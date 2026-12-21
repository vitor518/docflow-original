"""Testes do classificador. Os 15 primeiros portam a suíte original; o restante cobre os bugs corrigidos."""

import pytest

from classifier import GENERAL, Classifier, normalize
from conftest import CATEGORIES

clf = Classifier(CATEGORIES)


@pytest.mark.parametrize("text,expected", [
    ("ORDEM DE PRODUCAO Nº 4872 LOTE 221B LINHA 3", "PRODUCAO"),
    ("ORDEM DE PRODUÇÃO - FICHA TÉCNICA APROVADA", "PRODUCAO"),
    ("NOTA FISCAL ELETRÔNICA NF-E DANFE CNPJ 12.345.678/0001-99", "FISCAL"),
    ("DANFE DOCUMENTO AUXILIAR DA NOTA FISCAL ELETRÔNICA", "FISCAL"),
    ("ROMANEIO DE CARGA TRANSPORTADORA EXPRESSO NORTE", "LOGISTICA"),
    ("CONHECIMENTO DE TRANSPORTE ELETRÔNICO CT-E Nº 00123", "LOGISTICA"),
    ("HOLERITE FOLHA DE PAGAMENTO FUNCIONÁRIO JANEIRO 2025", "RH"),
    ("CONTRATO DE TRABALHO ADMISSÃO CLT INSS FGTS", "RH"),
    ("LAUDO DE INSPEÇÃO DE QUALIDADE APROVADO", "QUALIDADE"),
    ("REGISTRO DE NÃO CONFORMIDADE PRODUTO FORA DO PADRÃO", "QUALIDADE"),
    ("MEMORANDO INTERNO REUNIÃO DIRETORIA PAUTA", GENERAL),
    ("", GENERAL),
    ("   ", GENERAL),
    ("OP 5432 LOTE 881 LINHA 7", "PRODUCAO"),
    ("NOTA FISCAL valor total da nota r$ 1.500,00", "FISCAL"),  # minúsculas
])
def test_original_suite(text, expected):
    assert clf.classify(text).category == expected


# ── regressões dos bugs da versão anterior ────────────────────────────────────
def test_sigla_nao_casa_dentro_de_palavra_cte():
    # antes: "CARACTERISTICAS" continha "CTE" e virava LOGISTICA
    assert clf.classify("CARACTERISTICAS TECNICAS DO EQUIPAMENTO").category == GENERAL


def test_lote_nao_casa_dentro_de_loteamento():
    # antes: "LOTEAMENTO" continha "LOTE" e virava PRODUCAO
    assert clf.classify("LOTEAMENTO RESIDENCIAL MATRICULA DO IMOVEL").category == GENERAL


def test_acento_dos_dois_lados():
    c = Classifier([{"name": "RH", "priority": 1, "keywords": ["Admissão", "FÉRIAS"]}])
    assert c.classify("exame de admissao").category == "RH"
    assert c.classify("PROGRAMAÇÃO DE FERIAS").category == "RH"


def test_pontuacao_vence_ordem_da_lista():
    # antes: 'FICHA TECNICA' (PRODUCAO, 1a da lista) ganhava de 'CONTRATO DE TRABALHO' (RH)
    r = clf.classify("CONTRATO DE TRABALHO - FICHA TECNICA DO CARGO")
    assert r.category == "RH"


def test_empate_resolvido_por_prioridade():
    c = Classifier([
        {"name": "B", "priority": 2, "keywords": ["ALFA"]},
        {"name": "A", "priority": 1, "keywords": ["BETA"]},
    ])
    assert c.classify("ALFA BETA").category == "A"


def test_confianca_e_palavras_encontradas():
    r = clf.classify("NOTA FISCAL ELETRONICA DANFE")
    assert r.category == "FISCAL" and r.confidence == 1.0
    assert set(r.matched) == {"NOTA FISCAL", "DANFE"}


def test_confianca_cai_com_categorias_concorrentes():
    # LOGISTICA = 3 pontos, FISCAL = 1 ponto -> vence com 75% de confiança
    r = clf.classify("ROMANEIO DESPACHO TRANSPORTADORA DANFE")
    assert r.category == "LOGISTICA" and r.confidence == 0.75


def test_empate_entre_categorias_reais_vai_para_a_mais_prioritaria():
    # FISCAL = 'NOTA FISCAL'(2) + 'DANFE'(1) = 3 ; LOGISTICA = 3 palavras soltas = 3
    r = clf.classify("NOTA FISCAL DANFE ROMANEIO DESPACHO TRANSPORTADORA")
    assert r.category == "FISCAL" and r.confidence == 0.5


def test_repeticao_excessiva_nao_domina():
    # 'LOTE' repetido 50x vale no máximo 3 acertos; 'NOTA FISCAL' (2 palavras) x1 = 2
    r = clf.classify("LOTE " * 50 + "NOTA FISCAL NOTA FISCAL")
    assert r.category == "FISCAL"  # 2 frases x2 palavras = 4 > 3


def test_categoria_geral_nao_pode_ser_cadastrada():
    assert "GERAL" not in [r.category for r in Classifier([{"name": "GERAL", "keywords": ["X"]}])._rules]


def test_normalize():
    assert normalize("  Produção   Não\tConformidade ") == "PRODUCAO NAO CONFORMIDADE"
