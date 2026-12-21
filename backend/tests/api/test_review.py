"""Before/after review pages (#19). Synthetic images only."""

import io
import json
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api import db, main, storage
from pipeline.colour import SRGB_ICC
from pipeline.guidance import THANKS, message_for

PASSWORD = "review-password-for-tests"
ADMIN = ("admin", PASSWORD)
REPORT = {
    "photo_size": [400, 300],
    "gemini": {"exposure": "ok", "worst_issue": "none", "note": "<script>alert(1)</script>"},
    "measurements": {"wb": 3.2, "brightness": -14.0, "contrast": 6.5, "vibrancy": 1.0},
    "over_cap": ["brightness"],
    # shape written by pipeline.cap.apply_capped
    "applied": {
        "wb": {"raw": 3.2, "applied": 0.0, "clamped": False},
        "brightness": {"raw": -14.0, "applied": -10.0, "clamped": True},
        "contrast": {"raw": 6.5, "applied": 6.5, "clamped": False},
        "vibrancy": {"raw": 1.0, "applied": 1.0, "clamped": False},
    },
    "reason": "accepted",
    "crop_size": [1600, 1200],
}


def jpeg_bytes(colour=(150, 90, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), colour).save(buf, "JPEG", quality=90, icc_profile=SRGB_ICC)
    return buf.getvalue()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_TOKEN", "test-token-0123456789abcdef")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    return tmp_path


@pytest.fixture
def client(env):
    with TestClient(main.app) as c:
        yield c


def add_upload(env, status="accepted", issue="none", message=THANKS, report=REPORT, uid=None):
    raw = jpeg_bytes()
    upload_id, original = storage.save_original(raw, "jpg", upload_id=uid)
    processed = None
    if status == "accepted":
        processed = storage.save_processed(upload_id, Image.open(io.BytesIO(raw)))
    db.record(
        upload_id,
        status,
        issue,
        message,
        original.relative_to(env).as_posix(),
        processed.relative_to(env).as_posix() if processed else None,
        report,
    )
    return upload_id, original, processed


@pytest.mark.parametrize("path", ["/review", "/review/x", "/review/x/original"])
def test_no_or_wrong_password_is_401(client, env, path):
    uid, _, _ = add_upload(env, uid="x")
    for auth in (None, ("admin", "wrong"), ("someone", PASSWORD)):
        r = client.get(path, auth=auth)
        assert r.status_code == 401
        assert r.headers["www-authenticate"].startswith("Basic")


def test_right_password_is_200(client, env):
    uid, _, _ = add_upload(env)
    assert client.get("/review", auth=ADMIN).status_code == 200
    assert client.get(f"/review/{uid}", auth=ADMIN).status_code == 200


def test_missing_password_env_is_503_everywhere(client, env, monkeypatch):
    uid, _, _ = add_upload(env)
    monkeypatch.delenv("ADMIN_PASSWORD")
    for path in ("/review", f"/review/{uid}", f"/review/{uid}/original"):
        assert client.get(path, auth=ADMIN).status_code == 503


def test_detail_shows_everything_for_an_accepted_upload(client, env):
    uid, _, _ = add_upload(env)
    html = client.get(f"/review/{uid}", auth=ADMIN).text

    assert ">accepted<" in html
    assert THANKS in html
    assert f'src="/review/{uid}/original"' in html
    assert f'src="/review/{uid}/processed"' in html
    assert "Reason:</b> accepted" in html
    # measurement table: raw, applied, clamped per setting
    for label in ("White balance", "Brightness", "Contrast", "Vibrancy"):
        assert label in html
    assert re.search(r"Brightness</td><td[^>]*>-14\.0%</td><td[^>]*>-10\.0%</td><td>yes</td>", html)
    assert re.search(r"Contrast</td><td[^>]*>\+6\.5%</td><td[^>]*>\+6\.5%</td><td>no</td>", html)
    assert re.search(r"applied\)</td><td[^>]*>\+3\.2%</td><td[^>]*>\+0\.0%</td><td>n/a", html)
    # Gemini JSON pretty-printed and escaped
    assert '  &quot;exposure&quot;: &quot;ok&quot;' in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "crop_size" in html


def test_detail_for_retake_has_no_corrected_image(client, env):
    sentence = message_for("blurry")
    report = {"gemini": {"blur": "severe"}, "reason": "blurry"}
    uid, _, _ = add_upload(env, status="retake", issue="blurry", message=sentence, report=report)

    html = client.get(f"/review/{uid}", auth=ADMIN).text

    assert ">retake<" in html and sentence in html
    assert f"/review/{uid}/processed" not in html
    assert "No corrected image: retake" in html
    assert "Not measured" in html
    assert client.get(f"/review/{uid}/processed", auth=ADMIN).status_code == 404


def test_manual_without_gemini_answer(client, env):
    uid, _, _ = add_upload(env, status="manual", issue="assess_failed", report={"reason": "down"})
    html = client.get(f"/review/{uid}", auth=ADMIN).text
    assert ">manual<" in html and THANKS in html and "No answer from Gemini" in html


def test_images_are_the_stored_bytes(client, env):
    uid, original, processed = add_upload(env)

    o = client.get(f"/review/{uid}/original", auth=ADMIN)
    p = client.get(f"/review/{uid}/processed", auth=ADMIN)

    assert o.content == original.read_bytes()
    assert p.content == processed.read_bytes()
    assert o.headers["content-type"] == p.headers["content-type"] == "image/jpeg"
    assert Image.open(io.BytesIO(p.content)).info["icc_profile"] == SRGB_ICC


def test_unknown_id_is_404(client, env):
    for path in ("/review/nope", "/review/nope/original", "/review/nope/processed"):
        assert client.get(path, auth=ADMIN).status_code == 404


def test_stored_path_outside_storage_is_404(client, env, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.jpg"
    outside.write_bytes(b"secret")
    db.record("evil", "manual", "x", THANKS, str(outside), "../../etc/passwd", {})
    assert client.get("/review/evil/original", auth=ADMIN).status_code == 404
    assert client.get("/review/evil/processed", auth=ADMIN).status_code == 404


def test_list_newest_first_with_links_and_thumbnails(client, env):
    first, _, _ = add_upload(env, uid="20261220T070000Z-aaaa")
    second, _, _ = add_upload(env, status="retake", issue="glare", uid="20261220T080000Z-bbbb")

    html = client.get("/review", auth=ADMIN).text

    assert html.index(second) < html.index(first)
    assert f'href="/review/{first}"' in html
    assert f'src="/review/{first}/processed"' in html
    assert f'src="/review/{second}/original"' in html
    assert ">glare<" in html


def test_list_empty(client, env):
    assert "No uploads yet" in client.get("/review", auth=ADMIN).text


def test_pages_make_no_external_requests(client, env):
    uid, _, _ = add_upload(env)
    for path in ("/review", f"/review/{uid}"):
        r = client.get(path, auth=ADMIN)
        assert not re.search(r"https?://|//[a-z0-9]", r.text, re.I)
        assert r.headers["cache-control"] == "no-store"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_report_json_round_trips(env):
    storage.ensure_dirs()
    db.record("r", "manual", "x", THANKS, "originals/r.jpg", None, REPORT)
    assert json.loads(db.get("r")["report_json"]) == REPORT


def test_measure_table_reads_real_pipeline_output(client, env):
    from pipeline.cap import apply_capped
    from pipeline.measure import Measurements

    m = Measurements(wb_pct=12.0, brightness_pct=-14.0, contrast_pct=3.0, vibrancy_pct=0.0)
    _, applied = apply_capped(Image.new("RGB", (8, 8), (120, 100, 80)), m)
    report = {"measurements": m.as_dict(), "applied": applied, "reason": "accepted"}
    uid, _, _ = add_upload(env, report=report)

    html = client.get(f"/review/{uid}", auth=ADMIN).text

    assert re.search(r"applied\)</td><td[^>]*>\+12\.0%</td><td[^>]*>\+0\.0%</td><td>n/a", html)
    assert re.search(r"Brightness</td><td[^>]*>-14\.0%</td><td[^>]*>-10\.0%</td><td>yes</td>", html)
    assert re.search(r"Contrast</td><td[^>]*>\+3\.0%</td><td[^>]*>\+3\.0%</td><td>no</td>", html)
