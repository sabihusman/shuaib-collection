# ruff: noqa: E501  (the owner's prompt is kept verbatim, long lines included)
"""The owner's Gemini assessment prompt, verbatim, and the JSON schema that enforces it.

Owner rule: use the prompt as written; changes need owner approval. A test compares PROMPT
with the copy in docs/brief.md, so an edit here fails until the owner's text changes too.
"""

PROMPT = """You are assessing a phone photo of a painting that will be displayed on a gallery website. The photographer is elderly and not technical. Look at the photo and return ONLY JSON with these fields:
{
  "painting_found": boolean,
  "corners": [{"x": 0-1000, "y": 0-1000} x4, clockwise from top-left, the outer corners of the canvas or frame],
  "corner_confidence": 0-1,
  "sharpness": 0-10,
  "exposure": "too_dark" | "ok" | "too_bright",
  "glare": "none" | "mild" | "severe",
  "painting_cut_off": boolean,
  "worst_issue": "none" | "too_dark" | "too_bright" | "blurry" | "glare" | "too_far" | "bad_angle" | "clutter" | "cut_off",
  "retake_guidance": "one short, kind, simple instruction for fixing the worst issue, or empty string if none"
}
Judge the photo, not the painting. A beautiful painting in a bad photo must score badly."""

EXPOSURE = ("too_dark", "ok", "too_bright")
GLARE = ("none", "mild", "severe")
WORST_ISSUE = (
    "none",
    "too_dark",
    "too_bright",
    "blurry",
    "glare",
    "too_far",
    "bad_angle",
    "clutter",
    "cut_off",
)

_POINT = {
    "type": "object",
    "properties": {
        "x": {"type": "number", "minimum": 0, "maximum": 1000},
        "y": {"type": "number", "minimum": 0, "maximum": 1000},
    },
    "required": ["x", "y"],
}

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "painting_found": {"type": "boolean"},
        "corners": {"type": "array", "items": _POINT, "maxItems": 4},
        "corner_confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "sharpness": {"type": "number", "minimum": 0, "maximum": 10},
        "exposure": {"type": "string", "enum": list(EXPOSURE)},
        "glare": {"type": "string", "enum": list(GLARE)},
        "painting_cut_off": {"type": "boolean"},
        "worst_issue": {"type": "string", "enum": list(WORST_ISSUE)},
        "retake_guidance": {"type": "string"},
    },
    "required": [
        "painting_found",
        "corners",
        "corner_confidence",
        "sharpness",
        "exposure",
        "glare",
        "painting_cut_off",
        "worst_issue",
        "retake_guidance",
    ],
}
