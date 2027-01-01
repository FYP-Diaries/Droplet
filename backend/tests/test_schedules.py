"""Scheduled workflows (DFR-012/013, D-18): timing, Activate rules and the scheduler tick."""

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.services.engine import run_service, schedules
from app.services.engine.schedules import ScheduleError, describe, next_run_after
from app.services.engine.validation import validate_workflow
from tests.test_run_queue import FakeDB, Table

# ------------------------------------------------------------------ timing

KHI = "Asia/Karachi"  # UTC+5


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_hourly_is_the_next_full_hour():
    assert next_run_after({"frequency": "hourly"}, KHI, at("2026-12-23T07:20:00")) == at("2026-12-23T08:00:00")


def test_daily_uses_the_users_time_zone():
    # 09:00 in Karachi is 04:00 UTC; at 07:20 UTC today's has passed.
    cfg = {"frequency": "daily", "at_time": "09:00"}
    assert next_run_after(cfg, KHI, at("2026-12-23T03:00:00")) == at("2026-12-23T04:00:00")
    assert next_run_after(cfg, KHI, at("2026-12-23T07:20:00")) == at("2026-12-24T04:00:00")


def test_weekly_picks_the_next_chosen_day():
    # 23 Dec 2026 is a Wednesday.
    cfg = {"frequency": "weekly", "days": ["mon", "fri"], "at_time": "17:30"}
    assert next_run_after(cfg, "UTC", at("2026-12-23T10:00:00")) == at("2026-12-25T17:30:00")
    assert next_run_after(cfg, "UTC", at("2026-12-25T17:30:00")) == at("2026-12-28T17:30:00")


@pytest.mark.parametrize(
    "cfg",
    [{"frequency": "every_minutes"}, {"frequency": "custom"}, {"frequency": "weekly", "at_time": "09:00"}],
)
def test_only_the_presets_are_allowed(cfg):
    with pytest.raises(ScheduleError):
        next_run_after(cfg, "UTC", at("2026-12-23T10:00:00"))


def test_describe():
    assert describe({"frequency": "weekly", "days": ["fri", "mon"], "at_time": "09:00"}) == "Every week on Mon, Fri at 09:00"


# ------------------------------------------------------------------ fake database


class SchedTable(Table):
    def neq(self, k, v):
        self.filters.append(lambda r: r.get(k) != v)
        return self

    def lte(self, k, v):
        self.filters.append(lambda r: (r.get(k) or "") <= v)
        return self

    def upsert(self, row, on_conflict=None):
        self.op, self.payload, self._key = "upsert", row, on_conflict
        return self

    def execute(self):
        if self.op == "upsert":
            existing = [r for r in self.rows if r.get(self._key) == self.payload[self._key]]
            for r in existing:
                self.rows.remove(r)
            self.rows.append(dict(self.payload))
            res = type("R", (), {})()
            res.data, res.count = [self.payload], 1
            return res
        return super().execute()


class SchedDB(FakeDB):
    def __init__(self):
        super().__init__()
        self.tables.update({"schedules": [], "app_triggers": [], "workflows": [], "nodes": []})

    def table(self, name):
        return SchedTable(self.tables[name])


TRIGGER = {
    "node_id": "t",
    "workflow_id": "w1",
    "node_type": "trigger",
    "action_name": "schedule",
    "config": {"frequency": "daily", "at_time": "09:00"},
}


@pytest.fixture
def db(monkeypatch):
    fake = SchedDB()
    monkeypatch.setattr(schedules, "_db", lambda: fake)
    monkeypatch.setattr(run_service, "_db", lambda: fake)
    fake.tables["workflows"].append(
        {"workflow_id": "w1", "user_id": "u1", "title": "Daily", "version": 1, "is_valid": True, "is_active": False, "edges": []}
    )
    fake.tables["nodes"].append(dict(TRIGGER))
    return fake


def workflow(**over):
    return {"workflow_id": "w1", "title": "Daily", "version": 1, "is_valid": True, "nodes": [dict(TRIGGER)], "edges": [], **over}


# ------------------------------------------------------------------ Activate


def test_activate_adds_a_schedule(db):
    row = schedules.activate(workflow(), "u1", KHI)
    assert row["summary"] == "Every day at 09:00"
    assert db.tables["schedules"][0]["workflow_id"] == "w1"
    assert db.tables["workflows"][0]["is_active"] is True


def test_manual_workflows_cannot_be_activated(db):
    manual = dict(TRIGGER, action_name="manual", config={})
    with pytest.raises(ScheduleError, match="press Run"):
        schedules.activate(workflow(nodes=[manual]), "u1", KHI)


def test_invalid_workflows_cannot_be_activated(db):
    with pytest.raises(ScheduleError, match="Fix the problems"):
        schedules.activate(workflow(is_valid=False), "u1", KHI)


def test_at_most_three_active(db, monkeypatch):
    monkeypatch.setattr(settings, "MAX_ACTIVE_SCHEDULES", 3)
    db.tables["schedules"] += [{"workflow_id": f"x{i}", "user_id": "u1"} for i in range(3)]
    with pytest.raises(ScheduleError, match="3 scheduled"):
        schedules.activate(workflow(), "u1", KHI)


def test_deactivate(db):
    schedules.activate(workflow(), "u1", KHI)
    schedules.deactivate("w1", "u1")
    assert db.tables["schedules"] == [] and db.tables["workflows"][0]["is_active"] is False


# ------------------------------------------------------------------ scheduler tick


def test_due_schedule_queues_one_run_and_moves_on(db):
    db.tables["workflows"][0]["is_active"] = True
    db.tables["schedules"].append({"workflow_id": "w1", "user_id": "u1", "timezone": "UTC", "next_run_at": "2026-12-20T09:00:00+00:00"})
    started = []
    # Three planned times were missed while the server was off: it runs once.
    queued = schedules.tick(now=at("2026-12-23T07:00:00"), start_worker=started.append)
    assert queued == 1 and started == ["w1"]
    run = db.tables["execution_logs"][0]
    assert run["trigger_type"] == "schedule" and run["trigger_data"]["scheduled_for"].startswith("2026-12-20")
    assert db.tables["schedules"][0]["next_run_at"] == "2026-12-23T09:00:00+00:00"
    assert schedules.tick(now=at("2026-12-23T07:00:30"), start_worker=started.append) == 0


def test_switched_off_or_invalid_workflows_are_dropped(db):
    db.tables["workflows"][0]["is_valid"] = False
    db.tables["schedules"].append({"workflow_id": "w1", "user_id": "u1", "timezone": "UTC", "next_run_at": "2026-12-20T09:00:00+00:00"})
    assert schedules.tick(now=at("2026-12-23T07:00:00"), start_worker=lambda w: None) == 0
    assert db.tables["schedules"] == []


def test_daily_limit_skips_but_keeps_the_schedule(db, monkeypatch):
    monkeypatch.setattr(settings, "DAILY_RUN_LIMIT", 0)
    db.tables["workflows"][0]["is_active"] = True
    db.tables["schedules"].append({"workflow_id": "w1", "user_id": "u1", "timezone": "UTC", "next_run_at": "2026-12-23T06:00:00+00:00"})
    assert schedules.tick(now=at("2026-12-23T07:00:00"), start_worker=lambda w: None) == 0
    assert db.tables["schedules"][0]["next_run_at"] == "2026-12-23T09:00:00+00:00"


def test_scheduled_run_carries_its_planned_time():
    from app.services.engine.runner import execute

    snap = {"nodes": [dict(TRIGGER)], "edges": []}
    out = execute(snap, action_runner=lambda *a: {}, trigger_data={"scheduled_for": "2026-12-23T04:00:00+00:00"})
    assert out["status"] == "success"
    assert out["node_results"][0]["output"]["scheduled_for"].startswith("2026-12-23")


def test_validation_rejects_a_non_preset_schedule():
    trig = dict(TRIGGER, config={"frequency": "every_minutes", "every_minutes": 15})
    result = validate_workflow([trig], [], account_ready=lambda *a: True)
    codes = {p["code"] for p in result["problems"]}
    assert "schedule" in codes or "not_available" in codes


# ---- The daily sign-in check


@pytest.fixture
def sign_in_checks(monkeypatch):
    from app.services.connectors import connections

    calls = []
    monkeypatch.setattr(schedules, "_next_sign_in_check", None)
    monkeypatch.setattr(connections, "check_everyone", lambda: calls.append(1) or {"working": 1, "ended": 0, "unknown": 0})
    return calls


def test_sign_ins_are_checked_once_a_day_starting_soon_after_start_up(sign_in_checks):
    from datetime import timedelta

    start = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)
    run_now = lambda job: job()  # noqa: E731
    assert not schedules.check_sign_ins_if_due(start, start=run_now)  # just started: wait a little
    assert not schedules.check_sign_ins_if_due(start + timedelta(minutes=5), start=run_now)
    assert schedules.check_sign_ins_if_due(start + timedelta(minutes=10), start=run_now)
    assert not schedules.check_sign_ins_if_due(start + timedelta(hours=12), start=run_now)
    assert schedules.check_sign_ins_if_due(start + timedelta(hours=24, minutes=10), start=run_now)
    assert len(sign_in_checks) == 2


def test_a_failing_sign_in_check_never_stops_the_scheduler(monkeypatch):
    from app.services.connectors import connections

    def broken():
        raise RuntimeError("Google is down")

    monkeypatch.setattr(connections, "check_everyone", broken)
    schedules._check_sign_ins()  # logs the problem, raises nothing