"""Apps telling Droplet that something happened (event starts).

POST /api/events/slack  Slack's Events API request URL. Public: Slack can't
                        sign in, so every request is checked against the
                        signing secret instead (SLACK_SIGNING_SECRET).

A new message in a channel queues a run for every switched-on workflow whose
start step is "New Slack message in a channel" on that channel. Droplet
answers straight away and runs the workflows in the background, because
Slack gives up after 3 seconds and sends the event again.
"""

import hashlib
import hmac
import json
import time

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from app.core.config import settings
from app.services.engine import app_triggers

router = APIRouter(prefix="/api/events", tags=["events"])

SLACK_TRIGGER = "new_channel_message"
MAX_AGE_SECONDS = 5 * 60  # older requests may be replays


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
    body = await request.body()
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
