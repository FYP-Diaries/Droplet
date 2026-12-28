"""Users' connected accounts: the app_connections table (Module IV).

One row per connected account. `provider` is the sign-in provider ("google",
"slack", ...), so a single Google row serves Gmail, Calendar, Drive, Sheets,
Docs and Classroom. Tokens are encrypted with core/crypto.py before they are
stored and decrypted only here, just before a step uses them. The browser can
never read the token columns (column grants, migration 004).

Everything goes through `store`, which talks to Supabase with the service role.
Tests swap it for MemoryStore, so they never need a database.
"""

import time
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from app.core.crypto import TokenCryptoError, decrypt_token, encrypt_token
from app.models.app_connect import PUBLIC_COLUMNS
from app.services.connectors.base import Connection, ConnectorError

TABLE = "app_connections"
REFRESH_EARLY_SECONDS = 120  # renew an access token this long before it runs out


class ConnectionStore(Protocol):
    def select(self, **match: Any) -> list[dict[str, Any]]: ...
    def insert(self, row: dict[str, Any]) -> dict[str, Any]: ...
    def update(self, connection_id: str, values: dict[str, Any]) -> None: ...
    def delete(self, connection_id: str) -> None: ...


class SupabaseStore:
    """The real table, through the service-role client (it can read the token columns)."""

    def _table(self):
        from app.core.database import (
            supabase,  # imported here so tests never need Supabase
        )

        return supabase.table(TABLE)

    def select(self, **match: Any) -> list[dict[str, Any]]:
        query = self._table().select("*")
        for key, value in match.items():
            query = query.eq(key, value)
        return query.order("created_at").execute().data or []

    def insert(self, row: dict[str, Any]) -> dict[str, Any]:
        return self._table().insert(row).execute().data[0]

    def update(self, connection_id: str, values: dict[str, Any]) -> None:
        self._table().update(values).eq("connection_id", connection_id).execute()

    def delete(self, connection_id: str) -> None:
        self._table().delete().eq("connection_id", connection_id).execute()


class MemoryStore:
    """An in-memory table for tests."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def select(self, **match: Any) -> list[dict[str, Any]]:
        return [dict(r) for r in self.rows if all(r.get(k) == v for k, v in match.items())]

    def insert(self, row: dict[str, Any]) -> dict[str, Any]:
        stored = {
            "connection_id": f"conn-{len(self.rows) + 1}",
            "created_at": datetime.now(UTC).isoformat(),
            "status": "connected",
            "is_default": False,
            "scopes": [],
            **row,
        }
        self.rows.append(stored)
        return dict(stored)

    def update(self, connection_id: str, values: dict[str, Any]) -> None:
        for row in self.rows:
            if row["connection_id"] == connection_id:
                row.update(values)

    def delete(self, connection_id: str) -> None:
        self.rows = [r for r in self.rows if r["connection_id"] != connection_id]


store: ConnectionStore = SupabaseStore()

_PUBLIC = PUBLIC_COLUMNS.split(",")


def public(row: dict[str, Any]) -> dict[str, Any]:
    """The columns the browser may see. Never the tokens."""
    return {key: row.get(key) for key in _PUBLIC}


def list_for_user(user_id: str) -> list[dict[str, Any]]:
    return [public(r) for r in store.select(user_id=user_id)]


def save(
    *,
    user_id: str,
    provider: str,
    access_token: str,
    refresh_token: str | None,
    expires_in: float | None,
    account_label: str | None,
    external_account_id: str | None,
    scopes: list[str],
) -> dict[str, Any]:
    """Stores a new sign-in. Signing in again with the same account updates its row.

    The user's first account for a provider becomes the default one.
    """
    existing = store.select(user_id=user_id, provider=provider)
    values = {
        "encrypted_access_token": encrypt_token(access_token),
        "encrypted_refresh_token": encrypt_token(refresh_token) if refresh_token else None,
        "expires_at": _expires_at(expires_in),
        "account_label": account_label,
        "external_account_id": external_account_id,
        "scopes": scopes,
        "status": "connected",
    }
    same = next((r for r in existing if external_account_id and r.get("external_account_id") == external_account_id), None)
    if same:
        if not refresh_token and same.get("encrypted_refresh_token"):
            values["encrypted_refresh_token"] = same["encrypted_refresh_token"]  # Google sends it only the first time
        store.update(same["connection_id"], values)
        return public({**same, **values})
    has_default = any(r.get("is_default") for r in existing)
    row = store.insert({"user_id": user_id, "provider": provider, "is_default": not has_default, **values})
    return public(row)


def remove(user_id: str, connection_id: str) -> dict[str, Any] | None:
    """Deletes one of the user's connections and returns the row it deleted (or None).

    If it was the default, the user's next account for that provider becomes the default.
    """
    rows = store.select(connection_id=connection_id, user_id=user_id)
    if not rows:
        return None
    row = rows[0]
    store.delete(connection_id)
    if row.get("is_default"):
        others = store.select(user_id=user_id, provider=row["provider"])
        if others:
            store.update(others[0]["connection_id"], {"is_default": True})
    return row


def usable(row: dict[str, Any]) -> bool:
    return row.get("status") == "connected" and bool(row.get("encrypted_access_token"))


def find(provider: str, connection_id: str | None, user_id: str | None) -> dict[str, Any] | None:
    """The row to use: the chosen connection, or else the user's default for the provider."""
    if connection_id:
        match = {"connection_id": connection_id, "provider": provider}
        if user_id:
            match["user_id"] = user_id  # a workflow can only use its owner's accounts
        rows = store.select(**match)
        return rows[0] if rows else None
    if not user_id:
        return None
    rows = store.select(user_id=user_id, provider=provider)
    return next((r for r in rows if r.get("is_default")), rows[0] if rows else None)


def open_connection(provider: str, app_name: str, connection_id: str | None, user_id: str | None) -> Connection:
    """A Connection with a fresh access token, or a plain ConnectorError saying what to do."""
    from app.services.connectors import signin  # signin imports this module

    row = find(provider, connection_id, user_id)
    if row is None:
        raise ConnectorError("auth", f"Connect {app_name} first, on the Connected apps page.")
    if not usable(row):
        raise ConnectorError("auth", f"Your {app_name} sign-in has expired. Reconnect it on the Connected apps page.")
    try:
        token = decrypt_token(row["encrypted_access_token"])
        refresh_token = decrypt_token(row.get("encrypted_refresh_token"))
    except TokenCryptoError as exc:
        raise ConnectorError("auth", f"Droplet couldn't read your {app_name} sign-in. Reconnect it on the Connected apps page.") from exc

    if refresh_token and _runs_out_soon(row.get("expires_at")):
        try:
            fresh = signin.refresh(provider, refresh_token)
        except ConnectorError as exc:
            if exc.category == "auth":
                store.update(row["connection_id"], {"status": "expired"})
            raise
        token = fresh["access_token"]
        values = {"encrypted_access_token": encrypt_token(token), "expires_at": _expires_at(fresh.get("expires_in"))}
        if fresh.get("refresh_token"):  # Microsoft hands out a new one each time
            values["encrypted_refresh_token"] = encrypt_token(fresh["refresh_token"])
        store.update(row["connection_id"], values)

    return Connection(
        connection_id=row["connection_id"],
        user_id=row["user_id"],
        provider=provider,
        access_token=token or "",
        account_label=row.get("account_label"),
        external_account_id=row.get("external_account_id"),
        scopes=list(row.get("scopes") or []),
    )


def _expires_at(expires_in: float | None) -> str | None:
    if not expires_in:
        return None
    return (datetime.now(UTC) + timedelta(seconds=float(expires_in))).isoformat()


def _runs_out_soon(expires_at: Any) -> bool:
    if not expires_at:
        return False
    try:
        when = datetime.fromisoformat(str(expires_at))
    except ValueError:
        return True
    return when.timestamp() - time.time() < REFRESH_EARLY_SECONDS