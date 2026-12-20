"""
Testes de regressão da V1 (auditoria). Cada teste leva o ID do achado que ele protege (F-0xx).
"""

import os
import time
from pathlib import Path

import pytest

import classifier
import ocr
import validators
from api_client import AUTH, NETWORK, OK, REJECT, RETRY
from hasher import sha256_file
from state import MAX_ATTEMPTS, StateStore
from test_pipeline_e2e import FISCAL, drop, engine  # noqa: F401  (fixture reutilizada)

RH = ["CONTRACHEQUE", "HOLERITE", "FGTS", "Salario liquido R$ 3.200,00", "Funcionario Maria"]


# ── F-002: queda entre reservar o hash e mover NÃO pode virar "duplicata de si mesmo" ──
def test_f002_reserva_antiga_de_processo_que_caiu_nao_gera_falsa_duplicata(engine, backend):
    src = drop(engine, "scan1.pdf", FISCAL)
    engine.state.claim_hash(sha256_file(str(src)), "scan1.pdf", src_path=str(src))
    engine.state.session = "outro-processo-anterior"          # simula: quem reservou morreu (sessão diferente)
    engine.state.session, antiga = "novo-processo", engine.state.session
    engine.pipeline.process(str(src))
    assert [d["status"] for d in backend.documents] == ["PROCESSED"]
    assert not list(engine.bootstrap.data_root.rglob("Duplicatas/*scan1*"))


def test_f002_reserva_de_outro_worker_em_andamento_continua_sendo_duplicata(engine):
    assert engine.state.claim_hash("abc", "a.pdf", src_path="/x/a.pdf") is None
    assert engine.state.claim_hash("abc", "b.pdf", src_path="/x/b.pdf") == "a.pdf"   # mesma sessão: duplicata
    assert engine.state.lookup_hash("abc") is None            # reserva não concluída não conta como "original"


def test_f002_f003_recuperacao_na_partida_libera_reserva_e_devolve_orfao_a_entrada(engine, backend):
    src = drop(engine, "scan2.pdf", FISCAL)
    digest = sha256_file(str(src))
    cfg = engine.cfgm.current
    dest_hint = cfg.storage_dir / "FISCAL" / "2026" / "01" / "2026-01-01_FISCAL_Nota.pdf"
    dest_hint.parent.mkdir(parents=True)
    engine.state.claim_hash(digest, "scan2.pdf", src_path=str(src), dest_hint=str(dest_hint))
    os.replace(src, dest_hint)                               # simula: moveu e morreu antes de registrar
    engine.state.session = "novo-processo"
    assert engine.pipeline.recover_stale_claims(cfg.input_dir) == 1
    assert not dest_hint.exists() and (cfg.input_dir / "scan2.pdf").exists()
    engine.pipeline.process(str(cfg.input_dir / "scan2.pdf"))
    assert [d["status"] for d in backend.documents] == ["PROCESSED"]
    assert engine.state.lookup_hash(digest)                    # agora concluído de verdade


def test_f002_reserva_de_arquivo_que_ainda_esta_na_entrada_so_e_liberada(engine):
    src = drop(engine, "scan3.pdf", FISCAL)
    engine.state.claim_hash("h3", "scan3.pdf", src_path=str(src))
    engine.state.session = "novo-processo"
    engine.pipeline.recover_stale_claims(engine.cfgm.current.input_dir)
    assert src.exists() and engine.state.stale_claims() == []


# ── F-003: falha ao registrar depois de mover => arquivo volta para a entrada ─────────
def test_f003_falha_ao_registrar_devolve_o_arquivo_e_libera_o_hash(engine, backend, monkeypatch):
    src = drop(engine, "scan4.pdf", FISCAL)
    digest = sha256_file(str(src))

    def quebra(**kw):
        raise OSError("disco do estado cheio")

    monkeypatch.setattr(engine.state, "commit_atomic", quebra)
    engine.pipeline.process(str(src))                         # a exceção é tratada dentro do process()
    cfg = engine.cfgm.current
    assert list(cfg.storage_dir.rglob("*.pdf")) == []         # nada ficou arquivado sem registro
    assert src.exists()                                       # o arquivo voltou (ou nunca saiu) da entrada
    assert list(cfg.quarantine_dir.glob("*.pdf")) == []       # e NÃO foi culpado: não vai para a quarentena
    assert engine.state.lookup_hash(digest) is None and engine.state.stale_claims() == []


def test_f003_registro_atomico_evento_e_mensagem_juntos(engine):
    engine.state.claim_hash("h", "a.pdf")
    engine.state.commit_atomic(sha256="h", file_name="x.pdf", category="RH",
                               events=[("PROCESSED", "x.pdf", "RH", "")], outbox=[("document", {"eventId": "1"})])
    assert engine.state.lookup_hash("h") == "x.pdf" and engine.state.lookup_category("h") == "RH"
    assert engine.state.pending_count() == 1 and len(engine.state.events_for_day(time.strftime("%Y-%m-%d"))) == 1


# ── F-001 (lado do motor): duplicata herda a categoria do original ───────────────────
def test_f001_duplicata_de_documento_de_rh_continua_em_rh(engine, backend):
    primeiro = drop(engine, "holerite1.pdf", RH)
    segundo = engine.cfgm.current.input_dir / "holerite2.pdf"
    segundo.write_bytes(primeiro.read_bytes())                           # cópia byte a byte => mesmo hash
    engine.pipeline.process(str(primeiro))
    engine.pipeline.process(str(segundo))
    original, copia = backend.documents
    assert original["category"] == "RH" and copia["status"] == "DUPLICATE" and copia["category"] == "RH"


def test_f001_categoria_com_nome_inseguro_cai_em_geral(engine, backend, monkeypatch):
    class Fake:
        category, confidence, matched, score = "../../etc", 1.0, ("X",), 9.0

    monkeypatch.setattr(engine.cfgm.current.classifier, "classify", lambda t: Fake)
    engine.pipeline.process(str(drop(engine, "x.pdf", FISCAL)))
    assert backend.documents[0]["category"] == "GERAL"
    assert ".." not in backend.documents[0]["relativePath"]


# ── F-010: fila de envio ────────────────────────────────────────────────────────────
def test_f010_mensagem_com_erro_persistente_nao_trava_as_outras(engine, backend):
    engine.state.enqueue("document", {"eventId": "venenosa"})
    for i in range(3):
        engine.state.enqueue("document", {"eventId": f"ok{i}"})
    orig = engine.outbox._client.send
    engine.outbox._client.send = lambda k, p: (RETRY, "HTTP 500") if p["eventId"] == "venenosa" else orig(k, p)
    assert engine.outbox.flush() == 3
    assert engine.state.pending_count() == 1                   # só a ruim ficou, em espera
    assert engine.outbox.flush() == 0                          # e está em espera (backoff), não é reenviada de imediato


def test_f010_mensagem_desiste_depois_de_varias_tentativas_e_fica_visivel(engine):
    engine.state.enqueue("document", {"eventId": "x"})
    item = engine.state.pending(1)[0]
    morreu = False
    for _ in range(MAX_ATTEMPTS):
        morreu = engine.state.mark_attempt(item["id"], "HTTP 500")
    assert morreu and engine.state.dead_count() == 1 and engine.state.pending_count() == 0
    assert engine.state.dead_letters()[0]["error"] == "HTTP 500"
    assert engine.state.requeue_dead() == 1 and engine.state.pending_count() == 1


def test_f010_chave_errada_nao_descarta_nada_e_sinaliza(engine):
    engine.state.enqueue("document", {"eventId": "a"})
    engine.outbox._client.send = lambda k, p: (AUTH, "HTTP 401")
    engine.outbox.flush()
    assert engine.state.pending_count() == 1 and engine.state.dead_count() == 0
    assert engine.outbox.auth_failing is True


def test_f010_sem_rede_interrompe_o_ciclo_sem_penalizar_a_mensagem(engine):
    engine.state.enqueue("document", {"eventId": "a"})
    engine.outbox._client.send = lambda k, p: (NETWORK, "ConnectionError")
    engine.outbox.flush()
    assert engine.state.pending(1)[0]["attempts"] == 0


def test_f010_rejeitada_fica_visivel_como_dead(engine):
    engine.state.enqueue("document", {"eventId": "a"})
    engine.outbox._client.send = lambda k, p: (REJECT, "HTTP 422: invalido")
    engine.outbox.flush()
    assert engine.state.dead_count() == 1 and "422" in engine.state.dead_letters()[0]["error"]


def test_f010_http_409_de_documento_e_tratado_como_entregue_e_404_de_arquivo_tenta_de_novo(backend):
    from api_client import BackendClient
    c = BackendClient(backend.url, "test-key", 3)
    backend.fail_with = 409
    assert c.send("document", {"eventId": "e"})[0] == OK
    backend.fail_with = 404
    assert c.send("archive", {"fromPath": "a"})[0] == RETRY
    assert c.send("document", {"eventId": "e"})[0] == REJECT


def test_f010_heartbeat_informa_mensagens_mortas(engine, backend):
    engine.state.enqueue("document", {"eventId": "a"})
    engine.state.mark_dead(engine.state.pending(1)[0]["id"], "x")
    engine._heartbeat()
    assert backend.heartbeats[-1]["deadLetters"] == 1 and backend.heartbeats[-1]["authFailing"] is False


# ── F-014: confiança precisa de evidência, não só de fatia ───────────────────────────
CATS = [{"name": "RH", "priority": 10, "keywords": ["FERIAS", "CONTRACHEQUE", "FGTS"]},
        {"name": "FISCAL", "priority": 20, "keywords": ["NOTA FISCAL", "DANFE"]}]


def test_f014_uma_palavra_so_nao_da_confianca_total_e_vai_para_revisao():
    r = classifier.Classifier(CATS).classify("segue a ferias coletivas combinada")
    assert r.category == "RH" and r.confidence < 0.6


def test_f014_evidencia_forte_mantem_confianca_alta():
    r = classifier.Classifier(CATS).classify("contracheque fgts ferias salario")
    assert r.category == "RH" and r.confidence == 1.0


def test_f014_frase_longa_conta_mais_que_palavra_solta():
    forte = classifier.Classifier(CATS).classify("nota fiscal danfe")
    assert forte.category == "FISCAL" and forte.confidence >= 0.6


# ── F-013 / F-029 ────────────────────────────────────────────────────────────────────
def test_f029_arquivo_parado_ha_tempo_nao_ocupa_o_worker_dormindo(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.4 x")
    old = time.time() - 60
    os.utime(f, (old, old))
    dormiu = []
    assert validators.wait_until_stable(str(f), sleep=dormiu.append) is True and dormiu == []


def test_f029_arquivo_recem_gravado_continua_esperando(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.4 x")
    dormiu = []
    assert validators.wait_until_stable(str(f), sleep=dormiu.append) is True and dormiu == [2]


# ── F-015 ────────────────────────────────────────────────────────────────────────────
def test_f015_pagina_gigante_nao_vai_para_o_ocr(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr, "_pages_too_large", lambda *a, **k: True)
    text, err = ocr._ocr(str(tmp_path / "x.pdf"), "por", 300, 5)
    assert text == "" and "grande demais" in err


def test_f015_tempo_excedido_vira_mensagem_clara(tmp_path, monkeypatch):
    import pdf2image

    def lento(*a, **k):
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(ocr, "_pages_too_large", lambda *a, **k: False)
    monkeypatch.setattr(pdf2image, "convert_from_path", lento)
    assert ocr._ocr("x.pdf", "por", 300, 5)[1] == "OCR excedeu o tempo limite"
    # o limite é repassado às ferramentas externas
    assert ocr.OCR_TIMEOUT_SECONDS > 0


# ── migração do estado antigo ───────────────────────────────────────────────────────
def test_estado_antigo_e_migrado_sem_perder_hashes(tmp_path):
    import sqlite3
    db = tmp_path / "s.db"
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE hashes (sha256 TEXT PRIMARY KEY, file_name TEXT NOT NULL, created_at TEXT NOT NULL);"
                      "INSERT INTO hashes VALUES ('h','velho.pdf','2025-01-01');"
                      "CREATE TABLE outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, payload TEXT NOT NULL,"
                      " status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);")
    con.commit(); con.close()
    st = StateStore(db)
    assert st.lookup_hash("h") == "velho.pdf"                   # registros antigos contam como concluídos
    assert st.claim_hash("h", "novo.pdf") == "velho.pdf"
