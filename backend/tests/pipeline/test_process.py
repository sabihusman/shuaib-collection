import json
import re
from io import BytesIO

import numpy as np
import pytest
from PIL import Image

from assess import AssessError
from assess.client import Assessment
from pipeline import process
from pipeline.guidance import SENTENCES, THANKS
from pipeline.measure import linear_to_srgb, srgb_to_linear

W, H = 2400, 1800
BOX = (300, 250, 2100, 1450)  # painting in the photo: 1800 x 1200

OWNER_SENTENCES = {
    "too_dark": "The photo is too dark. Please take it again near a window in daylight, "
    "with the flash off.",
    "blurry": "The photo is not sharp. Please hold the phone with both hands and tap the "
    "painting on the screen before taking the photo.",
    "too_far": "The painting is too small in the photo. Please move closer so it fills the "
    "screen.",
    "glare": "There is a bright shine on the painting. Please turn off the flash, or move so "
    "the light is not reflecting.",
    "bad_angle": "Please stand directly in front of the painting, with only the painting in "
    "the photo.",
    "clutter": "Please stand directly in front of the painting, with only the painting in the "
    "photo.",
    "cut_off": "Part of the painting is outside the photo. Please step back a little so the "
    "whole painting fits, with some wall around it.",
    "too_bright": "The photo is too bright. Please move away from strong sunlight or lamps, "
    "and turn the flash off.",
}

SEEN_MESSAGES: list[str] = []


def photo_bytes(box=BOX, cast=None, haze=0.0, darken=1.0) -> bytes:
    rng = np.random.default_rng(2)
    img = np.full((H, W, 3), 128.0) + rng.normal(0, 2, (H, W, 3))
    left, top, right, bottom = box
    colours = rng.uniform(0, 255, (6, 8, 3))
    colours[0, 0], colours[1, 1] = (3, 3, 3), (250, 248, 245)
    ph, pw = bottom - top, right - left
    paint = colours.repeat(-(-ph // 6), axis=0).repeat(-(-pw // 8), axis=1)[:ph, :pw]
    img[top:bottom, left:right] = paint
    lin = srgb_to_linear(np.clip(img, 0, 255) / 255.0)
    if cast is not None:
        lin = lin * np.asarray(cast)
    if haze:
        lin[top:bottom, left:right] = lin[top:bottom, left:right] * (1 - haze) + haze
    lin = lin * darken
    buf = BytesIO()
    Image.fromarray(np.round(linear_to_srgb(lin) * 255).astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


def answer(box=BOX, **changes) -> Assessment:
    left, top, right, bottom = box
    corners = [(left / W * 1000, top / H * 1000), (right / W * 1000, top / H * 1000),
               (right / W * 1000, bottom / H * 1000), (left / W * 1000, bottom / H * 1000)]
    fields = dict(painting_found=True, corners=corners, corner_confidence=0.95, sharpness=8.0,
                  exposure="ok", glare="none", painting_cut_off=False, worst_issue="none",
                  retake_guidance="", raw={"from": "fake"})
    fields.update(changes)
    return Assessment(**fields)


def run(raw, assessment=None, error=None):
    def assessor(_photo):
        if error:
            raise error
        return assessment

    result = process(raw, assessor=assessor)
    SEEN_MESSAGES.append(result.message)
    json.dumps(result.report)  # always JSON-safe
    return result


@pytest.fixture(scope="module")
def good_photo():
    return photo_bytes()


def test_sentences_are_the_owners_verbatim():
    assert SENTENCES == OWNER_SENTENCES
    assert THANKS == "Thank you, your painting has been received"


def test_unreadable_file_is_manual_with_thanks():
    r = run(b"not an image", answer())
    assert (r.status, r.issue, r.message) == ("manual", "unreadable", THANKS)


def test_gemini_failure_is_manual_with_thanks(good_photo):
    r = run(good_photo, error=AssessError("down"))
    assert (r.status, r.issue, r.message) == ("manual", "assess_failed", THANKS)


@pytest.mark.parametrize(
    "changes, issue",
    [
        (dict(painting_found=False, corners=[], worst_issue="clutter"), "clutter"),
        (dict(painting_found=False, corners=[], worst_issue="none"), "bad_angle"),
        (dict(corner_confidence=0.5), "bad_angle"),
        (dict(painting_cut_off=True), "cut_off"),
        (dict(glare="severe"), "glare"),
        (dict(sharpness=3.0), "blurry"),
    ],
    ids=["not found: clutter", "not found: none", "low confidence", "cut off", "glare",
         "blurry"],
)
def test_hard_rejects(good_photo, changes, issue):
    r = run(good_photo, answer(**changes))
    assert (r.status, r.issue, r.message) == ("retake", issue, OWNER_SENTENCES[issue])
    assert r.processed is None


def test_small_painting_is_too_far():
    small = (1000, 800, 1500, 1150)
    r = run(photo_bytes(box=small), answer(box=small))
    assert (r.status, r.issue, r.message) == ("retake", "too_far", OWNER_SENTENCES["too_far"])


@pytest.mark.parametrize("worst, issue", [("none", "too_dark"), ("glare", "glare")])
def test_three_faults_mean_retake(worst, issue):
    raw = photo_bytes(cast=(1.0, 1.0, 1.15), haze=0.25, darken=0.6**2.2)
    r = run(raw, answer(exposure="too_dark", worst_issue=worst))
    assert (r.status, r.issue) == ("retake", issue)
    assert r.message == OWNER_SENTENCES[issue]
    assert len(r.report["over_cap"]) >= 3


@pytest.mark.parametrize(
    "darken, exposure, issue",
    [(0.6**2.2, "too_dark", "too_dark"), (3.5, "too_bright", "too_bright")],
    ids=["dark", "bright"],
)
def test_exposure_retake_when_gemini_and_wall_agree(darken, exposure, issue):
    r = run(photo_bytes(darken=darken), answer(exposure=exposure))
    assert (r.status, r.issue, r.message) == ("retake", issue, OWNER_SENTENCES[issue])
    assert exposure in r.report["reason"]


def test_dark_photo_is_not_rejected_on_the_wall_check_alone():
    r = run(photo_bytes(darken=0.6**2.2), answer(exposure="ok"))
    assert r.issue != "too_dark"


def test_gemini_alone_does_not_reject_a_normal_photo(good_photo):
    r = run(good_photo, answer(exposure="too_dark"))
    assert r.status == "accepted"


def test_good_photo_is_accepted(good_photo):
    r = run(good_photo, answer())
    assert (r.status, r.issue, r.message) == ("accepted", "none", THANKS)
    assert r.processed.mode == "RGB" and 1200 <= max(r.processed.size) <= 1600
    assert all(abs(v["applied"]) <= 10 for v in r.report["applied"].values())
    assert r.report["reason"] == "accepted"


def test_messages_never_look_technical():
    assert SEEN_MESSAGES, "run after the other tests"
    for message in SEEN_MESSAGES:
        assert not re.search(r"\d|error|json|gemini|score", message, re.IGNORECASE), message
        assert message == THANKS or message in OWNER_SENTENCES.values()
