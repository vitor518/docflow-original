"""
state.py — Estado local do motor (SQLite)
==========================================
Substitui os arquivos hashes_processados.json e pendentes.json.

Por que mudou: com 2+ workers, ler-modificar-gravar um JSON sem trava
perde registros (duas threads leem o mesmo estado e uma sobrescreve a
outra). Aqui toda escrita é serializada por lock + transação do SQLite,
e a reserva de hash é atômica (INSERT OR IGNORE).

Tabelas:
  hashes  — SHA-256 dos arquivos já aceitos (detecção de duplicata)
  outbox  — mensagens para o backend que ainda não foram confirmadas
  events  — histórico local, usado no relatório diário
  kv      — pequenos valores (ex.: data da última limpeza)
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path

MAX_ATTEMPTS = 12            # depois disso a mensagem vai para 'dead' (visível em métrica/heartbeat)
BACKOFF_BASE_SECONDS = 5
BACKOFF_MAX_SECONDS = 900


class StateStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.session = uuid.uuid4().hex   # identifica ESTE processo: reservas de outro processo são "antigas"
        with self._tx() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS hashes (
                    sha256 TEXT PRIMARY KEY, file_name TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS outbox (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, payload TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, ts TEXT NOT NULL,
                    status TEXT NOT NULL, category TEXT, name TEXT NOT NULL, note TEXT);
                CREATE INDEX IF NOT EXISTS idx_events_day ON events(day);
                CREATE TABLE IF NOT EXISTS fingerprints (
                    sha256 TEXT PRIMARY KEY, simhash TEXT NOT NULL, file_name TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                """
            )
            self._migrate(c)

    def _migrate(self, c: sqlite3.Connection) -> None:
        """Colunas novas (idempotente, preserva o que já existe)."""
        def add(table: str, column: str, ddl: str) -> None:
            cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            if column not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

        add("hashes", "state", "TEXT NOT NULL DEFAULT 'committed'")  # claimed -> committed
        add("hashes", "owner", "TEXT")
        add("hashes", "src_path", "TEXT")
        add("hashes", "dest_hint", "TEXT")       # pasta + nome previstos, para recuperar após uma queda
        add("hashes", "category", "TEXT")        # categoria do original: duplicatas herdam a restrição
        add("outbox", "next_attempt_at", "TEXT")
        add("outbox", "last_error", "TEXT")

    # ── infraestrutura ───────────────────────────────────────────────────────
    def _tx(self):
        store = self

        class _Ctx:
            def __enter__(self_inner):
                store._lock.acquire()
                self_inner.conn = sqlite3.connect(store.path, timeout=30)
                self_inner.conn.row_factory = sqlite3.Row
                self_inner.conn.execute("PRAGMA journal_mode=WAL")
                return self_inner.conn

            def __exit__(self_inner, exc_type, exc, tb):
                try:
                    if exc_type is None:
                        self_inner.conn.commit()
                    else:
                        self_inner.conn.rollback()
                finally:
                    self_inner.conn.close()
                    store._lock.release()
                return False

        return _Ctx()

    # ── hashes ───────────────────────────────────────────────────────────────
    def claim_hash(self, sha256: str, file_name: str, src_path: str = "", dest_hint: str = "") -> str | None:
        """
        Reserva o hash de forma atômica (estado 'claimed' até o arquivo ser movido E registrado).
        Retorna None se a reserva é nossa (arquivo novo, ou reserva ANTIGA de um processo que caiu no meio),
        ou o nome do original se já existe um documento aceito (duplicata de verdade).
        """
        now = datetime.now().isoformat()
        with self._tx() as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO hashes(sha256, file_name, created_at, state, owner, src_path, dest_hint) "
                "VALUES (?,?,?,?,?,?,?)", (sha256, file_name, now, "claimed", self.session, src_path, dest_hint))
            if cur.rowcount == 1:
                return None
            row = c.execute("SELECT file_name, state, owner FROM hashes WHERE sha256=?", (sha256,)).fetchone()
            if row is None:
                return "desconhecido"
            if row["state"] == "claimed" and row["owner"] != self.session:
                # reserva de um processo anterior que caiu antes de concluir: quem chegou agora assume
                c.execute("UPDATE hashes SET owner=?, src_path=?, dest_hint=?, file_name=? WHERE sha256=?",
                          (self.session, src_path, dest_hint, file_name, sha256))
                return None
            return row["file_name"]

    def lookup_hash(self, sha256: str) -> str | None:
        """Consulta sem reservar: nome do original, só se já estiver CONCLUÍDO (uma reserva em andamento não conta)."""
        with self._tx() as c:
            row = c.execute("SELECT file_name FROM hashes WHERE sha256=? AND state='committed'", (sha256,)).fetchone()
        return row["file_name"] if row else None

    def lookup_category(self, sha256: str) -> str | None:
        with self._tx() as c:
            row = c.execute("SELECT category FROM hashes WHERE sha256=?", (sha256,)).fetchone()
        return row["category"] if row else None

    def release_hash(self, sha256: str) -> None:
        """Desfaz a reserva quando o processamento falhou, permitindo nova tentativa."""
        with self._tx() as c:
            c.execute("DELETE FROM hashes WHERE sha256=? AND state='claimed'", (sha256,))

    def stale_claims(self) -> list[dict]:
        """Reservas deixadas por um processo anterior (queda entre reservar e concluir)."""
        with self._tx() as c:
            rows = c.execute("SELECT sha256, src_path, dest_hint FROM hashes WHERE state='claimed' AND "
                             "(owner IS NULL OR owner != ?)", (self.session,)).fetchall()
        return [dict(r) for r in rows]

    def commit_atomic(self, *, sha256: str | None = None, file_name: str = "", category: str | None = None,
                      fingerprint: tuple[int, str] | None = None, events: list[tuple] = (),
                      outbox: list[tuple[str, dict]] = ()) -> None:
        """
        UMA transação para tudo o que precisa ficar junto depois de mover um arquivo:
        conclui o hash, grava a impressão digital, o evento local e a mensagem para o backend.
        Ou tudo é gravado, ou nada (não existe "arquivado mas sem registro").
        """
        now = datetime.now()
        with self._tx() as c:
            if sha256:
                c.execute("UPDATE hashes SET file_name=?, state='committed', category=? WHERE sha256=?",
                          (file_name, category, sha256))
            if fingerprint is not None and sha256:
                c.execute("INSERT OR REPLACE INTO fingerprints(sha256, simhash, file_name) VALUES (?,?,?)",
                          (sha256, f"{fingerprint[0]:016x}", fingerprint[1]))
            for status, name, cat, note in events:
                c.execute("INSERT INTO events(day, ts, status, category, name, note) VALUES (?,?,?,?,?,?)",
                          (now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), status, cat, name, note))
            for kind, payload in outbox:
                c.execute("INSERT INTO outbox(kind, payload, created_at) VALUES (?,?,?)",
                          (kind, json.dumps(payload, ensure_ascii=False), now.isoformat()))

    # ── impressão digital do texto (duplicata por conteúdo) ──────────────────
    def add_fingerprint(self, sha256: str, simhash: int, file_name: str) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO fingerprints(sha256, simhash, file_name) VALUES (?,?,?)",
                      (sha256, f"{simhash:016x}", file_name))

    def nearest_fingerprint(self, simhash: int, max_bits: int) -> tuple[str, int] | None:
        """O documento já arquivado mais parecido (nome, distância), se estiver dentro do limite."""
        with self._tx() as c:
            rows = c.execute("SELECT simhash, file_name FROM fingerprints").fetchall()
        best: tuple[str, int] | None = None
        for r in rows:
            dist = (simhash ^ int(r["simhash"], 16)).bit_count()
            if dist <= max_bits and (best is None or dist < best[1]):
                best = (r["file_name"], dist)
        return best

    # ── outbox ───────────────────────────────────────────────────────────────
    def enqueue(self, kind: str, payload: dict) -> None:
        with self._tx() as c:
            c.execute(
                "INSERT INTO outbox(kind, payload, created_at) VALUES (?,?,?)",
                (kind, json.dumps(payload, ensure_ascii=False), datetime.now().isoformat()),
            )

    def pending(self, limit: int = 50) -> list[dict]:
        """Mensagens prontas para envio (as que estão em espera por falha anterior só voltam na hora marcada)."""
        now = datetime.now().isoformat()
        with self._tx() as c:
            rows = c.execute(
                "SELECT id, kind, payload, attempts FROM outbox WHERE status='pending' AND "
                "(next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id LIMIT ?", (now, limit)).fetchall()
        return [
            {"id": r["id"], "kind": r["kind"], "payload": json.loads(r["payload"]), "attempts": r["attempts"]}
            for r in rows
        ]

    def pending_count(self) -> int:
        with self._tx() as c:
            return c.execute("SELECT COUNT(*) FROM outbox WHERE status='pending'").fetchone()[0]

    def dead_count(self) -> int:
        with self._tx() as c:
            return c.execute("SELECT COUNT(*) FROM outbox WHERE status='dead'").fetchone()[0]

    def dead_letters(self, limit: int = 50) -> list[dict]:
        with self._tx() as c:
            rows = c.execute("SELECT id, kind, payload, attempts, last_error FROM outbox WHERE status='dead' "
                             "ORDER BY id LIMIT ?", (limit,)).fetchall()
        return [{"id": r["id"], "kind": r["kind"], "attempts": r["attempts"], "error": r["last_error"],
                 "payload": json.loads(r["payload"])} for r in rows]

    def requeue_dead(self) -> int:
        """Devolve as mensagens mortas à fila (use depois de corrigir a causa)."""
        with self._tx() as c:
            return c.execute("UPDATE outbox SET status='pending', attempts=0, next_attempt_at=NULL "
                             "WHERE status='dead'").rowcount

    def reset_backoff(self) -> None:
        """Na partida do motor: tenta de novo já (as esperas por falha de antes não fazem mais sentido)."""
        with self._tx() as c:
            c.execute("UPDATE outbox SET next_attempt_at=NULL WHERE status='pending'")

    def mark_sent(self, outbox_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM outbox WHERE id=?", (outbox_id,))

    def mark_attempt(self, outbox_id: int, error: str = "") -> bool:
        """
        Registra uma falha desta mensagem e a coloca em espera (backoff exponencial). Depois de MAX_ATTEMPTS
        ela vai para 'dead' em vez de travar a fila para sempre. Devolve True se morreu.
        """
        with self._tx() as c:
            row = c.execute("SELECT attempts FROM outbox WHERE id=?", (outbox_id,)).fetchone()
            attempts = (row["attempts"] if row else 0) + 1
            if attempts >= MAX_ATTEMPTS:
                c.execute("UPDATE outbox SET status='dead', attempts=?, last_error=? WHERE id=?",
                          (attempts, error[:300], outbox_id))
                return True
            delay = min(BACKOFF_BASE_SECONDS * 2 ** (attempts - 1), BACKOFF_MAX_SECONDS)
            c.execute("UPDATE outbox SET attempts=?, last_error=?, next_attempt_at=? WHERE id=?",
                      (attempts, error[:300], (datetime.now() + timedelta(seconds=delay)).isoformat(), outbox_id))
            return False

    def mark_dead(self, outbox_id: int, error: str = "") -> None:
        """Rejeitado em definitivo pelo backend (4xx): não adianta reenviar. Fica visível (métrica e heartbeat)."""
        with self._tx() as c:
            c.execute("UPDATE outbox SET status='dead', last_error=? WHERE id=?", (error[:300], outbox_id))

    # ── eventos / relatório ──────────────────────────────────────────────────
    def record_event(self, status: str, name: str, category: str | None = None, note: str = "") -> None:
        now = datetime.now()
        with self._tx() as c:
            c.execute(
                "INSERT INTO events(day, ts, status, category, name, note) VALUES (?,?,?,?,?,?)",
                (now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), status, category, name, note),
            )

    def events_for_day(self, day: str) -> list[dict]:
        with self._tx() as c:
            rows = c.execute("SELECT * FROM events WHERE day=? ORDER BY id", (day,)).fetchall()
        return [dict(r) for r in rows]

    # ── kv ───────────────────────────────────────────────────────────────────
    def get(self, key: str, default: str | None = None) -> str | None:
        with self._tx() as c:
            row = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        with self._tx() as c:
            c.execute("INSERT INTO kv(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, value))
