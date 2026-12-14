from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HTTPS_SCHEMES = ("https", "wss")
HSTS_HEADER = "Strict-Transport-Security"
HSTS_VALUE = "max-age=31536000; includeSubDomains"
CSP_HEADER = "Content-Security-Policy"
CSP_VALUE = "default-src 'none'; frame-ancestors 'none'"
CSP_CONTENT_TYPES = ("application/json", "text/event-stream")
PLAIN_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("Cross-Origin-Resource-Policy", "cross-origin"),
)


def apply_security_headers(headers: MutableHeaders, secure: bool) -> None:
    wanted = list(PLAIN_HEADERS)
    if secure:
        wanted.append((HSTS_HEADER, HSTS_VALUE))
    if headers.get("content-type", "").startswith(CSP_CONTENT_TYPES):
        wanted.append((CSP_HEADER, CSP_VALUE))
    for name, value in wanted:
        if name not in headers:
            headers[name] = value


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        secure = scope["scheme"] in HTTPS_SCHEMES

        async def send_secured(message: Message) -> None:
            if message["type"] == "http.response.start":
                apply_security_headers(MutableHeaders(scope=message), secure)
            await send(message)

        await self.app(scope, receive, send_secured)
