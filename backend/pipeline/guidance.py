"""What Shuaib sees: a thank-you, or exactly one kind retake sentence. Owner's words, verbatim.

Sources: docs/brief.md Phase 1 item 3, plus two sentences the owner approved on 2026-12-18
(cut off, too bright). Change any sentence only with the owner's approval.
"""

THANKS = "Thank you, your painting has been received"

_ANGLE = "Please stand directly in front of the painting, with only the painting in the photo."

SENTENCES: dict[str, str] = {
    "too_dark": (
        "The photo is too dark. Please take it again near a window in daylight, "
        "with the flash off."
    ),
    "blurry": (
        "The photo is not sharp. Please hold the phone with both hands and tap the painting "
        "on the screen before taking the photo."
    ),
    "too_far": "The painting is too small in the photo. Please move closer so it fills the screen.",
    "glare": (
        "There is a bright shine on the painting. Please turn off the flash, or move so the "
        "light is not reflecting."
    ),
    "bad_angle": _ANGLE,
    "clutter": _ANGLE,
    "cut_off": (
        "Part of the painting is outside the photo. Please step back a little so the whole "
        "painting fits, with some wall around it."
    ),
    "too_bright": (
        "The photo is too bright. Please move away from strong sunlight or lamps, "
        "and turn the flash off."
    ),
}


def message_for(issue: str) -> str:
    """The sentence for a retake issue; the standing-in-front sentence if the issue is unknown."""
    return SENTENCES.get(issue, _ANGLE)
