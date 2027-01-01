"""Trello and GitHub on the user's own account, Trello's sign-in, and the Notion new-page start. All faked."""

import json
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.services.connectors import (
    ConnectorError,
    check_trigger,
    list_options,
    run_action,
    signin,
)
from tests.fake_apps import OTHER_USER, USER, install

TRELLO = "api.trello.com/1"
GH = "api.github.com"


@pytest.fixture
def world(monkeypatch):
    w = install(monkeypatch)
    monkeypatch.setattr(signin.creds, "TRELLO_API_KEY", "trello-key")
    return w


@pytest.fixture
def trello(world):
    world.connect("trello", token="trello-token")
    return world.web


@pytest.fixture
def github(world):
    world.connect("github", token="gho_user1")
    return world.web


# ---------------------------------------------------------------- Trello


def test_create_card_with_the_users_token_in_a_header(trello):
    trello.routes[("POST", f"{TRELLO}/cards")] = (200, {"id": "c1", "name": "Ticket 42", "shortUrl": "https://trello.com/c/AbC123"})
    out = run_action("trello", "create_card", {"list": "L1", "name": "Ticket  42", "description": "Printer jam", "due": "2026-12-28T09:30"}, None, user_id=USER)
    assert out == {"url": "https://trello.com/c/AbC123", "card_id": "c1", "name": "Ticket 42"}
    req = trello[-1]
    assert req.headers["Authorization"] == 'OAuth oauth_consumer_key="trello-key", oauth_token="trello-token"'
    assert "token" not in req.url.query.decode()
    assert dict(req.url.params) == {"idList": "L1", "name": "Ticket 42", "pos": "bottom", "desc": "Printer jam", "due": "2026-12-28T09:30:00"}


def test_move_card_takes_a_card_link(trello):
    trello.routes[("PUT", f"{TRELLO}/cards/AbC123")] = (200, {"id": "c1", "shortUrl": "https://trello.com/c/AbC123"})
    out = run_action("trello", "move_card", {"card": "https://trello.com/c/AbC123/42-ticket", "list": "L2"}, None, user_id=USER)
    assert out["card_id"] == "c1"
    assert trello[-1].url.params["idList"] == "L2"


def test_lists_come_from_every_open_board_in_one_request(trello):
    trello.routes[("GET", f"{TRELLO}/members/me/boards")] = (
        200,
        [{"name": "IT Helpdesk", "lists": [{"id": "L2", "name": "Done"}, {"id": "L1", "name": "To do"}]}, {"name": "CS Lab", "lists": [{"id": "L3", "name": "Bookings"}]}],
    )
    assert list_options("trello.lists", user_id=USER) == [
        {"value": "L3", "label": "CS Lab › Bookings"},
        {"value": "L2", "label": "IT Helpdesk › Done"},
        {"value": "L1", "label": "IT Helpdesk › To do"},
    ]
    assert len(trello) == 1


@pytest.mark.parametrize(("status", "category"), [(401, "auth"), (404, "not_found"), (400, "invalid_input"), (429, "rate_limit")])
def test_trello_errors(trello, status, category):
    trello.routes[("POST", f"{TRELLO}/cards")] = lambda request: httpx.Response(status, text="invalid value")
    with pytest.raises(ConnectorError) as err:
        run_action("trello", "create_card", {"list": "L1", "name": "x"}, None, user_id=USER)
    assert err.value.category == category


def test_trello_sign_in_link_returns_to_the_front_end(world, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "FRONTEND_URL", "https://droplet.test")
    params = {k: v[0] for k, v in parse_qs(urlparse(signin.start("trello", USER)).query).items()}
    assert params["key"] == "trello-key" and params["response_type"] == "token" and params["callback_method"] == "fragment"
    back = urlparse(params["return_url"])
    assert f"{back.scheme}://{back.netloc}{back.path}" == "https://droplet.test/apps/trello"
    assert signin.read_state("trello", parse_qs(back.query)["state"][0])["u"] == USER


@pytest.fixture
def api(world):
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(user_id=USER, email="me@example.com", token="t")
    yield TestClient(app)
    app.dependency_overrides.clear()


def _state(user=USER):
    url = signin.start("trello", user)
    back = urlparse(parse_qs(urlparse(url).query)["return_url"][0])
    return parse_qs(back.query)["state"][0]


def test_trello_token_route_checks_the_token_and_saves_it(api, world):
    world.web.routes[("GET", f"{TRELLO}/members/me")] = (200, {"id": "m1", "username": "ayesha", "fullName": "Ayesha Khan"})
    res = api.post("/api/connections/trello/token", json={"state": _state(), "token": "abc123def"})
    assert res.status_code == 200
    assert res.json()["account_label"] == "Ayesha Khan"
    assert res.json()["return_to"] == "/apps"
    [row] = world.store.rows
    assert row["provider"] == "trello" and row["encrypted_access_token"] != "abc123def"


def test_trello_token_from_another_users_sign_in_is_refused(api, world):
    res = api.post("/api/connections/trello/token", json={"state": _state(OTHER_USER), "token": "abc123def"})
    assert res.status_code == 400
    assert world.store.rows == []


def test_a_token_trello_rejects_is_not_saved(api, world):
    world.web.routes[("GET", f"{TRELLO}/members/me")] = (401, {})
    res = api.post("/api/connections/trello/token", json={"state": _state(), "token": "abc123def"})
    assert res.status_code == 400
    assert world.store.rows == []


def test_disconnecting_trello_deletes_the_token_there(api, world):
    conn = world.connect("trello", token="tok999")
    world.web.routes[("DELETE", f"{TRELLO}/tokens/tok999")] = (200, {})
    assert api.delete(f"/api/connections/{conn}").status_code == 200
    assert world.web[-1].method == "DELETE"


# ---------------------------------------------------------------- GitHub


def test_create_issue(github):
    github.routes[("POST", f"{GH}/repos/fyp/droplet/issues")] = (201, {"number": 7, "html_url": "https://github.com/fyp/droplet/issues/7", "title": "Bug"})
    out = run_action("github", "create_issue", {"repo": "fyp/droplet", "title": "Bug", "body": "Steps…", "labels": "bug, urgent"}, None, user_id=USER)
    assert out == {"url": "https://github.com/fyp/droplet/issues/7", "issue_number": 7, "title": "Bug"}
    assert json.loads(github[-1].content) == {"title": "Bug", "body": "Steps…", "labels": ["bug", "urgent"]}
    assert github[-1].headers["Authorization"] == "Bearer gho_user1"
    assert github[-1].headers["X-GitHub-Api-Version"] == "2022-11-28"


@pytest.mark.parametrize("number", ["7", "#7", "https://github.com/fyp/droplet/issues/7"])
def test_comment_on_issue_takes_a_number_or_link(github, number):
    github.routes[("POST", f"{GH}/repos/fyp/droplet/issues/7/comments")] = (201, {"id": 99, "html_url": "u"})
    assert run_action("github", "comment_on_issue", {"repo": "fyp/droplet", "issue_number": number, "comment": "On it"}, None, user_id=USER)["comment_id"] == "99"


def test_a_repo_that_isnt_owner_slash_name_is_refused(github):
    with pytest.raises(ConnectorError) as err:
        run_action("github", "create_issue", {"repo": "../../user", "title": "x"}, None, user_id=USER)
    assert err.value.category == "invalid_input"
    assert github == []


def test_issues_switched_off(github):
    github.routes[("POST", f"{GH}/repos/fyp/droplet/issues")] = (410, {"message": "Issues are disabled for this repo"})
    with pytest.raises(ConnectorError, match="switched off"):
        run_action("github", "create_issue", {"repo": "fyp/droplet", "title": "x"}, None, user_id=USER)


def test_new_issue_start_skips_pull_requests_and_old_issues(github):
    route = ("GET", f"{GH}/repos/fyp/droplet/issues")
    github.routes[route] = (200, [{"number": 5, "title": "Old"}])
    first = check_trigger("github", "new_issue", {"repo": "fyp/droplet"}, None, {}, user_id=USER)
    assert first == {"items": [], "since": {"last": 5}}
    github.routes[route] = (
        200,
        [
            {"number": 8, "title": "Crash", "body": "It broke", "user": {"login": "sara"}, "html_url": "u8"},
            {"number": 7, "title": "A PR", "pull_request": {}},
            {"number": 6, "title": "Typo", "body": None, "user": {"login": "ali"}, "html_url": "u6"},
            {"number": 5, "title": "Old"},
        ],
    )
    second = check_trigger("github", "new_issue", {"repo": "fyp/droplet"}, None, first["since"], user_id=USER)
    assert [i["issue_number"] for i in second["items"]] == [6, 8]
    assert second["items"][0] == {"title": "Typo", "body": "", "author": "ali", "url": "u6", "issue_number": 6}
    assert second["since"] == {"last": 8}


def test_repo_list_skips_archived(github):
    github.routes[("GET", f"{GH}/user/repos")] = (
        200,
        [{"full_name": "fyp/droplet", "private": True}, {"full_name": "fyp/old", "archived": True}, {"full_name": "ali/notes"}],
    )
    assert list_options("github.repos", user_id=USER) == [
        {"value": "fyp/droplet", "label": "fyp/droplet (private)"},
        {"value": "ali/notes", "label": "ali/notes"},
    ]


# ---------------------------------------------------------------- Notion new page start


def test_notion_new_page_start(world):
    world.connect("notion", token="ntn-1")
    route = ("POST", "api.notion.com/v1/data_sources/ds1/query")

    def page(pid, title, created="2026-12-26T08:00:00Z"):
        return {"id": pid, "url": f"https://notion.so/{pid}", "created_time": created, "created_by": {"name": "Sara"}, "properties": {"Name": {"type": "title", "title": [{"plain_text": title}]}}}

    world.web.routes[route] = (200, {"results": [page("p1", "Old row")]})
    first = check_trigger("notion", "new_database_page", {"database": "ds1"}, None, {}, user_id=USER)
    assert first == {"items": [], "since": {"seen": ["p1"]}}
    world.web.routes[route] = (200, {"results": [page("p3", "Newest"), page("p2", "New"), page("p1", "Old row")]})
    second = check_trigger("notion", "new_database_page", {"database": "ds1"}, None, first["since"], user_id=USER)
    assert [i["title"] for i in second["items"]] == ["New", "Newest"]
    assert second["items"][0]["created_by"] == "Sara"
    assert json.loads(world.web[-1].content)["sorts"] == [{"timestamp": "created_time", "direction": "descending"}]


# ---------------------------------------------------------------- registry


def test_event_starts_need_no_check_function():
    from types import SimpleNamespace

    from app.services.connectors.registry import _check, get_app

    slack = get_app("slack")
    assert next(t for t in slack.triggers if t.name == "new_channel_message").available
    _check(
        slack,
        SimpleNamespace(send_channel_message=lambda c, x: {}, send_direct_message=lambda c, x: {}, list_channels=lambda c: [], list_users=lambda c: []),
    )