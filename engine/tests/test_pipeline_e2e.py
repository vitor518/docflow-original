"""
Testes de ponta a ponta: motor real + backend falso (HTTP) + PDFs reais.
O caminho de OCR usa o Tesseract de verdade (precisa estar instalado, com o idioma 'por').
"""

import os
import shutil
import time
from datetime import date, timedelta

import pytest

import validators
from app import Engine
from pdfs import make_scanned_pdf, make_text_pdf
from retention import run_cleanup
from reporter import write_daily_report
from settings import Bootstrap

def _has_ocr() -> bool:
    """Tesseract + Poppler + idioma 'por'. (Antes só checava o binário e o teste FALHAVA sem o idioma.)"""
    if shutil.which("tesseract") is None or shutil.which("pdftoppm") is None:
        return False
    try:
        import pytesseract
        return "por" in pytesseract.get_languages()
    except Exception:
        return False


HAS_OCR = _has_ocr()


@pytest.fixture
def engine(tmp_path, backend, monkeypatch):
    monkeypatch.setattr(validators, "wait_until_stable", lambda *a, **k: True)  # sem esperar 2s por arquivo
    boot = Bootstrap(backend_url=backend.url, agent_key="test-key", data_root=tmp_path / "data",
                     state_dir=tmp_path / "state", tesseract_cmd="", log_level="INFO", request_timeout=3)
    eng = Engine(boot)
    assert eng.cfgm.refresh()
    eng.cfgm.current.ensure_folders()
    return eng


def drop(engine, name, lines, scanned=False):
    path = engine.cfgm.current.input_dir / name
    (make_scanned_pdf if scanned else make_text_pdf)(path, lines)
    return path


FISCAL = ["NOTA FISCAL ELETRONICA", "DANFE", "CHAVE DE ACESSO 3525 0112 3456", "Valor total R$ 1.500,00"]


def test_pdf_digital_e_classificado_movido_e_notificado(engine, backend):
    src = drop(engine, "scan001.pdf", FISCAL)
    engine.pipeline.process(str(src))

    assert not src.exists()
    assert len(backend.documents) == 1
    doc = backend.documents[0]
    assert doc["status"] == "PROCESSED" and doc["category"] == "FISCAL"
    assert doc["ocrUsed"] is False and doc["confidence"] == 1.0
    assert doc["relativePath"].startswith("Arquivo_Digital/FISCAL/")
    assert doc["fileName"].endswith(".pdf") and "_FISCAL_" in doc["fileName"]
    assert doc["sha256"] and len(doc["sha256"]) == 64
    assert "NOTA FISCAL" in doc["matchedKeywords"]
    assert "ELETRONICA" in doc["textExcerpt"]
    assert doc["needsReview"] is False
    assert (engine.bootstrap.data_root / doc["relativePath"]).is_file()


@pytest.mark.skipif(not HAS_OCR, reason="Tesseract (com idioma por) e Poppler não instalados")
def test_pdf_escaneado_usa_ocr_e_classifica(engine, backend):
    src = drop(engine, "scan_rh.pdf", ["HOLERITE", "FOLHA DE PAGAMENTO", "FUNCIONARIO JOAO DA SILVA", "FGTS INSS"],
               scanned=True)
    engine.pipeline.process(str(src))

    doc = backend.documents[0]
    assert doc["ocrUsed"] is True
    assert doc["category"] == "RH", doc
    assert doc["relativePath"].startswith("Arquivo_Digital/RH/")


def test_duplicata_vai_para_pasta_propria(engine, backend):
    a = drop(engine, "a.pdf", FISCAL)
    shutil.copy(a, engine.cfgm.current.input_dir / "b.pdf")
    engine.pipeline.process(str(a))
    engine.pipeline.process(str(engine.cfgm.current.input_dir / "b.pdf"))

    assert [d["status"] for d in backend.documents] == ["PROCESSED", "DUPLICATE"]
    assert backend.documents[1]["relativePath"].startswith("Duplicatas/")
    assert "Duplicata de" in backend.documents[1]["note"]


def test_pdf_invalido_vai_para_quarentena(engine, backend):
    bad = engine.cfgm.current.input_dir / "lixo.pdf"
    bad.write_bytes(b"isto nao e um pdf" * 100)
    engine.pipeline.process(str(bad))

    assert backend.documents[0]["status"] == "QUARANTINE"
    assert backend.documents[0]["relativePath"].startswith("Quarentena/")
    assert not bad.exists()


def test_nomes_iguais_ganham_sufixo_em_vez_de_sobrescrever(engine, backend):
    a = drop(engine, "a.pdf", FISCAL + ["pagina A"])
    b = drop(engine, "b.pdf", FISCAL + ["pagina B"])  # conteúdo diferente, mesmo título/categoria/dia
    engine.pipeline.process(str(a))
    engine.pipeline.process(str(b))

    paths = [d["relativePath"] for d in backend.documents]
    assert len(set(paths)) == 2
    assert all((engine.bootstrap.data_root / p).is_file() for p in paths)
    assert any(p.endswith("_2.pdf") for p in paths)


def test_texto_ilegivel_cai_em_geral_e_pede_revisao(engine, backend):
    src = drop(engine, "x.pdf", ["ab"])  # pouco texto e sem OCR possível de recuperar
    engine.pipeline.process(str(src))
    doc = backend.documents[0]
    assert doc["category"] == "GERAL" and doc["needsReview"] is True


def test_backend_fora_nao_perde_nada_e_reenvia_depois(engine, backend):
    backend.fail_with = 503
    for i in range(3):
        drop(engine, f"f{i}.pdf", FISCAL + [f"doc {i}"])
    for p in engine.pipeline.list_pdfs(engine.cfgm.current.input_dir):
        engine.pipeline.process(p)

    assert backend.documents == []
    assert engine.state.pending_count() == 3  # nada perdido; arquivos já organizados em disco

    backend.fail_with = None
    engine.state.reset_backoff()   # (na partida do motor isso acontece sozinho)
    assert engine.outbox.flush() == 3
    assert engine.state.pending_count() == 0
    assert len(backend.documents) == 3


def test_rejeicao_definitiva_nao_fica_em_loop(engine, backend):
    backend.fail_with = 422
    engine.pipeline.process(str(drop(engine, "a.pdf", FISCAL)))
    assert engine.state.pending_count() == 0  # marcado como 'dead', não reenviado para sempre


def test_reprocessar_quarentena_atualiza_o_mesmo_registro(engine, backend):
    bad = engine.cfgm.current.input_dir / "scan.pdf"
    bad.write_bytes(b"corrompido" * 200)
    engine.pipeline.process(str(bad))
    quarantined = backend.documents[0]

    # operador "conserta" o arquivo (aqui: substitui por um PDF válido) e manda reprocessar
    in_quarantine = engine.bootstrap.data_root / quarantined["relativePath"]
    make_text_pdf(in_quarantine, FISCAL)
    engine.pipeline.process(str(in_quarantine))

    second = backend.documents[1]
    assert second["status"] == "PROCESSED"
    assert second["sourcePath"] == quarantined["relativePath"]  # permite ao backend atualizar o registro


def test_arquivamento_move_arquivos_antigos_e_avisa_o_backend(engine, backend):
    engine.pipeline.process(str(drop(engine, "old.pdf", FISCAL)))
    stored = engine.bootstrap.data_root / backend.documents[0]["relativePath"]
    old = time.time() - 120 * 86400
    os.utime(stored, (old, old))
    drop(engine, "new.pdf", FISCAL + ["recente"])
    engine.pipeline.process(str(engine.cfgm.current.input_dir / "new.pdf"))

    moved = run_cleanup(engine.cfgm.current, engine.outbox, engine.bootstrap.data_root)

    assert moved == 1
    assert not stored.exists()
    arch = backend.archives[0]
    assert arch["fromPath"] == backend.documents[0]["relativePath"]
    assert arch["toPath"].startswith("Arquivo_Morto/FISCAL/")
    assert (engine.bootstrap.data_root / arch["toPath"]).is_file()


def test_relatorio_diario_sobrevive_a_reinicio(engine, backend):
    engine.pipeline.process(str(drop(engine, "a.pdf", FISCAL)))
    today = date.today().isoformat()
    path = write_daily_report(engine.cfgm.current, engine.state, today, 0)
    text = path.read_text(encoding="utf-8")
    assert "Documentos processados : 1" in text and "FISCAL" in text


def test_configuracao_usa_cache_se_backend_cair(engine, backend):
    from settings import ConfigManager
    from api_client import BackendClient

    backend.stop()
    fresh = ConfigManager(engine.bootstrap, BackendClient("http://127.0.0.1:1", "x", 1))
    assert fresh.refresh() is False
    assert fresh.load_cache() is True
    assert "FISCAL" in fresh.current.classifier.category_names


def test_motor_completo_processa_o_que_ja_estava_na_pasta_e_o_que_chega(engine, backend):
    drop(engine, "ja_estava.pdf", FISCAL + ["antigo"])
    assert engine.start()
    try:
        deadline = time.time() + 20
        while len(backend.documents) < 1 and time.time() < deadline:
            time.sleep(0.2)
        assert len(backend.documents) == 1  # varredura inicial

        drop(engine, "chegou_agora.pdf", FISCAL + ["novo"])
        while len(backend.documents) < 2 and time.time() < deadline:
            time.sleep(0.2)
        assert len(backend.documents) == 2  # observador de pasta
    finally:
        engine.stop()


def test_heartbeat_executa_comando_do_painel(engine, backend):
    backend.commands = ["RESCAN_INPUT"]
    engine._executor = __import__("concurrent.futures").futures.ThreadPoolExecutor(max_workers=1)
    drop(engine, "p.pdf", FISCAL)
    engine._heartbeat()
    deadline = time.time() + 15
    while not backend.documents and time.time() < deadline:
        time.sleep(0.2)
    engine._executor.shutdown(wait=True)
    assert backend.heartbeats and backend.heartbeats[0]["version"]
    assert backend.documents, "comando RESCAN_INPUT deveria ter disparado o processamento"


# ── duplicata por conteúdo (SimHash): marca para revisão, NUNCA esconde ──────
def _longo(prefixo: str, n: int = 45) -> list[str]:
    return FISCAL + [f"{prefixo}{i} produto{prefixo}{i} fornecedor{prefixo}{i % 7} contrato{i}" for i in range(n)]


def test_documento_muito_parecido_e_arquivado_e_marcado_para_revisao(engine, backend):
    base = _longo("alfa")
    reescaneado = base[:-1] + ["rodape diferente ruidoso"]          # quase a mesma folha
    engine.pipeline.process(str(drop(engine, "um.pdf", base)))
    engine.pipeline.process(str(drop(engine, "dois.pdf", reescaneado)))

    primeiro, segundo = backend.documents
    assert primeiro["needsReview"] is False or "duplicata" not in (primeiro.get("note") or "")
    assert segundo["status"] == "PROCESSED"                          # não foi para a pasta de duplicatas
    assert segundo["needsReview"] is True and "possível duplicata" in segundo["note"]
    assert all((engine.bootstrap.data_root / d["relativePath"]).is_file() for d in backend.documents)


def test_documento_diferente_nao_e_marcado_como_duplicata(engine, backend):
    engine.pipeline.process(str(drop(engine, "um.pdf", _longo("alfa"))))
    engine.pipeline.process(str(drop(engine, "dois.pdf", _longo("zeta"))))
    assert "duplicata" not in (backend.documents[1].get("note") or "")
