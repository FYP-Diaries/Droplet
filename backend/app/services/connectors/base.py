"""What every app's code shares (Module IV).

* ConnectorError: the only error an app step raises. Its category is one of
  error_catalogue.CATEGORIES, so the run screens can explain it in plain words.
* Connection: the user's connected account, with a fresh access token, handed
  to every action, trigger and picker function.
* call(): one HTTPS request to an app's API, with timeouts and the usual
  status codes turned into plain ConnectorErrors.
"""

import re
from dataclasses import dataclass, field
from email.utils import getaddresses
from typing import Any

import httpx

from app.services.error_catalogue import CATEGORIES

TIMEOUT = httpx.Timeout(20.0)


class ConnectorError(Exception):
    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category if category in CATEGORIES else "unknown"
        self.message = message


@dataclass
class Connection:
    """A user's connected account, ready to use. Never logged, never sent to the browser."""

    connection_id: str
    user_id: str
    provider: str  # the sign-in provider, e.g. "google"
    access_token: str
    account_label: str | None = None  # "ayesha@example.com", "Acme workspace", "#general in Acme"
    external_account_id: str | None = None
    scopes: list[str] = field(default_factory=list)


MAX_RECIPIENTS = 50
EMAIL = re.compile(r"^[^@\s<>(),;:\"]+@[^@\s<>(),;:\"]+\.[^@\s<>(),;:\"]+$")


def emails(value: Any, label: str, *, required: bool) -> list[str]:
    """Plain addresses from "a@x.com, Name <b@y.com>". Refuses anything that isn't an address."""
    raw = text(value).replace(";", ",").replace("\n", ",")
    found = [addr.strip() for _, addr in getaddresses([raw]) if addr.strip()]
    if required and not found:
        raise ConnectorError("invalid_input", f"Add at least one address in {label}.")
    bad = [a for a in found if not EMAIL.match(a)]
    if bad:
        raise ConnectorError("invalid_input", f"{bad[0]} in {label} isn't an email address.")
    if len(found) > MAX_RECIPIENTS:
        raise ConnectorError("invalid_input", f"{label} has more than {MAX_RECIPIENTS} addresses.")
    return found



def text(value: Any) -> str:
    """A config value as text; None becomes ""."""
    return "" if value is None else str(value)


def call(
    method: str,
    url: str,
    app: str,
    *,
    token: str | None = None,
    errors: dict[str, Any] | None = None,
    error_code: Any = None,
    **kwargs: Any,
) -> Any:
    """Calls an app's API and returns its JSON (or {} when it sends none).

    `app` is the app's name for messages ("Google Sheets"). `errors` is the
    manifest's error table; `error_code(body)` picks the app's own error code
    out of an error answer so the table can explain it.
    """
    headers = dict(kwargs.pop("headers", {}) or {})
    if token:
        headers.setdefault("Authorization", f"Bearer {token}")
    try:
        with httpx.Client(timeout=kwargs.pop("timeout", TIMEOUT)) as client:
            res = client.request(method, url, headers=headers, **kwargs)
    except httpx.TimeoutException as exc:
        raise ConnectorError("timeout", f"{app} took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise ConnectorError("network", f"Droplet could not reach {app}.") from exc

    body = _json(res)
    if res.status_code < 400:
        return body
    code = error_code(body) if error_code and isinstance(body, dict) else None
    known = (errors or {}).get(code) if code else None
    if known is not None:
        raise ConnectorError(known.category, known.message)
    raise status_error(res.status_code, app)


def status_error(status: int, app: str) -> ConnectorError:
    """A plain ConnectorError for an HTTP error status."""
    if status == 401:
        return ConnectorError("auth", f"Your {app} sign-in has expired or was removed. Reconnect {app} on the Connected apps page.")
    if status == 403:
        return ConnectorError("permission", f"Your {app} account isn't allowed to do this.")
    if status == 410:
        return ConnectorError("permission", f"That {app} item was removed, or that feature is switched off.")
    if status == 404:
        return ConnectorError("not_found", f"That {app} item no longer exists, or your account can't see it.")
    if status == 429:
        return ConnectorError("rate_limit", f"{app} asked Droplet to slow down.")
    if status in (400, 409, 422):
        return ConnectorError("invalid_input", f"{app} didn't accept the values in this step.")
    if status >= 500:
        return ConnectorError("app_server", f"{app} had a problem on its side.")
    return ConnectorError("unknown", f"{app} refused the request.")


def _json(res: httpx.Response) -> Any:
    if not res.content:
        return {}
    try:
        return res.json()
    except ValueError:
        if res.status_code >= 400:
            return {}
        raise ConnectorError("app_server", "The app sent back an answer Droplet couldn't read.") from None