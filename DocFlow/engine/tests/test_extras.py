"""Testes de: métricas, impressão digital do texto, simulador, retenção e retenção."""

import json
import os
import random
import time
import urllib.request
from types import SimpleNamespace

import fingerprint
import retention
import simular
from metrics import Metrics


# ── métricas ─────────────────────────────────────────────────────────────────
def test_metricas_formato_prometheus_e_escape():
    m = Metrics()
    m.describe("docs_total", "Docs")
    m.inc("docs_total", status="PROCESSED"); m.inc("docs_total", 2, status="PROCESSED")
    m.inc("docs_total", status='a"b\nc')
    m.observe("ocr_seconds", 1.5); m.observe("ocr_seconds", 0.5)
    m.gauge("fila", lambda: 7); m.gauge("quebrado", lambda: 1 / 0)
    out = m.render()
    assert '# TYPE docs_total counter' in out and 'docs_total{status="PROCESSED"} 3' in out
    assert 'status="a\\"b\\nc"' in out
    assert "ocr_seconds_sum 2" in out and "ocr_seconds_count 2" in out
    assert "fila 7" in out and "quebrado" not in out      # gauge quebrado não derruba o /metrics


def test_servidor_de_metricas_responde_so_em_metrics():
    m = Metrics(); m.inc("x_total")
    server = m.serve(0)
    try:
        port = server.server_address[1]
        body = urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=3).read().decode()
        assert "x_total 1" in body and server.server_address[0] == "127.0.0.1"
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/outro", timeout=3)
            raise AssertionError("deveria dar 404")
        except urllib.error.HTTPError as exc:
            assert exc.code == 404
    finally:
        server.shutdown()


# ── impressão digital do texto ───────────────────────────────────────────────
def _doc(rnd, n=400):
    vocab = [f"termo{i}" for i in range(3000)]
    weights = [1 / (i + 1) for i in range(3000)]
    return rnd.choices(vocab, weights, k=n)


def _ruido(tokens, rnd, taxa):
    return [t[:-1] + rnd.choice("xyzq") if rnd.random() < taxa else t for t in tokens]


def test_reescaneamento_com_ruido_de_ocr_e_detectado_e_documento_diferente_nao():
    rnd = random.Random(1)
    achou, falso, n = 0, 0, 100
    for _ in range(n):
        base = _doc(rnd)
        h = fingerprint.simhash(" ".join(base))
        achou += fingerprint.distance(h, fingerprint.simhash(" ".join(_ruido(base, rnd, .03)))) <= fingerprint.max_bits()
        falso += fingerprint.distance(h, fingerprint.simhash(" ".join(_doc(rnd)))) <= fingerprint.max_bits()
    assert achou >= 90          # medido: ~95%+ com 3% das palavras erradas
    assert falso <= 2           # medido: <1% contra documentos sem relação


def test_texto_curto_nao_gera_impressao():
    assert fingerprint.simhash("nota fiscal curta") is None


def test_limiar_configuravel_por_ambiente(monkeypatch):
    monkeypatch.setenv("DOCFLOW_SIMILARITY_BITS", "4")
    assert fingerprint.max_bits() == 4
    monkeypatch.setenv("DOCFLOW_SIMILARITY_BITS", "lixo")
    assert fingerprint.max_bits() == fingerprint.DEFAULT_MAX_BITS


def test_estado_acha_o_mais_parecido_dentro_do_limite(tmp_path):
    from state import StateStore
    st = StateStore(tmp_path / "s.db")
    st.add_fingerprint("a", 0b1111, "a.pdf"); st.add_fingerprint("b", (1 << 40) - 1, "b.pdf")
    assert st.nearest_fingerprint(0b1110, 2) == ("a.pdf", 1)
    assert st.nearest_fingerprint(1 << 60, 2) is None


# ── simulador ────────────────────────────────────────────────────────────────
CATS = [{"name": "FISCAL", "priority": 20, "keywords": ["NOTA FISCAL", "DANFE"]},
        {"name": "RH", "priority": 40, "keywords": ["HOLERITE", "FGTS"]}]


def test_simulador_mostra_antes_e_depois_sem_salvar(tmp_path, monkeypatch):
    f = tmp_path / "c.json"; f.write_text(json.dumps(CATS))
    monkeypatch.setenv("DOCFLOW_STATE_DIR", str(tmp_path))
    linhas = []
    rc = simular.main(["Contracheque digital com FGTS e DANFE", "--categorias", str(f), "--adicionar", "RH=contracheque"],
                      out=linhas.append)
    txt = "\n".join(linhas)
    assert rc == 0 and "RESULTADO ATUAL" in txt and "COM AS PALAVRAS ADICIONADAS" in txt
    antes, depois = txt.split("COM AS PALAVRAS")
    assert "=> FISCAL" in antes and "[vai para REVISÃO]" in antes    # empate 1x1: FISCAL por prioridade, a revisar
    assert "=> RH" in depois                         # a palavra nova vira o veredito (2 pontos: evidência ainda fraca -> revisão)
    assert json.loads(f.read_text()) == CATS               # nada foi alterado no arquivo


def test_explain_nao_muda_o_resultado_de_classify():
    from classifier import Classifier
    c = Classifier(CATS)
    for texto in ["holerite fgts", "danfe", "nada a ver", ""]:
        assert c.classify(texto).category == (c.explain(texto)[0]["category"] if c.explain(texto) else "GERAL")


# ── retenção: arquivo morto dentro do armazenamento ──────────────────────────
def test_retencao_nao_empurra_o_arquivo_morto_para_dentro_de_si_mesmo(tmp_path):
    storage = tmp_path / "Arquivo_Digital"; archive = storage / "Arquivo_Morto"
    f = storage / "FISCAL" / "2020" / "01" / "nota.pdf"
    f.parent.mkdir(parents=True); f.write_bytes(b"x")
    old = time.time() - 400 * 86400; os.utime(f, (old, old))
    cfg = SimpleNamespace(storage_dir=storage, archive_dir=archive, retention_days=90)
    outbox = SimpleNamespace(submit=lambda *a, **k: None)
    assert retention.run_cleanup(cfg, outbox, tmp_path) == 1
    assert retention.run_cleanup(cfg, outbox, tmp_path) == 0
    assert retention.run_cleanup(cfg, outbox, tmp_path) == 0
    assert [p for p in archive.rglob("*.pdf")] == [archive / "FISCAL" / "2020" / "01" / "nota.pdf"]
