"""
ocr.py — Extração de texto de PDFs
===================================
Uma única passada por documento (a versão anterior extraía o texto uma vez
para classificar e outra para montar o título, repetindo o OCR inteiro):

1. Texto digital via pdfplumber (instantâneo)
2. Se não houver texto suficiente, OCR via Tesseract

Só as primeiras `ocr_max_pages` páginas são lidas: para classificar não é
preciso ler um PDF de 300 páginas.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass

log = logging.getLogger("docflow.ocr")

STOPWORDS = {
    "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "ao", "aos", "as", "os",
    "um", "uma", "uns", "umas", "o", "a", "e", "ou", "por", "para", "com", "sem", "sob", "que",
}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # PostgreSQL rejeita \x00 em texto


@dataclass
class Extraction:
    text: str
    page_count: int
    used_ocr: bool
    error: str = ""


def configure_tesseract(cmd: str) -> None:
    if cmd:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = cmd


def text_usable(text: str, min_chars: int) -> bool:
    """Rejeita texto curto demais ou com poucas letras (sinal de OCR corrompido)."""
    if not text or len(text.strip()) < min_chars:
        return False
    letters = sum(c.isalpha() for c in text)
    ratio = letters / len(text)
    if ratio < 0.3:
        log.warning("Qualidade baixa de texto: só %.0f%% de letras.", ratio * 100)
        return False
    return True


OCR_TIMEOUT_SECONDS = 120          # por etapa (conversão do PDF e cada página no Tesseract)
MAX_PIXELS_PER_PAGE = 120_000_000  # evita PDFs com página gigante (bomba de descompressão)


def clean(text: str) -> str:
    return _CONTROL.sub("", text)


def extract(path: str, *, language: str, dpi: int, max_pages: int, min_chars: int) -> Extraction:
    text, pages = _digital(path, max_pages)
    if text_usable(text, min_chars):
        return Extraction(clean(text), pages, used_ocr=False)

    log.info("Sem texto digital suficiente — iniciando OCR.")
    ocr_text, error = _ocr(path, language, dpi, max_pages)
    return Extraction(clean(ocr_text), pages, used_ocr=True, error=error)


def build_title(text: str, words: int) -> str:
    """Primeiras palavras significativas do cabeçalho, em formato seguro para nome de arquivo."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "Documento"
    header = " ".join(lines[:5])
    ascii_text = unicodedata.normalize("NFKD", header).encode("ascii", "ignore").decode()
    cleaned = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9\s]", " ", ascii_text)).strip()
    tokens = cleaned.split()
    chosen = [t for t in tokens if len(t) > 2 and t.lower() not in STOPWORDS][:words] or tokens[:words]
    if not chosen:
        return "Documento"
    return "_".join(t.capitalize() for t in chosen)[:40]


def _digital(path: str, max_pages: int) -> tuple[str, int]:
    import pdfplumber

    chunks: list[str] = []
    pages = 0
    try:
        with pdfplumber.open(path) as pdf:
            pages = len(pdf.pages)
            for page in pdf.pages[:max_pages]:
                content = page.extract_text()
                if content:
                    chunks.append(content)
    except Exception as exc:  # PDF protegido, malformado...
        log.warning("Falha na extração digital: %s", exc)
    return "\n".join(chunks), pages


def _pages_too_large(path: str, dpi: int, max_pages: int) -> bool:
    """True se alguma página renderizaria acima do limite de pixels (tamanho em pontos: 72 por polegada)."""
    try:
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages[:max_pages]:
                if (float(page.width) * dpi / 72) * (float(page.height) * dpi / 72) > MAX_PIXELS_PER_PAGE:
                    return True
    except Exception:
        return False  # não conseguiu medir: deixa o OCR (com timeout) decidir
    return False


def _ocr(path: str, language: str, dpi: int, max_pages: int) -> tuple[str, str]:
    if _pages_too_large(path, dpi, max_pages):
        log.warning("Página grande demais para OCR: %s", path)
        return "", "Página grande demais para OCR"
    try:
        import pytesseract
        from pdf2image import convert_from_path

        images = convert_from_path(path, dpi=dpi, first_page=1, last_page=max_pages, timeout=OCR_TIMEOUT_SECONDS)
        parts = []
        for i, image in enumerate(images, 1):
            log.info("OCR — página %d/%d", i, len(images))
            parts.append(pytesseract.image_to_string(image, lang=language, timeout=OCR_TIMEOUT_SECONDS))
        return "\n".join(parts), ""
    except Exception as exc:  # Tesseract/Poppler ausentes, idioma não instalado, tempo excedido...
        log.error("Falha no OCR: %s", exc)
        if "timeout" in f"{exc.__class__.__name__} {exc}".lower():
            return "", "OCR excedeu o tempo limite"
        return "", f"OCR indisponível: {exc.__class__.__name__}"
