"""Cut the painting out of the photo and make it a straight-on rectangle, in code.

Gemini gives rough corners (0-1000 scale). Code snaps each to the strongest nearby image
corner, warps the quad to a rectangle, and enforces the size rule. Pixels are only
resampled (cubic, then Lanczos for the final size), never generated.
"""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

MIN_LONG_EDGE = 1200  # smaller crop = painting too far away: retake
TARGET_LONG_EDGE = 1600
HARRIS_K = 0.04
CLEARLY_BETTER = 1.5  # a candidate must beat the original point's corner response by this
STRONG_SHARE = 0.3  # peaks at least this share of the window's strongest count as candidates
EDGE_GAIN = 1.1  # a move must make the corner's two edges this much better aligned
EDGE_SAMPLES = 64


class TooFar(Exception):
    """The straightened painting is under MIN_LONG_EDGE px on its long edge."""


def to_pixels(corners_1000, width: int, height: int) -> np.ndarray:
    """Map Gemini's 0-1000 corners to pixel coordinates, shape (4, 2), float."""
    pts = np.array([(c["x"], c["y"]) if isinstance(c, dict) else c for c in corners_1000],
                   dtype=np.float64).reshape(4, 2)
    return pts * np.array([width / 1000.0, height / 1000.0])


def order_corners(corners_px) -> np.ndarray:
    """Return corners clockwise from top-left, whatever order they came in."""
    pts = np.asarray(corners_px, dtype=np.float64).reshape(4, 2)
    s, d = pts.sum(axis=1), pts[:, 1] - pts[:, 0]
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]])


def refine_corners(img: Image.Image, corners_px, window_frac: float = 0.03) -> np.ndarray:
    """Snap each corner to the strongest image corner within window_frac x long edge of it.

    A point moves only when a candidate is clearly stronger than the point itself, and never
    leaves its window. Of the strong candidates the outermost wins, so a frame's outer corner
    beats its inner one (the prompt asks for outer corners). And a move is kept only if the
    corner's two edges then follow real image edges better (a texture detail inside the
    painting does not); otherwise Gemini's point stays. Two passes; order is kept.
    """
    gray = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2GRAY).astype(np.float32)
    h, w = gray.shape
    reach = max(3, round(window_frac * max(h, w)))
    block = max(3, reach // 6)
    smooth = cv2.GaussianBlur(gray, (0, 0), 1.5)
    grads = (cv2.Sobel(smooth, cv2.CV_32F, 1, 0), cv2.Sobel(smooth, cv2.CV_32F, 0, 1))
    given = np.asarray(corners_px, dtype=np.float64).reshape(4, 2)
    out = given.copy()
    centre = given.mean(axis=0)
    for _ in range(2):
        for i in range(4):
            found = _candidate(gray, given[i], centre, reach, block)  # window stays put
            if found is None:
                continue
            prev, nxt = out[i - 1], out[(i + 1) % 4]
            before = _edge(grads, prev, out[i]) + _edge(grads, out[i], nxt)
            after = _edge(grads, prev, found) + _edge(grads, found, nxt)
            if after > EDGE_GAIN * before:
                out[i] = found
    return out


def _edge(grads, p, q) -> float:
    """Mean image gradient across the segment p-q (how well it follows a real edge)."""
    gx, gy = grads
    d = np.asarray(q, dtype=np.float64) - np.asarray(p, dtype=np.float64)
    length = np.hypot(*d)
    if length < 1:
        return 0.0
    normal = np.array([-d[1], d[0]]) / length
    t = np.linspace(0.1, 0.9, EDGE_SAMPLES)[:, None]
    pts = np.asarray(p, dtype=np.float64) + t * d
    xs = np.clip(np.round(pts[:, 0]).astype(int), 0, gx.shape[1] - 1)
    ys = np.clip(np.round(pts[:, 1]).astype(int), 0, gx.shape[0] - 1)
    return float(np.abs(gx[ys, xs] * normal[0] + gy[ys, xs] * normal[1]).mean())


def _candidate(gray, point, centre, reach, block):
    """The outermost strong Harris corner near ``point``, sub-pixel; None if none is clear."""
    h, w = gray.shape
    x, y = point
    x0, x1 = max(0, round(x) - reach), min(w, round(x) + reach + 1)
    y0, y1 = max(0, round(y) - reach), min(h, round(y) + reach + 1)
    if x1 - x0 < 2 * block or y1 - y0 < 2 * block:
        return None
    resp = cv2.cornerHarris(gray[y0:y1, x0:x1], block, 3, HARRIS_K)
    cy = min(max(round(y) - y0, 0), resp.shape[0] - 1)
    cx = min(max(round(x) - x0, 0), resp.shape[1] - 1)
    top = resp.max()
    if top <= 0 or top <= CLEARLY_BETTER * max(resp[cy, cx], 0.0):
        return None
    # Strong local peaks; of those, the outermost (frames have inner and outer corners).
    peaks = (resp == cv2.dilate(resp, np.ones((block, block), np.uint8))) & (
        resp >= STRONG_SHARE * top
    )
    ys, xs = np.nonzero(peaks)
    pts = np.stack([xs + x0, ys + y0], axis=1).astype(np.float64)
    best = pts[np.argmax(np.linalg.norm(pts - centre, axis=1))]
    found = np.array([[best]], dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.01)
    cv2.cornerSubPix(gray, found, (block, block), (-1, -1), criteria)
    fx, fy = found[0, 0]
    return np.array([min(max(fx, x0), x1 - 1), min(max(fy, y0), y1 - 1)])  # stay in window


def warp(img: Image.Image, corners_px) -> Image.Image:
    """Perspective-correct the quad to a rectangle sized by its longer opposite edges."""
    tl, tr, br, bl = order_corners(corners_px)
    width = round(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    height = round(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    src = np.array([tl, tr, br, bl], dtype=np.float32)
    dst = np.array([[0, 0], [width, 0], [width, height], [0, height]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src, dst)
    arr = cv2.warpPerspective(np.asarray(img.convert("RGB")), matrix, (width, height),
                              flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(arr, "RGB")


def fit_size(img: Image.Image) -> Image.Image:
    """Reject crops under 1200 px long edge; shrink larger than 1600 px to 1600."""
    long_edge = max(img.size)
    if long_edge < MIN_LONG_EDGE:
        raise TooFar(f"crop long edge {long_edge}px < {MIN_LONG_EDGE}px")
    if long_edge <= TARGET_LONG_EDGE:
        return img
    scale = TARGET_LONG_EDGE / long_edge
    size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    return img.resize(size, Image.LANCZOS)
