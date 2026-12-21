"""Admin before/after review: a list of recent uploads and one page per upload. Read-only.

HTTP Basic auth, user ``admin``, password from env ``ADMIN_PASSWORD``; if it is not set every
review request gets 503. Images are sent as the stored bytes, never re-encoded, so the
embedded sRGB profile reaches the browser intact.
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
from html import escape
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from api import db, storage
from pipeline.cap import CAP_PCT

ADMIN_USER = "admin"
SETTINGS = (
    ("wb", "White balance"),
    ("brightness", "Brightness"),
    ("contrast", "Contrast"),
    ("vibrancy", "Vibrancy"),
)
_SHOWN_APART = {"gemini", "measurements", "applied", "over_cap", "reason"}
_TEMPLATE = (Path(__file__).parent / "static" / "review.html").read_text(encoding="utf-8")
_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
}
_basic = HTTPBasic(auto_error=False)


def require_admin(
    creds: Annotated[HTTPBasicCredentials | None, Depends(_basic)],
) -> None:
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not password:
        raise HTTPException(503, "Review is not set up")
    ok = creds is not None
    # Compare both parts every time, in constant time, so timing reveals nothing.
    user_ok = secrets.compare_digest((creds.username if ok else "").encode(), ADMIN_USER.encode())
    pass_ok = secrets.compare_digest((creds.password if ok else "").encode(), password.encode())
    if not (ok and user_ok and pass_ok):
        raise HTTPException(401, headers={"WWW-Authenticate": 'Basic realm="review"'})


router = APIRouter(prefix="/review", dependencies=[Depends(require_admin)])


def _page(title: str, body: str) -> HTMLResponse:
    html = _TEMPLATE.replace("{{title}}", escape(title)).replace("{{body}}", body)
    return HTMLResponse(html, headers=_HEADERS)


def _row_or_404(upload_id: str) -> dict:
    row = db.get(upload_id)
    if row is None:
        raise HTTPException(404)
    return row


def _when(created_utc: str) -> str:
    return created_utc.replace("T", " ")[:16] + " UTC"


def _tag(status: str) -> str:
    s = escape(status)
    return f'<span class="tag {s}">{s}</span>'


def _num(value) -> str:
    return f"{value:+.1f}%" if isinstance(value, int | float) else "–"


@router.get("")
def review_list() -> HTMLResponse:
    rows = db.latest(50)
    if not rows:
        return _page("Uploads", "<h1>Uploads</h1><p class=muted>No uploads yet.</p>")
    trs = []
    for r in rows:
        uid = escape(r["id"])
        kind = "processed" if r["processed_path"] else "original"
        trs.append(
            f'<tr><td><a href="/review/{uid}"><img class=thumb loading=lazy alt="" '
            f'src="/review/{uid}/{kind}"></a></td>'
            f'<td><a href="/review/{uid}">{escape(_when(r["created_utc"]))}</a></td>'
            f"<td>{_tag(r['status'])}</td><td>{escape(r['issue'])}</td></tr>"
        )
    body = (
        f"<h1>Uploads</h1><p class=muted>Latest {len(rows)}, newest first.</p>"
        "<table><tr><th></th><th>Time</th><th>Status</th><th>Issue</th></tr>"
        + "".join(trs)
        + "</table>"
    )
    return _page("Uploads", body)


def _measure_table(report: dict) -> str:
    raw = report.get("measurements") or {}
    if not raw:
        return "<p class=muted>Not measured (stopped before this step).</p>"
    applied = report.get("applied") or {}  # per setting: {"raw", "applied", "clamped"}
    trs = []
    for key, label in SETTINGS:
        need = raw.get(key)
        over = isinstance(need, int | float) and abs(need) > CAP_PCT
        done = applied.get(key) or {}
        if key == "wb":
            label += " (measured only, never applied)"
            clamped = "n/a"
        elif done:
            clamped = "yes" if done.get("clamped") else "no"
        else:
            clamped = "–"
        cls = ' class="num over"' if over else ' class="num"'
        trs.append(
            f"<tr><td>{label}</td><td{cls}>{_num(need)}</td>"
            f"<td class=num>{_num(done.get('applied'))}</td><td>{clamped}</td></tr>"
        )
    return (
        f"<table><tr><th>Setting</th><th>Needed (raw)</th><th>Applied</th>"
        f"<th>Clamped to ±{CAP_PCT:g}%</th></tr>{''.join(trs)}</table>"
    )


def _figure(uid: str, kind: str, caption: str) -> str:
    return (
        f'<figure><figcaption>{caption}</figcaption><a href="/review/{uid}/{kind}">'
        f'<img alt="{caption}" src="/review/{uid}/{kind}"></a></figure>'
    )


@router.get("/{upload_id}")
def review_detail(upload_id: str) -> HTMLResponse:
    r = _row_or_404(upload_id)
    report = json.loads(r["report_json"] or "{}")
    uid = escape(r["id"])
    if r["processed_path"]:
        corrected = _figure(uid, "processed", "Corrected")
    else:
        corrected = (
            f'<figure><figcaption>Corrected</figcaption><div class="none">No corrected image: '
            f"{escape(r['status'])}</div></figure>"
        )
    gemini = report.get("gemini")
    gemini_html = (
        f"<pre>{escape(json.dumps(gemini, indent=2, ensure_ascii=False))}</pre>"
        if gemini is not None
        else "<p class=muted>No answer from Gemini.</p>"
    )
    rest = {k: v for k, v in report.items() if k not in _SHOWN_APART}
    body = (
        '<p><a href="/review">← All uploads</a></p>'
        f"<h1>{escape(_when(r['created_utc']))} {_tag(r['status'])}</h1>"
        f"<p class=muted>Upload {uid} · issue: {escape(r['issue'])}</p>"
        f'<h2>What Shuaib saw</h2><div class="said">{escape(r["message"])}</div>'
        f"<p><b>Reason:</b> {escape(str(report.get('reason', '–')))}</p>"
        f'<h2>Before and after</h2><div class="pair">'
        f"{_figure(uid, 'original', 'Original (as sent)')}{corrected}</div>"
        f"<h2>Measurements</h2>{_measure_table(report)}"
        f"<h2>Gemini's answer</h2>{gemini_html}"
        f"<h2>Other details</h2><pre>{escape(json.dumps(rest, indent=2, default=str))}</pre>"
    )
    return _page(f"Upload {r['id']}", body)


def _stored_file(rel: str | None) -> FileResponse:
    if not rel:
        raise HTTPException(404)
    root = storage.storage_dir().resolve()
    path = (root / rel).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(404)
    media = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    return FileResponse(path, media_type=media, headers=headers)


@router.get("/{upload_id}/original")
def review_original(upload_id: str) -> FileResponse:
    return _stored_file(_row_or_404(upload_id)["original_path"])


@router.get("/{upload_id}/processed")
def review_processed(upload_id: str) -> FileResponse:
    return _stored_file(_row_or_404(upload_id)["processed_path"])
