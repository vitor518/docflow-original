"""Geradores de PDF para os testes (digital e 'escaneado')."""

import subprocess
from pathlib import Path

from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def make_text_pdf(path: Path, lines: list[str]) -> Path:
    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for line in lines:
        c.setFont("Helvetica", 14)
        c.drawString(60, y, line)
        y -= 24
    c.save()
    return path


def make_scanned_pdf(path: Path, lines: list[str]) -> Path:
    """PDF só de imagem (sem camada de texto): obriga o motor a usar OCR."""
    tmp_pdf = path.with_suffix(".tmp.pdf")
    make_text_pdf(tmp_pdf, lines)
    prefix = str(path.with_suffix(""))
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(tmp_pdf), prefix], check=True)
    Image.open(prefix + ".png").convert("RGB").save(path, "PDF", resolution=150)
    tmp_pdf.unlink()
    Path(prefix + ".png").unlink()
    return path
