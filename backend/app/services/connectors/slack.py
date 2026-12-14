"""Slack connector.

For the 12 December demo the lead chose a developer token: every user posts
through one Slack bot token read from SLACK_BOT_TOKEN. Per-user Slack sign-in
(OAuth with a state check and encrypted tokens) comes after the evaluation and
will only change how `_token()` finds the token.

Bot token scopes: chat:write and channels:read (channel messages; the bot must
be invited to the channel), plus users:read for the "Person" list used by
direct messages. Slack opens the direct message itself when chat.postMessage
is given a user ID.
"""

from typing import Any, ClassVar

import httpx

from app.core.config import settings
from app.services.connectors.base import Connector, ConnectorError

SLACK_API = "https://slack.com/api"
TIMEOUT = httpx.Timeout(15.0)

# Slack's own error codes -> our categories (error_catalogue.py)
SLACK_ERRORS: dict[str, tuple[str, str]] = {
    "not_authed": ("auth", "Droplet's Slack connection is not set up."),
    "invalid_auth": ("auth", "Droplet's Slack sign-in is no longer valid."),
    "token_revoked": ("auth", "Droplet's Slack sign-in was removed."),
    "account_inactive": ("auth", "The Slack account Droplet uses is no longer active."),
    "missing_scope": ("permission", "Droplet's Slack app is missing a permission it needs."),
    "not_in_channel": ("permission", "The Droplet app is not in that channel. Invite it, then try again."),
    "is_archived": ("not_found", "That channel has been archived."),
    "channel_not_found": ("not_found", "That channel no longer exists, or Droplet can't see it."),
    "no_text": ("invalid_input", "The message is empty."),
    "msg_too_long": ("invalid_input", "The message is too long for Slack."),
    "restricted_action": ("permission", "Slack doesn't allow posting in that channel."),
    "ratelimited": ("rate_limit", "Slack asked Droplet to slow down."),
    "user_not_found": ("not_found", "That person isn't in the Slack workspace any more."),
    "cannot_dm_bot": ("invalid_input", "Slack doesn't allow direct messages to bots."),
}


def _token(connection_id: str | None) -> str:
    # connection_id is ignored while every user shares the developer token.
    if not settings.SLACK_BOT_TOKEN:
        raise ConnectorError("auth", "Droplet's Slack connection is not set up.")
    return settings.SLACK_BOT_TOKEN


def _call(method: str, token: str, *, json: dict | None = None, params: dict | None = None) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            if json is not None:
                res = client.post(f"{SLACK_API}/{method}", headers=headers, json=json)
            else:
                res = client.get(f"{SLACK_API}/{method}", headers=headers, params=params)
    except httpx.TimeoutException as exc:
        raise ConnectorError("timeout", "Slack took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise ConnectorError("network", "Droplet could not reach Slack.") from exc

    if res.status_code == 429:
        raise ConnectorError("rate_limit", "Slack asked Droplet to slow down.")
    if res.status_code >= 500:
        raise ConnectorError("app_server", "Slack had a problem on its side.")
    try:
        body = res.json()
    except ValueError as exc:
        raise ConnectorError("app_server", "Slack sent back an answer Droplet couldn't read.") from exc

    if not body.get("ok"):
        code = body.get("error", "")
        category, message = SLACK_ERRORS.get(code, ("unknown", "Slack refused the request."))
        raise ConnectorError(category, message)
    return body


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def send_channel_message(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    channel = _text(config.get("channel")).strip()
    message = _text(config.get("message"))
    if not channel:
        raise ConnectorError("invalid_input", "No channel was chosen.")
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    body = _call("chat.postMessage", _token(connection_id), json={"channel": channel, "text": message})
    return {"channel_id": body.get("channel", channel), "message_id": body.get("ts", "")}


def send_direct_message(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    user = _text(config.get("user")).strip()
    message = _text(config.get("message"))
    if not user:
        raise ConnectorError("invalid_input", "No person was chosen.")
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    try:
        body = _call("chat.postMessage", _token(connection_id), json={"channel": user, "text": message})
    except ConnectorError as exc:
        if exc.category == "not_found":  # Slack says channel_not_found when it can't open the DM
            raise ConnectorError("not_found", "Droplet couldn't message that person. They may have left the workspace.") from exc
        raise
    return {"message_id": body.get("ts", "")}


def list_users(connection_id: str | None) -> list[dict[str, str]]:
    """People for the Person dropdown: real, active members only, by name."""
    token = _token(connection_id)
    people: list[dict[str, str]] = []
    cursor = ""
    for _ in range(10):
        params = {"limit": 200}
        if cursor:
            params["cursor"] = cursor
        body = _call("users.list", token, params=params)
        for u in body.get("members", []):
            if u.get("deleted") or u.get("is_bot") or u.get("id") == "USLACKBOT":
                continue
            profile = u.get("profile") or {}
            name = profile.get("real_name") or profile.get("display_name") or u.get("name", "")
            handle = profile.get("display_name") or u.get("name", "")
            label = f"{name} (@{handle})" if handle and handle != name else name
            people.append({"value": u["id"], "label": label})
        cursor = body.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return sorted(people, key=lambda p: p["label"].lower())


def list_channels(connection_id: str | None) -> list[dict[str, str]]:
    """Public channels for the Channel dropdown, alphabetical. Follows Slack's paging."""
    token = _token(connection_id)
    channels: list[dict[str, str]] = []
    cursor = ""
    for _ in range(10):  # at most 2,000 channels
        params = {"exclude_archived": "true", "types": "public_channel", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        body = _call("conversations.list", token, params=params)
        for ch in body.get("channels", []):
            label = f"#{ch.get('name', '')}"
            if not ch.get("is_member"):
                label += " (Droplet not invited)"
            channels.append({"value": ch["id"], "label": label})
        cursor = body.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return sorted(channels, key=lambda c: c["label"])


class SlackConnector(Connector):
    provider = "slack"
    label = "Slack"
    actions: ClassVar = {
        "send_channel_message": send_channel_message,
        "send_direct_message": send_direct_message,
    }
    options: ClassVar = {"channels": list_channels, "users": list_users}

    def is_ready(self, connection_id: str | None) -> bool:
        return bool(settings.SLACK_BOT_TOKEN)