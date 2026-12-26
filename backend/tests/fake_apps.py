"""Shared fakes for the connector tests: no database, no network.

install(monkeypatch) gives a test:
  * an in-memory app_connections table (connections.MemoryStore)
  * a Fernet key, so tokens are really encrypted and decrypted
  * a fake internet: every httpx.Client call goes to FakeWeb, which answers
    from `routes` and records each request
  * `connect(provider, user_id=USER, ...)` to give a user a connected account
"""

import urllib.parse
from dataclasses import dataclass, field
from typing import Any

import httpx
from cryptography.fernet import Fernet

from app.core import crypto
from app.services.connectors import connections, signin

USER = "user-1"
OTHER_USER = "user-2"


class FakeWeb(list):
    """Records requests. `routes` maps (method, host + path) to (status, json) or a function(request)."""

    def __init__(self) -> None:
        super().__init__()
        self.routes: dict[tuple[str, str], Any] = {}
        self.fallback: Any = None  # a reply for any route not listed

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.append(request)
        key = (request.method, request.url.host + urllib.parse.unquote(request.url.path))
        reply = self.routes.get(key, self.fallback)
        if reply is None:
            return httpx.Response(404, json={"error": {"code": 404, "message": "Not found", "status": "NOT_FOUND"}})
        if callable(reply):
            return reply(request)
        status, body = reply
        return httpx.Response(status, json=body)

    def to(self, host: str) -> list[httpx.Request]:
        return [r for r in self if r.url.host == host]


@dataclass
class World:
    web: FakeWeb
    store: connections.MemoryStore
    rows: list[dict[str, Any]] = field(default_factory=list)

    def connect(
        self,
        provider: str,
        *,
        user_id: str = USER,
        token: str = "token-1",
        refresh_token: str | None = None,
        expires_in: float | None = None,
        account: str = "acct-1",
        label: str = "me@example.com",
    ) -> str:
        row = connections.save(
            user_id=user_id,
            provider=provider,
            access_token=token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            account_label=label,
            external_account_id=account,
            scopes=[],
        )
        return row["connection_id"]


def install(monkeypatch) -> World:
    """Use from a test file's own fixture:

    @pytest.fixture
    def apps_world(monkeypatch):
        return install(monkeypatch)
    """
    fernet = Fernet(Fernet.generate_key())
    for module in (crypto, connections, signin):
        if hasattr(module, "_fernet"):
            monkeypatch.setattr(module, "_fernet", lambda: fernet)
    store = connections.MemoryStore()
    monkeypatch.setattr(connections, "store", store)
    web = FakeWeb()
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(web.handle), **kw))
    return World(web=web, store=store)