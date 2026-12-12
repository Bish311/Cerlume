import asyncio

from scripts.abo_download import Downloader, image_url, images_index


class ImageSource:
    def __init__(self, downloader: Downloader, index: dict[str, str]) -> None:
        self._downloader = downloader
        self._index = index
        self._loaded: dict[str, bytes] = {}

    async def load(self, image_id: str) -> bytes:
        if image_id not in self._loaded:
            url = image_url(self._index, image_id)
            self._loaded[image_id] = await asyncio.to_thread(self._downloader.fetch, url)
        return self._loaded[image_id]


async def open_image_source(downloader: Downloader) -> ImageSource:
    index = await asyncio.to_thread(images_index, downloader)
    return ImageSource(downloader, index)
