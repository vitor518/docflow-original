"""
fields.py — extração de campos úteis do texto de um documento (V2).

Só o que é verificável: CNPJ (com dígitos verificadores), número da nota, valor total e datas válidas.
Não extrai CPF nem dados pessoais. Documentos de categoria restrita não passam por aqui.
Cada extrator é conservador: se não tem certeza, não devolve nada (campo ausente é melhor que campo errado).
"""

from __future__ import annotations

import json
import re
from datetime import date

MAX_ITEMS = 3

_CNPJ = re.compile(r"(?<!\d)(\d{2})\.?(\d{3})\.?(\d{3})/?(\d{4})-?(\d{2})(?!\d)")
_NOTA = re.compile(r"(?:\bNF-?E?\b|NOTA FISCAL(?: ELETR[ÔO]NICA)?|\bDANFE\b)[^\n\d]{0,25}(?:N[º°o.]*\s*)?(\d{1,3}(?:\.\d{3})+|\d{3,9})\b",
                   re.IGNORECASE)
_NOTA_NUM = re.compile(r"\bN[ÚU]MERO\s*[:\-]?\s*(\d{1,3}(?:\.\d{3})+|\d{3,9})\b", re.IGNORECASE)
_CONTEXTO_FISCAL = re.compile(r"NOTA FISCAL|\bDANFE\b|\bNF-?E\b", re.IGNORECASE)
_NUM_SOLTO = re.compile(r"\bN[º°]\.?\s*(\d{1,3}(?:\.\d{3})+|\d{3,9})\b", re.IGNORECASE)
_VALOR = re.compile(r"(?:VALOR\s+TOTAL(?:\s+DA\s+NOTA)?|TOTAL\s+DA\s+NOTA|TOTAL\s+GERAL)[^\d\n]{0,20}R?\$?\s*"
                    r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})", re.IGNORECASE)
_DATA = re.compile(r"(?<!\d)(\d{2})/(\d{2})/(\d{4})(?!\d)")


def _cnpj_valid(digits: str) -> bool:
    if len(digits) != 14 or digits == digits[0] * 14:
        return False

    def check(base: str, weights: list[int]) -> str:
        total = sum(int(d) * w for d, w in zip(base, weights))
        rest = total % 11
        return "0" if rest < 2 else str(11 - rest)

    first = check(digits[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = check(digits[:12] + first, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return digits[12:] == first + second


def _unique(items: list[str]) -> list[str]:
    seen, out = set(), []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out[:MAX_ITEMS]


def extract_fields(text: str) -> dict:
    """Devolve só os campos encontrados, ex.: {"cnpj": ["12.345.678/0001-95"], "numero_nota": "1234", ...}."""
    if not text:
        return {}
    out: dict = {}

    cnpjs = []
    for m in _CNPJ.finditer(text):
        digits = "".join(m.groups())
        if _cnpj_valid(digits):
            cnpjs.append(f"{m.group(1)}.{m.group(2)}.{m.group(3)}/{m.group(4)}-{m.group(5)}")
    if cnpjs:
        out["cnpj"] = _unique(cnpjs)

    nota = _NOTA.search(text) or _NOTA_NUM.search(text)
    if nota:
        out["numero_nota"] = nota.group(1).replace(".", "")
    elif _CONTEXTO_FISCAL.search(text):
        # "Nº 4.321" em outra linha: só aceita se for a ÚNICA ocorrência (evita confundir com número de endereço)
        soltos = _NUM_SOLTO.findall(text)
        if len(soltos) == 1:
            out["numero_nota"] = soltos[0].replace(".", "")

    valor = _VALOR.search(text)
    if valor:
        out["valor_total"] = valor.group(1).replace(".", "").replace(",", ".")  # "1.234,56" -> "1234.56"

    datas = []
    for d, m_, y in _DATA.findall(text):
        try:
            date(int(y), int(m_), int(d))
        except ValueError:
            continue
        if 1990 <= int(y) <= 2100:
            datas.append(f"{y}-{m_}-{d}")
    if datas:
        out["datas"] = _unique(datas)
    return out


def to_json(fields: dict, limit: int = 1900) -> str | None:
    """JSON compacto para trafegar ao backend (coluna de 2000 caracteres); None se vazio."""
    if not fields:
        return None
    text = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return text if len(text) <= limit else None
