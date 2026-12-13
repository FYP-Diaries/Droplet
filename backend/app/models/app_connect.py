"""A connected app account (app_connections table).

This is the safe view: it never includes the token columns. The browser is
not even allowed to select them (column grants, migration 004), and the
backend decrypts them only inside a connector (app/core/crypto.py).
For 12 December every Slack step uses the shared developer token instead,
so no rows are needed yet; OAuth connections (Module IV) fill this table.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Provider = Literal["slack", "notion", "gmail", "google_calendar", "google_drive", "google_sheets"]

# The columns any reader may select. Never add the encrypted_* columns here.
PUBLIC_COLUMNS = (
    "connection_id,user_id,provider,account_label,external_account_id,"
    "is_default,status,expires_at,scopes,created_at"
)


class AppConnection(BaseModel):
    connection_id: str
    user_id: str
    provider: Provider
    account_label: str | None = None
    external_account_id: str | None = None
    is_default: bool = False
    status: Literal["connected", "expired", "disconnected"] = "connected"
    expires_at: datetime | None = None
    scopes: list[str] = []
    created_at: datetime | None = None