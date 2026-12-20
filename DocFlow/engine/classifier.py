"""
classifier.py — Classificação de documentos por palavras-chave
===============================================================
Diferenças em relação à versão anterior:

* Casamento por **palavra inteira** (a sigla "CTE" não casa mais com
  "CARACTERISTICAS", nem "LOTE" com "LOTEAMENTO").
* Acentos e caixa são normalizados dos dois lados, então não é preciso
  cadastrar "PRODUCAO" e "PRODUÇÃO" separadamente.
* **Pontuação** em vez de "a primeira categoria da lista vence": frases
  mais longas valem mais, e a categoria com maior pontuação ganha.
  Empate é resolvido pela prioridade (menor número = mais prioritária).
* Devolve confiança e as palavras que casaram, para auditoria e para a
  fila de revisão no painel web.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

GENERAL = "GERAL"
STRONG_EVIDENCE = 3.0     # pontos para confiança plena (ex.: 1 frase de 3 palavras, ou 3 palavras soltas)
MAX_HITS_PER_KEYWORD = 3  # evita que uma palavra repetida 50x domine o resultado


def normalize(text: str) -> str:
    """Caixa alta, sem acentos, espaços colapsados."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    no_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_marks.upper()).strip()


@dataclass(frozen=True)
class Classification:
    category: str
    score: float = 0.0
    confidence: float = 0.0
    matched: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class _Rule:
    category: str
    priority: int
    patterns: tuple[tuple[str, "re.Pattern[str]", int], ...]  # (rótulo, regex, peso)


class Classifier:
    """Construído uma vez por versão de configuração e reutilizado."""

    def __init__(self, categories: list[dict]):
        rules = []
        restricted: set[str] = set()
        for cat in categories:
            name = str(cat.get("name", "")).strip().upper()
            if not name or name == GENERAL:
                continue
            if cat.get("restricted"):
                restricted.add(name)
            patterns = []
            for raw in cat.get("keywords", []) or []:
                keyword = normalize(str(raw))
                if not keyword:
                    continue
                regex = re.compile(r"(?<![A-Z0-9])" + re.escape(keyword) + r"(?![A-Z0-9])")
                weight = len(keyword.split())  # frase de 3 palavras vale 3x
                patterns.append((keyword, regex, weight))
            rules.append(_Rule(name, int(cat.get("priority", 100)), tuple(patterns)))
        self._rules = sorted(rules, key=lambda r: r.priority)
        self._restricted = frozenset(restricted)

    def is_restricted(self, category: str) -> bool:
        """Categorias restritas (RH etc.): o motor não envia texto nem campos extraídos delas."""
        return category.upper() in self._restricted

    @property
    def category_names(self) -> list[str]:
        return [r.category for r in self._rules] + [GENERAL]

    def _score(self, text: str) -> tuple[dict[str, float], dict[str, list[str]]]:
        haystack = normalize(text)
        scores: dict[str, float] = {}
        matched: dict[str, list[str]] = {}
        if not haystack:
            return scores, matched
        for rule in self._rules:
            for label, regex, weight in rule.patterns:
                hits = len(regex.findall(haystack))
                if hits:
                    scores[rule.category] = scores.get(rule.category, 0.0) + weight * min(hits, MAX_HITS_PER_KEYWORD)
                    matched.setdefault(rule.category, []).append(label)
        return scores, matched

    def explain(self, text: str) -> list[dict]:
        """Ranking completo (para o simulador): categoria, pontuação, fatia do total e palavras que casaram."""
        scores, matched = self._score(text)
        total = sum(scores.values()) or 1.0
        return [{"category": c, "score": v, "share": round(v / total, 3), "matched": matched[c]}
                for c, v in sorted(scores.items(), key=lambda kv: -kv[1])]

    def classify(self, text: str) -> Classification:
        scores, matched = self._score(text)
        if not scores:
            return Classification(GENERAL)

        # sorted() é estável e as regras já estão por prioridade: empate -> mais prioritária
        best = max(scores.items(), key=lambda kv: kv[1])[0]
        total = sum(scores.values())
        # Confiança = (fatia da melhor categoria) x (força da evidência). Antes, uma única palavra dava 100%:
        # a evidência fraca nunca ia para a revisão. Agora precisa de STRONG_EVIDENCE pontos para chegar a 1,0.
        evidence = min(1.0, scores[best] / STRONG_EVIDENCE)
        return Classification(
            category=best,
            score=scores[best],
            confidence=round((scores[best] / total) * evidence, 3),
            matched=tuple(matched[best]),
        )
