"""Measure what the photo got wrong, not the painting's own colours (owner pick B).

Four settings, each a raw percentage change the crop would need:
- white balance: gray-world on a ring of wall just outside the painting, never the canvas;
- brightness: only when Gemini says the exposure is off and the wall ring agrees;
- contrast: a lifted black point (white veil from haze or glare), measured on the darkest
  colour channel so pale or misty paintings are not mistaken for haze, and judged relative to
  the photo's exposure (a dark photo darkens its veil too);
- vibrancy: only the saturation a veil still hides after the capped contrast fix.

All maths runs on float pixels in linear light. Thresholds are named constants below.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image

MEASURE_LONG_EDGE = 1600  # measure on a copy no larger than this
RING_WIDTH_FRAC = 0.04  # ring width as a share of the photo's long edge
RING_MIN_FRAC = 0.005  # usable ring pixels needed, as a share of photo pixels
RING_MAX_SATURATION = 0.25  # wall more saturated than this is not a neutral reference
CLIP_LEVEL = 250 / 255  # ring pixels at or above this in any channel are ignored
DARK_LEVEL = 10 / 255  # ring pixels with luma below this are ignored
WALL_LSTAR_LOW = 55.0  # a "too dark" photo is lifted until the wall reaches this L*
WALL_LSTAR_HIGH = 85.0  # a "too bright" photo is lowered until the wall reaches this L*
HAZE_PERCENTILE = 0.5  # percentile of the per-pixel darkest channel used as black point
HAZE_FLOOR = 0.02  # linear black point treated as the painting's own darks, not haze
CAP = 0.10  # never apply more than 10% on any setting

LUMA = np.array([0.2126, 0.7152, 0.0722])


@dataclass
class Measurements:
    wb_pct: float
    brightness_pct: float
    contrast_pct: float
    vibrancy_pct: float
    details: dict = field(default_factory=dict)

    def as_dict(self) -> dict[str, float]:
        return {
            "wb": self.wb_pct,
            "brightness": self.brightness_pct,
            "contrast": self.contrast_pct,
            "vibrancy": self.vibrancy_pct,
        }


def srgb_to_linear(a: np.ndarray) -> np.ndarray:
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(a: np.ndarray) -> np.ndarray:
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def y_to_lstar(y: float) -> float:
    return 116 * np.cbrt(y) - 16 if y > 216 / 24389 else y * 24389 / 27


def lstar_to_y(lstar: float) -> float:
    f = (lstar + 16) / 116
    return f**3 if f**3 > 216 / 24389 else lstar * 27 / 24389


def _to_float(img: Image.Image, long_edge: int | None = None) -> tuple[np.ndarray, float]:
    img = img.convert("RGB")
    scale = 1.0
    if long_edge and max(img.size) > long_edge:
        scale = long_edge / max(img.size)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.BILINEAR)
    return np.asarray(img, dtype=np.float64) / 255.0, scale


def _ring(photo: np.ndarray, corners_px: np.ndarray) -> np.ndarray:
    """sRGB pixels of a band just outside the corner polygon, clipped and dark ones removed."""
    h, w = photo.shape[:2]
    poly = np.zeros((h, w), np.uint8)
    cv2.fillPoly(poly, [np.round(corners_px).astype(np.int32)], 1)
    rw = max(1, round(RING_WIDTH_FRAC * max(h, w)))
    grown = cv2.dilate(poly, np.ones((2 * rw + 1, 2 * rw + 1), np.uint8))
    px = photo[(grown == 1) & (poly == 0)]
    keep = (px.max(axis=1) < CLIP_LEVEL) & (px @ LUMA >= DARK_LEVEL)
    return px[keep]


def measure(photo: Image.Image, corners_px, crop: Image.Image, exposure: str) -> Measurements:
    """Raw percentage change each setting needs to undo the photo's faults."""
    photo_a, scale = _to_float(photo, MEASURE_LONG_EDGE)
    crop_a, _ = _to_float(crop, MEASURE_LONG_EDGE)
    corners = np.asarray(corners_px, dtype=np.float64) * scale
    ring = _ring(photo_a, corners)
    details: dict = {"ring_pixels": int(len(ring)), "exposure": exposure}
    ring_ok = len(ring) >= RING_MIN_FRAC * photo_a.shape[0] * photo_a.shape[1]

    wb_pct, brightness_pct = 0.0, 0.0
    if ring_ok:
        sat = (ring.max(axis=1) - ring.min(axis=1)) / np.maximum(ring.max(axis=1), 1e-6)
        details["ring_saturation"] = float(sat.mean())
        ring_lin = srgb_to_linear(ring)
        means = ring_lin.mean(axis=0)
        wall_lstar = float(y_to_lstar(float(np.median(ring_lin @ LUMA))))
        details["wall_lstar"] = wall_lstar
        if details["ring_saturation"] <= RING_MAX_SATURATION:
            details["wb_means"] = means.tolist()
            wb_pct = (means.max() / means.min() - 1) * 100
        wall_y = lstar_to_y(wall_lstar)
        if exposure == "too_dark" and wall_lstar < WALL_LSTAR_LOW:
            brightness_pct = (lstar_to_y(WALL_LSTAR_LOW) / wall_y - 1) * 100
        elif exposure == "too_bright" and wall_lstar > WALL_LSTAR_HIGH:
            brightness_pct = (lstar_to_y(WALL_LSTAR_HIGH) / wall_y - 1) * 100
    details["ring_used"] = ring_ok

    exposure_gain = 1 + brightness_pct / 100  # undo under/over exposure before judging haze
    crop_lin = srgb_to_linear(crop_a)
    black = float(np.percentile(crop_lin.min(axis=2), HAZE_PERCENTILE))
    haze = min(0.9, max(0.0, black * exposure_gain - HAZE_FLOOR))
    details.update(black_point=black, exposure_gain=exposure_gain, haze=haze)
    contrast_pct = (1 / (1 - haze) - 1) * 100
    capped_haze = 1 - 1 / min(1 / (1 - haze), 1 + CAP)
    residual = (haze - capped_haze) / (1 - capped_haze)
    vibrancy_pct = (1 / (1 - residual) - 1) * 100

    return Measurements(
        wb_pct=float(wb_pct),
        brightness_pct=float(brightness_pct),
        contrast_pct=float(contrast_pct),
        vibrancy_pct=float(vibrancy_pct),
        details=details,
    )
