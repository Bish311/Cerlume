import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import UnsupportedImage, UploadTooLarge

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
FULL_LONGEST_SIDE = 800
PREVIEW_LONGEST_SIDE = 512
WEBP_QUALITY = 82
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALPHA_MODES = {"P", "LA", "PA"}
OPEN_ERRORS = (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError)


@dataclass(frozen=True)
class CompressedImage:
    full_webp: bytes
    preview_webp: bytes


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_upload(data: bytes, content_type: str) -> None:
    if len(data) > MAX_UPLOAD_BYTES:
        raise UploadTooLarge(f"upload exceeds {MAX_UPLOAD_BYTES} bytes")
    if content_type not in ALLOWED_TYPES:
        raise UnsupportedImage(f"unsupported content type {content_type}")
    try:
        Image.open(io.BytesIO(data)).verify()
    except OPEN_ERRORS as error:
        raise UnsupportedImage("file is not a readable image") from error


def normalise(image: Image.Image) -> Image.Image:
    if image.mode == "CMYK":
        return image.convert("RGB")
    if image.mode in ALPHA_MODES:
        return image.convert("RGBA")
    if image.mode in {"RGB", "RGBA"}:
        return image
    return image.convert("RGB")


def encode_webp(image: Image.Image, longest_side: int) -> bytes:
    scaled = image.copy()
    scaled.thumbnail((longest_side, longest_side))
    buffer = io.BytesIO()
    scaled.save(buffer, format="WEBP", quality=WEBP_QUALITY)
    return buffer.getvalue()


def compress_image(data: bytes) -> CompressedImage:
    try:
        image = normalise(ImageOps.exif_transpose(Image.open(io.BytesIO(data))))
        return CompressedImage(
            full_webp=encode_webp(image, FULL_LONGEST_SIDE),
            preview_webp=encode_webp(image, PREVIEW_LONGEST_SIDE),
        )
    except OPEN_ERRORS as error:
        raise UnsupportedImage("file is not a readable image") from error
