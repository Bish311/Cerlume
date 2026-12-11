import hashlib
import io

import pytest
from PIL import Image

from app.core.errors import UnsupportedImage, UploadTooLarge
from app.ingestion.images import (
    ALLOWED_TYPES,
    FULL_LONGEST_SIDE,
    MAX_UPLOAD_BYTES,
    PREVIEW_LONGEST_SIDE,
    compress_image,
    sha256_hex,
    validate_upload,
)

ORIENTATION_TAG = 274
ROTATE_90_CW = 6
RIFF = b"RIFF"
WEBP_MARK = b"WEBP"
PNG = "image/png"


def encode(image: Image.Image, fmt: str, **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def decode(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def png_bytes(size: tuple[int, int]) -> bytes:
    return encode(Image.new("RGB", size, (200, 30, 30)), "PNG")


def test_allowed_types() -> None:
    assert {"image/jpeg", "image/png", "image/webp"} == ALLOWED_TYPES


def test_sha256_hex_matches_hashlib() -> None:
    assert sha256_hex(b"bish1") == hashlib.sha256(b"bish1").hexdigest()


def test_validate_accepts_real_image() -> None:
    validate_upload(png_bytes((10, 10)), PNG)


def test_validate_rejects_oversize() -> None:
    with pytest.raises(UploadTooLarge):
        validate_upload(b"0" * (MAX_UPLOAD_BYTES + 1), PNG)


def test_validate_rejects_bad_content_type() -> None:
    with pytest.raises(UnsupportedImage):
        validate_upload(png_bytes((10, 10)), "image/gif")


def test_validate_rejects_non_image_bytes() -> None:
    with pytest.raises(UnsupportedImage):
        validate_upload(b"not an image", PNG)


def test_validate_rejects_decompression_bomb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(UnsupportedImage):
        validate_upload(png_bytes((200, 200)), PNG)


def test_compress_resizes_and_outputs_webp() -> None:
    result = compress_image(png_bytes((2000, 1000)))
    for data in (result.full_webp, result.preview_webp):
        assert data[:4] == RIFF and data[8:12] == WEBP_MARK
    assert decode(result.full_webp).size == (FULL_LONGEST_SIDE, 400)
    assert decode(result.preview_webp).size == (PREVIEW_LONGEST_SIDE, 256)


def test_compress_applies_exif_orientation() -> None:
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = ROTATE_90_CW
    source = encode(Image.new("RGB", (100, 200), (10, 120, 10)), "JPEG", exif=exif)
    assert decode(compress_image(source).full_webp).size == (200, 100)


def test_compress_handles_cmyk() -> None:
    source = encode(Image.new("CMYK", (300, 200), (0, 0, 0, 0)), "JPEG")
    assert decode(compress_image(source).full_webp).mode == "RGB"


def test_compress_keeps_alpha() -> None:
    source = encode(Image.new("RGBA", (300, 200), (255, 0, 0, 0)), "PNG")
    result = decode(compress_image(source).full_webp)
    assert result.mode == "RGBA"
    assert result.getchannel("A").getpixel((5, 5)) == 0


def test_compress_converts_palette() -> None:
    source = encode(Image.new("P", (300, 200)), "PNG")
    assert decode(compress_image(source).full_webp).mode in {"RGB", "RGBA"}


def test_compress_rejects_garbage() -> None:
    with pytest.raises(UnsupportedImage):
        compress_image(b"not an image")
