"""Connectors: one entry point for every app (Module IV).

Each app is a folder here (slack/, google_sheets/, ...) with a manifest.py and
an actions.py; see manifest.py for the shape. The engine (Ifra, Module III)
imports only what is below:

  run_action(provider, action_name, config, connection_id, *, user_id) -> dict
  check_trigger(provider, trigger_name, config, connection_id, since, *, user_id) -> {"items", "since"}
  connector_ready(provider, connection_id=None, *, user_id=None) -> bool
  list_options(source, connection_id=None, *, user_id=None) -> [{"value", "label"}]
  apps() / get_app(app_id)
  ConnectorError(category, message)

`provider` is the app id saved on the node ("google_sheets"). `user_id` is the
workflow's owner: with no connection_id, that user's default account for the
app's sign-in is used, and a connection_id must belong to that user.
"""

from typing import Any

from app.services.connectors import connections
from app.services.connectors.base import Connection, ConnectorError
from app.services.connectors.manifest import AppManifest
from app.services.connectors.registry import apps, function, get_app

__all__ = [
    "Connection",
    "ConnectorError",
    "apps",
    "check_trigger",
    "connector_ready",
    "get_app",
    "list_options",
    "run_action",
]


def _app(provider: str) -> AppManifest:
    manifest = get_app(provider)
    if manifest is None:
        raise ConnectorError("unknown", f"Droplet can't connect to {provider} yet.")
    return manifest


def _connect(manifest: AppManifest, connection_id: str | None, user_id: str | None) -> Connection:
    return connections.open_connection(manifest.sign_in.provider, manifest.name, connection_id, user_id)


def _run(manifest: AppManifest, what: str, fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except ConnectorError:
        raise
    except Exception as exc:  # never let an unexpected bug crash the run
        raise ConnectorError("unknown", f"Something unexpected went wrong in the {manifest.name} {what}.") from exc


def run_action(
    provider: str,
    action_name: str,
    resolved_config: dict[str, Any],
    connection_id: str | None = None,
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    manifest = _app(provider)
    spec = next((a for a in manifest.actions if a.name == action_name), None)
    fn = function(provider, action_name)
    if spec is None or not spec.available or fn is None:
        raise ConnectorError("unknown", f"This {manifest.name} step isn't available yet.")
    conn = _connect(manifest, connection_id, user_id)
    return _run(manifest, "step", fn, resolved_config, conn)


def check_trigger(
    provider: str,
    trigger_name: str,
    config: dict[str, Any],
    connection_id: str | None,
    since: dict[str, Any] | None,
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    """New items for a poll trigger: {"items": [...], "since": {...}}.

    Store "since" and pass it back on the next check; pass {} the first time.
    The first check only records where to start, so old items never fire.
    """
    manifest = _app(provider)
    spec = next((t for t in manifest.triggers if t.name == trigger_name), None)
    fn = function(provider, f"check_{trigger_name}")
    if spec is None or not spec.available or fn is None:
        raise ConnectorError("unknown", f"This {manifest.name} start isn't available yet.")
    conn = _connect(manifest, connection_id, user_id)
    result = _run(manifest, "start", fn, config, conn, dict(since or {}))
    return {"items": list(result.get("items") or []), "since": dict(result.get("since") or {})}


def connector_ready(provider: str, connection_id: str | None = None, *, user_id: str | None = None) -> bool:
    """True when the app exists and the user has a working account for it."""
    manifest = get_app(provider)
    if manifest is None:
        return False
    if manifest.sign_in.provider == "none":
        return True
    row = connections.find(manifest.sign_in.provider, connection_id, user_id)
    return bool(row and connections.usable(row))


def list_options(source: str, connection_id: str | None = None, *, user_id: str | None = None) -> list[dict[str, str]]:
    """source looks like "slack.channels" (a field's options_source)."""
    provider, _, name = source.partition(".")
    manifest = _app(provider)
    fn = function(provider, f"list_{name}")
    if fn is None or not any(p.name == name for p in manifest.pickers):
        raise ConnectorError("not_found", "Droplet can't list these options yet.")
    conn = _connect(manifest, connection_id, user_id)
    return _run(manifest, "list", fn, conn)