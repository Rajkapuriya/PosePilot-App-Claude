"""Image validation and sanitisation.

- Detects the real format from magic bytes (never trusts the client's Content-Type).
- Rejects decompression bombs and corrupt files.
- Applies EXIF orientation, then re-encodes to JPEG *without* EXIF/GPS/XMP metadata.
- Produces advisory quality hints (exposure, sharpness, resolution) — never appearance judgements.
"""

import io
import warnings
from dataclasses import dataclass, field
from typing import Any

import pillow_heif
from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError

pillow_heif.register_heif_opener()

_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}

SUPPORTED_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/heic"})


class ImageRejectedError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def sniff_image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS:
        return "image/heic"
    return None


@dataclass(frozen=True, slots=True)
class SanitizedImage:
    data: bytes
    content_type: str
    width: int
    height: int
    source_type: str
    quality: dict[str, Any] = field(default_factory=dict)


def _quality(img: Image.Image, min_short_side: int) -> dict[str, Any]:
    gray = ImageOps.grayscale(img)
    gray.thumbnail((512, 512))
    stat = ImageStat.Stat(gray)
    brightness = float(stat.mean[0])
    contrast = float(stat.stddev[0])
    edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES))
    sharpness = float(edges.var[0])
    hints: list[str] = []
    if min(img.size) < min_short_side * 1.5:
        hints.append("low_resolution")
    if brightness < 45:
        hints.append("too_dark")
    elif brightness > 215:
        hints.append("too_bright")
    if contrast < 20:
        hints.append("low_contrast")
    if sharpness < 60:
        hints.append("possibly_blurry")
    return {
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "sharpness": round(sharpness, 1),
        "hints": hints,
    }


def sanitize_image(
    data: bytes, *, max_pixels: int, max_dimension: int, min_short_side: int
) -> SanitizedImage:
    source_type = sniff_image_type(data)
    if source_type is None:
        raise ImageRejectedError("unsupported_type", "File is not a supported image format")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as probe:
                width, height = probe.size
                if width * height > max_pixels:
                    raise ImageRejectedError("too_many_pixels", "Image dimensions are too large")
                probe.verify()
            opened = Image.open(io.BytesIO(data))
            opened.load()
    except ImageRejectedError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageRejectedError("too_many_pixels", "Image dimensions are too large") from exc
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
    ) as exc:
        raise ImageRejectedError("corrupt", "Image could not be decoded") from exc

    img: Image.Image = ImageOps.exif_transpose(opened)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.getchannel("A"))
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    if min(img.size) < min_short_side:
        raise ImageRejectedError(
            "too_small", f"Image must be at least {min_short_side}px on its shortest side"
        )

    img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    quality = _quality(img, min_short_side)

    out = io.BytesIO()
    # No exif=/xmp= arguments: all metadata (incl. GPS) is dropped. ICC kept for colour accuracy.
    img.save(
        out,
        format="JPEG",
        quality=90,
        optimize=True,
        progressive=True,
        icc_profile=img.info.get("icc_profile"),
    )
    return SanitizedImage(
        data=out.getvalue(),
        content_type="image/jpeg",
        width=img.width,
        height=img.height,
        source_type=source_type,
        quality=quality,
    )
