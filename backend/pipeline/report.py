"""Phase 1 acceptance report: the real pipeline on the owner's photos, before/after, one HTML page.

    python -m pipeline.report --photos <PHOTOS_DIR> --out private/report/acceptance.html

Needs GEMINI_API_KEY (about 21 Gemini calls). Writes outside the repo; never commit the output.
Cases: the wall and table test photos; three deliberately bad copies of the wall photo (dark,
blurred, glare); and each approved painting placed on a plain grey border, as if photographed
straight-on against a wall.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import sys
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from assess import assess
from pipeline import process
from pipeline.colour import load_srgb
from pipeline.guidance import message_for
from pipeline.measure import linear_to_srgb, srgb_to_linear

WALL, TABLE = "DSC04287-test.jpg", "DSC04235-test.jpg"
BORDER_FRAC = 0.08  # plain border around an approved painting, per side
BORDER_GREY = 185
PREVIEW = 640


@dataclass
class Case:
    name: str
    raw: bytes
    expected: str  # "accepted" or the expected retake issue
    reference: Image.Image | None = None  # true colours, for paintings


@dataclass
class Outcome:
    case: Case
    status: str
    issue: str
    message: str
    max_applied: float | None
    delta_e: float | None
    ok: bool
    result: object


def _png(arr: np.ndarray) -> bytes:
    buf = BytesIO()
    Image.fromarray(arr.astype(np.uint8), "RGB").save(buf, "PNG")
    return buf.getvalue()


def on_border(img: Image.Image) -> bytes:
    """The painting on a plain grey border: a straight-on photo with wall around it."""
    a = np.asarray(img.convert("RGB"))
    pad = round(BORDER_FRAC * max(a.shape[:2]))
    return _png(np.pad(a, ((pad, pad), (pad, pad), (0, 0)), constant_values=BORDER_GREY))


def bad_variants(raw: bytes) -> dict[str, bytes]:
    """Dark, blurred and glare copies of a photo, made in code."""
    a = np.asarray(load_srgb(raw), dtype=np.float64) / 255.0
    h, w = a.shape[:2]
    dark = linear_to_srgb(srgb_to_linear(a) * 0.12)  # 3 stops under; x0.35 still read as "ok"
    blurred = cv2.GaussianBlur(a, (0, 0), 0.015 * max(h, w))
    yy, xx = np.mgrid[0:h, 0:w]
    spot = np.exp(-(((xx - w / 2) / (w / 7)) ** 2 + ((yy - h / 2) / (h / 6)) ** 2))
    glare = linear_to_srgb(srgb_to_linear(a) + 1.6 * spot[..., None])
    return {k: _png(np.round(np.clip(v, 0, 1) * 255)) for k, v in
            (("too_dark", dark), ("blurry", blurred), ("glare", glare))}


def _lab(img: Image.Image, size: tuple[int, int]) -> np.ndarray:
    a = np.asarray(img.convert("RGB").resize(size, Image.LANCZOS), dtype=np.float64) / 255.0
    lin = srgb_to_linear(cv2.GaussianBlur(a, (0, 0), 1.5))
    xyz = lin @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                          [0.0193, 0.1192, 0.9505]]).T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], axis=-1).reshape(-1, 3)


def ciede2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """CIEDE2000 colour difference (Sharma, Wu, Dalal 2005), row-wise."""
    L1, a1, b1 = np.asarray(lab1, dtype=np.float64).T
    L2, a2, b2 = np.asarray(lab2, dtype=np.float64).T
    cbar = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 0.5 * (1 - np.sqrt(cbar**7 / (cbar**7 + 25.0**7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dlp, dcp = L2 - L1, c2p - c1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(c1p * c2p == 0, 0, dh)
    dhp = 2 * np.sqrt(c1p * c2p) * np.sin(np.radians(dh / 2))
    lbar, cbarp = (L1 + L2) / 2, (c1p + c2p) / 2
    hsum = h1p + h2p
    hbar = np.where(np.abs(h1p - h2p) > 180, np.where(hsum < 360, hsum + 360, hsum - 360), hsum)
    hbar = np.where(c1p * c2p == 0, hsum, hbar / 2)
    t = (1 - 0.17 * np.cos(np.radians(hbar - 30)) + 0.24 * np.cos(np.radians(2 * hbar))
         + 0.32 * np.cos(np.radians(3 * hbar + 6)) - 0.20 * np.cos(np.radians(4 * hbar - 63)))
    sl = 1 + 0.015 * (lbar - 50) ** 2 / np.sqrt(20 + (lbar - 50) ** 2)
    sc, sh = 1 + 0.045 * cbarp, 1 + 0.015 * cbarp * t
    rt = (-2 * np.sqrt(cbarp**7 / (cbarp**7 + 25.0**7))
          * np.sin(np.radians(60 * np.exp(-(((hbar - 275) / 25) ** 2)))))
    return np.sqrt((dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp / sh) ** 2
                   + rt * (dcp / sc) * (dhp / sh))


def mean_delta_e(reference: Image.Image, processed: Image.Image) -> float:
    size = (400, max(1, round(400 * reference.height / reference.width)))
    return float(ciede2000(_lab(reference, size), _lab(processed, size)).mean())


def build_cases(photos: Path) -> list[Case]:
    wall = (photos / "test-photos" / WALL).read_bytes()
    cases = [Case("Wall photo", wall, "accepted"),
             Case("Table photo", (photos / "test-photos" / TABLE).read_bytes(), "cut_off")]
    cases += [Case(f"Wall photo, made {k.replace('_', ' ')}", v, k)
              for k, v in bad_variants(wall).items()]
    manifest = json.loads((photos / "paintings.json").read_text(encoding="utf-8"))
    for room in manifest["rooms"]:
        for p in room["paintings"]:
            ref = load_srgb((photos / "paintings" / p["file"]).read_bytes())
            cases.append(Case(p["title"], on_border(ref), "accepted", ref))
    return cases


def run_case(case: Case, assessor) -> Outcome:
    r = process(case.raw, assessor=assessor)
    applied = r.report.get("applied")
    max_applied = max(abs(v["applied"]) for v in applied.values()) if applied else None
    de = mean_delta_e(case.reference, r.processed) if case.reference and r.processed else None
    if case.expected == "accepted":
        ok = r.status == "accepted" and (max_applied is None or max_applied <= 10)
    else:
        ok = r.status == "retake" and r.message == message_for(case.expected)
    return Outcome(case, r.status, r.issue, r.message, max_applied, de, ok, r)


def _img_tag(img: Image.Image | None) -> str:
    if img is None:
        return "<div class=none>no corrected image</div>"
    small = img.convert("RGB")
    small.thumbnail((PREVIEW, PREVIEW))
    buf = BytesIO()
    small.save(buf, "JPEG", quality=85)
    return f'<img src="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def _fmt(v: float | None) -> str:
    return "" if v is None else f"{v:.2f}"


def render(outcomes: list[Outcome]) -> str:
    esc = html.escape
    rows = "".join(
        f"<tr class={'ok' if o.ok else 'bad'}><td><a href=#c{i}>{esc(o.case.name)}</a></td>"
        f"<td>{esc(o.case.expected)}</td><td>{esc(o.status)}</td><td>{esc(o.issue)}</td>"
        f"<td>{esc(o.message)}</td><td>{_fmt(o.max_applied)}</td><td>{_fmt(o.delta_e)}</td></tr>"
        for i, o in enumerate(outcomes))
    sections = []
    for i, o in enumerate(outcomes):
        rep = o.result.report
        before = load_srgb(o.case.raw)
        meas = rep.get("measurements", {})
        applied = rep.get("applied", {})
        mrows = "".join(
            f"<tr><td>{k}</td><td>{_fmt(meas.get(k))}</td>"
            f"<td>{_fmt(applied.get(k, {}).get('applied'))}</td>"
            f"<td>{'yes' if k in rep.get('over_cap', []) else ''}</td></tr>"
            for k in ("wb", "brightness", "contrast", "vibrancy"))
        sections.append(
            f"<section id=c{i} class={'ok' if o.ok else 'bad'}><h2>{esc(o.case.name)}</h2>"
            f"<p><b>{esc(o.status)}</b> ({esc(o.issue)}): {esc(o.message)}<br>"
            f"<small>{esc(str(rep.get('reason', '')))}</small></p>"
            f"<div class=pair><figure>{_img_tag(before)}<figcaption>uploaded</figcaption></figure>"
            f"<figure>{_img_tag(o.result.processed)}<figcaption>corrected</figcaption></figure></div>"
            f"<table><tr><th>setting</th><th>measured %</th><th>applied %</th>"
            f"<th>over 10%</th></tr>{mrows}</table>"
            f"<pre>{esc(json.dumps(rep.get('gemini', {}), indent=1))}</pre></section>")
    passed = sum(o.ok for o in outcomes)
    style = ("body{font-family:Georgia,serif;margin:2em;max-width:1400px}"
             "table{border-collapse:collapse;margin:1em 0}td,th{border:1px solid #ccc;"
             "padding:4px 8px;text-align:left}tr.bad,section.bad h2{color:#b00}"
             ".pair{display:flex;gap:1em}img{max-width:640px;border:1px solid #ddd}"
             "pre{background:#f6f6f6;padding:1em;font-size:12px}.none{color:#888;padding:2em}")
    return (f"<!doctype html><meta charset=utf-8><title>Phase 1 acceptance report</title>"
            f"<style>{style}</style><h1>Phase 1 acceptance report</h1>"
            f"<p>{passed} of {len(outcomes)} cases as expected. Colour difference = mean "
            f"CIEDE2000 between the approved painting and the corrected result (under 2 is "
            f"hard to see).</p><table><tr><th>case</th><th>expected</th><th>got</th>"
            f"<th>issue</th><th>what Shuaib sees</th><th>max applied %</th>"
            f"<th>colour diff</th></tr>{rows}</table>{''.join(sections)}")


def build_report(photos: Path, out: Path, assessor=assess) -> list[Outcome]:
    outcomes = []
    for case in build_cases(photos):
        o = run_case(case, assessor)
        outcomes.append(o)
        print(f"{'ok ' if o.ok else 'BAD'} {case.name}: {o.status} {o.issue}"
              f" max_applied={_fmt(o.max_applied)} dE={_fmt(o.delta_e)}", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(outcomes), encoding="utf-8")
    return outcomes


REPO = Path(__file__).resolve().parents[2]


def safe_out(path: Path) -> Path:
    """Only .html files, and inside the repo only under private/ (git-ignored)."""
    out = path.resolve()
    if out.suffix.lower() != ".html":
        raise ValueError(f"--out must be an .html file: {out}")
    if out.is_relative_to(REPO) and not out.is_relative_to(REPO / "private"):
        raise ValueError(f"--out inside the repo must be under private/: {out}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--photos", required=True, type=Path)
    parser.add_argument("--out", default=REPO / "private/report/acceptance.html", type=Path)
    args = parser.parse_args(argv)
    try:
        out = safe_out(args.out)
    except ValueError as exc:
        parser.error(str(exc))
    outcomes = build_report(args.photos, out)
    print(f"{sum(o.ok for o in outcomes)} of {len(outcomes)} as expected -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
