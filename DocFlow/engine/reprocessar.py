"""
reprocessar.py — Reprocessamento manual
========================================
    python reprocessar.py caminho/do/arquivo.pdf
    python reprocessar.py --quarentena

Útil quando o OCR falhou, as palavras-chave foram ajustadas ou um arquivo
ficou na quarentena. Também pode ser disparado pelo painel web
(comando "Reprocessar quarentena").
"""

import sys
from pathlib import Path

from app import Engine, configure_logging
from settings import load_bootstrap


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1

    bootstrap = load_bootstrap()
    configure_logging(bootstrap)
    engine = Engine(bootstrap)
    if not (engine.cfgm.refresh() or engine.cfgm.load_cache()):
        print("Não foi possível obter a configuração (backend fora e sem cache).")
        return 2
    cfg = engine.cfgm.current
    cfg.ensure_folders()

    if argv[1] == "--quarentena":
        targets = engine.pipeline.list_pdfs(cfg.quarantine_dir)
    else:
        path = Path(argv[1])
        if not path.is_file() or path.suffix.lower() != ".pdf":
            print(f"Arquivo inválido: {path}")
            return 1
        targets = [str(path)]

    for target in targets:
        engine.pipeline.process(target)
    engine.outbox.flush()
    print(f"{len(targets)} arquivo(s) reprocessado(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
