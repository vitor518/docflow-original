"""
watcher.py — Ponto de entrada do motor DocFlow
================================================
    python watcher.py

Configuração mínima em config.yaml ou variáveis de ambiente:
    DOCFLOW_BACKEND_URL, DOCFLOW_AGENT_KEY, DOCFLOW_DATA_ROOT, DOCFLOW_STATE_DIR
Todo o resto (pastas, OCR, categorias) vem do painel web.
"""

from app import Engine, configure_logging
from settings import load_bootstrap


def main() -> None:
    bootstrap = load_bootstrap()
    configure_logging(bootstrap)
    engine = Engine(bootstrap)
    engine.install_signal_handlers()
    engine.run()


if __name__ == "__main__":
    main()
