"""The common connector interface (Module IV).

Every app (Slack now; Notion, Gmail, Calendar, Drive and Sheets later) is a
Connector. The engine never talks to an app directly: it calls run_action()
in __init__.py, which finds the right connector and action.

A failure is always a ConnectorError with one category from
error_catalogue.CATEGORIES, so the run screens can show a plain message.
"""

from collections.abc import Callable
from typing import Any, ClassVar

from app.services.error_catalogue import CATEGORIES


class ConnectorError(Exception):
    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category if category in CATEGORIES else "unknown"
        self.message = message


ActionFn = Callable[[dict[str, Any], str | None], dict[str, Any]]
OptionsFn = Callable[[str | None], list[dict[str, str]]]


class Connector:
    """One app. Subclasses fill in `provider`, `actions` and `options`."""

    provider: str = ""
    label: str = ""
    # action_name -> function(resolved_config, connection_id) -> output dict
    actions: ClassVar[dict[str, ActionFn]] = {}
    # options source (e.g. "channels") -> function(connection_id) -> [{value, label}]
    options: ClassVar[dict[str, OptionsFn]] = {}

    def is_ready(self, connection_id: str | None) -> bool:
        raise NotImplementedError