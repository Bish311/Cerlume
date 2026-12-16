from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.error_handlers import handle_cerlume_error
from app.core.errors import UploadTooLarge
from app.ingestion.images import MAX_UPLOAD_BYTES

MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 1024 * 1024
LIMIT_MESSAGE = f"request exceeds {MAX_REQUEST_BYTES} bytes"


async def reject(scope: Scope, receive: Receive, send: Send) -> None:
    response = await handle_cerlume_error(Request(scope), UploadTooLarge(LIMIT_MESSAGE))
    await response(scope, receive, send)


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = Request(scope).headers.get("content-length", "0")
        if declared.isdigit() and int(declared) > MAX_REQUEST_BYTES:
            await reject(scope, receive, send)
            return
        seen = 0
        tripped = False

        async def receive_capped() -> Message:
            nonlocal seen, tripped
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > MAX_REQUEST_BYTES:
                    tripped = True
                    raise UploadTooLarge(LIMIT_MESSAGE)
            return message

        async def send_unless_tripped(message: Message) -> None:
            if not tripped:
                await send(message)

        try:
            await self.app(scope, receive_capped, send_unless_tripped)
        except Exception:
            if not tripped:
                raise
        if tripped:
            await reject(scope, receive, send)
