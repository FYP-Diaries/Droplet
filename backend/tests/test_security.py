"""Login check tests: tokens Supabase would issue pass; anything else is 401."""

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core import security
from app.core.config import settings
from app.core.security import CurrentUser, get_current_user

USER_ID = "11111111-1111-1111-1111-111111111111"
ISS = f"{settings.supabase_base_url}/auth/v1"


def claims(**over):
    now = int(time.time())
    base = {
        "sub": USER_ID,
        "email": "ifra@example.com",
        "aud": "authenticated",
        "iss": ISS,
        "iat": now,
        "exp": now + 3600,
        "role": "authenticated",
    }
    base.update(over)
    return base


def hs256(**over):
    return jwt.encode(claims(**over), settings.SUPABASE_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def client():
    app = FastAPI()

    @app.get("/whoami")
    def whoami(user: CurrentUser = Depends(get_current_user)):
        return {"user_id": user.user_id, "email": user.email}

    return TestClient(app)


def call(client, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get("/whoami", headers=headers)


def test_valid_hs256_token(client):
    r = call(client, hs256())
    assert r.status_code == 200
    assert r.json() == {"user_id": USER_ID, "email": "ifra@example.com"}


def test_valid_es256_token_via_jwks(client, monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1())
    token = jwt.encode(claims(), private, algorithm="ES256", headers={"kid": "k1"})
    fake_jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda _t: SimpleNamespace(key=private.public_key())
    )
    monkeypatch.setattr(security, "_jwks_client", lambda: fake_jwks)
    assert call(client, token).status_code == 200


@pytest.mark.parametrize(
    "token",
    [
        None,
        "not-a-jwt",
        hs256(exp=int(time.time()) - 10),  # expired
        hs256(aud="anon"),  # not a logged-in user
        hs256(iss="https://other.supabase.co/auth/v1"),  # another project
        jwt.encode(claims(), "wrong-secret-wrong-secret-wrong-secret", algorithm="HS256"),
        jwt.encode(
            {k: v for k, v in claims().items() if k != "sub"},
            settings.SUPABASE_JWT_SECRET,
            algorithm="HS256",
        ),  # no user id
    ],
    ids=["missing", "garbage", "expired", "wrong-audience", "wrong-issuer",
         "wrong-signature", "no-sub"],
)
def test_rejected_tokens(client, token):
    r = call(client, token)
    assert r.status_code == 401
    assert "log in" in r.json()["detail"]


def test_none_algorithm_rejected(client):
    token = jwt.encode(claims(), None, algorithm="none")
    assert call(client, token).status_code == 401