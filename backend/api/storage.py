"""Where uploads live on disk. Originals are written once and never touched again.

Layout under ``STORAGE_DIR``: ``originals/<id>.<ext>`` (the exact bytes Shuaib sent, made
read-only) and ``processed/<id>.jpg`` (sRGB JPEG from the pipeline, accepted photos only).
"""

from __future__ import annotations

import os
import re
import secrets
import stat
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

from pipeline.colour import save_srgb_jpeg

_EXT = re.compile(r"^[a-z0-9]{1,5}$")


def storage_dir() -> Path:
    value = os.environ.get("STORAGE_DIR", "").strip()
    if not value:
        raise RuntimeError("STORAGE_DIR is not set")
    return Path(value)


def ensure_dirs() -> None:
    for sub in ("originals", "processed"):
        (storage_dir() / sub).mkdir(parents=True, exist_ok=True)


def new_id() -> str:
    """Sortable by time, unguessable: 20261220T133802Z-9f2c4a1b."""
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{secrets.token_hex(4)}"


def clean_ext(filename: str | None) -> str:
    """File extension from the uploaded name, lowercased; ``bin`` if missing or odd."""
    ext = Path(filename or "").suffix.lstrip(".").lower()
    return ext if _EXT.match(ext) else "bin"


def save_original(raw: bytes, ext: str, upload_id: str | None = None) -> tuple[str, Path]:
    """Write the uploaded bytes exactly as received. Fails if the file already exists."""
    if not _EXT.match(ext):
        raise ValueError(f"bad extension: {ext!r}")
    upload_id = upload_id or new_id()
    path = storage_dir() / "originals" / f"{upload_id}.{ext}"
    with open(path, "xb") as fh:  # exclusive create: never overwrites
        fh.write(raw)
    os.chmod(path, stat.S_IREAD)  # read-only, a second guard against later edits
    return upload_id, path


def save_processed(upload_id: str, img: Image.Image) -> Path:
    """Write the corrected image as an sRGB JPEG with the profile embedded. Never overwrites."""
    path = storage_dir() / "processed" / f"{upload_id}.jpg"
    open(path, "xb").close()  # claim the name first so an existing file is never replaced
    save_srgb_jpeg(img, path)
    return path
