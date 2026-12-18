import struct
from io import BytesIO

import numpy as np
import pytest
from PIL import Image, ImageCms, ImageOps

from pipeline.colour import SRGB_ICC, load_srgb, save_srgb_jpeg, verify_srgb_profile


def png_bytes(img: Image.Image, **params) -> bytes:
    buf = BytesIO()
    img.save(buf, "PNG", **params)
    return buf.getvalue()


def random_rgb(w=64, h=48, seed=0) -> Image.Image:
    rng = np.random.default_rng(seed)
    return Image.fromarray(rng.integers(0, 256, (h, w, 3), dtype=np.uint8), "RGB")


def display_p3_icc() -> bytes:
    """A minimal ICC v2 matrix/TRC profile with Display P3 primaries and gamma 2.2.

    Built here so the test needs no profile file: a wide-gamut source, like modern phones.
    """

    def s15(v):
        return struct.pack(">i", round(v * 65536))

    def xyz(x, y, z):
        return b"XYZ " + b"\0" * 4 + s15(x) + s15(y) + s15(z)

    name = b"Display P3 test\0"
    desc = (b"desc" + b"\0" * 4 + struct.pack(">I", len(name)) + name
            + struct.pack(">II", 0, 0) + struct.pack(">HB", 0, 0) + b"\0" * 67)
    curv = b"curv" + b"\0" * 4 + struct.pack(">IH", 1, round(2.2 * 256)) + b"\0\0"
    tags = [
        (b"desc", desc),
        (b"wtpt", xyz(0.9642, 1.0, 0.8249)),
        (b"rXYZ", xyz(0.5151, 0.2412, -0.0011)),
        (b"gXYZ", xyz(0.2920, 0.6922, 0.0419)),
        (b"bXYZ", xyz(0.1571, 0.0666, 0.7841)),
        (b"rTRC", curv),
        (b"gTRC", curv),
        (b"bTRC", curv),
    ]
    offset = 128 + 4 + 12 * len(tags)
    table, data = b"", b""
    for sig, body in tags:
        body += b"\0" * (-len(body) % 4)
        table += sig + struct.pack(">II", offset + len(data), len(body))
        data += body
    size = offset + len(data)
    header = (struct.pack(">I", size) + b"\0" * 4 + struct.pack(">I", 0x02100000)
              + b"mntrRGB XYZ " + b"\0" * 12 + b"acsp" + b"\0" * 24
              + struct.pack(">I", 0) + s15(0.9642) + s15(1.0) + s15(0.8249) + b"\0" * 48)
    assert len(header) == 128
    return header + struct.pack(">I", len(tags)) + table + data


def test_srgb_tagged_input_round_trips():
    img = random_rgb()
    out = load_srgb(png_bytes(img, icc_profile=SRGB_ICC))
    diff = np.abs(np.asarray(out, dtype=int) - np.asarray(img, dtype=int))
    assert out.mode == "RGB" and diff.mean() <= 1


def test_exif_orientation_is_applied():
    arr = np.zeros((20, 40, 3), np.uint8)
    arr[:4, :4] = (255, 0, 0)  # red block at top-left as stored
    img = Image.fromarray(arr, "RGB")
    exif = Image.Exif()
    exif[0x0112] = 6  # display rotated 90 degrees clockwise
    out = load_srgb(png_bytes(img, exif=exif))
    assert out.size == (20, 40)
    assert out.getpixel((18, 1)) == (255, 0, 0)  # top-left moved to top-right


def test_untagged_input_is_taken_as_srgb():
    img = random_rgb(seed=1)
    out = load_srgb(png_bytes(img))
    assert np.array_equal(np.asarray(out), np.asarray(img))


def test_wide_gamut_input_is_converted():
    icc = display_p3_icc()
    ImageCms.ImageCmsProfile(BytesIO(icc))  # the test profile itself must be valid
    swatch = Image.new("RGB", (4, 4), (200, 100, 50))
    grey = Image.new("RGB", (4, 4), (128, 128, 128))
    orange = load_srgb(png_bytes(swatch, icc_profile=icc)).getpixel((0, 0))
    neutral = load_srgb(png_bytes(grey, icc_profile=icc)).getpixel((0, 0))
    # P3 orange is more saturated than the same numbers in sRGB: red up, blue down.
    assert orange[0] > 205 and orange[2] < 45, orange
    # White point and grey axis are kept: grey stays grey.
    assert max(neutral) - min(neutral) <= 2, neutral


def test_unreadable_input_raises_value_error():
    with pytest.raises(ValueError):
        load_srgb(b"not an image")


def test_bad_profile_raises_value_error():
    with pytest.raises(ValueError):
        load_srgb(png_bytes(random_rgb(), icc_profile=b"\0" * 200))


def test_saved_jpeg_carries_srgb_profile(tmp_path):
    path = tmp_path / "out.jpg"
    save_srgb_jpeg(random_rgb(), path)
    with Image.open(path) as saved:
        desc = ImageCms.getProfileDescription(
            ImageCms.ImageCmsProfile(BytesIO(saved.info["icc_profile"])))
    assert "sRGB" in desc


def test_verify_fails_closed_without_profile(tmp_path):
    path = tmp_path / "bare.jpg"
    random_rgb().save(path, "JPEG")
    with pytest.raises(RuntimeError):
        verify_srgb_profile(path)


def test_owner_test_photos_load(photos_dir):
    files = sorted((photos_dir / "test-photos").glob("*.jpg"))
    assert files
    for f in files:
        out = load_srgb(f.read_bytes())
        with Image.open(f) as src:
            assert out.size == ImageOps.exif_transpose(src).size
        assert out.mode == "RGB"


def test_owner_paintings_are_unchanged_by_loading(photos_dir):
    """The approved display copies are already sRGB: loading must not shift their colours."""
    for f in sorted((photos_dir / "paintings").glob("*.jpg"))[:4]:
        with Image.open(f) as src:
            naive = np.asarray(src.convert("RGB"), dtype=int)
        out = np.asarray(load_srgb(f.read_bytes()), dtype=int)
        assert np.abs(out - naive).mean() <= 1, f.name
