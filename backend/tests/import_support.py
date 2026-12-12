import csv
import gzip
import io
import logging
from hashlib import sha256

from PIL import Image

from app.core.logging import trace_id_var
from scripts.abo_download import IMAGES_INDEX_URL, image_url
from scripts.abo_listings import AboItem

IMAGE_SIDE = 600


def abo_item(number: int, image_number: int | None = None) -> AboItem:
    shown = number if image_number is None else image_number
    return AboItem(
        item_id=f"B0Bish{number}",
        title=f"Bish{number} Walnut Chair",
        brand="Bishwayan2 Works",
        product_type="CHAIR",
        main_image_id=f"img{shown}",
        known={},
    )


def png_for(seed: str) -> bytes:
    digest = sha256(seed.encode()).digest()
    buffer = io.BytesIO()
    Image.new("RGB", (IMAGE_SIDE, IMAGE_SIDE), (digest[0], digest[1], digest[2])).save(
        buffer, format="PNG"
    )
    return buffer.getvalue()


class FakeDownloader:
    def __init__(self, items: list[AboItem]) -> None:
        self.index: dict[str, str] = {}
        for item in items:
            self.index[item.main_image_id] = f"aa/{item.main_image_id}.png"
        self.failures: dict[str, Exception] = {}
        self.requested: list[str] = []

    def url_for(self, item: AboItem) -> str:
        return image_url(self.index, item.main_image_id)

    def index_csv(self) -> bytes:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["image_id", "height", "width", "path"])
        for image_id, path in self.index.items():
            writer.writerow([image_id, IMAGE_SIDE, IMAGE_SIDE, path])
        return gzip.compress(buffer.getvalue().encode())

    def fetch(self, url: str) -> bytes:
        self.requested.append(url)
        if url == IMAGES_INDEX_URL:
            return self.index_csv()
        if url in self.failures:
            raise self.failures[url]
        return png_for(url)


class Recorder(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


class TraceRecordingDownloader(FakeDownloader):
    def __init__(self, items: list[AboItem]) -> None:
        super().__init__(items)
        self.traces: list[str] = []

    def fetch(self, url: str) -> bytes:
        self.traces.append(trace_id_var.get())
        return super().fetch(url)
