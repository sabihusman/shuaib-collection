import numpy as np
from PIL import Image

from pipeline.cap import CAP_PCT, apply_capped, over_cap
from pipeline.measure import Measurements


def random_measurements(rng):
    means = rng.uniform(0.05, 0.9, 3)
    return Measurements(
        wb_pct=float((means.max() / means.min() - 1) * 100),
        brightness_pct=float(rng.uniform(-60, 200)),
        contrast_pct=float(rng.uniform(0, 80)),
        vibrancy_pct=float(rng.uniform(0, 80)),
        details={"wb_means": means.tolist()},
    )


def test_applied_never_exceeds_the_cap():
    rng = np.random.default_rng(7)
    crop = Image.fromarray(rng.integers(0, 256, (40, 60, 3), dtype=np.uint8), "RGB")
    for _ in range(300):
        m = random_measurements(rng)
        out, report = apply_capped(crop, m)
        assert out.size == crop.size and out.mode == "RGB"
        for name, r in report.items():
            assert abs(r["applied"]) <= CAP_PCT + 1e-9, (name, r)
            assert r["clamped"] == (abs(r["raw"]) > CAP_PCT)


def test_small_needs_are_applied_in_full():
    m = Measurements(4.0, -3.0, 2.0, 0.0, {"wb_means": [0.5, 0.5, 0.52]})
    _, report = apply_capped(Image.new("RGB", (8, 8), (120, 120, 120)), m)
    assert report["wb"]["applied"] == 0  # owner pick "Option A": white balance never applied
    assert report["brightness"]["applied"] == -3.0
    assert report["contrast"]["applied"] == 2.0


def test_white_balance_never_changes_pixels():
    rng = np.random.default_rng(5)
    arr = rng.integers(0, 256, (30, 30, 3), dtype=np.uint8)
    m = Measurements(40.0, 0, 0, 0, {"wb_means": [0.4, 0.5, 0.7]})
    out, report = apply_capped(Image.fromarray(arr, "RGB"), m)
    assert np.abs(np.asarray(out, dtype=int) - arr).max() <= 1
    assert report["wb"] == {"raw": 40.0, "applied": 0.0, "clamped": True}


def test_no_change_leaves_pixels_alone():
    rng = np.random.default_rng(3)
    arr = rng.integers(0, 256, (30, 30, 3), dtype=np.uint8)
    out, _ = apply_capped(Image.fromarray(arr, "RGB"), Measurements(0, 0, 0, 0, {}))
    assert np.abs(np.asarray(out, dtype=int) - arr).max() <= 1


def test_over_cap_counts_settings_above_ten_percent():
    assert over_cap(Measurements(10.0, -10.5, 11, 0, {})) == ["brightness", "contrast"]
