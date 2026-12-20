"""hasher.py — SHA-256 do conteúdo do arquivo (usado para detectar duplicatas exatas)."""

from __future__ import annotations

import hashlib
import logging

log = logging.getLogger("docflow.hasher")


def sha256_file(path: str) -> str | None:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError as exc:
        log.error("Erro ao calcular hash de %s: %s", path, exc)
        return None
