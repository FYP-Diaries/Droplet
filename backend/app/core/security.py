"""Login check for every API request (Module VI, backend half).

The frontend logs in with Supabase Auth and receives an access token
(a JWT). It sends that token on each request as
``Authorization: Bearer <token>``. This module checks the token before
any route runs:

1. The signature must be Supabase's. Newer projects sign with a private
   key and publish the public keys at ``/auth/v1/.well-known/jwks.json``;
   older projects use one shared secret (HS256). Both are supported.
2. It must not be expired, must be meant for logged-in users
   (``aud = authenticated``) and must come from this project (``iss``).
3. The user id is the token's ``sub`` claim.

Any failure returns 401 with a plain message, never a stack trace.
"""

from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

_bearer = HTTPBearer(auto_error=False)

SESSION_EXPIRED = "Your session has ended. Please log in again."
NOT_LOGGED_IN = "Please log in to continue."


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    email: str | None
    token: str


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    # Public keys are cached for 10 minutes, so most requests need no network call.
    return jwt.PyJWKClient(
        f"{settings.supabase_base_url}/auth/v1/.well-known/jwks.json",
        cache_jwk_set=True,
        lifespan=600,
    )


def decode_supabase_token(token: str) -> dict:
    """Verify a Supabase access token and return its claims.

    Raises ``jwt.InvalidTokenError`` (or a subclass) if anything is wrong.
    """
    alg = jwt.get_unverified_header(token).get("alg")
    if alg == "HS256":
        if not settings.SUPABASE_JWT_SECRET:
            raise jwt.InvalidTokenError("HS256 token but SUPABASE_JWT_SECRET is not set")
        key = settings.SUPABASE_JWT_SECRET
    elif alg in ("ES256", "RS256"):
        try:
            key = _jwks_client().get_signing_key_from_jwt(token).key
        except jwt.PyJWKClientError as exc:
            raise jwt.InvalidTokenError(str(exc)) from exc
    else:
        raise jwt.InvalidTokenError(f"Unsupported algorithm: {alg}")

    return jwt.decode(
        token,
        key,
        algorithms=[alg],
        audience="authenticated",
        issuer=f"{settings.supabase_base_url}/auth/v1",
        options={"require": ["exp", "sub", "aud"]},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CurrentUser:
    """FastAPI dependency: the logged-in user, or 401."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, NOT_LOGGED_IN)
    try:
        claims = decode_supabase_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, SESSION_EXPIRED) from None
    return CurrentUser(
        user_id=claims["sub"],
        email=claims.get("email"),
        token=credentials.credentials,
    )