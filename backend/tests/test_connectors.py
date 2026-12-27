"""The connector framework (registry, manifests, per-user accounts) and Slack. Slack is faked."""

import json

import httpx
import pytest

from app.services.connectors import (
    ConnectorError,
    connector_ready,
    list_options,
    run_action,
    signin,
)
from app.services.connectors.registry import apps, get_app, is_live
from app.services.error_catalogue import CATEGORIES, ERROR_CATEGORIES_EXPECTED, explain
from app.services.node_catalogue import ALL_NODE_TYPES, NODE_TYPES_BY_ID
from tests.fake_apps import OTHER_USER, USER, install


@pytest.fixture
def apps_world(monkeypatch):
    return install(monkeypatch)

POST = ("POST", "slack.com/api/chat.postMessage")


@pytest.fixture
def slack(apps_world):
    apps_world.connect("slack", token="xoxb-user-1", label="Acme")
    return apps_world.web


def ok(**body):
    return (200, {"ok": True, **body})


# ---------------------------------------------------------------- registry and manifests


def test_every_app_folder_loads_and_matches_its_manifest():
    found = apps()
    assert {"slack", "notion", "google_drive", "google_sheets", "gmail", "google_calendar", "discord", "microsoft_teams", "google_docs", "google_classroom", "trello", "github"} <= set(found)
    for app_id, manifest in found.items():
        assert manifest.id == app_id
        assert manifest.sign_in.provider in signin.PROVIDERS or manifest.sign_in.provider == "none"


def test_app_steps_reach_the_catalogue_with_account_and_retry_fields():
    step = NODE_TYPES_BY_ID["action.slack.send_channel_message"]
    keys = [f.key for f in step.fields]
    assert keys[0] == "connection_id"
    assert {"channel", "message", "retry_enabled", "on_failure"} <= set(keys)
    assert step.group == "Slack" and step.available and step.supports_retry
    assert NODE_TYPES_BY_ID["trigger.gmail.new_email"].node_type == "trigger"


def test_every_dropdown_points_at_a_picker_its_app_declares():
    for step in ALL_NODE_TYPES:
        for f in step.fields:
            if f.options_source:
                app_id, _, picker = f.options_source.partition(".")
                assert picker in {p.name for p in get_app(app_id).pickers}, f.options_source


def test_every_live_app_has_a_help_page():
    from pathlib import Path

    pages = Path(__file__).resolve().parents[1] / "app" / "kb" / "apps"
    assert [m.id for m in apps().values() if is_live(m) and not (pages / f"{m.id}.md").exists()] == []


def test_only_apps_with_a_step_switched_on_are_live():
    assert is_live(get_app("slack"))
    slack = get_app("slack")
    actions_off = [a.model_copy(update={"available": False}) for a in slack.actions]
    triggers_off = [t.model_copy(update={"available": False}) for t in slack.triggers]
    assert not is_live(slack.model_copy(update={"actions": actions_off, "triggers": triggers_off}))


def test_a_folder_missing_a_function_fails_at_start_up():
    from types import SimpleNamespace

    from app.services.connectors.registry import ManifestError, _check

    with pytest.raises(ManifestError, match="send_channel_message"):
        _check(get_app("slack"), SimpleNamespace(send_direct_message=lambda c, x: {}, list_channels=lambda c: [], list_users=lambda c: []))


# ---------------------------------------------------------------- whose account is used


def test_send_channel_message_uses_the_owners_token(slack):
    slack.routes[POST] = ok(channel="C1", ts="1700.01")
    out = run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hello"}, None, user_id=USER)
    assert out == {"channel_id": "C1", "message_id": "1700.01"}
    req = slack[0]
    assert req.headers["Authorization"] == "Bearer xoxb-user-1"
    assert json.loads(req.content) == {"channel": "C1", "text": "Hello"}


def test_a_chosen_account_is_used_over_the_default(apps_world):
    apps_world.connect("slack", token="xoxb-first", account="T1")
    second = apps_world.connect("slack", token="xoxb-second", account="T2")
    apps_world.web.routes[POST] = ok(channel="C1", ts="1")
    run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, second, user_id=USER)
    assert apps_world.web[0].headers["Authorization"] == "Bearer xoxb-second"


def test_another_users_account_cannot_be_used(apps_world):
    theirs = apps_world.connect("slack", user_id=OTHER_USER, token="xoxb-theirs")
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, theirs, user_id=USER)
    assert err.value.category == "auth"
    assert apps_world.web == []


def test_without_an_account_the_user_is_told_to_connect(apps_world):
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None, user_id=USER)
    assert err.value.category == "auth"
    assert "Connect Slack" in err.value.message


def test_ready_follows_the_users_accounts(apps_world):
    assert connector_ready("slack", user_id=USER) is False
    apps_world.connect("slack")
    assert connector_ready("slack", user_id=USER) is True
    assert connector_ready("slack", user_id=OTHER_USER) is False
    assert connector_ready("no_such_app", user_id=USER) is False


def test_one_google_account_serves_every_google_app(apps_world):
    apps_world.connect("google")
    assert connector_ready("google_sheets", user_id=USER)
    assert connector_ready("google_drive", user_id=USER)


def test_an_expired_account_is_not_ready(apps_world):
    conn = apps_world.connect("slack")
    apps_world.store.update(conn, {"status": "expired"})
    assert connector_ready("slack", user_id=USER) is False
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C", "message": "m"}, None, user_id=USER)
    assert "expired" in err.value.message


def test_a_step_that_is_not_switched_on_is_refused(apps_world):
    apps_world.connect("google")
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "share_file", {"email": "a@b.c"}, None, user_id=USER)
    assert err.value.category == "unknown"
    assert apps_world.web == []


def test_unexpected_bug_becomes_unknown(slack, monkeypatch):
    from app.services.connectors.slack import actions

    def boom(config, conn):
        raise KeyError("oops")

    monkeypatch.setattr(actions, "send_channel_message", boom)
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C", "message": "m"}, None, user_id=USER)
    assert err.value.category == "unknown"


# ---------------------------------------------------------------- Slack


@pytest.mark.parametrize(
    "error, category",
    [("not_in_channel", "permission"), ("channel_not_found", "not_found"), ("invalid_auth", "auth"), ("weird_new_code", "unknown")],
)
def test_slack_errors_map_to_categories(slack, error, category):
    slack.routes[POST] = (200, {"ok": False, "error": error})
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None, user_id=USER)
    assert err.value.category == category


@pytest.mark.parametrize("status, category", [(429, "rate_limit"), (500, "app_server"), (503, "app_server")])
def test_http_failures_map_to_categories(slack, status, category):
    slack.routes[POST] = (status, {})
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None, user_id=USER)
    assert err.value.category == category


def test_timeout_is_its_own_category(slack):
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    slack.routes[POST] = slow
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "Hi"}, None, user_id=USER)
    assert err.value.category == "timeout"


def test_empty_message_is_refused_before_calling_slack(slack):
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_channel_message", {"channel": "C1", "message": "  "}, None, user_id=USER)
    assert err.value.category == "invalid_input"
    assert slack == []


def test_direct_message_posts_to_the_user_id(slack):
    slack.routes[POST] = ok(channel="D1", ts="9.9")
    out = run_action("slack", "send_direct_message", {"user": "U7", "message": "Hey"}, None, user_id=USER)
    assert out == {"message_id": "9.9"}
    assert json.loads(slack[0].content)["channel"] == "U7"


def test_direct_message_to_missing_person_is_not_found(slack):
    slack.routes[POST] = (200, {"ok": False, "error": "channel_not_found"})
    with pytest.raises(ConnectorError) as err:
        run_action("slack", "send_direct_message", {"user": "U7", "message": "Hey"}, None, user_id=USER)
    assert err.value.category == "not_found"
    assert "left the workspace" in err.value.message


def test_channel_options_follow_paging_and_sort(slack):
    pages = iter(
        [
            ok(channels=[{"id": "C2", "name": "random", "is_member": True}], response_metadata={"next_cursor": "abc"}),
            ok(channels=[{"id": "C1", "name": "general", "is_member": False}], response_metadata={"next_cursor": ""}),
        ]
    )
    slack.routes[("GET", "slack.com/api/conversations.list")] = lambda request: httpx.Response(200, json=next(pages)[1])
    options = list_options("slack.channels", user_id=USER)
    assert options == [
        {"value": "C1", "label": "#general (Droplet not invited)"},
        {"value": "C2", "label": "#random"},
    ]
    assert slack[1].url.params["cursor"] == "abc"


def test_people_list_skips_bots_and_deleted(slack):
    slack.routes[("GET", "slack.com/api/users.list")] = ok(
        members=[
            {"id": "U2", "name": "zara", "profile": {"real_name": "Zara Khan", "display_name": "zara"}},
            {"id": "U1", "name": "ali", "profile": {"real_name": "Ali", "display_name": ""}},
            {"id": "B1", "name": "bot", "is_bot": True, "profile": {}},
            {"id": "U3", "name": "gone", "deleted": True, "profile": {}},
            {"id": "USLACKBOT", "name": "slackbot", "profile": {}},
        ]
    )
    assert list_options("slack.users", user_id=USER) == [
        {"value": "U1", "label": "Ali (@ali)"},
        {"value": "U2", "label": "Zara Khan (@zara)"},
    ]


def test_unknown_list_is_not_found(slack):
    with pytest.raises(ConnectorError) as err:
        list_options("slack.emoji", user_id=USER)
    assert err.value.category == "not_found"


# ---------------------------------------------------------------- error catalogue


def test_catalogue_matches_engine_categories():
    assert set(CATEGORIES) == set(ERROR_CATEGORIES_EXPECTED)
    for category in CATEGORIES:
        info = explain(category)
        assert info["title"] and info["what_to_do"]
    assert explain("made_up")["category"] == "unknown"