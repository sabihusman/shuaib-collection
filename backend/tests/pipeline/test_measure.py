import json

import numpy as np
from PIL import Image

from pipeline.cap import apply_capped, over_cap
from pipeline.measure import linear_to_srgb, measure, srgb_to_linear

W, H = 1200, 900
BOX = (200, 150, 1000, 750)  # left, top, right, bottom of the painting in the photo
CORNERS = np.array([[200, 150], [1000, 150], [1000, 750], [200, 750]], dtype=float)


def make_scene(palette="mixed", cast=None, haze=0.0, darken=1.0, seed=1):
    """A painting on a neutral grey wall, with photo faults applied in linear light."""
    rng = np.random.default_rng(seed)
    photo = np.full((H, W, 3), 128.0) + rng.normal(0, 2, (H, W, 3))
    left, top, right, bottom = BOX
    ph, pw = bottom - top, right - left
    if palette == "blue":
        base = np.stack([rng.uniform(0, 60, 48), rng.uniform(20, 110, 48),
                         rng.uniform(60, 230, 48)], axis=1)
    else:
        base = rng.uniform(0, 255, (48, 3))
    base[0], base[1] = (3, 3, 3), (250, 248, 245)  # a true dark and a true light
    blocks = rng.integers(0, len(base), (6, 8))
    paint = base[blocks].repeat(ph // 6, axis=0).repeat(pw // 8, axis=1)
    photo[top:bottom, left:right] = paint + rng.normal(0, 3, paint.shape)
    lin = srgb_to_linear(np.clip(photo, 0, 255) / 255.0)
    if cast is not None:
        lin = lin * np.asarray(cast)
    if haze:
        region = lin[top:bottom, left:right]
        lin[top:bottom, left:right] = region * (1 - haze) + haze
    lin = lin * darken
    out = np.round(linear_to_srgb(lin) * 255).astype(np.uint8)
    photo_img = Image.fromarray(out, "RGB")
    return photo_img, photo_img.crop(BOX)


def run(photo, crop, exposure="ok"):
    return measure(photo, CORNERS, crop, exposure)


def test_no_fault_measures_near_zero():
    m = run(*make_scene())
    for name, value in m.as_dict().items():
        assert abs(value) <= 2, (name, value)


def test_blue_cast_is_found_on_the_wall_counted_but_not_applied():
    photo, crop = make_scene(cast=(1.0, 1.0, 1.15))
    m = run(photo, crop)
    assert 10 < m.wb_pct < 20
    assert "wb" in over_cap(m)  # still counts toward the retake decision
    _, report = apply_capped(crop, m)
    assert report["wb"]["applied"] == 0  # owner pick "Option A": never applied
    assert report["wb"]["clamped"]


def test_haze_lifts_contrast_need():
    m = run(*make_scene(haze=0.25))
    assert m.contrast_pct > 10


def test_dark_photo_needs_brightness_only_when_gemini_agrees():
    photo, crop = make_scene(darken=0.6**2.2)  # sRGB values x0.6
    assert run(photo, crop, "too_dark").brightness_pct > 10
    assert run(photo, crop, "ok").brightness_pct == 0


def test_three_faults_together_mean_retake():
    photo, crop = make_scene(cast=(1.0, 1.0, 1.15), haze=0.25, darken=0.6**2.2)
    assert len(over_cap(run(photo, crop, "too_dark"))) >= 3


def test_blue_painting_on_neutral_wall_keeps_its_blue():
    m = run(*make_scene(palette="blue"))
    assert abs(m.wb_pct) <= 2


def test_strongly_coloured_wall_gives_no_white_balance():
    photo, crop = make_scene(cast=(0.5, 0.8, 1.6))
    m = run(photo, crop)
    assert m.wb_pct == 0 and "wb_means" not in m.details


def test_approved_paintings_pass_with_tiny_changes(photos_dir):
    """Calibration: the 16 approved display copies, used as if uploaded straight-on."""
    manifest = json.loads((photos_dir / "paintings.json").read_text(encoding="utf-8"))
    rows = []
    for room in manifest["rooms"]:
        for p in room["paintings"]:
            img = Image.open(photos_dir / "paintings" / p["file"]).convert("RGB")
            w, h = img.size
            corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=float)
            m = measure(img, corners, img, "ok")
            _, report = apply_capped(img, m)
            rows.append((p["title"], m.as_dict(), report))
            assert not over_cap(m), p["title"]
            for name, r in report.items():
                assert abs(r["applied"]) <= 3, (p["title"], name, r)
    print("\n| Painting | WB | Bright | Contrast | Vibrancy | applied (max abs) |")
    print("|---|---|---|---|---|---|")
    for title, raw, report in rows:
        top = max(abs(r["applied"]) for r in report.values())
        vals = " | ".join(f"{raw[k]:.2f}" for k in ("wb", "brightness", "contrast", "vibrancy"))
        print(f"| {title} | {vals} | {top:.2f} |")
