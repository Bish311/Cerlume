from typing import Literal
from uuid import UUID

import jwt
from fastapi import Request
from jwt import PyJWK, PyJWKClient
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import Forbidden, Unauthorized

Role = Literal["admin", "demo"]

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
NO_ROLE = "account has no valid role"
ADMIN_ONLY = "admin role required"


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
        role = ROLES.get(role_name or "")
        if role is None:
            raise Forbidden(NO_ROLE)
        return AuthUser(id=claims.sub, role=role)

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


def require_admin(request: Request) -> AuthUser:
    user = require_user(request)
    if user.role != "admin":
        raise Forbidden(ADMIN_ONLY)
    return user
