"""Discord: the code behind the manifest.

conn.access_token is the channel's webhook address (see signin._account). It
works like a password for that channel, so it never appears in an error.
"""

from typing import Any
from urllib.parse import urlsplit

from app.services.connectors.base import Connection, ConnectorError, call, text
from app.services.connectors.discord.manifest import MAX_MESSAGE

APP = "Discord"
HOSTS = {"discord.com", "discordapp.com"}


def send_message(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    message = text(config.get("message"))
    if not message.strip():
        raise ConnectorError("invalid_input", "The message is empty.")
    if len(message) > MAX_MESSAGE:
        raise ConnectorError("invalid_input", f"The message is too long. Discord allows {MAX_MESSAGE:,} characters.")
    address = urlsplit(conn.access_token)
    if address.scheme != "https" or address.hostname not in HOSTS:
        raise ConnectorError("auth", "Your Discord sign-in isn't complete. Reconnect Discord on the Connected apps page.")
    try:
        body = call(
            "POST",
            conn.access_token,
            APP,
            params={"wait": "true"},  # answer with the message, so a failure is noticed
            # Text from other apps must not be able to ping everyone in the server.
            json={"content": message, "allowed_mentions": {"parse": []}},
        )
    except ConnectorError as exc:
        if exc.category in ("not_found", "auth"):
            raise ConnectorError(
                "auth", "Droplet can't post in that Discord channel any more. Reconnect Discord and pick the channel again."
            ) from exc
        raise
    return {"message_id": text(body.get("id"))}