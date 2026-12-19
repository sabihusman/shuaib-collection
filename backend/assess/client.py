"""Ask Gemini to judge a photo with the owner's prompt; return validated, typed results.

Gemini only judges. This module sends a downscaled copy and reads JSON back; it never asks
for an image to be generated or edited, and refuses image-generation models outright.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from io import BytesIO

from PIL import Image

from assess.prompt import EXPOSURE, GLARE, PROMPT, RESPONSE_SCHEMA, WORST_ISSUE

DEFAULT_MODEL = "gemini-3.8-flash"  # newest stable Flash in Google's model list, 2026-12-18
SEND_LONG_EDGE = 1600
SEND_QUALITY = 90
TIMEOUT_MS = 60_000
ATTEMPTS = 2  # one retry on an invalid answer


class AssessError(Exception):
    """Gemini could not give a usable answer (invalid twice, network error, no key)."""


@dataclass
class Assessment:
    painting_found: bool
    corners: list[tuple[float, float]]
    corner_confidence: float
    sharpness: float
    exposure: str
    glare: str
    painting_cut_off: bool
    worst_issue: str
    retake_guidance: str
    raw: dict = field(default_factory=dict)


def _model() -> str:
    model = os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL
    if "image" in model.lower():
        raise AssessError(f"refusing image-generation model {model!r}: Gemini only judges")
    return model


def _client():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise AssessError("GEMINI_API_KEY is not set")
    from google import genai
    from google.genai import types

    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def _jpeg(img: Image.Image) -> bytes:
    small = img.convert("RGB")
    if max(small.size) > SEND_LONG_EDGE:
        small = small.copy()
        small.thumbnail((SEND_LONG_EDGE, SEND_LONG_EDGE), Image.LANCZOS)
    buf = BytesIO()
    small.save(buf, "JPEG", quality=SEND_QUALITY)
    return buf.getvalue()


def _number(data: dict, key: str, low: float, high: float) -> float:
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{key}={value!r} not a number in [{low}, {high}]")
    return float(value)


def _flag(data: dict, key: str) -> bool:
    if not isinstance(data[key], bool):
        raise ValueError(f"{key}={data[key]!r} not a boolean")
    return data[key]


def _choice(data: dict, key: str, allowed: tuple[str, ...]) -> str:
    if data[key] not in allowed:
        raise ValueError(f"{key}={data[key]!r} not one of {allowed}")
    return data[key]


def parse(text: str) -> Assessment:
    """Validate Gemini's JSON text; ValueError (or KeyError/TypeError) on anything off-spec."""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("answer is not a JSON object")
    found = _flag(data, "painting_found")
    corners = [(_number(c, "x", 0, 1000), _number(c, "y", 0, 1000)) for c in data["corners"]]
    if found and len(corners) != 4:
        raise ValueError(f"{len(corners)} corners, need 4")
    guidance = data["retake_guidance"]
    if not isinstance(guidance, str):
        raise ValueError("retake_guidance not a string")
    return Assessment(
        painting_found=found,
        corners=corners if found else [],
        corner_confidence=_number(data, "corner_confidence", 0, 1),
        sharpness=_number(data, "sharpness", 0, 10),
        exposure=_choice(data, "exposure", EXPOSURE),
        glare=_choice(data, "glare", GLARE),
        painting_cut_off=_flag(data, "painting_cut_off"),
        worst_issue=_choice(data, "worst_issue", WORST_ISSUE),
        retake_guidance=guidance,
        raw=data,
    )


def assess(img: Image.Image, client=None) -> Assessment:
    """Send a downscaled copy of the photo with the owner's prompt; return the validated answer."""
    from google.genai import types

    model = _model()
    client = client or _client()
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=RESPONSE_SCHEMA,
        temperature=0,
    )
    contents = [types.Part.from_bytes(data=_jpeg(img), mime_type="image/jpeg"), PROMPT]
    problem = "no attempt made"
    for _ in range(ATTEMPTS):
        try:
            response = client.models.generate_content(
                model=model, contents=contents, config=config
            )
        except Exception as exc:  # network, timeout, quota, auth: not worth a blind retry
            raise AssessError(f"Gemini request failed: {type(exc).__name__}") from exc
        try:
            return parse(response.text or "")
        except (ValueError, KeyError, TypeError) as exc:
            problem = str(exc)
    raise AssessError(f"Gemini gave no valid answer in {ATTEMPTS} tries: {problem}")
