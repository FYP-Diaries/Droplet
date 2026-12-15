"""Slack direct messages and the Notion connector. Both apps are faked."""

import json

import httpx
import pytest

from app.core.config import settings
from app.services import connectors as connectors_mod
from app.services.connectors import (
    ConnectorError,
    connector_ready,
    list_options,
    run_action,
)
from app.services.connectors import notion as notion_mod
from app.services.connectors import slack as slack_mod


class Fake(list):
    """Records requests; `routes` maps (method, path) -> (status, json) or a function(request)."""

    def __init__(self):
        super().__init__()
        self.routes = {}

    def handle(self, request):
        self.append(request)
        reply = self.routes.get((request.method, request.url.path))
        if reply is None:
            return httpx.Response(404, json={"object": "error", "code": "object_not_found"})
        if callable(reply):
            return reply(request)
        status, body = reply
        return httpx.Response(status, json=body)


def _patch(monkeypatch, module, fake):
    real = httpx.Client
    monkeypatch.setattr(module.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake.handle), **kw))


@pytest.fixture
def slack(monkeypatch):
    fake = Fake()
    _patch(monkeypatch, slack_mod, fake)
    monkeypatch.setattr(settings, "SLACK_BOT_TOKEN", "xoxb-test")
    return fake


def _register_notion(monkeypatch):
    # Notion is switched off for the review; these tests turn it on just for themselves.
    monkeypatch.setitem(connectors_mod.CONNECTORS, "notion", notion_mod.NotionConnector())


@pytest.fixture
def notion(monkeypatch):
    fake = Fake()
    _patch(monkeypatch, notion_mod, fake)
    _register_notion(monkeypatch)
    monkeypatch.setattr(settings, "NOTION_API_KEY", "ntn-test")
    return fake


# ---------------------------------------------------------------- Slack DM


def test_direct_message_posts_to_the_user_id(slack):
    slack.routes[("POST", "/api/chat.postMessage")] = (200, {"ok": True, "channel": "D1", "ts": "9.9"})
    out = run_action("slack", "send_direct_message", {"user": "U42", "message": "Hi"}, None)
    assert out == {"message_id": "9.9"}
    assert json.loads(slack[0].content) == {"channel": "U42", "text": "Hi"}


def test_direct_message_to_missing_person_is_not_found(slack):
    slack.routes[("POST", "/api/chat.postMessage")] = (200, {"ok": False, "error": "channel_not_found"})
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_direct_message", {"user": "U42", "message": "Hi"}, None)
    assert exc.value.category == "not_found"
    assert "person" in exc.value.message


def test_people_list_skips_bots_and_deleted(slack):
    slack.routes[("GET", "/api/users.list")] = (
        200,
        {
            "ok": True,
            "members": [
                {"id": "U2", "name": "zara", "profile": {"real_name": "Zara Khan", "display_name": "zara"}},
                {"id": "U1", "name": "ali", "profile": {"real_name": "Ali", "display_name": ""}},
                {"id": "B1", "name": "bot", "is_bot": True, "profile": {}},
                {"id": "U3", "name": "gone", "deleted": True, "profile": {}},
                {"id": "USLACKBOT", "name": "slackbot", "profile": {}},
            ],
        },
    )
    assert list_options("slack.users") == [
        {"value": "U1", "label": "Ali (@ali)"},
        {"value": "U2", "label": "Zara Khan (@zara)"},
    ]


# ---------------------------------------------------------------- Notion


def test_add_row_finds_the_title_column_and_creates_the_page(notion):
    notion.routes[("GET", "/v1/data_sources/ds1")] = (
        200,
        {"object": "data_source", "properties": {"Status": {"type": "select"}, "Task": {"type": "title"}}},
    )
    notion.routes[("POST", "/v1/pages")] = (200, {"object": "page", "url": "https://notion.so/row"})
    out = run_action("notion", "add_database_row", {"database": "ds1", "title": "Buy milk"}, None)
    assert out == {"url": "https://notion.so/row"}
    sent = json.loads(notion[1].content)
    assert sent["parent"] == {"data_source_id": "ds1"}
    assert sent["properties"]["Task"]["title"][0]["text"]["content"] == "Buy milk"
    assert notion[1].headers["Notion-Version"] == notion_mod.NOTION_VERSION
    assert notion[1].headers["Authorization"] == "Bearer ntn-test"


def test_create_page_turns_lines_into_paragraphs(notion):
    notion.routes[("POST", "/v1/pages")] = (200, {"object": "page", "url": "https://notion.so/p"})
    run_action("notion", "create_page", {"parent_page": "p1", "title": "Notes", "content": "one\ntwo"}, None)
    sent = json.loads(notion[0].content)
    assert sent["parent"] == {"page_id": "p1"}
    texts = [b["paragraph"]["rich_text"][0]["text"]["content"] for b in sent["children"]]
    assert texts == ["one", "two"]


def test_long_text_is_split_into_2000_character_pieces(notion):
    notion.routes[("POST", "/v1/pages")] = (200, {"object": "page", "url": "u"})
    run_action("notion", "create_page", {"parent_page": "p1", "title": "T", "content": "x" * 4500}, None)
    pieces = json.loads(notion[0].content)["children"][0]["paragraph"]["rich_text"]
    assert [len(p["text"]["content"]) for p in pieces] == [2000, 2000, 500]


@pytest.mark.parametrize(
    "status, code, category",
    [(401, "unauthorized", "auth"), (404, "object_not_found", "not_found"), (400, "validation_error", "invalid_input"),
     (429, "rate_limited", "rate_limit"), (502, "bad_gateway", "app_server")],
)
def test_notion_errors_map_to_categories(notion, status, code, category):
    notion.routes[("POST", "/v1/pages")] = (status, {"object": "error", "code": code})
    with pytest.raises(ConnectorError) as exc:
        run_action("notion", "create_page", {"parent_page": "p1", "title": "T"}, None)
    assert exc.value.category == category


def test_database_and_page_lists(notion):
    def search(request):
        kind = json.loads(request.content)["filter"]["value"]
        if kind == "data_source":
            return httpx.Response(200, json={"results": [{"id": "ds2", "title": [{"plain_text": "Tasks"}]}], "has_more": False})
        return httpx.Response(
            200,
            json={
                "results": [
                    {"id": "p1", "parent": {"type": "workspace"}, "properties": {"title": {"type": "title", "title": [{"plain_text": "Home"}]}}},
                    {"id": "r1", "parent": {"type": "data_source_id"}, "properties": {"Name": {"type": "title", "title": [{"plain_text": "a row"}]}}},
                    {"id": "p2", "parent": {"type": "page_id"}, "in_trash": True, "properties": {}},
                ],
                "has_more": False,
            },
        )

    notion.routes[("POST", "/v1/search")] = search
    assert list_options("notion.databases") == [{"value": "ds2", "label": "Tasks"}]
    assert list_options("notion.pages") == [{"value": "p1", "label": "Home"}]


def test_notion_without_token_is_not_ready(monkeypatch):
    _register_notion(monkeypatch)
    monkeypatch.setattr(settings, "NOTION_API_KEY", "")
    assert connector_ready("notion") is False
    with pytest.raises(ConnectorError) as exc:
        run_action("notion", "create_page", {"parent_page": "p1", "title": "T"}, None)
    assert exc.value.category == "auth"

def test_notion_is_switched_off_for_the_review(monkeypatch):
    monkeypatch.setattr(settings, "NOTION_API_KEY", "ntn-real-key-in-env")
    assert "notion" not in connectors_mod.CONNECTORS
    assert connector_ready("notion") is False