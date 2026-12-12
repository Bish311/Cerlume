import hashlib
import io

import pytest
from PIL import Image, ImageOps

from app.core.errors import UnsupportedImage, UploadTooLarge
from app.ingestion import images
from app.ingestion.images import (
    ALLOWED_TYPES,
    FULL_LONGEST_SIDE,
    MAX_QUERY_PIXELS,
    MAX_SOURCE_PIXELS,
    MAX_UPLOAD_BYTES,
    PREVIEW_LONGEST_SIDE,
    compress_image,
    compress_preview,
    sha256_hex,
    validate_upload,
)

ORIENTATION_TAG = 274
ROTATE_90_CW = 6
RIFF = b"RIFF"
WEBP_MARK = b"WEBP"
PNG = "image/png"
NEAR_WHITE = 250
EXPECTED_QUERY_PIXELS = 12_000_000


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
    result = decode(compress_image(source).full_webp)
    assert result.mode == "RGB"
    pixel = result.convert("RGB").getpixel((5, 5))
    assert isinstance(pixel, tuple)
    assert min(pixel) >= NEAR_WHITE


def test_compress_keeps_alpha() -> None:
    source = encode(Image.new("RGBA", (300, 200), (255, 0, 0, 0)), "PNG")
    result = decode(compress_image(source).full_webp)
    assert result.mode == "RGBA"
    assert result.getchannel("A").getpixel((5, 5)) == 0


def test_compress_converts_palette_with_transparency() -> None:
    image = Image.new("P", (300, 200), 0)
    image.putpalette([255, 0, 0, 0, 255, 0])
    source = encode(image, "PNG", transparency=0)
    result = decode(compress_image(source).full_webp)
    assert result.mode == "RGBA"
    assert result.getchannel("A").getpixel((5, 5)) == 0


def test_validate_rejects_gif_declared_as_png() -> None:
    with pytest.raises(UnsupportedImage):
        validate_upload(encode(Image.new("P", (10, 10)), "GIF"), PNG)


def test_validate_rejects_bmp_declared_as_jpeg() -> None:
    with pytest.raises(UnsupportedImage):
        validate_upload(encode(Image.new("RGB", (10, 10)), "BMP"), "image/jpeg")


def test_compress_rejects_unlisted_format() -> None:
    with pytest.raises(UnsupportedImage):
        compress_image(encode(Image.new("RGB", (10, 10)), "BMP"))


def raise_value_error(_: Image.Image) -> Image.Image:
    raise ValueError("bad exif")


def test_compress_maps_exif_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ImageOps, "exif_transpose", raise_value_error)
    with pytest.raises(UnsupportedImage):
        compress_image(png_bytes((10, 10)))


def test_compress_rejects_garbage() -> None:
    with pytest.raises(UnsupportedImage):
        compress_image(b"not an image")


def flat_png(size: tuple[int, int]) -> bytes:
    return encode(Image.new("1", size), "PNG")


@pytest.mark.parametrize("size", [(8000, 8000), (13000, 13000)])
def test_validate_rejects_pixel_flood(size: tuple[int, int]) -> None:
    assert size[0] * size[1] > MAX_SOURCE_PIXELS
    with pytest.raises(UnsupportedImage):
        validate_upload(flat_png(size), PNG)


@pytest.mark.parametrize("size", [(8000, 8000), (13000, 13000)])
def test_compress_rejects_pixel_flood(size: tuple[int, int]) -> None:
    with pytest.raises(UnsupportedImage):
        compress_image(flat_png(size))


def test_photo_sized_image_still_passes() -> None:
    source = png_bytes((4000, 3000))
    validate_upload(source, PNG)
    assert decode(compress_image(source).full_webp).size == (FULL_LONGEST_SIDE, 600)


@pytest.mark.parametrize(("mode", "output_modes"), [("P", ("RGB", "RGBA")), ("1", ("RGB",))])
def test_compress_shrinks_palette_and_bilevel_before_converting(
    mode: str, output_modes: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[int, int]] = []

    def record(image: Image.Image) -> Image.Image:
        seen.append(image.size)
        return original_normalise(image)

    original_normalise = images.normalise
    monkeypatch.setattr(images, "normalise", record)
    source = encode(Image.new(mode, (7000, 7000)), "PNG")
    result = compress_image(source)
    assert seen
    assert max(seen[0]) <= FULL_LONGEST_SIDE * images.EARLY_SHRINK_FACTOR
    assert decode(result.full_webp).size == (FULL_LONGEST_SIDE, FULL_LONGEST_SIDE)
    assert decode(result.full_webp).mode in output_modes


def test_query_budget_is_smaller_than_ingestion_budget() -> None:
    assert MAX_QUERY_PIXELS == EXPECTED_QUERY_PIXELS
    assert MAX_QUERY_PIXELS < MAX_SOURCE_PIXELS


def test_query_budget_boundary() -> None:
    validate_upload(flat_png((4000, 3000)), PNG, MAX_QUERY_PIXELS)
    with pytest.raises(UnsupportedImage):
        validate_upload(flat_png((4001, 3000)), PNG, MAX_QUERY_PIXELS)
    validate_upload(flat_png((4001, 3000)), PNG)


def test_preview_only_matches_the_full_pipeline_preview() -> None:
    source = png_bytes((2000, 1000))
    assert compress_preview(source) == compress_image(source).preview_webp
    assert decode(compress_preview(source)).size == (PREVIEW_LONGEST_SIDE, 256)


def test_preview_rejects_over_query_budget() -> None:
    with pytest.raises(UnsupportedImage):
        compress_preview(flat_png((4001, 3000)))
    assert compress_image(flat_png((4001, 3000))).preview_webp
