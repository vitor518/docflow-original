"""
build_desktop.py — Gera o executável do painel desktop (PyInstaller)
=====================================================================
    pip install -r requirements.txt pyinstaller
    python build_desktop.py

Saída: dist/docflow-motor (Linux) ou dist/docflow-motor.exe (Windows).
O executável é do sistema onde foi gerado: para Windows, rode este
script num Windows (PyInstaller não faz cross-compile).

Tesseract e Poppler NÃO vão dentro do executável: precisam estar
instalados no computador (no Windows, instale o Tesseract-OCR e, se
precisar, aponte tesseract_cmd no config.yaml).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--windowed",
        "--name", "docflow-motor",
        "--distpath", str(HERE / "dist"),
        "--workpath", str(HERE / "build"),
        "--specpath", str(HERE / "build"),
        str(HERE / "desktop.py"),
    ]
    print(" ".join(cmd))
    return subprocess.call(cmd, cwd=HERE)


if __name__ == "__main__":
    raise SystemExit(main())
