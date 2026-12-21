import os

import validators


def test_estavel_apos_primeira_espera(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"x" * 100)
    waited = []
    assert validators.wait_until_stable(str(f), sleep=waited.append) is True
    assert waited == [2]  # antes eram necessários >= 7s (2s + 5s)


def test_instavel_enquanto_cresce(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"x")

    def grow(_):
        with open(f, "ab") as fh:
            fh.write(b"yyyy")

    assert validators.wait_until_stable(str(f), sleep=grow) is False


def test_arquivo_que_some(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"x")
    assert validators.wait_until_stable(str(f), sleep=lambda _: os.remove(f)) is False


def test_pdf_valido_e_truncado(tmp_path):
    ok = tmp_path / "ok.pdf"
    ok.write_bytes(b"%PDF-1.4\n" + b"0" * 500 + b"\n%%EOF\n")
    assert validators.is_valid_pdf(str(ok), 100)

    truncated = tmp_path / "cut.pdf"
    truncated.write_bytes(b"%PDF-1.4\n" + b"0" * 5000)  # sem %%EOF
    assert not validators.is_valid_pdf(str(truncated), 100)

    not_pdf = tmp_path / "x.pdf"
    not_pdf.write_bytes(b"MZ" + b"0" * 500)
    assert not validators.is_valid_pdf(str(not_pdf), 100)

    tiny = tmp_path / "t.pdf"
    tiny.write_bytes(b"%PDF-1.4\n%%EOF")
    assert not validators.is_valid_pdf(str(tiny), 100)


def test_disco_em_pasta_inexistente_nao_bloqueia(tmp_path):
    assert validators.enough_disk(str(tmp_path / "nao" / "existe"), 0.0001)
