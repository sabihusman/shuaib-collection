import cv2
import numpy as np
import pytest
from PIL import Image

from pipeline.crop import TooFar, fit_size, order_corners, refine_corners, to_pixels, warp

PW, PH = 1500, 1000  # the painting, straight-on
SW, SH = 2400, 1800  # the photo
QUAD = np.array([[500, 300], [2000, 350], [1980, 1330], [520, 1300]], dtype=np.float64)


def make_painting(seed=4):
    rng = np.random.default_rng(seed)
    colours = rng.integers(20, 236, (6, 8, 3)).astype(np.uint8)
    paint = cv2.resize(colours, (PW, PH), interpolation=cv2.INTER_NEAREST)
    paint = cv2.GaussianBlur(paint, (0, 0), 4)
    paint[:30], paint[-30:], paint[:, :30], paint[:, -30:] = 35, 35, 35, 35  # dark frame
    return paint


def make_photo(paint):
    """Paint seen at an angle on a light wall, with clutter away from the painting."""
    rng = np.random.default_rng(9)
    photo = np.full((SH, SW, 3), (205, 198, 188), np.uint8)
    for _ in range(25):  # clutter in the bottom strip, below the painting
        x, y = int(rng.integers(0, SW - 200)), int(rng.integers(1500, SH - 100))
        cv2.rectangle(photo, (x, y), (x + 180, y + 90), rng.integers(0, 255, 3).tolist(), -1)
    src = np.array([[0, 0], [PW, 0], [PW, PH], [0, PH]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src, QUAD.astype(np.float32))
    seen = cv2.warpPerspective(paint, matrix, (SW, SH), flags=cv2.INTER_CUBIC)
    mask = cv2.warpPerspective(np.ones((PH, PW), np.uint8), matrix, (SW, SH)) > 0
    photo[mask] = seen[mask]
    return Image.fromarray(photo, "RGB")


@pytest.fixture(scope="module")
def scene():
    paint = make_painting()
    return paint, make_photo(paint)


def test_warp_recovers_the_painting(scene):
    paint, photo = scene
    out = warp(photo, QUAD)
    assert abs(out.width / out.height - PW / PH) / (PW / PH) < 0.02
    back = np.asarray(out.resize((PW, PH), Image.BICUBIC), dtype=int)
    m = 75  # ignore a 5% border where resampling meets the frame edge
    err = np.abs(back[m:-m, m:-m] - paint[m:-m, m:-m].astype(int)).mean()
    assert err < 8, err


@pytest.mark.parametrize("sign", [1, -1], ids=["inward", "outward"])
def test_refine_snaps_to_the_outer_frame_corner(scene, sign):
    _, photo = scene
    offset = 0.02 * SW
    dirs = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]]) / np.sqrt(2)
    rough = QUAD + sign * dirs * offset
    refined = refine_corners(photo, rough)
    before = np.linalg.norm(rough - QUAD, axis=1).mean()
    after = np.linalg.norm(refined - QUAD, axis=1).mean()
    assert after <= before / 2, (before, after)  # issue criterion
    assert after <= 3, after  # and it finds the outer corner, not the frame's inner one


def test_refine_never_leaves_its_window(scene):
    _, photo = scene
    rough = QUAD + 300  # far from any real corner
    refined = refine_corners(photo, rough, window_frac=0.03)
    assert (np.abs(refined - rough) <= 0.03 * SW + 1).all()


def test_refine_keeps_points_on_a_blank_image():
    blank = Image.new("RGB", (800, 600), (128, 128, 128))
    pts = np.array([[100, 100], [700, 100], [700, 500], [100, 500]], dtype=float)
    assert np.array_equal(refine_corners(blank, pts), pts)


def test_fit_size_rules():
    with pytest.raises(TooFar):
        fit_size(Image.new("RGB", (1100, 800)))
    same = Image.new("RGB", (1200, 900))
    assert fit_size(same) is same
    big = fit_size(Image.new("RGB", (3000, 2000)))
    assert big.size == (1600, 1067)


def test_to_pixels_maps_the_scale_ends_to_image_corners():
    pts = to_pixels([(0, 0), (1000, 0), (1000, 1000), (0, 1000)], 2400, 1800)
    assert np.array_equal(pts, [[0, 0], [2400, 0], [2400, 1800], [0, 1800]])
    as_dicts = to_pixels([{"x": 500, "y": 250}] * 4, 2000, 1000)
    assert np.array_equal(as_dicts[0], [1000, 250])


def test_order_corners_fixes_any_order():
    shuffled = QUAD[[2, 0, 3, 1]]
    assert np.array_equal(order_corners(shuffled), QUAD)


def test_textured_corners_do_not_pull_good_points_inward():
    """Gemini's corners already within 2 px; busy texture near the corners must not move them."""
    rng = np.random.default_rng(11)
    tiles = rng.integers(0, 256, (25, 35, 3)).astype(np.uint8)
    paint = cv2.resize(tiles, (1400, 1000), interpolation=cv2.INTER_NEAREST)
    pad = 150
    photo = np.full((1000 + 2 * pad, 1400 + 2 * pad, 3), 185, np.uint8)
    photo[pad:pad + 1000, pad:pad + 1400] = paint
    true = np.array([[pad, pad], [pad + 1400, pad], [pad + 1400, pad + 1000], [pad, pad + 1000]],
                    dtype=float)
    rough = true + np.array([[1.5, -1.0], [-2.0, 1.0], [1.0, 1.5], [-1.5, -2.0]])
    refined = refine_corners(Image.fromarray(photo, "RGB"), rough)
    assert np.linalg.norm(refined - true, axis=1).max() <= 3
