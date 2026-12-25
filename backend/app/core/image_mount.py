import mimetypes
import os

from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from app.core.storage_key import IMAGE_CACHE_CONTROL

mimetypes.add_type("image/webp", ".webp")


class ImageFiles(StaticFiles):
    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["Cache-Control"] = IMAGE_CACHE_CONTROL
        return response
