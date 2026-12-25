"""The engine's link to app actions (Fayzan's connectors, Module IV).

Agreed interface, implemented in app/services/connectors/:
  run_action(provider, action_name, resolved_config, connection_id, *, user_id) -> dict
      raises ConnectorError(category, message)
  connector_ready(provider, connection_id=None, *, user_id=None) -> bool
user_id is the workflow's owner: with no connection_id, the connector uses
that user's default connection for the app (each user's own sign-in).

Until the connectors package provides these, the engine still runs:
app steps fail with a plain message instead of crashing the run.
"""

import inspect
from typing import Any, Protocol

ERROR_CATEGORIES = {
    "auth",
    "permission",
    "not_found",
    "invalid_input",
    "rate_limit",
    "network",
    "app_server",
    "ai",
    "timeout",
    "unknown",
}


class ActionFailed(Exception):
    """An app step failed. category is one of ERROR_CATEGORIES."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category if category in ERROR_CATEGORIES else "unknown"
        self.message = message


class ActionRunner(Protocol):
    def __call__(
        self, provider: str, action_name: str, config: dict[str, Any], connection_id: str | None
    ) -> dict[str, Any]: ...


def _takes_user_id(fn) -> bool:
    try:
        return "user_id" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def default_action_runner(user_id: str | None = None) -> ActionRunner:
    """The runner for one user's runs: every app step uses that user's connections."""
    try:
        from app.services.connectors import ConnectorError, run_action
    except ImportError:

        def not_ready(provider, action_name, config, connection_id):
            raise ActionFailed("unknown", f"The {provider} action isn't available yet.")

        return not_ready

    extra = {"user_id": user_id} if _takes_user_id(run_action) else {}

    def run(provider, action_name, config, connection_id):
        try:
            return run_action(provider, action_name, config, connection_id, **extra) or {}
        except ConnectorError as exc:
            raise ActionFailed(
                getattr(exc, "category", "unknown"), getattr(exc, "message", str(exc))
            ) from exc

    return run


def default_account_check(user_id: str | None = None):
    """Returns check(provider, connection_id) -> bool for validation, for one user."""
    try:
        from app.services.connectors import connector_ready
    except ImportError:
        return lambda provider, connection_id: False
    if not _takes_user_id(connector_ready):
        return connector_ready
    return lambda provider, connection_id: connector_ready(provider, connection_id, user_id=user_id)