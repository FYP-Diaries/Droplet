"""Microsoft Teams: the code behind the manifest, through Microsoft Graph.

Posting works only for work and school accounts:
https://learn.microsoft.com/en-us/graph/api/channel-post-messages
"""

from typing import Any
from urllib.parse import quote

from app.services.connectors.base import Connection, ConnectorError, call, text
from app.services.connectors.microsoft_teams.manifest import MANIFEST

GRAPH = "https://graph.microsoft.com/v1.0"
APP = "Microsoft Teams"
MAX_TEAMS = 25  # each team needs its own request for its channels
SEPARATOR = "|"  # a choice is "<team id>|<channel id>"; neither id contains it


def _code(body: dict[str, Any]) -> str | None:
    error = body.get("error")
    return error.get("code") if isinstance(error, dict) else None


def _graph(method: str, path: str, conn: Connection, **kwargs: Any) -> dict[str, Any]:
    return call(method, f"{GRAPH}{path}", APP, token=conn.access_token, errors=MANIFEST.errors, error_code=_code, **kwargs)


def send_channel_message(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    team, _, channel = text(config.get("channel")).strip().partition(SEPARATOR)
    message = text(config.get("message"))
    if not team or not channel:
        raise ConnectorError("invalid_input", "No channel was chosen.")
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    body = _graph(
        "POST",
        f"/teams/{quote(team, safe='')}/channels/{quote(channel, safe='')}/messages",
        conn,
        json={"body": {"contentType": "text", "content": message}},
    )
    return {"message_id": text(body.get("id")), "url": text(body.get("webUrl"))}


def list_channels(conn: Connection) -> list[dict[str, str]]:
    """Every channel of the user's teams, as "Team › Channel", by name."""
    choices: list[dict[str, str]] = []
    for team in _graph("GET", "/me/joinedTeams", conn).get("value", [])[:MAX_TEAMS]:
        try:
            channels = _graph("GET", f"/teams/{quote(team['id'], safe='')}/channels", conn).get("value", [])
        except ConnectorError as exc:
            if exc.category in ("permission", "not_found"):  # an archived or restricted team
                continue
            raise
        choices += [
            {"value": f"{team['id']}{SEPARATOR}{c['id']}", "label": f"{team.get('displayName', 'Team')} › {c.get('displayName', 'Channel')}"}
            for c in channels
        ]
    return sorted(choices, key=lambda c: c["label"].lower()) 