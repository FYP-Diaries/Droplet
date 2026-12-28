"""The 12 December demo path, end to end inside the backend:
template graph -> validation -> engine -> Slack connector (Slack faked) -> run result.

Catches contract slips between the engine (Ifra) and the connectors and node
catalogue (Fayzan): chip format, action names, error categories.
"""

import json

import pytest

from app.api.templates import load_templates
from app.services.engine.actions import default_account_check, default_action_runner
from app.services.engine.runner import execute
from app.services.engine.validation import validate_workflow
from tests.fake_apps import install


@pytest.fixture
def apps_world(monkeypatch):
    return install(monkeypatch)

POST = ("POST", "slack.com/api/chat.postMessage")


@pytest.fixture
def slack(apps_world):
    """The workflow owner has connected Slack; Slack answers every post with ok."""
    apps_world.slack_connection = apps_world.connect("slack", token="xoxb-test")
    apps_world.web.routes[POST] = (200, {"ok": True, "channel": "C1", "ts": "1.2"})
    return apps_world


def template_graph(template_id, channel="C1", connection_id=None):
    t = next(t for t in load_templates() if t["template_id"] == template_id)
    graph = json.loads(json.dumps(t["graph"]))
    for n in graph["nodes"]:
        if n.get("provider") == "slack":
            n["config"]["channel"] = channel
            n["connection_id"] = connection_id  # the owner's account, until the engine passes user_id
    return graph


def test_slack_template_runs_and_posts_resolved_message(slack):
    graph = template_graph("slack-message-with-time", connection_id=slack.slack_connection)
    check = validate_workflow(graph["nodes"], graph["edges"], account_ready=default_account_check())
    assert check["is_valid"], check["problems"]

    outcome = execute(graph, action_runner=default_action_runner())
    assert outcome["status"] == "success", outcome
    sent = json.loads(slack.web[0].content)
    assert sent["channel"] == "C1"
    assert sent["text"].startswith("Droplet run started at ")
    assert "chip" not in sent["text"]  # the chip was filled in, not sent raw


def test_slack_failure_reaches_the_run_with_a_catalogue_category(slack):
    slack.web.routes[POST] = (200, {"ok": False, "error": "not_in_channel"})
    graph = template_graph("slack-message-with-time", connection_id=slack.slack_connection)
    outcome = execute(graph, action_runner=default_action_runner())
    assert outcome["status"] == "failed"
    assert outcome["error_category"] == "permission"
    results = outcome["node_results"]
    failed = [r for r in (results if isinstance(results, list) else results.values()) if r["status"] == "failed"]
    assert failed and "isn't in that channel" in failed[0]["message"]


def test_slack_step_without_an_account_is_flagged_before_running(apps_world):
    graph = template_graph("slack-message-with-time")
    check = validate_workflow(graph["nodes"], graph["edges"], account_ready=default_account_check())
    assert not check["is_valid"]