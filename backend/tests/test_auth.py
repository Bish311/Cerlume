import threading
from typing import Annotated, Any
from uuid import UUID

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends, FastAPI, Request
from httpx import ASGITransport, AsyncClient
from jwt import PyJWK, PyJWKClient, PyJWKClientError
from jwt.algorithms import ECAlgorithm

from app.core.auth import (
    JWKS_TIMEOUT_S,
    AuthUser,
    TokenVerifier,
    optional_user,
    require_member,
    require_user,
)
from app.core.config import Settings
from app.core.error_handlers import register_error_handlers
from app.core.errors import Unauthorized

SECRET = "bish1-test-secret-with-at-least-32-bytes"
USER_ID = "6f1c0a52-3b7e-4e0a-9d3c-2a5c1f7b8e91"
FUTURE_EXP = 4_102_444_800
PAST_EXP = 1
KEY_ID = "bish1-key"
OK_STATUS = 200
UNAUTHORIZED_STATUS = 401
FORBIDDEN_STATUS = 403


class StubJwkClient(PyJWKClient):
    def __init__(self, jwk: PyJWK) -> None:
        super().__init__("http://localhost:54321/auth/v1/.well-known/jwks.json")
        self.jwk = jwk

    def get_signing_key_from_jwt(self, token: str | bytes) -> PyJWK:
        return self.jwk


class FailingJwkClient(PyJWKClient):
    def __init__(self, error: Exception) -> None:
        super().__init__("http://localhost:54321/auth/v1/.well-known/jwks.json")
        self.error = error

    def get_signing_key_from_jwt(self, token: str | bytes) -> PyJWK:
        raise self.error


def claims(role: str | None = "demo", exp: int = FUTURE_EXP) -> dict[str, Any]:
    payload: dict[str, Any] = {"sub": USER_ID, "aud": "authenticated", "exp": exp}
    if role is not None:
        payload["app_metadata"] = {"role": role}
    return payload


def hs_token(payload: dict[str, Any], secret: str = SECRET) -> str:
    return jwt.encode(payload, secret, algorithm="HS256")


def build_verifier(settings: Settings, secret: str = SECRET) -> TokenVerifier:
    return TokenVerifier(settings.model_copy(update={"supabase_jwt_secret": secret}))


def test_hs256_demo_token_yields_demo_user(settings: Settings) -> None:
    user = build_verifier(settings).verify(hs_token(claims("demo")))
    assert user.role == "demo"
    assert str(user.id) == USER_ID


def test_expired_token_is_unauthorized(settings: Settings) -> None:
    with pytest.raises(Unauthorized):
        build_verifier(settings).verify(hs_token(claims(exp=PAST_EXP)))


def test_wrong_signature_audience_and_garbage_are_unauthorized(settings: Settings) -> None:
    verifier = build_verifier(settings)
    wrong_audience = claims()
    wrong_audience["aud"] = "anon"
    for token in (hs_token(claims(), SECRET + "x"), hs_token(wrong_audience), "not-a-token"):
        with pytest.raises(Unauthorized):
            verifier.verify(token)


def test_hs256_is_refused_without_a_configured_secret(settings: Settings) -> None:
    with pytest.raises(Unauthorized):
        build_verifier(settings, "").verify(hs_token(claims()))


def test_unsigned_token_is_unauthorized(settings: Settings) -> None:
    token = jwt.encode(claims(), "", algorithm="none")
    with pytest.raises(Unauthorized):
        build_verifier(settings).verify(token)


def test_no_role_is_waitlisted(settings: Settings) -> None:
    verifier = build_verifier(settings)
    for role in (None, "owner"):
        user = verifier.verify(hs_token(claims(role)))
        assert user.role == "waitlisted"
        assert str(user.id) == USER_ID


def test_es256_token_is_checked_against_jwks(settings: Settings) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk_data = ECAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    jwk_data["kid"] = KEY_ID
    verifier = TokenVerifier(settings, StubJwkClient(PyJWK.from_dict(jwk_data)))
    token = jwt.encode(claims("admin"), private_key, algorithm="ES256", headers={"kid": KEY_ID})
    assert verifier.verify(token).role == "admin"
    other_key = ec.generate_private_key(ec.SECP256R1())
    forged = jwt.encode(claims("admin"), other_key, algorithm="ES256", headers={"kid": KEY_ID})
    with pytest.raises(Unauthorized):
        verifier.verify(forged)


def test_jwks_failures_are_unauthorized(settings: Settings) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    token = jwt.encode(claims("admin"), private_key, algorithm="ES256", headers={"kid": KEY_ID})
    for error in (PyJWKClientError("jwks unreachable"), ValueError("bad jwks payload")):
        verifier = TokenVerifier(settings, FailingJwkClient(error))
        with pytest.raises(Unauthorized):
            verifier.verify(token)


def test_jwks_client_has_a_timeout(settings: Settings) -> None:
    jwks = TokenVerifier(settings).jwks
    assert jwks.timeout == JWKS_TIMEOUT_S


def build_app(settings: Settings) -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)
    app.state.token_verifier = build_verifier(settings)

    @app.get("/me")
    def me(user: Annotated[AuthUser, Depends(require_user)]) -> AuthUser:
        return user

    @app.get("/member")
    def member(user: Annotated[AuthUser, Depends(require_member)]) -> AuthUser:
        return user

    return app


async def get_status(app: FastAPI, path: str, authorization: str | None) -> int:
    headers: dict[str, str] = {}
    if authorization is not None:
        headers["Authorization"] = authorization
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        return (await http.get(path, headers=headers)).status_code


async def test_missing_bearer_header_is_unauthorized(settings: Settings) -> None:
    app = build_app(settings)
    assert await get_status(app, "/me", None) == UNAUTHORIZED_STATUS
    assert await get_status(app, "/me", f"Basic {hs_token(claims())}") == UNAUTHORIZED_STATUS
    assert await get_status(app, "/me", "Bearer ") == UNAUTHORIZED_STATUS


async def test_require_user_accepts_demo(settings: Settings) -> None:
    app = build_app(settings)
    demo = f"Bearer {hs_token(claims('demo'))}"
    assert await get_status(app, "/me", demo) == OK_STATUS


async def test_require_user_accepts_waitlisted(settings: Settings) -> None:
    app = build_app(settings)
    assert await get_status(app, "/me", f"Bearer {hs_token(claims(None))}") == OK_STATUS


async def test_require_member_accepts_demo_and_admin_but_not_waitlisted(settings: Settings) -> None:
    app = build_app(settings)
    for role in ("demo", "admin"):
        assert await get_status(app, "/member", f"Bearer {hs_token(claims(role))}") == OK_STATUS
    waitlisted = f"Bearer {hs_token(claims(None))}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/member", headers={"Authorization": waitlisted})
    assert response.status_code == FORBIDDEN_STATUS
    assert response.json()["error"] == "waitlisted"


class ThreadRecordingVerifier:
    def __init__(self) -> None:
        self.thread_id = 0

    def verify(self, token: str) -> AuthUser:
        self.thread_id = threading.get_ident()
        return AuthUser(id=UUID(USER_ID), role="demo")


async def test_optional_user_verifies_off_the_event_loop() -> None:
    verifier = ThreadRecordingVerifier()
    app = FastAPI()
    app.state.token_verifier = verifier
    request = Request(
        {
            "type": "http",
            "app": app,
            "headers": [(b"authorization", b"Bearer token")],
        }
    )
    user = await optional_user(request)
    assert user is not None
    assert verifier.thread_id != threading.get_ident()
