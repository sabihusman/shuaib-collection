"""Shared test fixtures.

Owner-held images (the 16 curated paintings and the test photos) are never committed.
Tests that need them use the ``photos_dir`` fixture, which skips unless ``PHOTOS_DIR``
points at a folder containing ``paintings/``, ``test-photos/`` and ``paintings.json``.
"""

import os
from pathlib import Path

import pytest


@pytest.fixture
def photos_dir() -> Path:
    value = os.environ.get("PHOTOS_DIR")
    if not value:
        pytest.skip("PHOTOS_DIR not set: owner-held photos unavailable")
    path = Path(value)
    needed = [path / "paintings", path / "test-photos", path / "paintings.json"]
    missing = [str(p) for p in needed if not p.exists()]
    if missing:
        pytest.skip(f"PHOTOS_DIR incomplete, missing: {', '.join(missing)}")
    return path
