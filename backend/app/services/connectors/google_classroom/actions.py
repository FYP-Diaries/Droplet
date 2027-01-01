"""Google Classroom: the code behind the manifest.

Classroom gives due dates as a date and a time of day in UTC, without a
time zone, and coursework with no due date has neither.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from app.services.connectors._google import call_google
from app.services.connectors.base import Connection, ConnectorError, text

CLASSROOM_API = "https://classroom.googleapis.com/v1/courses"
APP = "Google Classroom"
MAX_NEW = 20


def _now() -> datetime:
    return datetime.now(UTC)


def _course(config: dict[str, Any]) -> str:
    course = text(config.get("course")).strip()
    if not course:
        raise ConnectorError("invalid_input", "No class was chosen.")
    return course


def _due(work: dict[str, Any]) -> datetime | None:
    date = work.get("dueDate") or {}
    if not date.get("year"):
        return None
    clock = work.get("dueTime") or {}
    return datetime(
        date["year"], date.get("month", 1), date.get("day", 1), clock.get("hours", 23), clock.get("minutes", 59), tzinfo=UTC
    )


def _coursework(course: str, conn: Connection) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    page = None
    for _ in range(5):  # at most 250 items
        params = {"courseWorkStates": "PUBLISHED", "pageSize": "50"}
        if page:
            params["pageToken"] = page
        res = call_google("GET", f"{CLASSROOM_API}/{quote(course, safe='')}/courseWork", APP, conn, params=params)
        found += res.get("courseWork") or []
        page = res.get("nextPageToken")
        if not page:
            break
    return found


def _item(work: dict[str, Any], course_name: str) -> dict[str, str]:
    due = _due(work)
    return {
        "title": work.get("title") or "Untitled coursework",
        "due_at": due.isoformat() if due else "",
        "url": work.get("alternateLink") or "",
        "course": course_name,
    }


def _course_name(course: str, conn: Connection) -> str:
    try:
        return call_google("GET", f"{CLASSROOM_API}/{quote(course, safe='')}", APP, conn).get("name") or ""
    except ConnectorError:
        return ""


def post_announcement(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    course = _course(config)
    message = text(config.get("text"))
    if not message.strip():
        raise ConnectorError("invalid_input", "The announcement is empty.")
    try:
        posted = call_google(
            "POST",
            f"{CLASSROOM_API}/{quote(course, safe='')}/announcements",
            APP,
            conn,
            json={"text": message, "state": "PUBLISHED"},
        )
    except ConnectorError as exc:
        if exc.category == "permission":
            raise ConnectorError("permission", "Only a teacher of this class can post announcements.") from exc
        raise
    return {"url": text(posted.get("alternateLink")), "announcement_id": text(posted.get("id"))}


def list_coursework_due_soon(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    course = _course(config)
    try:
        hours = max(1, min(int(float(config.get("within_hours") or 48)), 336))
    except (TypeError, ValueError) as exc:
        raise ConnectorError("invalid_input", "Due within must be a number of hours.") from exc
    now = _now()
    until = now + timedelta(hours=hours)
    name = _course_name(course, conn)
    due_soon = [w for w in _coursework(course, conn) if (d := _due(w)) and now <= d <= until]
    items = [_item(w, name) for w in sorted(due_soon, key=_due)]
    lines = [f"{i['title']} (due {i['due_at']})" for i in items]
    return {"items": items, "items_text": "\n".join(lines), "item_count": len(items), "first_item": lines[0] if lines else ""}


def check_new_coursework(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Coursework posted since the last check, oldest first. The first check only notes what's there."""
    course = _course(config)
    work = _coursework(course, conn)
    ids = [w["id"] for w in work if w.get("id")]
    if not since:
        return {"items": [], "since": {"seen": ids}}
    seen = set(since.get("seen") or [])
    fresh = [w for w in work if w.get("id") and w["id"] not in seen]
    fresh.sort(key=lambda w: w.get("creationTime") or "")
    name = _course_name(course, conn) if fresh else ""
    items = [_item(w, name) for w in fresh[:MAX_NEW]]
    left = {w["id"] for w in fresh[MAX_NEW:]}  # picked up at the next check
    return {"items": items, "since": {"seen": [i for i in ids if i not in left]}}


def list_courses(conn: Connection) -> list[dict[str, str]]:
    found = call_google("GET", CLASSROOM_API, APP, conn, params={"courseStates": "ACTIVE", "pageSize": "100"})
    courses = sorted(found.get("courses") or [], key=lambda c: (c.get("name") or "").lower())
    return [{"value": c["id"], "label": " · ".join(x for x in (c.get("name"), c.get("section")) if x) or c["id"]} for c in courses]