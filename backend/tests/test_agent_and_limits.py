"""AI Agent step in the engine, the shared daily allowance (D-15), and limits in config."""

import pytest

from app.core.config import settings
from app.services.engine import run_service
from app.services.engine.actions import ActionFailed
from app.services.engine.agent import normalise_answer
from app.services.engine.runner import execute
from tests.test_run_queue import FakeDB


def graph(*steps):
    nodes = [{"node_id": "t", "node_type": "trigger", "action_name": "manual", "config": {}}]
    edges, prev = [], "t"
    for i, (node_type, config) in enumerate(steps):
        nid = f"n{i}"
        nodes.append({"node_id": nid, "node_type": node_type, "config": config})
        edges.append({"id": f"e{i}", "source": prev, "target": nid, "sourceHandle": "main"})
        prev = nid
    return {"nodes": nodes, "edges": edges}


CHIP_START = {"chip": {"node_id": "t", "output": "started_at"}}
AGENT = ("ai_agent", {"instructions": [{"text": "Is "}, CHIP_START, {"text": " a weekday?"}], "answer_type": "yes_no"})


def test_agent_step_runs_and_fills_chips():
    seen = {}

    def agent(instructions, answer_type, choices, length):
        seen["instructions"] = instructions
        return "Yes, it is."

    out = execute(graph(AGENT), action_runner=lambda *a: {}, agent_runner=agent)
    assert out["status"] == "success" and out["ai_calls"] == 1
    assert out["node_results"][1]["output"] == {"answer": "yes"}
    assert seen["instructions"].startswith("Is 20") and "chip" not in seen["instructions"]


def test_agent_answer_feeds_an_if_else():
    rule = {"value_type": "text", "left": [{"chip": {"node_id": "n0", "output": "answer"}}], "operator": "equals", "right": "High"}
    cond = ("condition", {"match": "all", "rules": [rule]})
    agent = ("ai_agent", {"instructions": "Urgency?", "answer_type": "choice", "choices": ["High", "Low"]})
    out = execute(graph(agent, cond), action_runner=lambda *a: {}, agent_runner=lambda *a: "Highest: High")
    assert out["node_results"][1]["output"] == {"answer": "High"}
    assert out["status"] == "success"


def test_agent_stops_when_the_day_is_used_up():
    out = execute(graph(AGENT, AGENT), action_runner=lambda *a: {}, agent_runner=lambda *a: "no", ai_allowance=1)
    assert out["status"] == "failed" and out["error_category"] == "rate_limit"
    assert [r["status"] for r in out["node_results"]] == ["success", "success", "failed"]
    assert out["ai_calls"] == 1


def test_agent_not_switched_on_fails_plainly(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def no_llm(name, *args, **kwargs):
        if name == "app.services.llm_service":
            raise ImportError
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_llm)
    out = execute(graph(AGENT), action_runner=lambda *a: {})
    assert out["status"] == "failed" and out["error_category"] == "ai"


@pytest.mark.parametrize(
    ("raw", "kind", "choices", "expected"),
    [
        ("No.", "yes_no", [], "no"),
        ("About 1,250 rows", "number", [], "1250"),
        ("low", "choice", ["High", "Low"], "Low"),
        ("  A summary.  ", "text", [], "A summary."),
    ],
)
def test_answers_are_normalised(raw, kind, choices, expected):
    assert normalise_answer(raw, kind, choices) == expected


def test_unusable_answer_is_a_plain_failure():
    with pytest.raises(ActionFailed) as exc:
        normalise_answer("Maybe", "yes_no", [])
    assert exc.value.category == "ai"


def test_time_limit_comes_from_config(monkeypatch):
    monkeypatch.setattr(settings, "RUN_TIME_LIMIT_SECONDS", 0)
    ticks = iter(range(100))
    out = execute(graph(AGENT), action_runner=lambda *a: {}, agent_runner=lambda *a: "yes", clock=lambda: next(ticks))
    assert out["status"] == "timed_out"


def test_ai_calls_count_toward_the_daily_allowance(monkeypatch):
    fake = FakeDB()
    monkeypatch.setattr(run_service, "_db", lambda: fake)
    monkeypatch.setattr(settings, "DAILY_RUN_LIMIT", 3)
    fake.tables["execution_logs"].append({"log_id": "a", "user_id": "u1", "queued_at": "9999-01-01", "ai_calls": 2})
    assert run_service.usage_today("u1") == 3
    with pytest.raises(run_service.DailyLimitReached):
        run_service.start_run({"workflow_id": "w", "nodes": [], "edges": []}, "u1")


def test_limits_endpoint_shape():
    limits = settings.limits()
    assert limits["max_steps"] == settings.MAX_NODES_PER_WORKFLOW
    assert limits["daily_runs"] == settings.DAILY_RUN_LIMIT
    assert limits["schedule_presets"] == ["hourly", "daily", "weekly"]


def test_app_steps_use_the_owners_connections(monkeypatch):
    import app.services.connectors as connectors
    from app.services.engine.actions import default_account_check, default_action_runner

    calls = []

    def run_action(provider, action_name, config, connection_id, *, user_id=None):
        calls.append(user_id)
        return {"ok": True}

    def connector_ready(provider, connection_id=None, *, user_id=None):
        return user_id == "owner"

    monkeypatch.setattr(connectors, "run_action", run_action, raising=False)
    monkeypatch.setattr(connectors, "connector_ready", connector_ready, raising=False)
    assert default_action_runner("owner")("slack", "send", {}, None) == {"ok": True}
    assert calls == ["owner"]
    assert default_account_check("owner")("slack", None) is True
    assert default_account_check("someone else")("slack", None) is False
