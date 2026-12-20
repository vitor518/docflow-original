"""
fingerprint.py — Impressão digital do TEXTO do documento (SimHash)
===================================================================
Resolve o achado F-10: o hash SHA-256 é do ARQUIVO, então escanear a mesma folha duas vezes
(ruído diferente) gera hashes diferentes. O SimHash é do TEXTO: dois textos quase iguais dão
impressões a poucos bits de distância.

Uso conservador: uma possível duplicata por conteúdo NÃO é escondida. O documento é arquivado
normalmente e marcado para revisão, porque duas notas fiscais do mesmo fornecedor também são
muito parecidas e não são duplicatas.
"""

from __future__ import annotations

import hashlib
import os
import re

from classifier import normalize
from ocr import STOPWORDS

MIN_TOKENS = 30          # textos com poucas palavras distintas geram impressões pouco confiáveis
DEFAULT_MAX_BITS = 10    # distância de Hamming máxima (de 64); escolhido por medição (docs/ANALISE_E_ROADMAP.md)


def max_bits() -> int:
    try:
        return max(0, min(32, int(os.environ.get("DOCFLOW_SIMILARITY_BITS", DEFAULT_MAX_BITS))))
    except ValueError:
        return DEFAULT_MAX_BITS


def simhash(text: str) -> int | None:
    # Palavras ÚNICAS, sem stopwords: contar repetições deixa as palavras mais comuns dominarem
    # e dois documentos SEM relação passam a parecer iguais (medido: 28% de falsos alarmes).
    tokens = {t for t in re.findall(r"[A-Z0-9]+", normalize(text)) if len(t) > 2 and t.lower() not in STOPWORDS}
    if len(tokens) < MIN_TOKENS:
        return None
    votes = [0] * 64
    for token in tokens:
        h = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big")
        for bit in range(64):
            votes[bit] += 1 if (h >> bit) & 1 else -1
    return sum(1 << bit for bit in range(64) if votes[bit] > 0)


def distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()
