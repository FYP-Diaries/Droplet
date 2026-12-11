"""Slack connector, connector registry and error catalogue. Slack itself is faked."""

import httpx 
import pytest

from app.core.config import settings
from app.services import connectors
from app.services.connectors import (
    ConnectorError,
    connector_ready,
    list_options,
    run_action,
)
from app.services.connectors import slack as slack_mod
from app.services.engine_contract import ERROR_CATEGORIES_EXPECTED
from app.services.error_catalogue import CATEGORIES, explain


class FakeSlack(list):
    reply = None


@pytest.fixture
def slack(monkeypatch):
    """Route Slack calls to a fake. Set calls.reply = (status, json) or a function(request)."""
    calls = FakeSlack()

    def handler(request: httpx.Request):
        calls.append(request)
        reply = calls.reply
        if callable(reply):
            return reply(request)
        status, body = reply
        return httpx.Response(status, json=body)

    real_client = httpx.Client
    monkeypatch.setattr(slack_mod.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(settings, "SLACK_BOT_TOKEN", "xoxb-test")
    return calls


def test_send_channel_message_posts_and_returns_outputs(slack):
    slack.reply = (200, {"ok": True, "channel": "C1", "ts": "1700.01"})
    out = run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hello"}, None)
    assert out == {"channel_id": "C1", "message_id": "1700.01"}
    req = slack[0]
    assert req.url.path == "/api/chat.postMessage"
    assert req.headers["Authorization"] == "Bearer xoxb-test"
    assert b'"text":"Hello"' in req.content


@pytest.mark.parametrize(
    "error, category",
    [("not_in_channel", "permission"), ("channel_not_found", "not_found"), ("invalid_auth", "auth"), ("weird_new_code", "unknown")],
)
def test_slack_errors_map_to_categories(slack, error, category):
    slack.reply = (200, {"ok": False, "error": error})
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None)
    assert exc.value.category == category


def test_http_failures_map_to_categories(slack):
    slack.reply = (429, {})
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None)
    assert exc.value.category == "rate_limit"

    slack.reply = (503, {})
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None)
    assert exc.value.category == "app_server"

    def boom(request):
        raise httpx.ConnectError("down")

    slack.reply = boom
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None)
    assert exc.value.category == "network"


def test_empty_message_is_refused_before_calling_slack(slack):
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "  "}, None)
    assert exc.value.category == "invalid_input"
    assert slack == []


def test_missing_token_is_an_auth_error_and_not_ready(monkeypatch):
    monkeypatch.setattr(settings, "SLACK_BOT_TOKEN", "")
    assert connector_ready("slack") is False
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None)
    assert exc.value.category == "auth"


def test_ready_and_unknown_apps(slack):
    assert connector_ready("slack") is True
    assert connector_ready("notion") is False
    with pytest.raises(ConnectorError):
        run_action("notion", "create_page", {}, None)
    with pytest.raises(ConnectorError):
        run_action("slack", "send_direct_message", {}, None)


def test_unexpected_bug_becomes_unknown(monkeypatch):
    def broken(config, connection_id):
        raise KeyError("x")

    monkeypatch.setitem(connectors.CONNECTORS["slack"].actions, "send_channel_message", broken)
    with pytest.raises(ConnectorError) as exc:
        run_action("slack", "send_channel_message", {}, None)
    assert exc.value.category == "unknown"


def test_channel_options_follow_paging_and_sort(slack):
    pages = iter(
        [
            {"ok": True, "channels": [{"id": "C2", "name": "zeta", "is_member": True}], "response_metadata": {"next_cursor": "abc"}},
            {"ok": True, "channels": [{"id": "C1", "name": "alpha", "is_member": False}], "response_metadata": {"next_cursor": ""}},
        ]
    )
    slack.reply = lambda request: httpx.Response(200, json=next(pages))
    assert list_options("slack.channels") == [
        {"value": "C1", "label": "#alpha (Droplet not invited)"},
        {"value": "C2", "label": "#zeta"},
    ]
    assert slack[1].url.params["cursor"] == "abc"


def test_catalogue_matches_engine_categories():
    assert CATEGORIES == ERROR_CATEGORIES_EXPECTED
    assert explain("nonsense")["category"] == "unknown"
    assert all(explain(c)["title"] and explain(c)["what_to_do"] for c in CATEGORIES)