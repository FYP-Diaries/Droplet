"""Google Calendar: the code behind the manifest."""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.services.connectors._google import call_google
from app.services.connectors.base import Connection, ConnectorError, emails, text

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


def _calendar_id(config: dict[str, Any]) -> str:
    calendar = text(config.get("calendar")).strip()
    if not calendar:
        raise ConnectorError("invalid_input", "No calendar was chosen.")
    return calendar


def _number(value: Any, label: str, default: int, low: int, high: int) -> int:
    try:
        number = int(float(value if value not in (None, "") else default))
    except (TypeError, ValueError) as exc:
        raise ConnectorError("invalid_input", f"{label} must be a number.") from exc
    return max(low, min(number, high))


def _start(value: Any) -> datetime:
    """The start as typed in the form ("2026-12-28T09:30") or from a chip (ISO, with or without an offset)."""
    raw = text(value).strip().replace(" ", "T", 1)
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ConnectorError("invalid_input", "Starts must be a date and time, like 2026-12-28 09:30.") from exc


def create_event(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    calendar = _calendar_id(config)
    title = text(config.get("title")).strip()
    if not title:
        raise ConnectorError("invalid_input", "The event title is empty.")
    start = _start(config.get("starts_at"))
    end = start + timedelta(minutes=_number(config.get("duration_minutes"), "Length in minutes", 30, 5, 1440))
    event: dict[str, Any] = {"summary": title}
    if start.tzinfo is None:
        # A time from the form has no offset: it means the calendar's own time zone.
        zone = call_google("GET", f"{CALENDAR_API}/calendars/{quote(calendar, safe='')}", APP, conn).get("timeZone") or "UTC"
        event["start"] = {"dateTime": start.isoformat(timespec="minutes"), "timeZone": zone}
        event["end"] = {"dateTime": end.isoformat(timespec="minutes"), "timeZone": zone}
    else:
        event["start"] = {"dateTime": start.isoformat()}
        event["end"] = {"dateTime": end.isoformat()}
    for key, field in (("description", "description"), ("location", "location")):
        if text(config.get(field)).strip():
            event[key] = text(config.get(field)).strip()
    guests = emails(config.get("attendees"), "Invite", required=False)
    if guests:
        event["attendees"] = [{"email": g} for g in guests]
    created = call_google(
        "POST",
        f"{CALENDAR_API}/calendars/{quote(calendar, safe='')}/events",
        APP,
        conn,
        params={"sendUpdates": "all" if guests else "none"},
        json=event,
    )
    return {
        "url": text(created.get("htmlLink")),
        "event_id": text(created.get("id")),
        "starts_at": text((created.get("start") or {}).get("dateTime") or start.isoformat()),
    }


def _when(event: dict[str, Any]) -> str:
    start = event.get("start") or {}
    return start.get("dateTime") or start.get("date") or ""


def list_upcoming_events(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    calendar = _calendar_id(config)
    how_many = _number(config.get("how_many"), "How many events", 10, 1, 50)
    days = _number(config.get("days_ahead"), "Days ahead", 7, 1, 60)
    now = _now()
    found = call_google(
        "GET",
        f"{CALENDAR_API}/calendars/{quote(calendar, safe='')}/events",
        APP,
        conn,
        params={
            "timeMin": now.isoformat(),
            "timeMax": (now + timedelta(days=days)).isoformat(),
            "singleEvents": "true",
            "orderBy": "startTime",
            "maxResults": str(how_many),
        },
    )
    events = [
        {
            "title": e.get("summary") or "Untitled event",
            "starts_at": _when(e),
            "ends_at": (e.get("end") or {}).get("dateTime") or (e.get("end") or {}).get("date") or "",
            "location": e.get("location") or "",
            "url": e.get("htmlLink") or "",
        }
        for e in (found.get("items") or [])[:how_many]
        if e.get("status") != "cancelled"
    ]
    lines = [f"{e['starts_at']}: {e['title']}" for e in events]
    return {"events": events, "events_text": "\n".join(lines), "event_count": len(events), "first_event": lines[0] if lines else ""}