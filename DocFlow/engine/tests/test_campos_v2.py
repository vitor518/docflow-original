"""V2: extração de campos (CNPJ, nota, valor, datas) e minimização de dados em categorias restritas."""

import json

import pytest

from fields import _cnpj_valid, extract_fields, to_json
from test_pipeline_e2e import FISCAL, drop, engine  # noqa: F401

CNPJ_OK = "11.222.333/0001-81"      # dígitos verificadores corretos
CNPJ_OK2 = "45.723.174/0001-10"
CNPJ_RUIM = "11.222.333/0001-80"    # dígito verificador errado


def test_cnpj_valido_e_invalido():
    assert _cnpj_valid("11222333000181") and _cnpj_valid("45723174000110")
    assert not _cnpj_valid("11222333000180") and not _cnpj_valid("00000000000000") and not _cnpj_valid("123")


def test_extrai_cnpj_valido_formatado_ou_so_digitos_e_ignora_invalido():
    t = f"Emitente CNPJ {CNPJ_OK} destinatário 45723174000110 e um número solto {CNPJ_RUIM} fim"
    assert extract_fields(t)["cnpj"] == [CNPJ_OK, CNPJ_OK2]


def test_cnpj_repetido_aparece_uma_vez_e_limita_a_tres():
    assert extract_fields(f"{CNPJ_OK} {CNPJ_OK} {CNPJ_OK}")["cnpj"] == [CNPJ_OK]


@pytest.mark.parametrize("texto,esperado", [
    ("NOTA FISCAL ELETRÔNICA Nº 1.234", "1234"),
    ("DANFE NF-e N° 000045678", "000045678"),
    ("NF-e nº 98765 série 1", "98765"),
    ("Número: 55123 emissão", "55123"),
])
def test_numero_da_nota(texto, esperado):
    assert extract_fields(texto)["numero_nota"] == esperado


def test_numero_da_nota_ausente_nao_inventa():
    assert "numero_nota" not in extract_fields("contrato sem nota, página 12 de 40")


@pytest.mark.parametrize("texto,esperado", [
    ("VALOR TOTAL DA NOTA R$ 1.234,56", "1234.56"),
    ("Total da nota: 98,00", "98.00"),
    ("valor total 12.345.678,90", "12345678.90"),
])
def test_valor_total_em_formato_decimal(texto, esperado):
    assert extract_fields(texto)["valor_total"] == esperado


def test_valor_que_nao_e_total_e_ignorado():
    assert "valor_total" not in extract_fields("Valor unitário R$ 10,00 quantidade 3")


def test_datas_validas_em_iso_e_ignora_impossiveis_e_fora_da_faixa():
    t = "emissão 05/03/2026 vencimento 31/02/2026 antiga 01/01/1850 futura 10/12/2026"
    assert extract_fields(t)["datas"] == ["2026-03-05", "2026-12-10"]


def test_texto_vazio_ou_sem_campos():
    assert extract_fields("") == {} and extract_fields("só prosa sem números relevantes") == {}


def test_to_json_compacto_e_limite():
    assert to_json({}) is None
    assert json.loads(to_json({"cnpj": [CNPJ_OK]})) == {"cnpj": [CNPJ_OK]}
    assert to_json({"x": "a" * 3000}) is None          # maior que a coluna do backend: não envia


# ── ponta a ponta no pipeline ────────────────────────────────────────────────────
NOTA = ["NOTA FISCAL ELETRONICA DANFE chave de acesso", f"CNPJ {CNPJ_OK}", "Nº 4.321", "VALOR TOTAL DA NOTA R$ 1.500,00",
        "emissão 05/03/2026", "base de calculo faturamento"]


def test_pipeline_envia_campos_extraidos_de_documento_fiscal(engine, backend):
    engine.pipeline.process(str(drop(engine, "nf.pdf", NOTA)))
    doc = backend.documents[0]
    assert doc["category"] == "FISCAL"
    campos = json.loads(doc["extractedFields"])
    assert campos["cnpj"] == [CNPJ_OK] and campos["numero_nota"] == "4321" and campos["valor_total"] == "1500.00"


def test_categoria_restrita_nao_envia_texto_nem_campos(engine, backend):
    rh = ["CONTRACHEQUE HOLERITE FGTS INSS", f"CNPJ empregador {CNPJ_OK}", "Salario liquido R$ 3.200,00 Funcionario Maria"]
    engine.pipeline.process(str(drop(engine, "rh.pdf", rh)))
    doc = backend.documents[0]
    assert doc["category"] == "RH"
    assert doc["textExcerpt"] == "" and doc["extractedFields"] is None
    assert "Maria" not in json.dumps(doc, ensure_ascii=False)         # nenhum dado pessoal sai do motor


def test_categoria_nao_restrita_continua_enviando_texto_para_busca(engine, backend):
    engine.pipeline.process(str(drop(engine, "nf2.pdf", NOTA)))
    assert "NOTA FISCAL" in backend.documents[0]["textExcerpt"].upper()


def test_numero_solto_so_em_contexto_fiscal_e_se_for_unico():
    assert extract_fields("DANFE\nemitente x\nNº 4.321")["numero_nota"] == "4321"
    assert "numero_nota" not in extract_fields("Contrato\nRua das Flores, Nº 1200")                     # sem contexto fiscal
    assert "numero_nota" not in extract_fields("NOTA FISCAL\nRua das Flores, Nº 1200\nNº 4.321")        # ambíguo: 2 candidatos
