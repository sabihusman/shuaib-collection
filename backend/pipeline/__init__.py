"""pipeline area: turn an uploaded photo into a decision. Entry point: ``process``.

Gemini judges; code corrects. Order (first failure wins): load as sRGB, Gemini check,
hard rejects, crop and straighten, measure photo faults, the 10% rule, the exposure rule
(owner pick 2026-12-18: Gemini and the wall check agree it is too dark or too bright by more
than 10%), apply capped fixes.
A failure on our side (unreadable file, Gemini down) is "manual": Shuaib still gets the
thank-you and the admins look at it. Only the photographer's faults ask for a retake.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image

from assess import AssessError, assess
from pipeline.cap import CAP_PCT, apply_capped, over_cap
from pipeline.colour import load_srgb
from pipeline.crop import TooFar, fit_size, refine_corners, to_pixels, warp
from pipeline.guidance import SENTENCES, THANKS, message_for
from pipeline.measure import measure

MIN_CORNER_CONFIDENCE = 0.6
MIN_SHARPNESS = 4.0
RETAKE_SETTINGS = 3  # this many settings over 10% means retake


@dataclass
class Result:
    status: str  # "accepted" | "retake" | "manual"
    issue: str
    message: str
    processed: Image.Image | None = None
    report: dict = field(default_factory=dict)


def _retake(issue: str, report: dict, reason: str) -> Result:
    report["reason"] = reason
    return Result("retake", issue, message_for(issue), None, report)


def _manual(issue: str, report: dict, reason: str) -> Result:
    report["reason"] = reason
    return Result("manual", issue, THANKS, None, report)


def _hard_reject(a) -> tuple[str, str] | None:
    if not a.painting_found:
        issue = a.worst_issue if a.worst_issue in SENTENCES else "bad_angle"
        return issue, "Gemini found no painting"
    if a.corner_confidence < MIN_CORNER_CONFIDENCE:
        return "bad_angle", f"corner confidence {a.corner_confidence} < {MIN_CORNER_CONFIDENCE}"
    if a.painting_cut_off:
        return "cut_off", "painting cut off by the photo edge"
    if a.glare == "severe":
        return "glare", "severe glare"
    if a.sharpness < MIN_SHARPNESS:
        return "blurry", f"sharpness {a.sharpness} < {MIN_SHARPNESS}"
    return None


def _issue_from_measurements(worst_issue: str, raw: dict[str, float]) -> str:
    if worst_issue != "none" and worst_issue in SENTENCES:
        return worst_issue
    name = max(raw, key=lambda k: abs(raw[k]))
    if name == "brightness":
        return "too_dark" if raw[name] > 0 else "too_bright"
    if name in ("contrast", "vibrancy"):
        return "glare"
    return "too_bright"  # colour cast: usually lamp light


def _exposure_retake(exposure: str, brightness_pct: float) -> str | None:
    """Both judges agree the exposure is off by more than the cap: ask for a retake."""
    if exposure == "too_dark" and brightness_pct > CAP_PCT:
        return "too_dark"
    if exposure == "too_bright" and brightness_pct < -CAP_PCT:
        return "too_bright"
    return None


def process(raw: bytes, assessor=assess) -> Result:
    """Decide what happens to one uploaded photo. Never raises for bad input or Gemini trouble."""
    report: dict = {}
    try:
        photo = load_srgb(raw)
    except ValueError as exc:
        return _manual("unreadable", report, f"could not read the file: {exc}")
    report["photo_size"] = list(photo.size)

    try:
        a = assessor(photo)
    except AssessError as exc:
        return _manual("assess_failed", report, f"Gemini check failed: {exc}")
    report["gemini"] = a.raw

    rejected = _hard_reject(a)
    if rejected:
        return _retake(rejected[0], report, rejected[1])

    rough = to_pixels(a.corners, *photo.size)
    corners = refine_corners(photo, rough)
    report["corners_gemini_px"] = rough.round(1).tolist()
    report["corners_refined_px"] = corners.round(1).tolist()
    try:
        crop = fit_size(warp(photo, corners))
    except TooFar as exc:
        return _retake("too_far", report, str(exc))
    report["crop_size"] = list(crop.size)

    m = measure(photo, corners, crop, a.exposure)
    over = over_cap(m)
    report["measurements"] = m.as_dict()
    report["over_cap"] = over
    if len(over) >= RETAKE_SETTINGS:
        issue = _issue_from_measurements(a.worst_issue, m.as_dict())
        return _retake(issue, report, f"{len(over)} settings need more than 10%: {over}")
    exposure_issue = _exposure_retake(a.exposure, m.brightness_pct)
    if exposure_issue:
        return _retake(exposure_issue, report, (
            f"Gemini says {a.exposure} and the wall check needs "
            f"{m.brightness_pct:+.0f}% brightness"))

    processed, applied = apply_capped(crop, m)
    report["applied"] = applied
    report["reason"] = "accepted"
    return Result("accepted", "none", THANKS, processed, report)
