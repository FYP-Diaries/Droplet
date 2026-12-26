"""Notion on the user's own Notion workspace. Notion is faked."""

import json

import httpx
import pytest

from app.services.connectors import (
    ConnectorError,
    connector_ready,
    list_options,
    run_action,
)
from app.services.connectors.notion.actions import NOTION_VERSION
from tests.fake_apps import USER, install


@pytest.fixture
def apps_world(monkeypatch):
    return install(monkeypatch)


@pytest.fixture
def notion(apps_world):
    apps_world.connect("notion", token="ntn-user-1", label="Ayesha's workspace")
    return apps_world.web


def test_add_row_finds_the_title_column_and_creates_the_page(notion):
    notion.routes[("GET", "api.notion.com/v1/data_sources/ds1")] = (
        200,
        {"object": "data_source", "properties": {"Status": {"type": "select"}, "Task": {"type": "title"}}},
    )
    notion.routes[("POST", "api.notion.com/v1/pages")] = (200, {"object": "page", "url": "https://notion.so/row"})
    out = run_action("notion", "add_database_row", {"database": "ds1", "title": "Buy milk"}, None, user_id=USER)
    assert out == {"url": "https://notion.so/row"}
    sent = json.loads(notion[1].content)
    assert sent["parent"] == {"data_source_id": "ds1"}
    assert sent["properties"]["Task"]["title"][0]["text"]["content"] == "Buy milk"
    assert notion[1].headers["Notion-Version"] == NOTION_VERSION
    assert notion[1].headers["Authorization"] == "Bearer ntn-user-1"


def test_create_page_turns_lines_into_paragraphs(notion):
    notion.routes[("POST", "api.notion.com/v1/pages")] = (200, {"object": "page", "url": "https://notion.so/p"})
    run_action("notion", "create_page", {"parent_page": "p1", "title": "Notes", "content": "one\ntwo"}, None, user_id=USER)
    sent = json.loads(notion[0].content)
    assert sent["parent"] == {"page_id": "p1"}
    texts = [b["paragraph"]["rich_text"][0]["text"]["content"] for b in sent["children"]]
    assert texts == ["one", "two"]


def test_long_text_is_split_into_2000_character_pieces(notion):
    notion.routes[("POST", "api.notion.com/v1/pages")] = (200, {"object": "page", "url": "u"})
    run_action("notion", "create_page", {"parent_page": "p1", "title": "T", "content": "x" * 4500}, None, user_id=USER)
    pieces = json.loads(notion[0].content)["children"][0]["paragraph"]["rich_text"]
    assert [len(p["text"]["content"]) for p in pieces] == [2000, 2000, 500]


@pytest.mark.parametrize(
    "status, code, category",
    [(401, "unauthorized", "auth"), (404, "object_not_found", "not_found"), (400, "validation_error", "invalid_input"),
     (429, "rate_limited", "rate_limit"), (502, "bad_gateway", "app_server")],
)
def test_notion_errors_map_to_categories(notion, status, code, category):
    notion.routes[("POST", "api.notion.com/v1/pages")] = (status, {"object": "error", "code": code})
    with pytest.raises(ConnectorError) as exc:
        run_action("notion", "create_page", {"parent_page": "p1", "title": "T"}, None, user_id=USER)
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

    notion.routes[("POST", "api.notion.com/v1/search")] = search
    assert list_options("notion.databases", user_id=USER) == [{"value": "ds2", "label": "Tasks"}]
    assert list_options("notion.pages", user_id=USER) == [{"value": "p1", "label": "Home"}]


def test_notion_without_an_account_is_not_ready(apps_world):
    assert connector_ready("notion", user_id=USER) is False
    with pytest.raises(ConnectorError) as exc:
        run_action("notion", "create_page", {"parent_page": "p1", "title": "T"}, None, user_id=USER)
    assert exc.value.category == "auth"