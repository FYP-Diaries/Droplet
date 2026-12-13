"""The engine's link to app actions (Fayzan's connectors, Module IV).

Agreed interface, implemented in app/services/connectors/:
  run_action(provider, action_name, resolved_config, connection_id) -> dict
      raises ConnectorError(category, message)
  connector_ready(provider, connection_id) -> bool

Until the connectors package provides these, the engine still runs:
app steps fail with a plain message instead of crashing the run.
"""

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


def default_action_runner() -> ActionRunner:
    try:
        from app.services.connectors import ConnectorError, run_action
    except ImportError:

        def not_ready(provider, action_name, config, connection_id):
            raise ActionFailed("unknown", f"The {provider} action isn't available yet.")

        return not_ready

    def run(provider, action_name, config, connection_id):
        try:
            return run_action(provider, action_name, config, connection_id) or {}
        except ConnectorError as exc:
            raise ActionFailed(
                getattr(exc, "category", "unknown"), getattr(exc, "message", str(exc))
            ) from exc

    return run


def default_account_check():
    """Returns check(provider, connection_id) -> bool for validation."""
    try:
        from app.services.connectors import connector_ready
    except ImportError:
        return lambda provider, connection_id: False
    return connector_ready