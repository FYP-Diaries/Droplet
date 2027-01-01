"""Department portals: the event address Droplet gives a custom app, and the
mock Demo University Portal used in the demo (portal/main.py)."""

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from app.main import app
from app.services import connectors
from app.services.engine import app_triggers
from fastapi.testclient import TestClient

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2])
)  # the repo folder, for portal/
from portal import main as portal  # noqa: E402

TOKEN, SECRET, PROVIDER = "tok123", "s3cret", "custom_abc"


@pytest.fixture
def delivered(monkeypatch):
    """Fakes Fayzan's custom app connector and records what reaches the engine."""
    custom = ModuleType("app.services.connectors.custom")
    custom.find_by_event_token = lambda token: (
        {"custom_app_id": "abc"} if token == TOKEN else None
    )
    custom.event_secret_ok = lambda row, secret: secret == SECRET
    custom.provider_for = lambda row: PROVIDER
    monkeypatch.setitem(sys.modules, "app.services.connectors.custom", custom)
    # Once the real module is imported, the package holds it as an attribute too.
    monkeypatch.setattr(connectors, "custom", custom, raising=False)
    events = [SimpleNamespace(name="ticket_created")]
    monkeypatch.setattr(
        connectors,
        "get_app",
        lambda p: SimpleNamespace(triggers=events) if p == PROVIDER else None,
    )
    calls = []
    monkeypatch.setattr(
        app_triggers, "deliver_event", lambda *a, **k: calls.append((a, k)) or 1
    )
    return calls


def post(body, secret=SECRET, token=TOKEN):
    return TestClient(app).post(
        f"/api/events/{token}", json=body, headers={"X-Droplet-Secret": secret}
    )


def test_a_portal_event_reaches_the_workflows_watching_it(delivered):
    r = post(
        {
            "event": "ticket_created",
            "id": "ticket-7",
            "data": {"title": "Projector broken"},
        }
    )
    assert r.status_code == 200
    [(args, kwargs)] = delivered
    assert args == (PROVIDER, "ticket_created", {"title": "Projector broken"})
    assert kwargs["event_id"] == "ticket-7" and kwargs["matches"]({}) is True


def test_without_an_id_the_same_body_counts_as_the_same_event(delivered):
    body = {"event": "ticket_created", "data": {"title": "x"}}
    post(body)
    post(body)
    assert delivered[0][1]["event_id"] == delivered[1][1]["event_id"]


@pytest.mark.parametrize(
    "token,secret", [("nope", SECRET), (TOKEN, "wrong"), (TOKEN, "")]
)
def test_a_wrong_address_or_secret_is_refused_the_same_way(delivered, token, secret):
    r = post({"event": "ticket_created", "data": {}}, secret=secret, token=token)
    assert (
        r.status_code == 401
        and r.json()["detail"] == "Unknown address or wrong secret."
    )
    assert delivered == []


@pytest.mark.parametrize(
    "body,code",
    [
        ({"data": {}}, 400),
        ({"event": "ticket_created", "data": []}, 400),
        ({"event": "no_such", "data": {}}, 404),
    ],
)
def test_bad_events_say_what_is_wrong(delivered, body, code):
    assert post(body).status_code == code and delivered == []


def test_a_huge_event_is_refused(delivered):
    big = {"event": "ticket_created", "data": {"description": "x" * 60_000}}
    assert post(big).status_code == 413 and delivered == []


def test_a_body_that_says_it_is_huge_is_refused_before_it_is_read(delivered):
    r = TestClient(app).post(
        f"/api/events/{TOKEN}",
        content=b"{}",
        headers={"X-Droplet-Secret": SECRET, "Content-Length": "9999999"},
    )
    assert r.status_code == 413 and delivered == []


def test_before_custom_apps_exist_the_address_says_so(monkeypatch):
    monkeypatch.setitem(sys.modules, "app.services.connectors.custom", None)
    monkeypatch.delattr(connectors, "custom", raising=False)
    assert post({"event": "x", "data": {}}).status_code == 503


def test_slack_still_has_its_own_address(delivered, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "SLACK_SIGNING_SECRET", "")
    assert TestClient(app).post("/api/events/slack", json={}).status_code == 503


# ----------------------------------------------------------------- The mock portal


@pytest.fixture
def web(monkeypatch):
    monkeypatch.delenv("DROPLET_EVENT_URL", raising=False)
    portal.store.reset()
    portal.sent.clear()
    return TestClient(portal.app)


KEY = {"X-API-Key": portal.API_KEY}


def test_every_action_can_be_imported_by_droplet(web):
    spec = web.get("/openapi.json").json()
    ops = [op for path in spec["paths"].values() for op in path.values()]
    names = {op["operationId"] for op in ops}
    assert names == {
        "listTickets",
        "createTicket",
        "updateTicket",
        "listCourses",
        "listAssignments",
        "createAssignment",
        "listEvents",
        "createEvent",
    }
    assert all(op.get("summary") for op in ops)
    assert not any(p.startswith(("/oauth", "/demo")) for p in spec["paths"])


def test_the_portal_needs_a_key_or_token(web):
    assert web.get("/it/tickets").status_code == 401
    assert web.get("/it/tickets", headers={"X-API-Key": "wrong"}).status_code == 401
    assert len(web.get("/it/tickets", headers=KEY).json()) == 2


def test_oauth_code_then_token_then_refresh(web):
    page = web.get(
        "/oauth/authorize",
        params={
            "client_id": portal.CLIENT_ID,
            "redirect_uri": "https://droplet.test/cb",
            "state": "xyz",
        },
    )
    assert page.status_code == 200 and "Allow" in page.text
    back = web.post(
        "/oauth/authorize",
        data={"redirect_uri": "https://droplet.test/cb", "state": "xyz"},
        follow_redirects=False,
    )
    code = back.headers["location"].split("code=")[1].split("&")[0]
    assert "state=xyz" in back.headers["location"]
    client = {"client_id": portal.CLIENT_ID, "client_secret": portal.CLIENT_SECRET}
    tokens = web.post(
        "/oauth/token",
        data={"grant_type": "authorization_code", "code": code, **client},
    ).json()
    bearer = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert web.get("/cs/courses", headers=bearer).status_code == 200
    # A code works once.
    assert (
        web.post(
            "/oauth/token",
            data={"grant_type": "authorization_code", "code": code, **client},
        ).status_code
        == 400
    )
    again = web.post(
        "/oauth/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": tokens["refresh_token"],
            **client,
        },
    )
    assert (
        again.status_code == 200
        and again.json()["access_token"] != tokens["access_token"]
    )


def test_new_things_tell_droplet(web):
    web.post(
        "/it/tickets",
        headers=KEY,
        json={
            "title": "Wi-Fi down in block C",
            "requester_email": "a@uni.edu.pk",
            "priority": "urgent",
        },
    )
    web.post(
        "/cs/assignments",
        headers=KEY,
        json={"course_code": "CSC102", "title": "Loops quiz", "due_date": "2027-01-10"},
    )
    web.post(
        "/humanities/events",
        headers=KEY,
        json={
            "title": "Film club",
            "speaker": "Dr. Ali",
            "venue": "Hall B",
            "starts_at": "2027-01-12T15:00",
        },
    )
    assert [e["event"] for e in portal.sent] == [
        "ticket_created",
        "assignment_created",
        "seminar_announced",
    ]
    assert portal.sent[0]["data"]["priority"] == "urgent"
    assert portal.sent[1]["data"]["course_name"] == "Programming Fundamentals"


def test_assignments_due_soon_and_ticket_updates(web):
    soon = web.get("/cs/assignments", headers=KEY, params={"due_within_days": 3}).json()
    assert [a["title"] for a in soon] == ["Linked list lab"]
    ticket = web.get("/it/tickets", headers=KEY).json()[0]
    done = web.patch(
        f"/it/tickets/{ticket['id']}",
        headers=KEY,
        json={"status": "resolved", "assignee": "IT desk"},
    ).json()
    assert done["status"] == "resolved" and done["assignee"] == "IT desk"
    assert (
        web.post(
            "/cs/assignments",
            headers=KEY,
            json={"course_code": "XX1", "title": "t", "due_date": "2027-01-01"},
        ).status_code
        == 404
    )