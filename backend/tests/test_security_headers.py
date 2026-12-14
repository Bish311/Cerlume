from fastapi import FastAPI, Response
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app

HTTPS_URL = "https://test"
HTTP_URL = "http://test"
HSTS = "strict-transport-security"
CSP = "content-security-policy"
CSP_VALUE = "default-src 'none'; frame-ancestors 'none'"
HSTS_VALUE = "max-age=31536000; includeSubDomains"
OK_STATUS = 200
PREFLIGHT_MAX_AGE = "600"
PIXEL = b"\x89PNG"
OWN_FRAME_HEADERS = {"X-Frame-Options": "SAMEORIGIN"}
PLAIN_HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "x-frame-options": "DENY",
    "cross-origin-resource-policy": "cross-origin",
}


def build_client(app: FastAPI, base_url: str = HTTP_URL) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url=base_url)


def with_extra_routes(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/api/pixel")
    async def pixel() -> Response:
        return Response(PIXEL, media_type="image/png")

    @app.get("/api/own-frame")
    async def own_frame() -> Response:
        return Response("{}", media_type="application/json", headers=OWN_FRAME_HEADERS)

    return app


async def test_json_response_has_security_headers(settings: Settings) -> None:
    async with build_client(with_extra_routes(settings)) as client:
        response = await client.get("/api/health")
    for name, value in PLAIN_HEADERS.items():
        assert response.headers[name] == value
    assert response.headers[CSP] == CSP_VALUE
    assert HSTS not in response.headers


async def test_hsts_only_on_https(settings: Settings) -> None:
    app = with_extra_routes(settings)
    async with build_client(app, HTTPS_URL) as secure:
        assert (await secure.get("/api/health")).headers[HSTS] == HSTS_VALUE
    async with build_client(app, HTTP_URL) as plain:
        assert HSTS not in (await plain.get("/api/health")).headers


async def test_image_response_has_no_csp(settings: Settings) -> None:
    async with build_client(with_extra_routes(settings)) as client:
        response = await client.get("/api/pixel")
    assert response.status_code == OK_STATUS
    assert CSP not in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"


async def test_route_header_is_not_overwritten(settings: Settings) -> None:
    async with build_client(with_extra_routes(settings)) as client:
        response = await client.get("/api/own-frame")
    assert response.headers["x-frame-options"] == "SAMEORIGIN"


async def test_cors_preflight_max_age(settings: Settings) -> None:
    origin = settings.cors_origins[0]
    request_headers = {"Origin": origin, "Access-Control-Request-Method": "GET"}
    async with build_client(create_app(settings)) as client:
        response = await client.options("/api/health", headers=request_headers)
    assert response.headers["access-control-max-age"] == PREFLIGHT_MAX_AGE
    assert response.headers["x-content-type-options"] == "nosniff"
