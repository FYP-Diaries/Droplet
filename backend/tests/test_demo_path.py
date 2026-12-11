"""The 12 December demo path, end to end inside the backend:
template graph -> validation -> engine -> Slack connector (Slack faked) -> run result.

Catches contract slips between the engine (Ifra) and the connectors and node
catalogue (Fayzan): chip format, action names, error categories.
"""

import json

import httpx
import pytest

from app.api.templates import load_templates
from app.core.config import settings
from app.services.connectors import slack as slack_mod
from app.services.engine.actions import default_account_check, default_action_runner
from app.services.engine.runner import execute
from app.services.engine.validation import validate_workflow


class FakeSlack(list):
    reply = (200, {"ok": True, "channel": "C1", "ts": "1.2"})


@pytest.fixture
def slack(monkeypatch):
    calls = FakeSlack()

    def handler(request):
        calls.append(request)
        status, body = calls.reply
        return httpx.Response(status, json=body)

    real = httpx.Client
    monkeypatch.setattr(slack_mod.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(settings, "SLACK_BOT_TOKEN", "xoxb-test")
    return calls


def template_graph(template_id, channel="C1"):
    t = next(t for t in load_templates() if t["template_id"] == template_id)
    graph = json.loads(json.dumps(t["graph"]))
    for n in graph["nodes"]:
        if n.get("provider") == "slack":
            n["config"]["channel"] = channel
    return graph


def test_slack_template_runs_and_posts_resolved_message(slack):
    graph = template_graph("slack-message-with-time")
    check = validate_workflow(graph["nodes"], graph["edges"], account_ready=default_account_check())
    assert check["is_valid"], check["problems"]

    outcome = execute(graph, action_runner=default_action_runner())
    assert outcome["status"] == "success", outcome
    sent = json.loads(slack[0].content)
    assert sent["channel"] == "C1"
    assert sent["text"].startswith("Droplet run started at ")
    assert "chip" not in sent["text"]  # the chip was filled in, not sent raw


def test_slack_failure_reaches_the_run_with_a_catalogue_category(slack):
    slack.reply = (200, {"ok": False, "error": "not_in_channel"})
    graph = template_graph("slack-message-with-time")
    outcome = execute(graph, action_runner=default_action_runner())
    assert outcome["status"] == "failed"
    assert outcome["error_category"] == "permission"
    results = outcome["node_results"]
    failed = [r for r in (results if isinstance(results, list) else results.values()) if r["status"] == "failed"]
    assert failed and "not in that channel" in failed[0]["message"]


def test_slack_step_without_token_is_flagged_before_running(monkeypatch):
    monkeypatch.setattr(settings, "SLACK_BOT_TOKEN", "")
    graph = template_graph("slack-message-with-time")
    check = validate_workflow(graph["nodes"], graph["edges"], account_ready=default_account_check())
    assert not check["is_valid"]