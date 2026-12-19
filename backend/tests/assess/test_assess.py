import json
import os
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from assess import AssessError, assess
from assess.client import DEFAULT_MODEL
from assess.prompt import PROMPT, RESPONSE_SCHEMA

VALID = {
    "painting_found": True,
    "corners": [{"x": 100, "y": 120}, {"x": 900, "y": 110}, {"x": 880, "y": 870},
                {"x": 120, "y": 880}],
    "corner_confidence": 0.9,
    "sharpness": 8,
    "exposure": "ok",
    "glare": "none",
    "painting_cut_off": False,
    "worst_issue": "none",
    "retake_guidance": "",
}


class FakeModels:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(text=answer if isinstance(answer, str) else json.dumps(answer))


def fake(*answers):
    return SimpleNamespace(models=FakeModels(answers))


def photo(w=3000, h=2000):
    return Image.new("RGB", (w, h), (120, 110, 100))


def with_field(**changes):
    return {**VALID, **changes}


def test_valid_answer_becomes_an_assessment():
    client = fake(VALID)
    a = assess(photo(), client=client)
    assert a.painting_found and a.corners[0] == (100.0, 120.0) and len(a.corners) == 4
    assert a.exposure == "ok" and a.sharpness == 8.0 and a.raw == VALID
    assert len(client.models.calls) == 1


def test_one_bad_answer_is_retried():
    client = fake("not json", VALID)
    assert assess(photo(), client=client).worst_issue == "none"
    assert len(client.models.calls) == 2


def test_two_bad_answers_raise():
    with pytest.raises(AssessError):
        assess(photo(), client=fake("{", "still not json"))


@pytest.mark.parametrize(
    "bad",
    [
        with_field(corners=VALID["corners"][:3]),
        with_field(corners=[{"x": 1200, "y": 5}] + VALID["corners"][1:]),
        with_field(corner_confidence=1.5),
        with_field(sharpness=11),
        with_field(exposure="dim"),
        with_field(glare="bright"),
        with_field(worst_issue="ugly"),
        with_field(painting_found="yes"),
        with_field(retake_guidance=None),
        {k: v for k, v in VALID.items() if k != "glare"},
    ],
    ids=["3 corners", "x out of range", "confidence", "sharpness", "exposure", "glare",
         "worst_issue", "found not bool", "guidance not str", "missing field"],
)
def test_out_of_spec_answers_are_retried_then_raise(bad):
    client = fake(bad, bad)
    with pytest.raises(AssessError):
        assess(photo(), client=client)
    assert len(client.models.calls) == 2


def test_painting_not_found_needs_no_corners():
    answer = with_field(painting_found=False, corners=[], worst_issue="clutter",
                        retake_guidance="Please stand in front of the painting.")
    a = assess(photo(), client=fake(answer))
    assert not a.painting_found and a.corners == []


def test_request_errors_raise_without_retry():
    client = fake(TimeoutError("slow"), VALID)
    with pytest.raises(AssessError):
        assess(photo(), client=client)
    assert len(client.models.calls) == 1


def test_request_shape(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    client = fake(VALID)
    assess(photo(4000, 3000), client=client)
    call = client.models.calls[0]
    image_part, text = call.contents
    sent = Image.open(BytesIO(image_part.inline_data.data))
    assert sent.format == "JPEG" and max(sent.size) <= 1600
    assert image_part.inline_data.mime_type == "image/jpeg"
    assert text == PROMPT
    assert call.model == DEFAULT_MODEL
    assert call.config.response_mime_type == "application/json"
    assert call.config.response_json_schema == RESPONSE_SCHEMA
    assert call.config.temperature == 0


def test_image_generation_models_are_refused(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.1-flash-image")
    with pytest.raises(AssessError):
        assess(photo(), client=fake(VALID))


def test_prompt_is_the_owners_text_verbatim():
    brief = (Path(__file__).resolve().parents[3] / "docs" / "brief.md").read_text(encoding="utf-8")
    start = brief.index("```\nYou are assessing") + 4
    assert PROMPT == brief[start : brief.index("\n```", start)]


@pytest.mark.live
def test_live_gemini_on_owner_test_photos(photos_dir):
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("GEMINI_API_KEY not set")
    for f in sorted((photos_dir / "test-photos").glob("*.jpg")):
        a = assess(Image.open(f).convert("RGB"))
        print(f"\n{f.name}: {json.dumps(a.raw)}")
        assert a.painting_found in (True, False)
