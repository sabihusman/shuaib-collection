"""The 10% rule: decide by raw need, apply corrections clamped to +/-10% each.

The one place a correction is clamped. Every applied value passes through ``_clamp``.
White balance is measured and counts toward the retake decision, but is never applied
(owner pick "Option A", 2026-12-18): a warm painted wall looks like a light cast, and
"correcting" it shifted a painting's own colours. Lighting colour is fixed by a retake.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from pipeline.measure import CAP, LUMA, Measurements, linear_to_srgb, srgb_to_linear

CAP_PCT = CAP * 100
SETTINGS = ("wb", "brightness", "contrast", "vibrancy")


def over_cap(m: Measurements) -> list[str]:
    """Names of settings whose raw need is more than 10%. Three or more means retake."""
    return [name for name, raw in m.as_dict().items() if abs(raw) > CAP_PCT]


def _clamp(raw_pct: float) -> float:
    return max(-CAP_PCT, min(CAP_PCT, raw_pct))


def apply_capped(crop: Image.Image, m: Measurements) -> tuple[Image.Image, dict]:
    """Apply all four corrections, each clamped to +/-10%, in linear light."""
    x = srgb_to_linear(np.asarray(crop.convert("RGB"), dtype=np.float64) / 255.0)
    raw = m.as_dict()
    applied: dict[str, float] = {}

    applied["wb"] = 0.0  # measured for the retake decision only; never applied

    applied["brightness"] = _clamp(raw["brightness"])
    x = x * (1 + applied["brightness"] / 100)

    applied["contrast"] = _clamp(raw["contrast"])
    stretch = 1 + applied["contrast"] / 100
    white = (1 + applied["brightness"] / 100) / m.details.get("exposure_gain", 1.0)
    x = (x - (1 - 1 / stretch) * white) * stretch  # veil scales with the photo's exposure

    applied["vibrancy"] = _clamp(raw["vibrancy"])
    y = (x @ LUMA)[..., None]
    x = y + (x - y) * (1 + applied["vibrancy"] / 100)

    out = np.round(linear_to_srgb(x) * 255).astype(np.uint8)
    report = {
        name: {"raw": raw[name], "applied": applied[name], "clamped": abs(raw[name]) > CAP_PCT}
        for name in SETTINGS
    }
    return Image.fromarray(out, "RGB"), report
