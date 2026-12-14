from app.ingestion.schemas import IngestInput
from scripts.abo_listings import AboItem

SOURCE = "abo"
UNKNOWN_TYPE = "application/octet-stream"
IMAGE_MAGIC = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)
WEBP_TYPE = "image/webp"
RIFF_HEAD = b"RIFF"
WEBP_TAG = b"WEBP"
WEBP_TAG_OFFSET = 8
WEBP_TAG_END = WEBP_TAG_OFFSET + len(WEBP_TAG)


def build_input(item: AboItem, image: bytes, price: int, stock: int) -> IngestInput:
    return IngestInput(
        image=image,
        content_type=sniff_content_type(image),
        title=item.title,
        brand=item.brand,
        price_cents=price,
        inventory_count=stock,
        source=SOURCE,
        visibility="public",
        source_id=item.item_id,
        known=item.known,
    )


def sniff_content_type(data: bytes) -> str:
    for magic, content_type in IMAGE_MAGIC:
        if data.startswith(magic):
            return content_type
    if data.startswith(RIFF_HEAD) and data[WEBP_TAG_OFFSET:WEBP_TAG_END] == WEBP_TAG:
        return WEBP_TYPE
    return UNKNOWN_TYPE
