"""Apps telling Droplet that something happened (event starts).

POST /api/events/slack  Slack's Events API request URL. Public: Slack can't
                        sign in, so every request is checked against the
                        signing secret instead (SLACK_SIGNING_SECRET).
POST /api/events/{event_token}
                        A custom app's private address (a department
                        portal). The portal sends the app's secret in the
                        X-Droplet-Secret header and a body of
                        {"event": "<event key>", "data": {...}, "id"?: "..."}.
                        data's keys become the start step's chips.

A new message in a channel queues a run for every switched-on workflow whose
start step is "New Slack message in a channel" on that channel. Droplet
answers straight away and runs the workflows in the background, because
Slack gives up after 3 seconds and sends the event again.
"""

import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from app.core.config import settings
from app.services import connectors
from app.services.engine import app_triggers

router = APIRouter(prefix="/api/events", tags=["events"])

SLACK_TRIGGER = "new_channel_message"
MAX_AGE_SECONDS = 5 * 60  # older requests may be replays
MAX_EVENT_BYTES = 50_000  # a portal event is a handful of fields
MAX_SLACK_BYTES = 500_000  # Slack's events are far smaller; this only stops floods


async def read_body(request: Request, limit: int) -> bytes:
    """The request body, refused with 413 when it is over `limit` bytes.
    A body that says it is too big is refused before it is read."""
    try:
        declared = int(request.headers.get("content-length") or 0)
    except ValueError:
        declared = 0
    if declared > limit:
        raise HTTPException(413, "That event is too big.")
    body = await request.body()
    if len(body) > limit:
        raise HTTPException(413, "That event is too big.")
    return body


def slack_signature_ok(
    body: bytes, timestamp: str | None, signature: str | None, *, now=None
) -> bool:
    """Slack signs v0:<timestamp>:<body> with the app's signing secret (HMAC SHA-256)."""
    secret = settings.SLACK_SIGNING_SECRET
    if not secret or not timestamp or not signature:
        return False
    try:
        age = abs((now or time.time()) - int(timestamp))
    except ValueError:
        return False
    if age > MAX_AGE_SECONDS:
        return False
    base = b"v0:" + timestamp.encode() + b":" + body
    expected = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def slack_message(event: dict) -> dict | None:
    """The start step's chips for a Slack message event, or None to ignore it.

    Only new messages people post: edits, deletes, joins and bot messages
    (Droplet's own included, which would otherwise start loops) are skipped.
    """
    if event.get("type") != "message" or event.get("subtype") or event.get("bot_id"):
        return None
    if not event.get("channel") or not event.get("ts"):
        return None
    return {
        "text": event.get("text") or "",
        "user": event.get("user") or "",
        "channel": event["channel"],
        "ts": event["ts"],
    }


@router.post("/slack")
async def slack_events(request: Request, background: BackgroundTasks):
    if not settings.SLACK_SIGNING_SECRET:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Slack events aren't set up yet."
        )
    body = await read_body(request, MAX_SLACK_BYTES)
    if not slack_signature_ok(
        body,
        request.headers.get("X-Slack-Request-Timestamp"),
        request.headers.get("X-Slack-Signature"),
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "This request isn't from Slack."
        )
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "That isn't valid JSON."
        ) from None

    # Slack checks the address once when it's saved in the Slack app's settings.
    if payload.get("type") == "url_verification":
        return {"challenge": payload.get("challenge")}
    if payload.get("type") != "event_callback":
        return {"ok": True}

    item = slack_message(payload.get("event") or {})
    if item:
        background.add_task(
            app_triggers.deliver_event,
            "slack",
            SLACK_TRIGGER,
            item,
            matches=lambda config: config.get("channel") == item["channel"],
            event_id=payload.get("event_id") or f"{item['channel']}:{item['ts']}",
        )
    return {"ok": True}


# ----------------------------------------------------------------- Custom apps


def _custom():
    """Fayzan's custom app connector (connectors/custom.py)."""
    from app.services.connectors import custom

    return custom


def portal_event(payload: Any) -> tuple[str, dict]:
    """Checks a portal's event body. Returns (event key, fields) or raises 400."""
    if not isinstance(payload, dict):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Send a JSON object.")
    event = payload.get("event")
    data = payload.get("data", {})
    if not isinstance(event, str) or not event.strip():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, 'Say which event happened in "event".'
        )
    if not isinstance(data, dict):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, '"data" must be an object of fields.'
        )
    return event.strip(), data


@router.post("/{event_token}")
async def custom_app_event(
    event_token: str, request: Request, background: BackgroundTasks
):
    try:
        custom = _custom()
    except ImportError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Custom apps aren't set up yet."
        ) from None
    row = custom.find_by_event_token(event_token)
    # The same answer for a wrong address and a wrong secret, so neither can be guessed.
    if not row or not custom.event_secret_ok(
        row, request.headers.get("X-Droplet-Secret") or ""
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Unknown address or wrong secret."
        )
    body = await read_body(request, MAX_EVENT_BYTES)
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "That isn't valid JSON."
        ) from None
    event, data = portal_event(payload)
    provider = custom.provider_for(row)
    manifest = connectors.get_app(provider)
    if manifest and not any(t.name == event for t in manifest.triggers):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f'This app has no event called "{event}".'
        )
    event_id = str(payload.get("id") or hashlib.sha256(body).hexdigest())
    background.add_task(
        app_triggers.deliver_event,
        provider,
        event,
        data,
        matches=lambda config: True,
        event_id=event_id,
    )
    return {"ok": True}