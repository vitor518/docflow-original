"""
retention.py — Arquivamento por idade
======================================
Move para o Arquivo Morto os documentos mais antigos que `retention_days`,
preservando a estrutura de pastas, e avisa o backend para o registro
continuar apontando para o arquivo certo.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from outbox import Outbox
from paths import move_unique, rel_posix
from settings import RuntimeConfig

log = logging.getLogger("docflow.retention")


def run_cleanup(cfg: RuntimeConfig, outbox: Outbox, data_root: Path) -> int:
    limit = time.time() - cfg.retention_days * 86400
    moved = 0
    log.info("Arquivamento iniciado (retenção: %d dias).", cfg.retention_days)

    archive_root = Path(cfg.archive_dir).resolve()
    if archive_root == Path(cfg.storage_dir).resolve() or Path(cfg.storage_dir).resolve() in archive_root.parents:
        log.warning("O arquivo morto (%s) está DENTRO do armazenamento (%s): ele será ignorado na varredura. "
                    "Prefira pastas irmãs.", cfg.archive_dir, cfg.storage_dir)

    for dirpath, dirnames, files in os.walk(cfg.storage_dir):
        # Poda o arquivo morto: sem isso, cada rodada o empurrava mais fundo (Arquivo_Morto/Arquivo_Morto/...)
        dirnames[:] = [d for d in dirnames if (Path(dirpath) / d).resolve() != archive_root]
        for name in files:
            src = Path(dirpath) / name
            try:
                if src.stat().st_mtime >= limit:
                    continue
                relative_dir = Path(dirpath).relative_to(cfg.storage_dir)
                dest = move_unique(src, cfg.archive_dir / relative_dir, name)
            except OSError as exc:
                log.error("Falha ao arquivar %s: %s", name, exc)
                continue
            outbox.submit("archive", {
                "fromPath": rel_posix(src, data_root),
                "toPath": rel_posix(dest, data_root),
            })
            moved += 1

    log.info("Arquivamento concluído — %d arquivo(s) movidos.", moved)
    return moved
