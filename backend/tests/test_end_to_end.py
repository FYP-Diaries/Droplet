"""The department demo, end to end through the backend's real parts:

    the portal posts an event -> /api/events/<event_token> checks its secret ->
    app_triggers finds the switched-on workflow -> run_service queues a run with
    what started it -> the worker runs the IT triage template -> Run history's row.

Only the outside world is faked: the database (in memory), the AI's answer, and
the apps the steps call. docs/portal-demo.md is the same path by hand.
"""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.templates import load_templates, with_portal
from app.main import app
from app.services.connectors import custom
from app.services.engine import app_triggers, run_service, schedules
from tests.test_run_queue import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the repo folder, for portal/
from portal import main as portal  # noqa: E402

USER = "u1"
WORKFLOW_ID = "w-triage"


class World:
    """Every table the path touches, in memory, plus what the steps did."""

    def __init__(self):
        self.tables = {name: [] for name in ("workflows", "nodes", "app_triggers", "schedules", "execution_logs")}
        self.tables["profiles"] = [{"user_id": USER, "timezone": "Asia/Karachi"}]
        self.calls, self.ai_answer = [], "urgent"

    def table(self, name):
        return Table(self.tables[name])

    def apps(self, provider, action, config, *rest):
        self.calls.append((provider, action, config))
        return {"ok": True}

    @property
    def runs(self):
        return self.tables["execution_logs"]


@pytest.fixture
def world(monkeypatch):
    w = World()
    for module in (app_triggers, run_service, schedules):
        monkeypatch.setattr(module, "_db", lambda: w)
    # The worker runs at once instead of in a thread, with the fake apps and AI.
    monkeypatch.setattr(
        schedules,
        "_start_worker",
        lambda wid: run_service.process_queue(wid, action_runner=w.apps, agent_runner=lambda *a: w.ai_answer),
    )
    return w


@pytest.fixture
def portal_app(monkeypatch):
    """The portal connected as docs/portal-demo.md says: its OpenAPI actions and its events."""
    monkeypatch.setattr(custom, "store", custom.MemoryStore())
    monkeypatch.setattr(custom, "resolve", lambda host: ["93.184.216.34"])
    custom._cache.clear()
    imported = custom._actions_from_spec(portal.app.openapi(), "https://portal.example.edu")
    events = [{"key": e["key"], "label": e["label"], "fields": e["fields"]} for e in portal.DROPLET_EVENTS]
    view, secret = custom.create(
        USER,
        name="Demo University Portal",
        base_url="https://portal.example.edu",
        definition={"actions": imported["actions"], "events": events},
    )
    return {**view, "secret": secret}


def switch_on_triage(world, portal_app, channel="C-helpdesk"):
    """What "Use this template", picking the channel and Activate leave in the database."""
    template = next(t for t in load_templates() if t["template_id"] == "it-helpdesk-triage")
    graph = json.loads(json.dumps(with_portal(template, portal_app["provider"], portal_app["definition"])))
    for n in graph["nodes"]:
        if n.get("provider") == "slack":
            n["config"]["channel"] = channel
        world.tables["nodes"].append({**n, "workflow_id": WORKFLOW_ID})
    world.tables["workflows"].append({
        "workflow_id": WORKFLOW_ID, "user_id": USER, "title": template["name"], "version": 1,
        "is_valid": True, "is_active": True, "edges": graph["edges"],
    })
    world.tables["app_triggers"].append({
        "workflow_id": WORKFLOW_ID, "user_id": USER, "provider": portal_app["provider"],
        "trigger_name": "ticket_created", "since": {},
    })


def post_ticket(portal_app, ticket, *, secret=None, event_id="t-1"):
    return TestClient(app).post(
        "/api/events/" + portal_app["event_url"].rsplit("/", 1)[-1],
        json={"event": "ticket_created", "id": event_id, "data": ticket},
        headers={"X-Droplet-Secret": secret or portal_app["secret"]},
    )


TICKET = {"id": 7, "title": "Wi-Fi down in Lab 3", "description": "Exam at 10", "requester_email": "a@uni.edu", "priority": "high"}


def test_an_urgent_ticket_goes_to_slack(world, portal_app):
    switch_on_triage(world, portal_app)
    assert post_ticket(portal_app, TICKET).status_code == 200

    [run] = world.runs
    assert run["status"] == "success", run
    assert run["trigger_type"] == "app"
    assert run["trigger_label"] == "Ticket created (Demo University Portal)"
    assert run["trigger_data"]["title"] == "Wi-Fi down in Lab 3"
    [(provider, action, config)] = world.calls
    assert (provider, action) == ("slack", "send_channel_message")
    assert config["channel"] == "C-helpdesk"
    assert "Wi-Fi down in Lab 3" in config["message"] and "#7" in config["message"]


def test_a_normal_ticket_goes_back_to_the_portal_queue(world, portal_app):
    switch_on_triage(world, portal_app)
    world.ai_answer = "normal"
    post_ticket(portal_app, {**TICKET, "priority": "low"})

    [run] = world.runs
    assert run["status"] == "success"
    [(provider, action, config)] = world.calls
    assert provider == portal_app["provider"] and action == "update_ticket"
    assert config == {**config, "ticket_id": "7", "status": "in_progress", "assignee": "Helpdesk queue"}


def test_the_same_event_sent_twice_runs_once(world, portal_app):
    switch_on_triage(world, portal_app)
    post_ticket(portal_app, TICKET, event_id="t-1")
    post_ticket(portal_app, TICKET, event_id="t-1")
    post_ticket(portal_app, TICKET, event_id="t-2")
    assert len(world.runs) == 2


def test_a_wrong_secret_starts_nothing(world, portal_app):
    switch_on_triage(world, portal_app)
    assert post_ticket(portal_app, TICKET, secret="guess").status_code == 401
    assert world.runs == [] and world.calls == []


def test_a_switched_off_workflow_is_left_alone(world, portal_app):
    switch_on_triage(world, portal_app)
    world.tables["workflows"][0]["is_active"] = False
    post_ticket(portal_app, TICKET)
    assert world.runs == []
    assert world.tables["app_triggers"] == []  # the stale watch is cleaned up


def test_a_failing_step_is_recorded_for_run_history(world, portal_app):
    from app.services.engine.actions import ActionFailed

    def slack_down(provider, action, config, *rest):
        raise ActionFailed("not_found", "Slack says the channel wasn't found.")

    world.apps = slack_down
    switch_on_triage(world, portal_app)
    post_ticket(portal_app, TICKET)

    [run] = world.runs
    assert run["status"] == "failed" and run["error_category"] == "not_found"
    assert "channel wasn't found" in run["error_summary"]
    failed = [r for r in run["node_results"] if r["status"] == "failed"]
    assert len(failed) == 1 and failed[0]["message"] == "Slack says the channel wasn't found."