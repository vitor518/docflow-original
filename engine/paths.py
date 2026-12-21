"""paths.py — utilitários de caminho."""

from __future__ import annotations

import errno
import os
import shutil
import threading
from pathlib import Path

from hasher import sha256_file

_unique_lock = threading.Lock()


def rel_posix(path: Path | str, root: Path) -> str:
    """Caminho relativo à raiz de dados, sempre com '/' (portável entre Windows e Linux)."""
    p = Path(path)
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.as_posix()  # fora da raiz (ex.: compartilhamento de rede absoluto)


def unique_path(directory: Path, file_name: str) -> Path:
    """
    Devolve directory/file_name, ou com sufixo _2, _3... se já existir.
    (A versão anterior sobrescrevia ou falhava quando dois documentos geravam o mesmo nome.)
    """
    directory.mkdir(parents=True, exist_ok=True)
    stem, ext = os.path.splitext(file_name)
    candidate = directory / file_name
    n = 2
    while candidate.exists():
        candidate = directory / f"{stem}_{n}{ext}"
        n += 1
    return candidate


def move_unique(src: Path | str, directory: Path, file_name: str) -> Path:
    """Escolhe o nome livre e move sob lock, para dois workers não disputarem o mesmo destino."""
    with _unique_lock:
        dest = unique_path(directory, file_name)
        shutil.move(str(src), str(dest))
    return dest


# ── mover sem nunca sobrescrever ─────────────────────────────────────────────
def _rename_checked(src: Path, dest: Path) -> None:
    """Rename com checagem prévia (para sistemas de arquivos sem hard link, como FAT/exFAT)."""
    if os.path.lexists(dest):
        raise FileExistsError(errno.EEXIST, "destino já existe", str(dest))
    os.rename(src, dest)


def _copy_verify_move(src: Path, dest: Path) -> None:
    """
    Movimento entre sistemas de arquivos diferentes: copia, CONFERE (tamanho e SHA-256)
    e só então remove a origem. Se a conferência falhar, a origem fica intacta.
    """
    tmp = dest.with_name(f".{dest.name}.docflow-part")
    try:
        shutil.copy2(src, tmp)
        digest_src, digest_tmp = sha256_file(str(src)), sha256_file(str(tmp))
        if digest_src is None or digest_src != digest_tmp or src.stat().st_size != tmp.stat().st_size:
            raise OSError(errno.EIO, "a cópia não confere com o original; a origem foi mantida", str(src))
        _rename_checked(tmp, dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    try:
        src.unlink()
    except OSError:
        dest.unlink(missing_ok=True)  # não deixa duas cópias; a origem continua onde estava
        raise


def no_clobber_move(src: Path | str, dest: Path | str) -> None:
    """
    Move src -> dest **sem jamais sobrescrever** um arquivo que já exista em dest.

    No Linux, os.rename e shutil.move substituem o destino em silêncio. Aqui o destino é criado
    de forma exclusiva (hard link + remoção da origem), então FileExistsError é a única
    consequência de uma colisão. Entre sistemas de arquivos diferentes, copia, confere e só
    depois remove a origem.
    """
    src, dest = Path(src), Path(dest)
    try:
        os.link(src, dest)
    except FileExistsError:
        raise
    except OSError as exc:
        if exc.errno == errno.EXDEV:
            _copy_verify_move(src, dest)
        else:  # sistema de arquivos sem hard link (FAT/exFAT...) ou proibido pelo kernel
            _rename_checked(src, dest)
        return
    try:
        os.unlink(src)
    except OSError:
        os.unlink(dest)  # desfaz o link: nunca deixa duas cópias
        raise
