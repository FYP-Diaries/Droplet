"""Retries in the engine, and starts that an app sends to Droplet (Slack messages)."""

import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import pytest
from app.core.config import settings
from app.main import app
from app.services.engine import app_triggers, run_service, schedules
from app.services.engine.actions import ActionFailed
from app.services.engine.runner import execute, retry_plan
from fastapi.testclient import TestClient

from tests.test_schedules import SchedDB


def flow(config):
    return {
        "nodes": [
            {
                "node_id": "t",
                "node_type": "trigger",
                "action_name": "manual",
                "config": {},
            },
            {
                "node_id": "a",
                "node_type": "action",
                "provider": "slack",
                "action_name": "send",
                "config": config,
            },
        ],
        "edges": [{"source": "t", "target": "a", "sourceHandle": "main"}],
    }


def flaky(failures, category="network"):
    calls = []

    def runner(*args):
        calls.append(args)
        if len(calls) <= failures:
            raise ActionFailed(category, "Slack didn't answer.")
        return {"ok": True}

    return runner, calls


RETRY = {"retry_enabled": True, "retry_times": "2", "retry_wait": "30s"}


# ---------------------------------------------------------------- Retries


def test_a_network_blip_is_tried_again_and_works():
    runner, calls = flaky(1)
    waits = []
    out = execute(flow(RETRY), action_runner=runner, sleep=waits.append)
    step = out["node_results"][1]
    assert out["status"] == "success" and len(calls) == 2 and waits == [30]
    assert step["attempts"] == 2 and step["message"] == "Worked on try 2."


def test_it_gives_up_after_the_tries_the_form_allows():
    runner, calls = flaky(5)
    out = execute(flow(RETRY), action_runner=runner, sleep=lambda s: None)
    step = out["node_results"][1]
    assert out["status"] == "failed" and len(calls) == 3
    assert step["attempts"] == 3 and "tried 3 times" in step["message"]


def test_mistakes_are_not_retried():
    runner, calls = flaky(5, category="invalid_input")
    out = execute(flow(RETRY), action_runner=runner, sleep=lambda s: None)
    assert out["status"] == "failed" and len(calls) == 1


def test_no_retry_unless_switched_on():
    runner, calls = flaky(1)
    assert (
        execute(flow({}), action_runner=runner, sleep=lambda s: None)["status"]
        == "failed"
    )
    assert len(calls) == 1


def test_a_wait_past_the_time_limit_is_not_taken():
    runner, calls = flaky(5)
    out = execute(
        flow(RETRY), action_runner=runner, sleep=lambda s: None, time_limit=10
    )
    assert out["status"] == "failed" and len(calls) == 1


def test_skip_after_the_last_try_carries_on():
    runner, calls = flaky(5)
    out = execute(
        flow({**RETRY, "on_failure": "skip"}),
        action_runner=runner,
        sleep=lambda s: None,
    )
    assert out["status"] == "success" and len(calls) == 3


@pytest.mark.parametrize(
    "config,plan",
    [
        ({}, (0, 0)),
        (RETRY, (2, 30)),
        ({"retry_enabled": True}, (1, 5)),
        ({"retry_enabled": True, "retry_times": "9"}, (3, 5)),
    ],
)
def test_retry_plan_reads_the_form(config, plan):
    assert retry_plan(config) == plan


# ---------------------------------------------------------------- Slack events

SECRET = "test-signing-secret"
START = {
    "node_id": "t",
    "workflow_id": "w1",
    "node_type": "trigger",
    "provider": "slack",
    "action_name": "new_channel_message",
    "connection_id": None,
    "config": {"channel": "C1"},
}


@pytest.fixture
def db(monkeypatch):
    fake = SchedDB()
    for module in (app_triggers, schedules, run_service):
        monkeypatch.setattr(module, "_db", lambda: fake)
    fake.tables["workflows"].append(
        {
            "workflow_id": "w1",
            "user_id": "u1",
            "title": "Slack",
            "version": 1,
            "is_valid": True,
            "is_active": True,
            "edges": [],
        }
    )
    fake.tables["nodes"].append(dict(START))
    fake.tables["app_triggers"].append(
        {
            "workflow_id": "w1",
            "user_id": "u1",
            "provider": "slack",
            "trigger_name": "new_channel_message",
            "since": {},
        }
    )
    return fake


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "SLACK_SIGNING_SECRET", SECRET)
    return TestClient(app)


def signed(payload, *, secret=SECRET, ts=None):
    body = json.dumps(payload).encode()
    ts = str(int(ts or time.time()))
    sig = (
        "v0="
        + hmac.new(
            secret.encode(), b"v0:" + ts.encode() + b":" + body, hashlib.sha256
        ).hexdigest()
    )
    return {
        "content": body,
        "headers": {
            "X-Slack-Request-Timestamp": ts,
            "X-Slack-Signature": sig,
            "Content-Type": "application/json",
        },
    }


def message(channel="C1", **event):
    return {
        "type": "event_callback",
        "event_id": f"Ev{channel}{event.get('ts', '1')}",
        "event": {
            "type": "message",
            "channel": channel,
            "user": "U9",
            "text": "Help, my laptop won't start",
            "ts": "1.0",
            **event,
        },
    }


def test_slack_checks_the_address_once(client):
    r = client.post(
        "/api/events/slack", **signed({"type": "url_verification", "challenge": "abc"})
    )
    assert r.status_code == 200 and r.json() == {"challenge": "abc"}


def test_requests_not_signed_by_slack_are_refused(client):
    assert (
        client.post(
            "/api/events/slack", **signed(message(), secret="wrong")
        ).status_code
        == 401
    )
    old = time.time() - 600
    assert (
        client.post("/api/events/slack", **signed(message(), ts=old)).status_code == 401
    )


def test_without_a_signing_secret_events_are_off(monkeypatch):
    monkeypatch.setattr(settings, "SLACK_SIGNING_SECRET", "")
    assert TestClient(app).post("/api/events/slack", json={}).status_code == 503


def test_a_message_in_the_picked_channel_starts_a_run(client, db, monkeypatch):
    started = []
    monkeypatch.setattr(schedules, "_start_worker", started.append)
    assert client.post("/api/events/slack", **signed(message())).json() == {"ok": True}
    [run] = db.tables["execution_logs"]
    assert run["trigger_type"] == "app"
    assert run["trigger_data"] == {
        "text": "Help, my laptop won't start",
        "user": "U9",
        "channel": "C1",
        "ts": "1.0",
    }
    assert started == ["w1"]


def test_the_same_event_sent_twice_runs_once(client, db, monkeypatch):
    monkeypatch.setattr(schedules, "_start_worker", lambda w: None)
    client.post("/api/events/slack", **signed(message()))
    client.post("/api/events/slack", **signed(message()))
    assert len(db.tables["execution_logs"]) == 1


@pytest.mark.parametrize(
    "event",
    [message(channel="C2"), message(bot_id="B1"), message(subtype="message_changed")],
)
def test_other_channels_bots_and_edits_are_ignored(client, db, monkeypatch, event):
    monkeypatch.setattr(schedules, "_start_worker", lambda w: None)
    client.post("/api/events/slack", **signed(event))
    assert db.tables["execution_logs"] == []


def test_a_switched_off_workflow_is_dropped(client, db, monkeypatch):
    monkeypatch.setattr(schedules, "_start_worker", lambda w: None)
    db.tables["workflows"][0]["is_active"] = False
    client.post("/api/events/slack", **signed(message()))
    assert db.tables["execution_logs"] == [] and db.tables["app_triggers"] == []


def test_activate_records_an_event_start_without_asking_the_app(db, monkeypatch):
    spec = SimpleNamespace(
        name="new_channel_message",
        label="New Slack message in a channel",
        kind="event",
        poll_minutes=None,
        available=True,
    )
    monkeypatch.setattr(
        app_triggers, "get_app", lambda p: SimpleNamespace(triggers=[spec])
    )
    monkeypatch.setattr(
        app_triggers,
        "check_trigger",
        lambda *a, **k: pytest.fail("event starts aren't polled"),
    )
    db.tables["app_triggers"].clear()
    out = app_triggers.activate(
        {"workflow_id": "w1", "is_valid": True, "nodes": [dict(START)]}, "u1"
    )
    assert out["summary"] == "New Slack message in a channel, as soon as it happens"
    assert db.tables["app_triggers"][0]["next_check_at"] == app_triggers.NEVER
