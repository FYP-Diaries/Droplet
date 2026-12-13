"""The run queue: a queued run is picked up, executed and stored; old runs are pruned."""

import uuid

import pytest

from app.core.config import settings
from app.services.engine import run_service


class Table:
    def __init__(self, rows):
        self.rows, self.filters, self.op, self.payload = rows, [], "select", None
        self._order, self._limit, self._range, self._single = None, None, None, False

    def select(self, *_a, **_k):
        return self

    def eq(self, k, v):
        self.filters.append(lambda r: r.get(k) == v)
        return self

    def gte(self, k, v):
        self.filters.append(lambda r: (r.get(k) or "") >= v)
        return self

    def in_(self, k, vs):
        self.filters.append(lambda r: r.get(k) in vs)
        return self

    def order(self, k, desc=False):
        self._order = (k, desc)
        return self

    def limit(self, n):
        self._limit = n
        return self

    def range(self, a, b):
        self._range = (a, b)
        return self

    def maybe_single(self):
        self._single = True
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, values):
        self.op, self.payload = "update", values
        return self

    def delete(self):
        self.op = "delete"
        return self

    def execute(self):
        Result = type("R", (), {})
        res = Result()
        if self.op == "insert":
            row = {
                "log_id": str(uuid.uuid4()),
                "queued_at": f"2026-12-10T00:00:{len(self.rows):02d}",
                **self.payload,
            }
            self.rows.append(row)
            res.data, res.count = [row], 1
            return res
        hits = [r for r in self.rows if all(f(r) for f in self.filters)]
        if self.op == "update":
            for r in hits:
                r.update(self.payload)
        elif self.op == "delete":
            for r in hits:
                self.rows.remove(r)
        if self._order:
            hits.sort(key=lambda r: r.get(self._order[0]) or "", reverse=self._order[1])
        if self._range:
            hits = hits[self._range[0] : self._range[1] + 1]
        if self._limit:
            hits = hits[: self._limit]
        res.count = len(hits)
        res.data = (hits[0] if hits else None) if self._single else hits
        return res


class FakeDB:
    def __init__(self):
        self.tables = {"execution_logs": [], "profiles": [{"user_id": "u1", "timezone": "UTC"}]}

    def table(self, name):
        return Table(self.tables[name])


@pytest.fixture
def db(monkeypatch):
    fake = FakeDB()
    monkeypatch.setattr(run_service, "_db", lambda: fake)
    return fake


WORKFLOW = {
    "workflow_id": "w1",
    "title": "Slack ping",
    "version": 3,
    "nodes": [
        {"node_id": "t", "node_type": "trigger", "action_name": "manual", "config": {}},
        {
            "node_id": "s",
            "node_type": "action",
            "provider": "slack",
            "action_name": "send_channel_message",
            "config": {"channel": "C1", "message": "hi"},
        },
    ],
    "edges": [{"id": "e", "source": "t", "target": "s", "sourceHandle": "main"}],
}


def test_queue_runs_and_stores_result(db):
    log = run_service.start_run(WORKFLOW, "u1")
    assert log["status"] == "queued" and log["graph_snapshot"]["version"] == 3
    run_service.process_queue("w1", action_runner=lambda *a: {"message_id": "m1"})
    row = db.tables["execution_logs"][0]
    assert row["status"] == "success" and row["started_at"] and row["finished_at"]
    assert [r["status"] for r in row["node_results"]] == ["success", "success"]


def test_daily_limit(db, monkeypatch):
    monkeypatch.setattr(settings, "DAILY_RUN_LIMIT", 2)
    db.tables["execution_logs"] += [
        {"log_id": str(i), "user_id": "u1", "queued_at": "9999-01-01T00:00:00"} for i in range(2)
    ]
    with pytest.raises(run_service.DailyLimitReached):
        run_service.start_run(WORKFLOW, "u1")


def test_keeps_latest_50(db):
    db.tables["execution_logs"] += [
        {
            "log_id": f"old{i}",
            "workflow_id": "w1",
            "user_id": "u1",
            "status": "success",
            "queued_at": f"2026-12-01T00:{i // 60:02d}:{i % 60:02d}",
        }
        for i in range(55)
    ]
    run_service.start_run(WORKFLOW, "u1")
    run_service.process_queue("w1", action_runner=lambda *a: {})
    rows = db.tables["execution_logs"]
    assert len(rows) == 50
    assert all(r["log_id"] not in {"old0", "old1", "old2", "old3", "old4", "old5"} for r in rows)