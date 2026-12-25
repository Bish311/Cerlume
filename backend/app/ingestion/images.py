import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import UnsupportedImage, UploadTooLarge

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_SOURCE_PIXELS = 50_000_000
MAX_QUERY_PIXELS = 12_000_000
FULL_LONGEST_SIDE = 800
PREVIEW_LONGEST_SIDE = 512
CARD_LONGEST_SIDE = 400
WEBP_QUALITY = 82
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALPHA_MODES = {"P", "LA", "PA"}
NEAREST_MODES = {"1", "P", "PA"}
EARLY_SHRINK_FACTOR = 4
FORMAT_BY_TYPE = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
OPEN_ERRORS = (
    UnidentifiedImageError,
    OSError,
    SyntaxError,
    ValueError,
    KeyError,
    Image.DecompressionBombError,
)

Image.MAX_IMAGE_PIXELS = None


@dataclass(frozen=True)
class CompressedImage:
    full_webp: bytes
    preview_webp: bytes


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def ensure_pixel_budget(image: Image.Image, max_pixels: int = MAX_SOURCE_PIXELS) -> None:
    width, height = image.size
    if width * height > max_pixels:
        raise UnsupportedImage(f"image exceeds {max_pixels} pixels")


def shrink(image: Image.Image) -> Image.Image:
    if image.mode in NEAREST_MODES:
        side = FULL_LONGEST_SIDE * EARLY_SHRINK_FACTOR
        image.thumbnail((side, side), resample=Image.Resampling.NEAREST)
    else:
        image.thumbnail((FULL_LONGEST_SIDE, FULL_LONGEST_SIDE))
    return image


def validate_upload(data: bytes, content_type: str, max_pixels: int = MAX_SOURCE_PIXELS) -> None:
    if len(data) > MAX_UPLOAD_BYTES:
        raise UploadTooLarge(f"upload exceeds {MAX_UPLOAD_BYTES} bytes")
    if content_type not in ALLOWED_TYPES:
        raise UnsupportedImage(f"unsupported content type {content_type}")
    try:
        with Image.open(io.BytesIO(data), formats=[FORMAT_BY_TYPE[content_type]]) as image:
            ensure_pixel_budget(image, max_pixels)
            image.verify()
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


def render_webps(data: bytes, max_pixels: int, longest_sides: tuple[int, ...]) -> list[bytes]:
    try:
        with Image.open(io.BytesIO(data), formats=list(FORMAT_BY_TYPE.values())) as source:
            ensure_pixel_budget(source, max_pixels)
            image = normalise(ImageOps.exif_transpose(shrink(source)))
            rendered: list[bytes] = []
            for side in longest_sides:
                rendered.append(encode_webp(image, side))
            return rendered
    except OPEN_ERRORS as error:
        raise UnsupportedImage("file is not a readable image") from error


def compress_image(data: bytes) -> CompressedImage:
    full, preview = render_webps(data, MAX_SOURCE_PIXELS, (FULL_LONGEST_SIDE, PREVIEW_LONGEST_SIDE))
    return CompressedImage(full_webp=full, preview_webp=preview)


def compress_card(data: bytes) -> bytes:
    return render_webps(data, MAX_SOURCE_PIXELS, (CARD_LONGEST_SIDE,))[0]


def compress_preview(data: bytes, max_pixels: int = MAX_QUERY_PIXELS) -> bytes:
    return render_webps(data, max_pixels, (PREVIEW_LONGEST_SIDE,))[0]
