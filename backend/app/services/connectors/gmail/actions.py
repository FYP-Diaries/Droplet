"""Gmail: the code behind the manifest."""

import base64
import html
import re
import time
from email.header import decode_header, make_header
from email.message import EmailMessage
from typing import Any
from urllib.parse import quote

from app.services.connectors._google import call_google
from app.services.connectors.base import Connection, ConnectorError, emails, text

GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
APP = "Gmail"
MAX_NEW = 25  # more than a day's runs
MAX_BODY = 20_000  # characters of an email passed to later steps
OVERLAP_SECONDS = 600  # Gmail can list an email a little late, so look back this far
def send_email(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    """Sends a plain-text email from the user's own Gmail."""
    to = emails(config.get("to"), "To", required=True)
    cc = emails(config.get("cc"), "Cc", required=False)
    subject = " ".join(text(config.get("subject")).split())  # one line: no header tricks
    body = text(config.get("body"))
    if not subject:
        raise ConnectorError("invalid_input", "The subject is empty.")
    if not body.strip():
        raise ConnectorError("invalid_input", "The email text is empty.")
    message = EmailMessage()
    message["To"] = ", ".join(to)
    if cc:
        message["Cc"] = ", ".join(cc)
    message["Subject"] = subject
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    sent = call_google("POST", f"{GMAIL_API}/send", APP, conn, json={"raw": raw})
    return {"message_id": text(sent.get("id")), "thread_id": text(sent.get("threadId")), "to": ", ".join(to)}


def check_new_email(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Inbox emails since the last check, oldest first.

    `since` holds the time watching began, the time of the last check, and the
    ids already seen in the stretch that is looked at twice.
    """
    now = int(time.time())
    if not since:
        return {"items": [], "since": {"began": now, "checked": now, "seen": []}}
    began, checked = int(since["began"]), int(since["checked"])
    start = max(began, checked - OVERLAP_SECONDS)
    listed = call_google("GET", GMAIL_API, APP, conn, params={"q": f"in:inbox after:{start - 1}", "maxResults": "100"})
    ids = [m["id"] for m in listed.get("messages") or []]
    seen = set(since.get("seen") or [])
    fresh = [i for i in reversed(ids) if i not in seen]  # Gmail lists the newest first
    items = []
    for message_id in fresh[:MAX_NEW]:
        try:
            message = call_google("GET", f"{GMAIL_API}/{quote(message_id, safe='')}", APP, conn, params={"format": "full"})
        except ConnectorError as exc:
            if exc.category == "not_found":  # deleted meanwhile
                continue
            raise
        if int(message.get("internalDate") or 0) // 1000 >= began:
            items.append(_email(message))
    left = set(fresh[MAX_NEW:])  # picked up at the next check
    return {
        "items": items,
        "since": {"began": began, "checked": checked if left else now, "seen": [i for i in ids if i not in left]},
    }


def _email(message: dict[str, Any]) -> dict[str, str]:
    payload = message.get("payload") or {}
    headers = {h.get("name", "").lower(): h.get("value", "") for h in payload.get("headers") or []}
    body = _text_of(payload, "text/plain") or _plain(_text_of(payload, "text/html")) or html.unescape(message.get("snippet") or "")
    return {"from": _words(headers.get("from", "")), "subject": _words(headers.get("subject", "")), "body": body.strip()[:MAX_BODY]}


def _text_of(part: dict[str, Any], mime_type: str) -> str:
    """The first part of this type, skipping attachments."""
    data = (part.get("body") or {}).get("data")
    if part.get("mimeType") == mime_type and data and not part.get("filename"):
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
    for child in part.get("parts") or []:
        found = _text_of(child, mime_type)
        if found:
            return found
    return ""


def _plain(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h[1-6])>", "\n", markup)
    lines = (" ".join(line.split()) for line in html.unescape(re.sub(r"<[^>]+>", " ", markup)).splitlines())
    return "\n".join(line for line in lines if line)


def _words(header: str) -> str:
    try:
        return str(make_header(decode_header(header)))
    except (ValueError, LookupError):
        return header