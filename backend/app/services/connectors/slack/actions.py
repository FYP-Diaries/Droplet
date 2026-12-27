"""Slack: the code behind the manifest. One function per action and picker."""

from typing import Any

from app.services.connectors.base import Connection, ConnectorError, call, text
from app.services.connectors.slack.manifest import MANIFEST

SLACK_API = "https://slack.com/api"


def _slack(method: str, conn: Connection, *, json: dict | None = None, params: dict | None = None) -> dict[str, Any]:
    """Slack answers 200 with ok=false on errors, so its error codes are read here."""
    body = call(
        "POST" if json is not None else "GET",
        f"{SLACK_API}/{method}",
        "Slack",
        token=conn.access_token,
        json=json,
        params=params,
    )
    if not body.get("ok"):
        known = MANIFEST.errors.get(body.get("error", ""))
        if known:
            raise ConnectorError(known.category, known.message)
        raise ConnectorError("unknown", "Slack refused the request.")
    return body


def send_channel_message(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    channel = text(config.get("channel")).strip()
    message = text(config.get("message"))
    if not channel:
        raise ConnectorError("invalid_input", "No channel was chosen.")
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    body = _slack("chat.postMessage", conn, json={"channel": channel, "text": message})
    return {"channel_id": body.get("channel", channel), "message_id": body.get("ts", "")}


def send_direct_message(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    user = text(config.get("user")).strip()
    message = text(config.get("message"))
    if not user:
        raise ConnectorError("invalid_input", "No person was chosen.")
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    try:
        # Slack opens the direct message itself when given a person's ID.
        body = _slack("chat.postMessage", conn, json={"channel": user, "text": message})
    except ConnectorError as exc:
        if exc.category == "not_found":
            raise ConnectorError("not_found", "Droplet couldn't message that person. They may have left the workspace.") from exc
        raise
    return {"message_id": body.get("ts", "")}


def list_users(conn: Connection) -> list[dict[str, str]]:
    """People for the Person dropdown: real, active members only, by name."""
    people: list[dict[str, str]] = []
    cursor = ""
    for _ in range(10):
        params: dict[str, Any] = {"limit": 200}
        if cursor:
            params["cursor"] = cursor
        body = _slack("users.list", conn, params=params)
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


def list_channels(conn: Connection) -> list[dict[str, str]]:
    """Public channels for the Channel dropdown, alphabetical."""
    channels: list[dict[str, str]] = []
    cursor = ""
    for _ in range(10):  # at most 2,000 channels
        params: dict[str, Any] = {"exclude_archived": "true", "types": "public_channel", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        body = _slack("conversations.list", conn, params=params)
        for ch in body.get("channels", []):
            label = f"#{ch.get('name', '')}"
            if not ch.get("is_member"):
                label += " (Droplet not invited)"
            channels.append({"value": ch["id"], "label": label})
        cursor = body.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return sorted(channels, key=lambda c: c["label"])