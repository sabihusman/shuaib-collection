"""One row per upload, in SQLite at ``STORAGE_DIR/uploads.sqlite``."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from api.storage import storage_dir

_SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads (
    id TEXT PRIMARY KEY,
    created_utc TEXT NOT NULL,
    status TEXT NOT NULL,
    issue TEXT NOT NULL,
    message TEXT NOT NULL,
    original_path TEXT NOT NULL,
    processed_path TEXT,
    report_json TEXT NOT NULL
)
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(storage_dir() / "uploads.sqlite", timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    return conn


def record(
    upload_id: str,
    status: str,
    issue: str,
    message: str,
    original_path: str,
    processed_path: str | None,
    report: dict,
) -> None:
    """Add the row for one upload. Paths are stored relative to ``STORAGE_DIR``."""
    row = (
        upload_id,
        datetime.now(UTC).isoformat(timespec="seconds"),
        status,
        issue,
        message,
        original_path,
        processed_path,
        json.dumps(report, default=str),
    )
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT INTO uploads VALUES (?, ?, ?, ?, ?, ?, ?, ?)", row)


def get(upload_id: str) -> dict | None:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
    return dict(row) if row else None


def latest(n: int = 50) -> list[dict]:
    """Newest first."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT * FROM uploads ORDER BY created_utc DESC, id DESC LIMIT ?", (n,)
        ).fetchall()
    return [dict(r) for r in rows]
