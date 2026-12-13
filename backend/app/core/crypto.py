"""Encrypting app tokens before they are stored (Module VII, data persistence).

app_connections keeps OAuth tokens in encrypted_access_token and
encrypted_refresh_token. The browser can never read those columns (column
grants, migration 004); this file makes sure that even the database only
ever holds ciphertext.

Uses Fernet (AES in CBC mode with an HMAC check) with the key in
FERNET_SECRET_KEY. Make a key once with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
and put it in backend/.env. There is no plain-text fallback: without a key,
saving a token fails loudly instead of storing it readable.
"""

from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class TokenCryptoError(Exception):
    """The key is missing or wrong, or a stored token was tampered with."""


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    key = settings.FERNET_SECRET_KEY.strip()
    if not key:
        raise TokenCryptoError("FERNET_SECRET_KEY is not set, so app tokens can't be stored safely.")
    try:
        return Fernet(key.encode())
    except ValueError as exc:
        raise TokenCryptoError("FERNET_SECRET_KEY is not a valid Fernet key.") from exc


def encrypt_token(token: str | None) -> str | None:
    """Plain token -> text that is safe to store. None stays None."""
    if token is None:
        return None
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(stored: str | None) -> str | None:
    """Stored text -> the plain token, for the backend only. None stays None."""
    if stored is None:
        return None
    try:
        return _fernet().decrypt(stored.encode()).decode()
    except InvalidToken as exc:
        raise TokenCryptoError("A stored app token could not be read. Reconnect the app.") from exc