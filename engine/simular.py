"""
simular.py — Simulador de regras de classificação
==================================================
Cole um texto e veja a categoria, a pontuação e as palavras que casaram, ANTES de mexer nas
palavras-chave do painel.

    python simular.py "NOTA FISCAL ELETRONICA DANFE chave de acesso"
    python simular.py --arquivo texto.txt
    cat texto.txt | python simular.py
    python simular.py --arquivo texto.txt --adicionar RH="holerite digital" --adicionar FISCAL=boleto

--adicionar CATEGORIA=palavra mostra o resultado ANTES e DEPOIS de incluir a palavra (não salva nada).
As categorias vêm do cache do motor (state/remote_config.json) ou de --categorias arquivo.json.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

from classifier import GENERAL, Classifier
from settings import load_bootstrap

REVIEW_THRESHOLD = 0.6


def load_categories(path: Path | None, state_dir: Path) -> list[dict]:
    source = path or (state_dir / "remote_config.json")
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    return data["categories"] if isinstance(data, dict) else data


def add_keywords(categories: list[dict], extra: list[str]) -> list[dict]:
    result = copy.deepcopy(categories)
    for item in extra:
        name, _, word = item.partition("=")
        name = name.strip().upper()
        target = next((c for c in result if str(c.get("name", "")).upper() == name), None)
        if target is None:
            target = {"name": name, "priority": 100, "keywords": []}
            result.append(target)
        target.setdefault("keywords", []).append(word.strip())
    return result


def describe(classifier: Classifier, text: str, out=print) -> None:
    ranking = classifier.explain(text)
    verdict = classifier.classify(text)
    if not ranking:
        out("  Nenhuma palavra-chave casou -> GERAL (vai para a fila de revisão).")
        return
    for i, r in enumerate(ranking, 1):
        out(f"  {i}. {r['category']:<14} pontos={r['score']:<5g} fatia={r['share']:.0%}   casou: {', '.join(r['matched'])}")
    review = verdict.category == GENERAL or verdict.confidence < REVIEW_THRESHOLD
    out(f"  => {verdict.category} (confiança {verdict.confidence:.0%})" + ("  [vai para REVISÃO]" if review else ""))


def main(argv: list[str] | None = None, out=print) -> int:
    ap = argparse.ArgumentParser(prog="simular.py", description="Simula a classificação de um texto.")
    ap.add_argument("texto", nargs="?")
    ap.add_argument("--arquivo")
    ap.add_argument("--categorias")
    ap.add_argument("--adicionar", action="append", default=[], metavar="CATEGORIA=palavra")
    args = ap.parse_args(argv)

    text = args.texto or (Path(args.arquivo).read_text(encoding="utf-8") if args.arquivo else
                          (sys.stdin.read() if not sys.stdin.isatty() else ""))
    if not text.strip():
        out("Informe um texto, --arquivo ou envie pela entrada padrão.")
        return 1
    try:
        categories = load_categories(Path(args.categorias) if args.categorias else None,
                                     load_bootstrap().state_dir)
    except (OSError, ValueError, KeyError) as exc:
        out(f"Não consegui carregar as categorias ({exc}). Rode o motor uma vez ou use --categorias.")
        return 2

    out("RESULTADO ATUAL")
    describe(Classifier(categories), text, out)
    if args.adicionar:
        out("\nCOM AS PALAVRAS ADICIONADAS (simulação; nada foi salvo)")
        describe(Classifier(add_keywords(categories, args.adicionar)), text, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
