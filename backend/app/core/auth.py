from typing import Literal
from uuid import UUID

import jwt
from fastapi import Request
from jwt import PyJWK, PyJWKClient
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.errors import Forbidden, Unauthorized, Waitlisted

Role = Literal["admin", "demo", "waitlisted"]

AUDIENCE = "authenticated"
JWKS_PATH = "/auth/v1/.well-known/jwks.json"
JWKS_TIMEOUT_S = 5
SECRET_ALGORITHM = "HS256"
JWKS_ALGORITHMS = frozenset({"ES256", "RS256"})
REQUIRED_CLAIMS = ["exp", "sub"]
BEARER_SCHEME = "bearer"
ROLES: dict[str, Role] = {"admin": "admin", "demo": "demo"}
INVALID_TOKEN = "invalid or expired token"
MISSING_TOKEN = "missing bearer token"
WAITLISTED = "your account is on the waitlist"
ADMIN_ONLY = "admin access required"


def resolve_role(name: str | None) -> Role:
    return ROLES.get(name or "", "waitlisted")


class AuthUser(BaseModel):
    id: UUID
    role: Role


class AppMetadata(BaseModel):
    role: str | None = None


class Claims(BaseModel):
    sub: UUID
    app_metadata: AppMetadata | None = None


class TokenVerifier:
    def __init__(self, settings: Settings, jwks_client: PyJWKClient | None = None) -> None:
        self._secret = settings.supabase_jwt_secret
        self.jwks = jwks_client or PyJWKClient(
            settings.supabase_url.rstrip("/") + JWKS_PATH, timeout=JWKS_TIMEOUT_S
        )

    def verify(self, token: str) -> AuthUser:
        try:
            algorithm = str(jwt.get_unverified_header(token).get("alg"))
            payload = jwt.decode(
                token,
                self._signing_key(token, algorithm),
                algorithms=[algorithm],
                audience=AUDIENCE,
                options={"require": REQUIRED_CLAIMS},
            )
            claims = Claims.model_validate(payload)
        except (jwt.PyJWTError, ValueError) as error:
            raise Unauthorized(INVALID_TOKEN) from error
        role_name = claims.app_metadata.role if claims.app_metadata else None
        return AuthUser(id=claims.sub, role=resolve_role(role_name))

    def _signing_key(self, token: str, algorithm: str) -> PyJWK | str:
        if algorithm == SECRET_ALGORITHM and self._secret:
            return self._secret
        if algorithm in JWKS_ALGORITHMS:
            return self.jwks.get_signing_key_from_jwt(token)
        raise Unauthorized(INVALID_TOKEN)


def bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != BEARER_SCHEME or not token.strip():
        raise Unauthorized(MISSING_TOKEN)
    return token.strip()


def require_user(request: Request) -> AuthUser:
    verifier: TokenVerifier = request.app.state.token_verifier
    return verifier.verify(bearer_token(request))


def ensure_member(user: AuthUser) -> AuthUser:
    if user.role == "waitlisted":
        raise Waitlisted(WAITLISTED)
    return user


def require_member(request: Request) -> AuthUser:
    return ensure_member(require_user(request))


def require_admin(request: Request) -> AuthUser:
    user = require_user(request)
    if user.role != "admin":
        raise Forbidden(ADMIN_ONLY)
    return user


async def optional_user(request: Request) -> AuthUser | None:
    if "authorization" not in request.headers:
        return None
    return await run_in_threadpool(require_user, request)
