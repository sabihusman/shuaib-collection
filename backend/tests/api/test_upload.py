"""Upload page and endpoint (#18). The pipeline is replaced by a stub; no Gemini calls."""

import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api import db, main, storage
from pipeline import Result
from pipeline.colour import verify_srgb_profile
from pipeline.guidance import THANKS, message_for

TOKEN = "test-token-0123456789abcdef"
RAW = b"\xff\xd8 not really a jpeg, kept byte for byte \x00\x01\xfe\xff"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_TOKEN", TOKEN)
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def client(env):
    with TestClient(main.app) as c:
        yield c


def stub(monkeypatch, result):
    calls = []

    def fake(raw):
        calls.append(raw)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(main, "process", fake)
    return calls


def upload(client, data=RAW, name="IMG_0001.JPG", token=TOKEN):
    return client.post(f"/u/{token}/photo", files={"photo": (name, data, "image/jpeg")})


def only_file(folder):
    files = list(folder.iterdir())
    assert len(files) == 1
    return files[0]


def test_accepted_keeps_original_saves_processed_and_records(client, env, monkeypatch):
    img = Image.new("RGB", (40, 30), (120, 80, 60))
    calls = stub(monkeypatch, Result("accepted", "", THANKS, img, {"note": 1}))

    r = upload(client)

    assert r.status_code == 200
    assert r.json() == {"status": "thanks", "message": THANKS}
    assert calls == [RAW]
    original = only_file(env / "originals")
    assert original.read_bytes() == RAW
    assert original.suffix == ".jpg"
    processed = only_file(env / "processed")
    verify_srgb_profile(processed)
    row = db.get(original.stem)
    assert row["status"] == "accepted"
    assert row["original_path"] == f"originals/{original.name}"
    assert row["processed_path"] == f"processed/{processed.name}"
    assert '"note": 1' in row["report_json"]


def test_retake_keeps_original_no_processed_and_returns_the_sentence(client, env, monkeypatch):
    sentence = message_for("blurry")
    stub(monkeypatch, Result("retake", "blurry", sentence, None, {}))

    r = upload(client)

    assert r.json() == {"status": "retake", "message": sentence}
    assert only_file(env / "originals").read_bytes() == RAW
    assert list((env / "processed").iterdir()) == []
    row = db.latest(1)[0]
    assert (row["status"], row["issue"], row["processed_path"]) == ("retake", "blurry", None)


def test_manual_shows_thanks(client, env, monkeypatch):
    stub(monkeypatch, Result("manual", "assess_failed", THANKS, None, {}))

    r = upload(client)

    assert r.json() == {"status": "thanks", "message": THANKS}
    assert db.latest(1)[0]["status"] == "manual"


def test_pipeline_crash_still_thanks_and_keeps_original(client, env, monkeypatch):
    stub(monkeypatch, RuntimeError("boom"))

    r = upload(client)

    assert r.json() == {"status": "thanks", "message": THANKS}
    assert only_file(env / "originals").read_bytes() == RAW
    row = db.latest(1)[0]
    assert (row["status"], row["issue"]) == ("manual", "error")


def test_too_large_is_kept_not_processed(client, env, monkeypatch):
    calls = stub(monkeypatch, Result("accepted", "", THANKS, Image.new("RGB", (4, 4)), {}))
    monkeypatch.setattr(main, "MAX_PROCESS_BYTES", len(RAW) - 1)

    r = upload(client)

    assert r.json() == {"status": "thanks", "message": THANKS}
    assert calls == []
    assert only_file(env / "originals").read_bytes() == RAW
    row = db.latest(1)[0]
    assert (row["status"], row["issue"]) == ("manual", "too_large")


def test_wrong_token_is_404_with_empty_page(client, env, monkeypatch):
    calls = stub(monkeypatch, Result("manual", "x", THANKS, None, {}))

    page = client.get("/u/not-the-token")
    post = upload(client, token="not-the-token")

    assert (page.status_code, page.content) == (404, b"")
    assert (post.status_code, post.content) == (404, b"")
    assert calls == []
    assert list((env / "originals").iterdir()) == []


@pytest.mark.parametrize("missing", ["UPLOAD_TOKEN", "STORAGE_DIR"])
def test_refuses_to_start_without_settings(env, monkeypatch, missing):
    monkeypatch.delenv(missing)
    with pytest.raises(RuntimeError, match=missing), TestClient(main.app):
        pass


def test_refuses_short_token(env, monkeypatch):
    monkeypatch.setenv("UPLOAD_TOKEN", "short")
    with pytest.raises(RuntimeError, match="UPLOAD_TOKEN"), TestClient(main.app):
        pass


def test_second_save_with_same_id_raises_and_keeps_first(env):
    storage.ensure_dirs()
    upload_id, path = storage.save_original(RAW, "jpg", upload_id="same")
    with pytest.raises(FileExistsError):
        storage.save_original(b"other bytes", "jpg", upload_id="same")
    assert path.read_bytes() == RAW


def test_processed_never_overwritten(env):
    storage.ensure_dirs()
    storage.save_processed("same", Image.new("RGB", (4, 4)))
    with pytest.raises(FileExistsError):
        storage.save_processed("same", Image.new("RGB", (4, 4)))


@pytest.mark.parametrize(
    "name, ext",
    [
        ("a.JPG", "jpg"),
        ("photo.heic", "heic"),
        (None, "bin"),
        ("x", "bin"),
        ("../../a.j/pg", "bin"),
        ("a.toolong", "bin"),
    ],
)
def test_extension_is_cleaned(name, ext):
    assert storage.clean_ext(name) == ext


def test_31st_upload_in_an_hour_is_refused(client, env, monkeypatch):
    stub(monkeypatch, Result("manual", "x", THANKS, None, {}))

    codes = [upload(client).status_code for _ in range(31)]

    assert codes == [200] * 30 + [429]
    assert upload(client).json() == {"status": "retake", "message": main.WAIT_MESSAGE}
    assert len(list((env / "originals").iterdir())) == 30


def test_rate_limit_window_slides():
    now = [0.0]
    rate = main.RateLimit(2, 3600, clock=lambda: now[0])
    assert rate.allow("t") and rate.allow("t") and not rate.allow("t")
    now[0] = 3600.0
    assert rate.allow("t")


def test_page_has_one_input_one_submit_and_no_external_urls(client):
    r = client.get(f"/u/{TOKEN}")
    html = r.text

    assert r.status_code == 200
    assert r.headers["referrer-policy"] == "no-referrer"
    assert len(re.findall(r"<input\b", html)) == 1
    assert len(re.findall(r'type="file"', html)) == 1
    assert len(re.findall(r'type="submit"', html)) == 1
    assert 'accept="image/*"' in html and "capture" not in html
    assert not re.search(r"https?://|//[a-z0-9]", html, re.I)
    assert not re.search(r"\b(src|href)=", html)
    assert "Send a painting photo" in html


def test_access_log_hides_the_token():
    import logging

    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s"', ("ip", "GET", f"/u/{TOKEN}"), None
    )
    main._RedactToken().filter(record)
    assert TOKEN not in record.getMessage()
