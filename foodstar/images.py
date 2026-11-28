"""Decode uploads once per operation, with shared display and OCR orientation."""

from base64 import b64encode
from io import BytesIO

from PIL import Image, ImageOps


class OCRProcessingError(RuntimeError):
    """The menu image could not be read or processed."""


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 24_000_000


def read_menu_image(data: bytes, turns: int = 0) -> Image.Image:
    if not data:
        raise OCRProcessingError("The uploaded image is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise OCRProcessingError("Choose a menu image of 10 MB or less.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_PIXELS:
                raise OCRProcessingError("Resize the image to 24 megapixels or less.")
            source.thumbnail((3000, 3000), Image.Resampling.LANCZOS)
            image = ImageOps.exif_transpose(source)
            if image.has_transparency_data:
                rgba = image.convert("RGBA")
                image = Image.new("RGB", rgba.size, "white")
                image.paste(rgba, mask=rgba.getchannel("A"))
            else:
                image = image.convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise OCRProcessingError(
            "This file could not be decoded. Choose a readable JPG, PNG, or WebP image."
        ) from exc
    return image.rotate(-90 * (turns % 4), expand=True) if turns % 4 else image


def preview_uri(data: bytes, turns: int = 0) -> str:
    image = read_menu_image(data, turns)
    image.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + b64encode(buffer.getvalue()).decode("ascii")
