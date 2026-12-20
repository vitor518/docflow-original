"""
pipeline.py — Pipeline de processamento de um PDF
==================================================
  1. estabilidade   o scanner terminou de gravar?
  2. validação      é PDF íntegro?
  3. disco          há espaço?
  4. duplicata      SHA-256 já conhecido?
  5. extração       texto digital ou OCR (uma passada)
  6. classificação  palavras-chave com pontuação
  7. nome/destino   AAAA-MM-DD_CATEGORIA_Titulo.pdf em categoria/ano/mês
  8. entrega        outbox -> backend

Falhas temporárias (disco cheio, arquivo ainda em gravação) deixam o arquivo
na pasta de entrada: a varredura periódica tenta de novo. Falhas definitivas
(PDF inválido, erro inesperado) vão para a quarentena.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fingerprint
import ocr
import validators
from fields import extract_fields, to_json
from classifier import GENERAL
from hasher import sha256_file
from metrics import METRICS
from outbox import Outbox
from paths import move_unique, rel_posix
from settings import ConfigManager, RuntimeConfig
from state import StateStore

log = logging.getLogger("docflow.pipeline")

REVIEW_THRESHOLD = 0.6  # confiança abaixo disso vai para a fila de revisão
EXCERPT_CHARS = 4000
_SAFE_CATEGORY = re.compile(r"^[A-Za-z0-9_]{1,40}$")  # categoria vira nome de pasta: nada de '..', '/' etc.


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class StateWriteError(Exception):
    """Não foi possível registrar o resultado (estado local/disco). O arquivo NÃO é culpado: não vai para a quarentena."""


class Pipeline:
    def __init__(self, cfgm: ConfigManager, state: StateStore, outbox: Outbox, data_root: Path):
        self._cfgm = cfgm
        self._state = state
        self._outbox = outbox
        self._root = data_root
        self._inflight: set[str] = set()
        self._lock = threading.Lock()

    # ── ponto de entrada ─────────────────────────────────────────────────────
    def process(self, path: str) -> None:
        cfg = self._cfgm.current
        if cfg is None:
            log.warning("Configuração indisponível; adiando %s", os.path.basename(path))
            return
        key = os.path.abspath(path)
        with self._lock:
            if key in self._inflight:  # evento duplo do watchdog, ou arquivo já em andamento
                return
            self._inflight.add(key)
        try:
            self._run(key, cfg)
        except StateWriteError:
            log.exception("Não consegui registrar o resultado de %s; o arquivo continua na entrada para nova tentativa.",
                          os.path.basename(key))
        except Exception as exc:
            log.exception("Erro inesperado ao processar %s", os.path.basename(key))
            self._quarantine(key, cfg, f"Erro inesperado: {exc.__class__.__name__}: {exc}"[:300])
        finally:
            with self._lock:
                self._inflight.discard(key)

    # ── etapas ───────────────────────────────────────────────────────────────
    def _run(self, path: str, cfg: RuntimeConfig) -> None:
        name = os.path.basename(path)
        if not os.path.exists(path):
            return
        log.info("─" * 50)
        log.info("Novo arquivo: %s", name)

        if not validators.wait_until_stable(path):
            log.warning("Arquivo ainda instável; será reavaliado na próxima varredura: %s", name)
            return

        if not validators.is_valid_pdf(path, cfg.min_file_bytes):
            self._quarantine(path, cfg, "PDF inválido, vazio ou truncado")
            return

        if not validators.enough_disk(str(cfg.storage_dir), cfg.disk_alert_gb):
            return  # transitório: continua na entrada

        digest = sha256_file(path)
        if digest is None:
            return
        original = self._state.lookup_hash(digest)
        if original:
            self._duplicate(path, cfg, digest, original)
            return

        size = os.path.getsize(path)
        t0 = time.monotonic()
        result = ocr.extract(
            path,
            language=cfg.ocr_language,
            dpi=cfg.ocr_dpi,
            max_pages=cfg.ocr_max_pages,
            min_chars=cfg.min_text_chars,
        )
        METRICS.observe("docflow_ocr_seconds", time.monotonic() - t0, ocr="sim" if result.used_ocr else "nao")
        usable = ocr.text_usable(result.text, cfg.min_text_chars)
        classification = cfg.classifier.classify(result.text if usable else "")
        title = ocr.build_title(result.text, cfg.title_words) if usable else "Documento"
        fp = fingerprint.simhash(result.text) if usable else None
        similar = self._state.nearest_fingerprint(fp, fingerprint.max_bits()) if fp is not None else None

        category = classification.category
        if not _SAFE_CATEGORY.match(category):  # defesa em profundidade: o nome vem do backend
            log.error("Nome de categoria inseguro ignorado: %r", category)
            category = GENERAL
        now = datetime.now()
        final_name = f"{now:%Y-%m-%d}_{category}_{title}.pdf"
        dest_dir = cfg.storage_dir / category / str(now.year) / f"{now.month:02d}"

        # Reserva atômica do hash (estado "claimed"). Só vira definitiva ("committed") na MESMA transação que
        # grava o evento e a mensagem ao backend; se o processo cair no meio, `recover_stale_claims` resolve.
        existing = self._state.claim_hash(digest, name, src_path=path, dest_hint=str(dest_dir / final_name))
        if existing is not None:
            self._duplicate(path, cfg, digest, existing)
            return
        try:
            dest = move_unique(path, dest_dir, final_name)
        except Exception:
            self._state.release_hash(digest)
            raise

        needs_review = category == GENERAL or classification.confidence < REVIEW_THRESHOLD
        note = result.error or ("" if usable else "Texto ilegível ou insuficiente")
        if similar:  # NÃO esconde: o documento é arquivado normalmente e vai para a fila de revisão
            needs_review = True
            note = (note + " " if note else "") + f"Texto muito parecido com {similar[0]} (possível duplicata)."
        # Minimização de dados: de categoria restrita (RH etc.) não vai texto nem campos para o banco do painel.
        restricted = cfg.classifier.is_restricted(category)
        excerpt = "" if restricted else result.text[:EXCERPT_CHARS]
        fields_json = None if (restricted or not usable) else to_json(extract_fields(result.text))
        log.info("Concluído: %s (categoria %s, confiança %.0f%%)", dest.name, category,
                 classification.confidence * 100)
        try:
            self._report(
                "PROCESSED", original_name=name, file_name=dest.name, path=dest, source=path, category=category,
                digest=digest, size=size, pages=result.page_count, ocr_used=result.used_ocr,
                confidence=classification.confidence, matched=classification.matched,
                excerpt=excerpt, extracted_fields=fields_json, needs_review=needs_review, note=note,
                commit_hash=True, fingerprint=(fp, dest.name) if fp is not None else None,
            )
        except Exception:
            # Não conseguiu registrar (ex.: disco do estado cheio). Devolve o arquivo à entrada para
            # reprocessar depois, em vez de deixá-lo arquivado e invisível.
            self._put_back(dest, Path(path), digest)
            raise StateWriteError("falha ao registrar o resultado") from None

    def _put_back(self, archived: Path, original: Path, digest: str) -> None:
        try:
            back = move_unique(archived, original.parent, original.name)
            log.warning("Falha ao registrar; arquivo devolvido à entrada: %s", back.name)
        except Exception as exc:
            log.error("Não foi possível devolver %s à entrada: %s (a reserva continua; será recuperada ao reiniciar)",
                      archived, exc)
            return
        self._state.release_hash(digest)

    def recover_stale_claims(self, input_dir: Path) -> int:
        """
        Roda na partida do motor. Para cada reserva deixada por um processo que caiu no meio:
          * o arquivo ainda está na entrada      -> só libera a reserva (será processado normalmente);
          * o arquivo já foi movido mas sem registro -> devolve à entrada e libera (será reprocessado e registrado).
        """
        fixed = 0
        for claim in self._state.stale_claims():
            digest, src = claim["sha256"], claim["src_path"]
            if src and os.path.exists(src):
                self._state.release_hash(digest)
                fixed += 1
                continue
            orphan = self._find_orphan(claim["dest_hint"], digest)
            if orphan is not None:
                self._put_back(orphan, input_dir / Path(src or orphan.name).name, digest)
            else:
                self._state.release_hash(digest)
            fixed += 1
        if fixed:
            log.warning("Recuperadas %d reserva(s) de hash deixadas por uma interrupção.", fixed)
        return fixed

    @staticmethod
    def _find_orphan(dest_hint: str, digest: str) -> Path | None:
        if not dest_hint:
            return None
        hint = Path(dest_hint)
        if not hint.parent.is_dir():
            return None
        stem, ext = os.path.splitext(hint.name)
        for candidate in sorted(hint.parent.iterdir()):
            if candidate.is_file() and candidate.suffix == ext and (
                    candidate.name == hint.name or re.fullmatch(re.escape(stem) + r"_\d+" + re.escape(ext), candidate.name)):
                if sha256_file(str(candidate)) == digest:
                    return candidate
        return None

    def _duplicate(self, path: str, cfg: RuntimeConfig, digest: str, original: str) -> None:
        name = os.path.basename(path)
        log.warning("Duplicata de '%s': %s", original, name)
        # A duplicata herda a categoria do original: se o original é restrito (RH), a cópia também é.
        category = self._state.lookup_category(digest) or GENERAL
        dest = move_unique(path, cfg.duplicates_dir, name)
        self._report(
            "DUPLICATE", original_name=name, file_name=dest.name, path=dest, source=path, category=category,
            digest=digest, size=os.path.getsize(dest), note=f"Duplicata de {original}",
        )

    def _quarantine(self, path: str, cfg: RuntimeConfig, reason: str) -> None:
        name = os.path.basename(path)
        if not os.path.exists(path):
            return
        try:
            if Path(path).resolve().parent == cfg.quarantine_dir.resolve():
                dest = Path(path)  # reprocessamento falhou de novo: fica onde está
            else:
                dest = move_unique(path, cfg.quarantine_dir, name)
        except Exception as exc:
            log.error("Não foi possível mover para quarentena: %s", exc)
            self._report("FAILED", original_name=name, file_name=name, path=Path(path), source=path,
                         note=f"{reason} (e falha ao mover: {exc})"[:300])
            return
        log.warning("Quarentena [%s]: %s", reason, name)
        self._report("QUARANTINE", original_name=name, file_name=dest.name, path=dest, source=path, note=reason)

    # ── entrega ──────────────────────────────────────────────────────────────
    def _report(self, status: str, *, original_name: str, file_name: str, path: Path, source: str,
                category: str = GENERAL, digest: str | None = None, size: int = 0, pages: int = 0,
                ocr_used: bool = False, confidence: float = 0.0, matched=(), excerpt: str = "",
                extracted_fields: str | None = None, needs_review: bool = False, note: str = "", commit_hash: bool = False,
                fingerprint: tuple[int, str] | None = None) -> None:
        payload = {
            "eventId": str(uuid.uuid4()),
            "originalName": original_name,
            "fileName": file_name,
            "relativePath": rel_posix(path, self._root),
            "sourcePath": rel_posix(source, self._root),  # onde o arquivo estava antes (p/ reprocessamento)
            "category": category,
            "status": status,
            "sha256": digest,
            "sizeBytes": size,
            "pageCount": pages,
            "ocrUsed": ocr_used,
            "confidence": confidence,
            "matchedKeywords": ", ".join(matched)[:500],
            "textExcerpt": excerpt,
            "extractedFields": extracted_fields,
            "needsReview": needs_review,
            "note": note,
            "processedAt": _now_iso(),
        }
        # evento local + mensagem ao backend (+ hash definitivo, quando for o caso) na MESMA transação
        self._state.commit_atomic(
            sha256=digest if commit_hash else None, file_name=file_name, category=category,
            fingerprint=fingerprint, events=[(status, file_name, category, note)], outbox=[("document", payload)])
        METRICS.inc("docflow_documents_total", status=status)
        self._outbox.flush()

    # ── utilitário usado pelo reprocessamento ────────────────────────────────
    def list_pdfs(self, directory: Path) -> list[str]:
        if not directory.exists():
            return []
        return sorted(str(p) for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")


