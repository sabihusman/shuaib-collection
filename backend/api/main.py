"""Shuaib's upload page and the endpoint behind it. Run: ``uvicorn api.main:app``.

The secret link ``/u/<UPLOAD_TOKEN>`` is the only way in: no login, one button. Every photo is
saved untouched first, then judged and corrected by the pipeline, then recorded. Shuaib only
ever sees the thank-you or one retake sentence: our own failures still say thank you.
"""

from __future__ import annotations

import hmac
import logging
import os
import re
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response

from api import db, review, storage
from pipeline import Result, process
from pipeline.guidance import THANKS

MAX_PROCESS_BYTES = 50 * 1024 * 1024  # bigger files are kept, not processed
RATE_LIMIT = 30  # uploads per token per window
RATE_WINDOW_S = 3600
WAIT_MESSAGE = "Please wait a few minutes and try again."  # owner approved 2026-12-20
MIN_TOKEN_LEN = 16

_PAGE = (Path(__file__).parent / "static" / "upload.html").read_text(encoding="utf-8")
_PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
        "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
}
_TOKEN_IN_PATH = re.compile(r"/u/[^/\s\"]+")

log = logging.getLogger("api")


class _RedactToken(logging.Filter):
    """Keep the secret link out of the server's access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                _TOKEN_IN_PATH.sub("/u/<token>", a) if isinstance(a, str) else a
                for a in record.args
            )
        return True


class RateLimit:
    """Sliding window: at most ``limit`` events per ``window_s`` seconds per key."""

    def __init__(self, limit: int, window_s: float, clock=time.monotonic):
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self._seen: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self.clock()
        with self._lock:
            seen = self._seen.setdefault(key, deque())
            while seen and now - seen[0] >= self.window_s:
                seen.popleft()
            if len(seen) >= self.limit:
                return False
            seen.append(now)
            return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    token = os.environ.get("UPLOAD_TOKEN", "").strip()
    if len(token) < MIN_TOKEN_LEN:
        raise RuntimeError(f"UPLOAD_TOKEN must be set, at least {MIN_TOKEN_LEN} characters")
    storage.storage_dir()  # raises if STORAGE_DIR is not set
    storage.ensure_dirs()
    db.latest(1)  # creates the table, fails early if the folder is not writable
    app.state.token = token
    app.state.rate = RateLimit(RATE_LIMIT, RATE_WINDOW_S)
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _RedactToken) for f in access.filters):
        access.addFilter(_RedactToken())
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(review.router)


def _token_ok(request: Request, token: str) -> bool:
    return hmac.compare_digest(token.encode(), request.app.state.token.encode())


def _not_found() -> Response:
    return Response(status_code=404)


def _reply(status: str, message: str, code: int = 200) -> JSONResponse:
    return JSONResponse({"status": status, "message": message}, status_code=code)


@app.get("/u/{token}")
def upload_page(request: Request, token: str) -> Response:
    if not _token_ok(request, token):
        return _not_found()
    return HTMLResponse(_PAGE, headers=_PAGE_HEADERS)


@app.post("/u/{token}/photo")
def upload_photo(request: Request, token: str, photo: Annotated[UploadFile, File()]) -> Response:
    # A plain ``def``: FastAPI runs it in a worker thread, so the pipeline never blocks the server.
    if not _token_ok(request, token):
        return _not_found()
    if not request.app.state.rate.allow(token):
        return _reply("retake", WAIT_MESSAGE, 429)

    raw = photo.file.read()
    upload_id, original = storage.save_original(raw, storage.clean_ext(photo.filename))

    if len(raw) > MAX_PROCESS_BYTES:
        result = Result("manual", "too_large", THANKS, None, {"bytes": len(raw)})
    else:
        try:
            result = process(raw)
        except Exception as exc:  # process() should never raise; Shuaib is never blamed
            log.exception("pipeline failed for %s", upload_id)
            result = Result("manual", "error", THANKS, None, {"reason": repr(exc)})

    processed = None
    if result.status == "accepted" and result.processed is not None:
        try:
            processed = storage.save_processed(upload_id, result.processed)
        except Exception as exc:
            log.exception("saving processed image failed for %s", upload_id)
            result = Result("manual", "save_failed", THANKS, None, result.report)
            result.report["save_error"] = repr(exc)

    root = storage.storage_dir()
    db.record(
        upload_id,
        result.status,
        result.issue,
        result.message,
        original.relative_to(root).as_posix(),
        processed.relative_to(root).as_posix() if processed else None,
        result.report,
    )
    if result.status == "retake":
        return _reply("retake", result.message)
    return _reply("thanks", THANKS)
