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


def sniff_content_type(data: bytes) -> str:
    for magic, content_type in IMAGE_MAGIC:
        if data.startswith(magic):
            return content_type
    if data.startswith(RIFF_HEAD) and data[WEBP_TAG_OFFSET:WEBP_TAG_END] == WEBP_TAG:
        return WEBP_TYPE
    return UNKNOWN_TYPE
