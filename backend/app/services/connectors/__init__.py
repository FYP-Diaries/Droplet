"""Connectors: one entry point for every app action.

The engine (Ifra, Module III) imports exactly these:
  run_action(provider, action_name, resolved_config, connection_id) -> dict
  connector_ready(provider, connection_id) -> bool
  ConnectorError(category, message)
and the form drawer's dropdowns use list_options(source, connection_id).
"""

from typing import Any

from app.services.connectors.base import Connector, ConnectorError
from app.services.connectors.google import GoogleDriveConnector, GoogleSheetsConnector
from app.services.connectors.slack import SlackConnector

# Notion is switched off for the 16 Dec review (lead's choice: Slack, Sheets and
# Drive are enough). Its code and tests stay; add NotionConnector() back here
# and set available=True on its two steps in node_catalogue.py to turn it on.
CONNECTORS: dict[str, Connector] = {
    c.provider: c for c in (SlackConnector(), GoogleSheetsConnector(), GoogleDriveConnector())
}

__all__ = ["ConnectorError", "connector_ready", "list_options", "run_action"]


def _connector(provider: str) -> Connector:
    connector = CONNECTORS.get(provider)
    if connector is None:
        raise ConnectorError("unknown", f"Droplet can't connect to {provider} yet.")
    return connector


def run_action(provider: str, action_name: str, resolved_config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    connector = _connector(provider)
    action = connector.actions.get(action_name)
    if action is None:
        raise ConnectorError("unknown", f"This {connector.label} action isn't available yet.")
    try:
        return action(resolved_config, connection_id)
    except ConnectorError:
        raise
    except Exception as exc:  # never let an unexpected bug crash the run
        raise ConnectorError("unknown", f"Something unexpected went wrong in the {connector.label} step.") from exc


def connector_ready(provider: str, connection_id: str | None = None) -> bool:
    connector = CONNECTORS.get(provider)
    return bool(connector and connector.is_ready(connection_id))


def list_options(source: str, connection_id: str | None = None) -> list[dict[str, str]]:
    """source looks like "slack.channels" (the options_source in the node catalogue)."""
    provider, _, name = source.partition(".")
    connector = _connector(provider)
    fn = connector.options.get(name)
    if fn is None:
        raise ConnectorError("not_found", "Droplet can't list these options yet.")
    return fn(connection_id)