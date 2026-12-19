import json

import numpy as np
import pytest
from PIL import Image

from assess.client import Assessment
from pipeline.report import BORDER_FRAC, REPO, build_report, ciede2000, on_border, safe_out

# Sharma, Wu, Dalal (2005) CIEDE2000 test data, pairs 1-3 and 7.
SHARMA = [
    ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
    ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
    ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
    ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
]


def test_ciede2000_matches_published_pairs():
    lab1 = np.array([p[0] for p in SHARMA])
    lab2 = np.array([p[1] for p in SHARMA])
    expected = np.array([p[2] for p in SHARMA])
    assert np.allclose(ciede2000(lab1, lab2), expected, atol=1e-4)


def painting(seed, w=1400, h=1000):
    rng = np.random.default_rng(seed)
    blocks = rng.integers(0, 256, (5, 7, 3), dtype=np.uint8)
    return Image.fromarray(np.kron(blocks, np.ones((200, 200, 1), np.uint8))[:h, :w], "RGB")


def bordered_corners(_photo):
    f = BORDER_FRAC * 1400 / (1400 + 2 * BORDER_FRAC * 1400) * 1000
    g = BORDER_FRAC * 1400 / (1000 + 2 * BORDER_FRAC * 1400) * 1000
    return Assessment(True, [(f, g), (1000 - f, g), (1000 - f, 1000 - g), (f, 1000 - g)],
                      0.95, 8.0, "ok", "none", False, "none", "", {"fake": True})


@pytest.fixture
def photos(tmp_path):
    (tmp_path / "paintings").mkdir()
    (tmp_path / "test-photos").mkdir()
    rooms = [{"name": "Room", "paintings": []}]
    for i in range(2):
        painting(i).save(tmp_path / "paintings" / f"p{i}.png")
        rooms[0]["paintings"].append({"file": f"p{i}.png", "title": f"Painting {i}"})
    (tmp_path / "paintings.json").write_text(json.dumps({"rooms": rooms}), encoding="utf-8")
    for name, seed in (("DSC04287-test.jpg", 7), ("DSC04235-test.jpg", 8)):
        (tmp_path / "test-photos" / name).write_bytes(on_border(painting(seed)))
    return tmp_path


def test_report_has_every_case_and_a_summary(photos, tmp_path):
    out = tmp_path / "out" / "report.html"
    outcomes = build_report(photos, out, assessor=bordered_corners)
    page = out.read_text(encoding="utf-8")
    assert len(outcomes) == 2 + 3 + 2  # wall, table, three bad copies, two paintings
    assert page.count("<section") == len(outcomes)
    assert "cases as expected" in page
    assert "what Shuaib sees" in page
    paintings = [o for o in outcomes if o.case.reference is not None]
    assert all(o.status == "accepted" for o in paintings)
    assert all(o.ok for o in paintings)
    assert all(o.delta_e is not None for o in paintings)
    assert all(o.delta_e < 2 for o in paintings)
    table = next(o for o in outcomes if o.case.name == "Table photo")
    assert not table.ok  # the fake says nothing is cut off, so the report flags it red
    assert "class=bad" in page


def test_output_path_is_restricted(tmp_path):
    assert safe_out(tmp_path / "r.html") == (tmp_path / "r.html").resolve()
    assert safe_out(REPO / "private" / "report" / "r.html").name == "r.html"
    for bad in (tmp_path / "r.txt", REPO / "backend" / "r.html", REPO / "r.html"):
        with pytest.raises(ValueError):
            safe_out(bad)
