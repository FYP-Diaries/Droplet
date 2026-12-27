"""Google Calendar: the code behind the manifest."""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.services.connectors._google import call_google
from app.services.connectors.base import Connection, ConnectorError, text

CALENDAR_API = "https://www.googleapis.com/calendar/v3"
APP = "Google Calendar"


def _now() -> datetime:
    return datetime.now(UTC)


def check_event_starts_soon(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Events that are now within `minutes_before` of starting, soonest first.

    `since` keeps the time of the last check, so an event that began between
    two checks still counts, and the events already reported. An event moved to
    a new time counts again. All-day events have no start time and are left out.
    """
    calendar = text(config.get("calendar")).strip()
    if not calendar:
        raise ConnectorError("invalid_input", "No calendar was chosen.")
    try:
        minutes = max(1, int(config.get("minutes_before") or 15))
    except (TypeError, ValueError) as exc:
        raise ConnectorError("invalid_input", "Minutes before it starts must be a number.") from exc
    now = _now()
    last = datetime.fromisoformat(since["checked"]) if since else now
    found = call_google(
        "GET",
        f"{CALENDAR_API}/calendars/{quote(calendar, safe='')}/events",
        APP,
        conn,
        params={
            "timeMin": last.isoformat(),
            "timeMax": (now + timedelta(minutes=minutes)).isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
            "maxResults": "50",
        },
    )
    reported = set(since.get("seen") or [])
    items, seen = [], []
    for event in found.get("items") or []:
        starts_at = (event.get("start") or {}).get("dateTime")
        if not starts_at or datetime.fromisoformat(starts_at) <= last:
            continue
        key = f"{event['id']} {starts_at}"
        seen.append(key)
        if key not in reported:
            items.append({"title": event.get("summary") or "Untitled event", "starts_at": starts_at})
    # The first check only notes what is already close, so it never fires.
    return {"items": items if since else [], "since": {"checked": now.isoformat(), "seen": seen}}


def list_calendars(conn: Connection) -> list[dict[str, str]]:
    """The user's calendars, their main one first."""
    found = call_google("GET", f"{CALENDAR_API}/users/me/calendarList", APP, conn, params={"maxResults": "250"})
    calendars = sorted(found.get("items") or [], key=lambda c: (not c.get("primary"), (c.get("summary") or "").lower()))
    return [{"value": c["id"], "label": c.get("summaryOverride") or c.get("summary") or c["id"]} for c in calendars]