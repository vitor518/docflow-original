"""
validators.py — Verificações antes de processar
================================================
* wait_until_stable : o scanner terminou de gravar?
* is_valid_pdf      : começa com %PDF, tem tamanho mínimo e termina com %%EOF
                      (pega PDFs truncados por falha de rede/scanner)
* enough_disk       : há espaço livre suficiente?
"""

from __future__ import annotations

import logging
import os
import shutil
import time
from typing import Callable

log = logging.getLogger("docflow.validators")

PDF_HEADER = b"%PDF"
PDF_EOF = b"%%EOF"
STABLE_INTERVALS = (2, 5, 10)  # backoff em segundos
SETTLED_AGE_SECONDS = 10       # arquivo sem alteração há tanto tempo já está estável: não ocupa o worker dormindo


def wait_until_stable(path: str, intervals=STABLE_INTERVALS, sleep: Callable[[float], None] = time.sleep) -> bool:
    """
    Considera estável quando tamanho e data de modificação não mudam entre
    duas leituras consecutivas. False se o arquivo sumiu ou continuou mudando.
    """
    try:
        st = os.stat(path)
    except OSError:
        return False
    if st.st_size > 0 and 0 <= time.time() - st.st_mtime >= SETTLED_AGE_SECONDS:
        return True  # backlog/varredura: o arquivo está parado há tempo
    previous = (st.st_size, st.st_mtime_ns)

    for wait in intervals:
        sleep(wait)
        try:
            st = os.stat(path)
        except OSError:
            log.warning("Arquivo desapareceu durante a espera: %s", path)
            return False
        current = (st.st_size, st.st_mtime_ns)
        if current == previous and st.st_size > 0:
            return True
        previous = current
        log.info("Arquivo ainda sendo gravado (%d bytes): %s", st.st_size, os.path.basename(path))
    return False


def is_valid_pdf(path: str, min_bytes: int) -> bool:
    try:
        size = os.path.getsize(path)
        if size < min_bytes:
            log.warning("Arquivo muito pequeno (%d bytes, mínimo %d): %s", size, min_bytes, path)
            return False
        with open(path, "rb") as f:
            if f.read(4) != PDF_HEADER:
                log.warning("Cabeçalho não é de PDF: %s", path)
                return False
            f.seek(max(0, size - 2048))
            if PDF_EOF not in f.read():
                log.warning("PDF sem marcador %%EOF (provavelmente truncado): %s", path)
                return False
    except OSError as exc:
        log.error("Erro ao ler %s: %s", path, exc)
        return False
    return True


def free_disk_gb(path: str) -> float | None:
    probe = path
    while probe and not os.path.exists(probe):  # sobe até uma pasta que exista
        parent = os.path.dirname(probe)
        if parent == probe:
            return None
        probe = parent
    try:
        return shutil.disk_usage(probe).free / (1024 ** 3)
    except OSError:
        return None


def enough_disk(path: str, min_gb: float) -> bool:
    free = free_disk_gb(path)
    if free is None:
        return True  # não bloqueia se não for possível medir
    if free < min_gb:
        log.error("ALERTA DE DISCO: %.1f GB livres em '%s' (mínimo %.1f GB).", free, path, min_gb)
        return False
    return True
