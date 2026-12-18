"""Colour management: every photo in as true sRGB, every output out with the sRGB profile.

Owner hard rule: "Colour-managed output: sRGB with embedded profile on every file". A past
mockup dulled the paintings by dropping the camera's profile; this module exists so that
cannot happen. Conversion only: nothing here adjusts or "improves" colour.
"""

from __future__ import annotations

from io import BytesIO
from os import PathLike

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
SRGB_ICC = SRGB.tobytes()
JPEG_QUALITY = 92


def load_srgb(raw: bytes) -> Image.Image:
    """Decode a photo, apply EXIF orientation, convert through its ICC profile to sRGB.

    No embedded profile means the file is taken as sRGB. Returns 8-bit RGB with no profile
    attached (sRGB by contract). Unsupported, corrupt or unconvertible input raises ValueError.
    """
    try:
        img = Image.open(BytesIO(raw))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"not a readable image: {exc}") from exc

    icc = img.info.get("icc_profile")
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L", "CMYK"):  # palette, alpha, 16-bit: drop to 8-bit RGB
        img = img.convert("RGB")

    if icc:
        try:
            source = ImageCms.ImageCmsProfile(BytesIO(icc))
            img = ImageCms.profileToProfile(
                img,
                source,
                SRGB,
                renderingIntent=ImageCms.Intent.PERCEPTUAL,
                outputMode="RGB",
            )
        except (ImageCms.PyCMSError, OSError, ValueError) as exc:
            raise ValueError(f"embedded colour profile could not be used: {exc}") from exc
    img = img.convert("RGB")
    img.info.pop("icc_profile", None)
    return img


def save_srgb_jpeg(img: Image.Image, path: str | PathLike, quality: int = JPEG_QUALITY) -> None:
    """Write a JPEG carrying the sRGB profile, then re-open it and fail closed if it is missing.

    Chroma subsampling is off (4:4:4) so fine colour detail in brushwork is kept.
    """
    img.convert("RGB").save(path, "JPEG", quality=quality, subsampling=0, icc_profile=SRGB_ICC)
    verify_srgb_profile(path)


def verify_srgb_profile(path: str | PathLike) -> None:
    """Raise RuntimeError unless the file at ``path`` embeds an sRGB ICC profile."""
    with Image.open(path) as saved:
        icc = saved.info.get("icc_profile")
    if not icc:
        raise RuntimeError(f"{path}: no ICC profile embedded")
    description = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(BytesIO(icc)))
    if "sRGB" not in description:
        raise RuntimeError(f"{path}: embedded profile is not sRGB ({description.strip()})")
