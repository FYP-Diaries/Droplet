"""Workflows that start from an app: Activate, the checker, and what a run receives.

The app itself is faked here: these tests cover the engine, not Gmail or Sheets.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from app.api import execution
from app.core.config import settings
from app.services.connectors import ConnectorError
from app.services.engine import app_triggers, run_service, schedules
from app.services.engine.runner import execute
from app.services.engine.schedules import ScheduleError
from fastapi import HTTPException

from tests.test_schedules import SchedDB

NOW = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)
START = {
    "node_id": "t",
    "workflow_id": "w1",
    "node_type": "trigger",
    "provider": "mail",
    "action_name": "new_email",
    "connection_id": None,
    "config": {"folder": "inbox"},
}


class FakeApp:
    """Stands in for check_trigger: hands out `new` once, and counts what it was asked."""

    def __init__(self):
        self.new, self.calls, self.error = [], [], None

    def check(self, provider, name, config, connection_id, since, *, user_id):
        self.calls.append((provider, name, config, since, user_id))
        if self.error:
            raise self.error
        items, self.new = self.new, []
        return {"items": items if since else [], "since": {"last": since.get("last", 0) + 1}}


@pytest.fixture
def mail(monkeypatch):
    fake = FakeApp()
    spec = SimpleNamespace(name="new_email", label="New email", kind="poll", poll_minutes=5, available=True)
    monkeypatch.setattr(app_triggers, "check_trigger", fake.check)
    monkeypatch.setattr(app_triggers, "get_app", lambda p: SimpleNamespace(triggers=[spec]) if p == "mail" else None)
    fake.spec = spec
    return fake


@pytest.fixture
def db(monkeypatch):
    fake = SchedDB()
    for module in (app_triggers, schedules, run_service):
        monkeypatch.setattr(module, "_db", lambda: fake)
    fake.tables["workflows"].append(
        {"workflow_id": "w1", "user_id": "u1", "title": "Mail", "version": 1, "is_valid": True, "is_active": False, "edges": []}
    )
    fake.tables["nodes"].append(dict(START))
    return fake


def workflow(**over):
    return {"workflow_id": "w1", "title": "Mail", "version": 1, "is_valid": True, "nodes": [dict(START)], "edges": [], **over}


def switched_on(db, **over):
    db.tables["workflows"][0]["is_active"] = True
    db.tables["app_triggers"].append(
        {
            "workflow_id": "w1",
            "user_id": "u1",
            "provider": "mail",
            "trigger_name": "new_email",
            "watching": {"config": {"folder": "inbox"}, "connection_id": None},
            "since": {"last": 1},
            "next_check_at": "2026-12-24T08:59:00+00:00",
            **over,
        }
    )


def tick(started=None):
    return app_triggers.tick(now=NOW, start_worker=(started if started is not None else []).append)


# ---------------------------------------------------------------- Activate


def test_activate_records_where_to_start_and_switches_on(db, mail):
    mail.new = [{"subject": "old"}]
    out = app_triggers.activate(workflow(), "u1")
    assert out["summary"] == "New email, checked every 5 minutes"
    [row] = db.tables["app_triggers"]
    assert row["since"] == {"last": 1} and row["watching"]["config"] == {"folder": "inbox"}
    assert db.tables["workflows"][0]["is_active"] is True
    assert db.tables["execution_logs"] == []  # old emails never fire


def test_activate_replaces_an_old_schedule(db, mail):
    db.tables["schedules"].append({"workflow_id": "w1", "user_id": "u1"})
    app_triggers.activate(workflow(), "u1")
    assert db.tables["schedules"] == []


def test_activate_passes_on_the_apps_own_message(db, mail):
    mail.error = ConnectorError("auth", "Connect Mail first.")
    with pytest.raises(ScheduleError, match="Connect Mail first"):
        app_triggers.activate(workflow(), "u1")
    assert db.tables["app_triggers"] == [] and db.tables["workflows"][0]["is_active"] is False


def test_activate_refuses_invalid_or_unavailable_starts(db, mail):
    with pytest.raises(ScheduleError, match="Fix the problems"):
        app_triggers.activate(workflow(is_valid=False), "u1")
    mail.spec.available = False
    with pytest.raises(ScheduleError, match="can't watch"):
        app_triggers.activate(workflow(), "u1")


def test_switching_off_stops_the_watch(db, mail):
    app_triggers.activate(workflow(), "u1")
    schedules.deactivate("w1", "u1")
    assert db.tables["app_triggers"] == [] and db.tables["workflows"][0]["is_active"] is False


# ---------------------------------------------------------------- the checker


def test_each_new_item_queues_a_run_with_its_fields(db, mail):
    switched_on(db)
    mail.new = [{"subject": "one"}, {"subject": "two"}]
    started = []
    assert tick(started) == 2
    runs = db.tables["execution_logs"]
    assert [r["trigger_data"]["subject"] for r in runs] == ["one", "two"]
    assert {r["trigger_type"] for r in runs} == {"app"}
    assert started == ["w1"]  # one worker empties the queue
    [row] = db.tables["app_triggers"]
    assert row["since"] == {"last": 2} and row["next_check_at"] == "2026-12-24T09:05:00+00:00"
    assert tick(started) == 0  # not due again yet
    assert len(mail.calls) == 1


def test_nothing_new_queues_nothing(db, mail):
    switched_on(db)
    started = []
    assert tick(started) == 0 and started == [] and db.tables["execution_logs"] == []


def test_a_failed_check_keeps_its_place_and_says_why(db, mail):
    switched_on(db)
    mail.error = ConnectorError("network", "Droplet could not reach Mail.")
    assert tick() == 0
    [row] = db.tables["app_triggers"]
    assert row["since"] == {"last": 1} and row["last_error"] == "Droplet could not reach Mail."
    assert db.tables["workflows"][0]["is_active"] is True


def test_changing_the_form_starts_afresh(db, mail):
    switched_on(db, watching={"config": {"folder": "other"}, "connection_id": None})
    mail.new = [{"subject": "from the other folder"}]
    assert tick() == 0
    assert mail.calls[0][3] == {}
    assert db.tables["app_triggers"][0]["watching"]["config"] == {"folder": "inbox"}


def test_the_daily_limit_skips_the_rest(db, mail, monkeypatch):
    monkeypatch.setattr(settings, "DAILY_RUN_LIMIT", 1)
    monkeypatch.setattr(run_service, "usage_today", lambda user_id: len(db.tables["execution_logs"]))
    switched_on(db)
    mail.new = [{"subject": "one"}, {"subject": "two"}]
    assert tick() == 1


@pytest.mark.parametrize("change", [{"is_valid": False}, {"is_active": False}])
def test_workflows_that_cannot_run_are_dropped(db, mail, change):
    switched_on(db)
    db.tables["workflows"][0].update(change)
    assert tick() == 0
    assert db.tables["app_triggers"] == [] and mail.calls == []


def test_a_workflow_with_another_start_is_dropped(db, mail):
    switched_on(db)
    db.tables["nodes"][0].update({"provider": None, "action_name": "manual"})
    assert tick() == 0 and db.tables["app_triggers"] == []


def test_one_broken_watch_does_not_stop_the_others(db, mail, monkeypatch):
    switched_on(db)
    switched_on(db, workflow_id="w2")
    real = schedules._load
    monkeypatch.setattr(schedules, "_load", lambda w, u: 1 / 0 if w == "w1" else real("w1", u))
    tick()
    assert len(mail.calls) == 1


# ---------------------------------------------------------------- the run


def test_a_run_gets_the_items_fields_as_the_start_steps_results():
    out = execute({"nodes": [dict(START)], "edges": []}, action_runner=lambda *a: {}, trigger_data={"subject": "Hi"})
    assert out["status"] == "success" and out["node_results"][0]["output"]["subject"] == "Hi"


def test_a_run_without_an_item_fails_plainly():
    out = execute({"nodes": [dict(START)], "edges": []}, action_runner=lambda *a: {})
    assert out["status"] == "failed" and "something new" in out["node_results"][0]["message"]


def test_run_by_hand_is_refused_with_directions(monkeypatch):
    monkeypatch.setattr(execution, "get_workflow", lambda *a: workflow())
    monkeypatch.setattr(execution, "_validate_and_store", lambda *a: {"is_valid": True, "problems": []})
    with pytest.raises(HTTPException) as err:
        execution.run("w1", None, SimpleNamespace(user_id="u1"), None)
    assert err.value.status_code == 409 and "Activate" in err.value.detail
