"""What counts as new for each app start: Gmail, Google Sheets and Google Calendar. Google is faked."""

import base64
from datetime import UTC, datetime, timedelta

import pytest
from app.services.connectors import check_trigger, list_options
from app.services.connectors.gmail import actions as gmail
from app.services.connectors.google_calendar import actions as calendar

from tests.fake_apps import USER, install

MAIL = "gmail.googleapis.com/gmail/v1/users/me/messages"
SHEET = "sheets.googleapis.com/v4/spreadsheets/s1/values/'Log'"
EVENTS = "www.googleapis.com/calendar/v3/calendars/me@example.com/events"
NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)


@pytest.fixture
def google(monkeypatch):
    world = install(monkeypatch)
    world.connect("google", token="ya29.user-1")
    return world.web


# ---------------------------------------------------------------- Gmail


@pytest.fixture
def inbox(google, monkeypatch):
    clock = {"now": 1_000_000}
    monkeypatch.setattr(gmail.time, "time", lambda: clock["now"])

    def arrive(*emails):
        """Each email is (id, seconds, payload); the newest is listed first, as Gmail does."""
        google.routes[("GET", MAIL)] = (200, {"messages": [{"id": i} for i, _, _ in reversed(emails)]})
        for message_id, seconds, payload in emails:
            google.routes[("GET", f"{MAIL}/{message_id}")] = (200, {"internalDate": str(seconds * 1000), "payload": payload, "snippet": "Snip &amp; more"})

    return clock, arrive


def _b64(words):
    return base64.urlsafe_b64encode(words.encode()).decode().rstrip("=")


def _mail(subject, body="Hello", mime="text/plain"):
    headers = [{"name": "From", "value": "Ali <ali@example.com>"}, {"name": "Subject", "value": subject}]
    return {"mimeType": "multipart/mixed", "headers": headers, "parts": [{"mimeType": mime, "body": {"data": _b64(body)}}]}


def _check_mail(since):
    return check_trigger("gmail", "new_email", {}, None, since, user_id=USER)


def test_gmail_first_check_reads_nothing(google, inbox):
    out = _check_mail({})
    assert out["items"] == [] and out["since"] and google == []


def test_gmail_gives_each_new_email_once_oldest_first(google, inbox):
    clock, arrive = inbox
    since = _check_mail({})["since"]
    arrive(("a", 1_000_010, _mail("First")), ("b", 1_000_020, _mail("Second")))
    clock["now"] += 300
    out = _check_mail(since)
    assert [i["subject"] for i in out["items"]] == ["First", "Second"]
    assert out["items"][0] == {"from": "Ali <ali@example.com>", "subject": "First", "body": "Hello"}
    clock["now"] += 300
    assert _check_mail(out["since"])["items"] == []


def test_gmail_skips_emails_from_before_it_was_switched_on(inbox):
    clock, arrive = inbox
    since = _check_mail({})["since"]
    arrive(("old", 999_999, _mail("Old")))
    assert _check_mail(since)["items"] == []


def test_gmail_leaves_the_overflow_for_the_next_check(inbox, monkeypatch):
    clock, arrive = inbox
    monkeypatch.setattr(gmail, "MAX_NEW", 1)
    since = _check_mail({})["since"]
    arrive(("a", 1_000_010, _mail("First")), ("b", 1_000_020, _mail("Second")))
    first = _check_mail(since)
    second = _check_mail(first["since"])
    assert [i["subject"] for i in first["items"] + second["items"]] == ["First", "Second"]


def test_gmail_reads_html_and_encoded_subjects(inbox):
    clock, arrive = inbox
    since = _check_mail({})["since"]
    page = "<style>p{}</style><p>Fee is &pound;5</p><p>Thanks</p>"
    arrive(("a", 1_000_010, _mail("=?utf-8?B?" + base64.b64encode("Café".encode()).decode() + "?=", page, "text/html")))
    [item] = _check_mail(since)["items"]
    assert item["subject"] == "Café" and item["body"] == "Fee is £5\nThanks"


# ---------------------------------------------------------------- Google Sheets


def _check_sheet(google, rows, since):
    google.routes[("GET", SHEET)] = (200, {"values": rows})
    return check_trigger("google_sheets", "new_row", {"spreadsheet": "s1", "sheet": "Log"}, None, since, user_id=USER)


def test_sheets_starts_from_the_rows_already_there(google):
    first = _check_sheet(google, [["Name"], ["Ali"]], {})
    assert first == {"items": [], "since": {"rows": 2}}
    out = _check_sheet(google, [["Name"], ["Ali"], ["Sara", "42"], []], first["since"])
    assert out["items"] == [{"row_text": "Sara, 42", "row": ["Sara", "42"], "row_number": 3}]


def test_sheets_deleting_rows_does_not_fire(google):
    out = _check_sheet(google, [["Name"]], {"rows": 5})
    assert out == {"items": [], "since": {"rows": 1}}
    assert len(_check_sheet(google, [["Name"], ["New"]], out["since"])["items"]) == 1


def test_an_empty_sheet_counts_its_first_row(google):
    first = _check_sheet(google, [], {})
    assert len(_check_sheet(google, [["Ali"]], first["since"])["items"]) == 1


# ---------------------------------------------------------------- Google Calendar


@pytest.fixture
def events(google, monkeypatch):
    clock = {"now": NOW}
    monkeypatch.setattr(calendar, "_now", lambda: clock["now"])

    def check(since, *found):
        google.routes[("GET", EVENTS)] = (200, {"items": list(found)})
        config = {"calendar": "me@example.com", "minutes_before": 15}
        return check_trigger("google_calendar", "event_starts_soon", config, None, since, user_id=USER)

    return clock, check


def _event(event_id, minutes, title="Viva"):
    return {"id": event_id, "summary": title, "start": {"dateTime": (NOW + timedelta(minutes=minutes)).isoformat()}}


def test_calendar_reports_an_event_once(google, events):
    clock, check = events
    since = check({})["since"]
    clock["now"] += timedelta(minutes=5)
    out = check(since, _event("e1", 18))
    assert [i["title"] for i in out["items"]] == ["Viva"]
    assert google[-1].url.params["timeMax"] == "2026-12-24T09:20:00+00:00"
    clock["now"] += timedelta(minutes=5)
    assert check(out["since"], _event("e1", 18))["items"] == []


def test_calendar_still_reports_an_event_that_began_between_checks(events):
    clock, check = events
    since = check({})["since"]
    clock["now"] += timedelta(minutes=5)
    assert len(check(since, _event("quick", 3))["items"]) == 1


def test_calendar_reports_a_moved_event_again_and_skips_all_day_ones(events):
    clock, check = events
    since = check({}, _event("e1", 10))["since"]
    out = check(since, _event("e1", 12), {"id": "day", "summary": "Holiday", "start": {"date": "2026-12-24"}})
    assert len(out["items"]) == 1


def test_calendar_list_puts_the_main_calendar_first(google):
    google.routes[("GET", "www.googleapis.com/calendar/v3/users/me/calendarList")] = (
        200,
        {"items": [{"id": "team", "summary": "A team"}, {"id": "me@example.com", "summary": "Me", "primary": True}]},
    )
    assert [c["value"] for c in list_options("google_calendar.calendars", user_id=USER)] == ["me@example.com", "team"]