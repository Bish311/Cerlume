from app.core.decode import decode_in_thread
from app.core.storage import Storage
from app.core.storage_key import card_name
from app.ingestion.images import compress_card

IMAGE_TYPE = "image/webp"


async def store_image(storage: Storage, key: str, full_webp: bytes) -> str:
    card = await decode_in_thread(compress_card, full_webp)
    url = await storage.put(key, full_webp, IMAGE_TYPE)
    await storage.put(card_name(key), card, IMAGE_TYPE)
    return url
