"""Gmail sending, Calendar events, Google Docs and Google Classroom. Google is faked."""

import base64
import email
import json
from datetime import UTC, datetime

import httpx
import pytest

from app.services.connectors import (
    ConnectorError,
    check_trigger,
    list_options,
    run_action,
)
from tests.fake_apps import USER, install

GMAIL = "gmail.googleapis.com/gmail/v1/users/me/messages"
CAL = "www.googleapis.com/calendar/v3"
CLASS = "classroom.googleapis.com/v1/courses"


@pytest.fixture
def google(monkeypatch):
    world = install(monkeypatch)
    world.connect("google", token="ya29.user-1")
    return world.web


def sent_email(web):
    raw = json.loads(web[-1].content)["raw"]
    return email.message_from_bytes(base64.urlsafe_b64decode(raw))


# ---------------------------------------------------------------- Gmail


def test_send_email_from_the_users_gmail(google):
    google.routes[("POST", f"{GMAIL}/send")] = (200, {"id": "m1", "threadId": "t1"})
    out = run_action(
        "gmail", "send_email", {"to": "Ali <ali@example.com>, sara@example.com", "cc": "boss@example.com", "subject": "Hello", "body": "Line one\nLine two"}, None, user_id=USER
    )
    assert out == {"message_id": "m1", "thread_id": "t1", "to": "ali@example.com, sara@example.com"}
    msg = sent_email(google)
    assert msg["To"] == "ali@example.com, sara@example.com"
    assert msg["Cc"] == "boss@example.com"
    assert msg["Subject"] == "Hello"
    assert "Line one\nLine two" in msg.get_payload(decode=True).decode()
    assert google[-1].headers["Authorization"] == "Bearer ya29.user-1"


def test_a_subject_with_line_breaks_cannot_add_headers(google):
    google.routes[("POST", f"{GMAIL}/send")] = (200, {"id": "m1", "threadId": "t1"})
    run_action("gmail", "send_email", {"to": "a@example.com", "subject": "Hi\nBcc: spy@evil.test", "body": "x"}, None, user_id=USER)
    msg = sent_email(google)
    assert msg["Bcc"] is None
    assert msg["Subject"] == "Hi Bcc: spy@evil.test"


@pytest.mark.parametrize(
    ("config", "words"),
    [
        ({"to": "", "subject": "s", "body": "b"}, "at least one address"),
        ({"to": "not an address", "subject": "s", "body": "b"}, "isn't an email address"),
        ({"to": "a@example.com", "subject": " ", "body": "b"}, "subject is empty"),
        ({"to": "a@example.com", "subject": "s", "body": "  "}, "email text is empty"),
        ({"to": ",".join(f"p{i}@example.com" for i in range(51)), "subject": "s", "body": "b"}, "more than 50"),
    ],
)
def test_bad_emails_are_refused_before_sending(google, config, words):
    with pytest.raises(ConnectorError, match=words) as err:
        run_action("gmail", "send_email", config, None, user_id=USER)
    assert err.value.category == "invalid_input"
    assert google == []


# ---------------------------------------------------------------- Calendar


def test_create_event_uses_the_calendars_time_zone(google):
    google.routes[("GET", f"{CAL}/calendars/primary")] = (200, {"timeZone": "Asia/Karachi"})
    google.routes[("POST", f"{CAL}/calendars/primary/events")] = (
        200,
        {"id": "e1", "htmlLink": "https://calendar.google.com/e1", "start": {"dateTime": "2026-12-28T09:30:00+05:00"}},
    )
    out = run_action(
        "google_calendar", "create_event", {"calendar": "primary", "title": "Lab", "starts_at": "2026-12-28T09:30", "duration_minutes": 90}, None, user_id=USER
    )
    assert out == {"url": "https://calendar.google.com/e1", "event_id": "e1", "starts_at": "2026-12-28T09:30:00+05:00"}
    sent = json.loads(google[-1].content)
    assert sent["start"] == {"dateTime": "2026-12-28T09:30", "timeZone": "Asia/Karachi"}
    assert sent["end"] == {"dateTime": "2026-12-28T11:00", "timeZone": "Asia/Karachi"}
    assert google[-1].url.params["sendUpdates"] == "none"


def test_create_event_with_an_offset_and_guests(google):
    google.routes[("POST", f"{CAL}/calendars/primary/events")] = (200, {"id": "e2", "htmlLink": "u", "start": {}})
    run_action(
        "google_calendar",
        "create_event",
        {"calendar": "primary", "title": "TA sync", "starts_at": "2026-12-28T09:00:00Z", "attendees": "ta1@uni.edu, ta2@uni.edu", "location": "Lab 3"},
        None,
        user_id=USER,
    )
    sent = json.loads(google[-1].content)
    assert sent["start"] == {"dateTime": "2026-12-28T09:00:00+00:00"}
    assert sent["attendees"] == [{"email": "ta1@uni.edu"}, {"email": "ta2@uni.edu"}]
    assert sent["location"] == "Lab 3"
    assert google[-1].url.params["sendUpdates"] == "all"
    assert not google.to("www.googleapis.com")[0].url.path.endswith("/primary")  # no time zone lookup


def test_create_event_with_a_bad_time(google):
    with pytest.raises(ConnectorError, match="date and time"):
        run_action("google_calendar", "create_event", {"calendar": "primary", "title": "x", "starts_at": "next Tuesday"}, None, user_id=USER)


def test_list_upcoming_events(google, monkeypatch):
    from app.services.connectors.google_calendar import actions

    monkeypatch.setattr(actions, "_now", lambda: datetime(2026, 12, 26, 8, 0, tzinfo=UTC))
    google.routes[("GET", f"{CAL}/calendars/primary/events")] = (
        200,
        {
            "items": [
                {"summary": "Lab", "start": {"dateTime": "2026-12-26T09:00:00Z"}, "end": {"dateTime": "2026-12-26T10:00:00Z"}, "htmlLink": "u1"},
                {"summary": "Holiday", "start": {"date": "2026-12-27"}, "end": {"date": "2026-12-28"}},
                {"summary": "Gone", "status": "cancelled", "start": {"dateTime": "2026-12-27T09:00:00Z"}},
            ]
        },
    )
    out = run_action("google_calendar", "list_upcoming_events", {"calendar": "primary", "how_many": 5, "days_ahead": 3}, None, user_id=USER)
    assert out["event_count"] == 2
    assert out["first_event"] == "2026-12-26T09:00:00Z: Lab"
    assert out["events"][1]["starts_at"] == "2026-12-27"
    params = google[-1].url.params
    assert params["timeMin"].startswith("2026-12-26T08:00") and params["timeMax"].startswith("2026-12-29T08:00")
    assert params["maxResults"] == "5"


# ---------------------------------------------------------------- Docs


def test_create_document_in_a_folder(google):
    google.routes[("POST", "www.googleapis.com/upload/drive/v3/files")] = (200, {"id": "d1", "name": "Seminar brief", "webViewLink": "https://docs.google.com/document/d/d1/edit"})
    out = run_action("google_docs", "create_document", {"title": "Seminar brief", "content": "Speaker: Dr Khan", "folder": "f9"}, None, user_id=USER)
    assert out == {"url": "https://docs.google.com/document/d/d1/edit", "document_id": "d1", "title": "Seminar brief"}
    body = google[-1].content.decode()
    meta = json.loads(body.split("\r\n\r\n", 1)[1].split("\r\n", 1)[0])
    assert meta == {"name": "Seminar brief", "parents": ["f9"], "mimeType": "application/vnd.google-apps.document"}
    assert "Speaker: Dr Khan" in body


def test_append_text_goes_at_the_end_and_takes_a_link(google):
    google.routes[("POST", "docs.googleapis.com/v1/documents/abc_123:batchUpdate")] = (200, {})
    out = run_action(
        "google_docs", "append_text", {"document": "https://docs.google.com/document/d/abc_123/edit?tab=t.0", "content": "Minutes added\n"}, None, user_id=USER
    )
    assert out == {"url": "https://docs.google.com/document/d/abc_123/edit", "document_id": "abc_123"}
    assert json.loads(google[-1].content) == {"requests": [{"insertText": {"endOfSegmentLocation": {}, "text": "\nMinutes added"}}]}


def test_document_list_asks_drive_for_docs(google):
    google.routes[("GET", "www.googleapis.com/drive/v3/files")] = (200, {"files": [{"id": "d1", "name": "Notes"}]})
    assert list_options("google_docs.documents", user_id=USER) == [{"value": "d1", "label": "Notes"}]
    assert "application/vnd.google-apps.document" in google[-1].url.params["q"]


# ---------------------------------------------------------------- Classroom


def work(wid, title, due=None, created="2026-12-20T00:00:00Z"):
    item = {"id": wid, "title": title, "alternateLink": f"https://classroom.google.com/{wid}", "creationTime": created}
    if due:
        item["dueDate"] = {"year": due.year, "month": due.month, "day": due.day}
        item["dueTime"] = {"hours": due.hour, "minutes": due.minute}
    return item


@pytest.fixture
def classroom(google, monkeypatch):
    from app.services.connectors.google_classroom import actions

    monkeypatch.setattr(actions, "_now", lambda: datetime(2026, 12, 26, 9, 0, tzinfo=UTC))
    google.routes[("GET", f"{CLASS}/c1")] = (200, {"id": "c1", "name": "CS101"})
    return google


def test_post_announcement(classroom):
    classroom.routes[("POST", f"{CLASS}/c1/announcements")] = (200, {"id": "a1", "alternateLink": "https://classroom.google.com/a1"})
    out = run_action("google_classroom", "post_announcement", {"course": "c1", "text": "Seminar on Friday"}, None, user_id=USER)
    assert out == {"url": "https://classroom.google.com/a1", "announcement_id": "a1"}
    assert json.loads(classroom[-1].content) == {"text": "Seminar on Friday", "state": "PUBLISHED"}


def test_a_student_cannot_post(classroom):
    classroom.routes[("POST", f"{CLASS}/c1/announcements")] = (403, {"error": {"code": 403, "status": "PERMISSION_DENIED"}})
    with pytest.raises(ConnectorError, match="Only a teacher"):
        run_action("google_classroom", "post_announcement", {"course": "c1", "text": "x"}, None, user_id=USER)


def test_coursework_due_soon_keeps_only_the_window(classroom):
    classroom.routes[("GET", f"{CLASS}/c1/courseWork")] = (
        200,
        {
            "courseWork": [
                work("w1", "Lab 4", datetime(2026, 12, 27, 23, 59)),
                work("w2", "Essay", datetime(2026, 12, 30, 12, 0)),
                work("w3", "Quiz", datetime(2026, 12, 26, 18, 0)),
                work("w4", "Reading"),
                work("w5", "Old", datetime(2026, 12, 20, 9, 0)),
            ]
        },
    )
    out = run_action("google_classroom", "list_coursework_due_soon", {"course": "c1", "within_hours": 48}, None, user_id=USER)
    assert [i["title"] for i in out["items"]] == ["Quiz", "Lab 4"]
    assert out["item_count"] == 2
    assert out["items"][0] == {"title": "Quiz", "due_at": "2026-12-26T18:00:00+00:00", "url": "https://classroom.google.com/w3", "course": "CS101"}
    assert out["first_item"] == "Quiz (due 2026-12-26T18:00:00+00:00)"


def test_new_coursework_start_fires_only_for_new_items(classroom):
    route = ("GET", f"{CLASS}/c1/courseWork")
    classroom.routes[route] = (200, {"courseWork": [work("w1", "Lab 4")]})
    first = check_trigger("google_classroom", "new_coursework", {"course": "c1"}, None, {}, user_id=USER)
    assert first == {"items": [], "since": {"seen": ["w1"]}}
    classroom.routes[route] = (200, {"courseWork": [work("w2", "Lab 5", created="2026-12-26T08:00:00Z"), work("w1", "Lab 4")]})
    second = check_trigger("google_classroom", "new_coursework", {"course": "c1"}, None, first["since"], user_id=USER)
    assert [i["title"] for i in second["items"]] == ["Lab 5"]
    assert second["items"][0]["course"] == "CS101"
    assert set(second["since"]["seen"]) == {"w1", "w2"}


def test_course_list_shows_name_and_section(google):
    google.routes[("GET", CLASS)] = (200, {"courses": [{"id": "c2", "name": "Ethics", "section": "B"}, {"id": "c1", "name": "CS101"}]})
    assert list_options("google_classroom.courses", user_id=USER) == [
        {"value": "c1", "label": "CS101"},
        {"value": "c2", "label": "Ethics · B"},
    ]
    assert google[-1].url.params["courseStates"] == "ACTIVE"


def test_paging_through_coursework(classroom):
    pages = iter([{"courseWork": [work("w1", "A")], "nextPageToken": "p2"}, {"courseWork": [work("w2", "B")]}])
    classroom.routes[("GET", f"{CLASS}/c1/courseWork")] = lambda request: httpx.Response(200, json=next(pages))
    first = check_trigger("google_classroom", "new_coursework", {"course": "c1"}, None, {}, user_id=USER)
    assert first["since"]["seen"] == ["w1", "w2"]