"""Carpetas de vídeo y captura de referencia de cada rutina (data/media/<id>/)."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from django.conf import settings

from engine.video import ANCHOR_FILE, DATA_FILE, INDEX_FILE, FrameStore


def root() -> Path:
    path = Path(settings.DATA_DIR) / "media"
    path.mkdir(parents=True, exist_ok=True)
    return path


def routine_dir(routine_id: int) -> Path:
    return root() / str(int(routine_id))


def new_session_dir() -> Path:
    """Carpeta temporal de una grabación en curso (aún sin rutina)."""
    return root() / f"_rec_{uuid.uuid4().hex[:12]}"


def store(routine_id: int) -> FrameStore:
    return FrameStore(routine_dir(routine_id))


def adopt(session: Path | None, routine_id: int) -> None:
    """Asigna a la rutina recién guardada el vídeo de su grabación."""
    if session is None or not session.exists():
        return
    dest = routine_dir(routine_id)
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    session.rename(dest)


def discard(folder: Path | None) -> None:
    if folder is not None:
        FrameStore.forget(folder)
        shutil.rmtree(folder, ignore_errors=True)


def delete_routine_media(routine_id: int, keep_anchor: bool = False) -> None:
    folder = routine_dir(routine_id)
    FrameStore.forget(folder)
    if not keep_anchor:
        shutil.rmtree(folder, ignore_errors=True)
        return
    for name in (DATA_FILE, INDEX_FILE):
        (folder / name).unlink(missing_ok=True)


def copy_media(src_id: int, dst_id: int) -> None:
    src = routine_dir(src_id)
    if src.exists():
        shutil.copytree(src, routine_dir(dst_id), dirs_exist_ok=True)


def info(routine_id: int) -> dict:
    """Resumen para la interfaz: si hay vídeo, cuánto dura y cuánto ocupa."""
    folder = routine_dir(routine_id)
    idx = None
    try:
        idx = FrameStore(folder).index()
    except (OSError, ValueError):
        idx = None
    frames = idx["frames"] if idx else []
    return {
        "video": bool(frames),
        "frames": len(frames),
        "duration": frames[-1][0] if frames else 0,
        "bytes": idx.get("bytes", 0) if idx else 0,
        "anchor": (folder / ANCHOR_FILE).exists(),
    }


def usage() -> dict:
    """Espacio total que ocupan los vídeos."""
    total, count = 0, 0
    for folder in root().iterdir():
        if not folder.is_dir():
            continue
        data = folder / DATA_FILE
        if data.exists():
            count += 1
            total += data.stat().st_size
    return {"bytes": total, "videos": count}


def cleanup_orphans(valid_ids: set[int]) -> None:
    """Borra grabaciones a medias (cierre inesperado) y carpetas de rutinas que ya no existen."""
    for folder in root().iterdir():
        if not folder.is_dir():
            continue
        if folder.name.startswith("_rec_") or (folder.name.isdigit() and int(folder.name) not in valid_ids):
            shutil.rmtree(folder, ignore_errors=True)
