"""Validation (Baseline 2.4) and the minimal engine."""

import pytest

from app.services.engine.actions import ActionFailed
from app.services.engine.conditions import ConditionError, evaluate
from app.services.engine.runner import execute
from app.services.engine.validation import validate_workflow


def trigger(nid="t"):
    return {
        "node_id": nid,
        "node_type": "trigger",
        "provider": None,
        "action_name": "manual",
        "config": {},
    }


def slack(nid="s", message="hi", channel="C1"):
    return {
        "node_id": nid,
        "node_type": "action",
        "provider": "slack",
        "action_name": "send_channel_message",
        "config": {"channel": channel, "message": message},
    }


def cond(nid="c", rules=None, match="all"):
    rules = (
        rules
        if rules is not None
        else [
            {
                "value_type": "text",
                "left": [{"text": "hello"}],
                "operator": "contains",
                "right": [{"text": "ell"}],
            }
        ]
    )
    return {
        "node_id": nid,
        "node_type": "condition",
        "provider": None,
        "action_name": None,
        "config": {"match": match, "rules": rules},
    }


def wire(a, b, handle="main"):
    return {"id": f"{a}-{b}", "source": a, "target": b, "sourceHandle": handle}


def check(nodes, edges, ready=True, max_nodes=7):
    return validate_workflow(nodes, edges, account_ready=lambda p, c: ready, max_nodes=max_nodes)


def codes(result, level="error"):
    """Problem codes at one level; "blocking" means error or todo (both stop a run)."""
    levels = ("error", "todo") if level == "blocking" else (level,)
    return sorted(p["code"] for p in result["problems"] if p["level"] in levels)


# ---------------------------------------------------------------- validation


def test_valid_demo_workflow():
    r = check([trigger(), slack()], [wire("t", "s")])
    assert r["is_valid"] and r["problems"] == []
    assert r["node_validity"] == {"t": True, "s": True}


def test_empty_and_missing_trigger():
    assert codes(check([], []), "todo") == ["empty"]
    assert "no_trigger" in codes(check([slack()], []))


def test_unconfigured_node_names_its_field():
    r = check([trigger(), slack(message="")], [wire("t", "s")])
    assert not r["is_valid"]
    p = r["problems"][0]
    assert (p["code"], p["node_id"], p["field"]) == ("field", "s", "message")
    assert r["node_validity"]["s"] is False


def test_orphan_and_unreachable():
    r = check([trigger(), slack("a"), slack("b"), slack("c")], [wire("t", "a"), wire("b", "c")])
    assert codes(r) == ["unreachable", "unreachable"]
    r = check([trigger(), slack("a"), slack("lonely")], [wire("t", "a")])
    assert codes(r) == [] and codes(r, "todo") == ["orphan"]
    assert not r["is_valid"] and r["node_validity"]["lonely"] is False


def test_cycle_and_trigger_not_first():
    r = check([trigger(), slack("a"), slack("b")], [wire("t", "a"), wire("a", "b"), wire("b", "a")])
    assert "cycle" in codes(r)
    r = check([trigger(), slack("a")], [wire("t", "a"), wire("a", "t")])
    assert "trigger_not_first" in codes(r)


def test_extra_trigger():
    assert "extra_trigger" in codes(check([trigger("t1"), trigger("t2")], []))


def test_account_and_limit():
    assert codes(check([trigger(), slack()], [wire("t", "s")], ready=False)) == ["no_account"]
    nodes = [trigger()] + [slack(f"s{i}") for i in range(7)]
    edges = [wire("t", "s0")] + [wire(f"s{i}", f"s{i + 1}") for i in range(6)]
    assert codes(check(nodes, edges)) == ["too_many_nodes"]


def test_chip_from_a_step_that_is_not_before():
    msg = [{"chip": {"node_id": "b", "output": "message_id"}}]
    r = check([trigger(), slack("a", message=msg), slack("b")], [wire("t", "a"), wire("a", "b")])
    assert codes(r) == ["field"]
    msg_ok = [{"text": "at "}, {"chip": {"node_id": "t", "output": "started_at"}}]
    assert check([trigger(), slack("a", message=msg_ok)], [wire("t", "a")])["is_valid"]


def test_condition_without_no_path_is_only_a_warning():
    r = check([trigger(), cond(), slack()], [wire("t", "c"), wire("c", "s", "true")])
    assert r["is_valid"]
    assert codes(r, "warning") == ["no_false_path"]


def test_bad_handle_and_coming_soon(monkeypatch):
    r = check([trigger(), slack(), slack("x")], [wire("t", "s", "true"), wire("t", "x")])
    assert "bad_wire" in codes(r)
    # Any step the catalogue marks as not available yet is refused. Slack is
    # switched off here so the test doesn't depend on which apps are on today.
    import app.services.engine.validation as validation

    real = validation.get_definition

    def switched_off(node_type, provider=None, action_name=None):
        defn = real(node_type, provider, action_name)
        if defn is None or provider != "slack":
            return defn
        return type(defn).model_validate({**defn.model_dump(), "available": False})

    monkeypatch.setattr(validation, "get_definition", switched_off)
    assert "not_available" in codes(check([trigger(), slack()], [wire("t", "s")]))


# ---------------------------------------------------------------- conditions


def rule(kind, left, op, right=None):
    r = {"value_type": kind, "left": [{"text": left}], "operator": op}
    if right is not None:
        r["right"] = [{"text": right}]
    return r


@pytest.mark.parametrize(
    "r,expected",
    [
        (rule("text", "Hello", "equals", "Hello"), True),
        (rule("text", "Hello", "not_contains", "x"), True),
        (rule("text", "  ", "is_empty"), True),
        (rule("number", "10", "gt", "9.5"), True),
        (rule("number", "3", "lte", "2"), False),
        (rule("yes_no", "Yes", "is_true"), True),
        (rule("yes_no", "no", "is_false"), True),
    ],
)
def test_rules(r, expected):
    assert evaluate({"rules": [r]}, {}) is expected


def test_all_vs_any_and_chips():
    outputs = {"t": {"count": 4}}
    left = [{"chip": {"node_id": "t", "output": "count"}}]
    rules = [
        {"value_type": "number", "left": left, "operator": "gt", "right": [{"text": "3"}]},
        rule("text", "a", "equals", "b"),
    ]
    assert evaluate({"match": "all", "rules": rules}, outputs) is False
    assert evaluate({"match": "any", "rules": rules}, outputs) is True


def test_not_a_number_is_a_plain_error():
    with pytest.raises(ConditionError, match='Rule 1: "abc" is not a number'):
        evaluate({"rules": [rule("number", "abc", "gt", "1")]}, {})


# ---------------------------------------------------------------- runner


class FakeSlack:
    def __init__(self, fail=None, fail_times=99):
        self.calls, self.fail, self.fail_times = [], fail, fail_times

    def __call__(self, provider, action_name, config, connection_id):
        self.calls.append((provider, action_name, config))
        if self.fail and len(self.calls) <= self.fail_times:
            raise ActionFailed(*self.fail)
        return {"channel_id": config["channel"], "message_id": f"m{len(self.calls)}"}


def statuses(outcome):
    return {r["node_id"]: r["status"] for r in outcome["node_results"]}


def test_run_fills_chips_and_records_results():
    msg = [{"text": "started "}, {"chip": {"node_id": "t", "output": "started_at"}}]
    fake = FakeSlack()
    out = execute(
        {"nodes": [trigger(), slack(message=msg)], "edges": [wire("t", "s")]}, action_runner=fake
    )
    assert out["status"] == "success"
    assert statuses(out) == {"t": "success", "s": "success"}
    sent = fake.calls[0][2]
    assert sent["message"].startswith("started 20") and "connection_id" not in sent
    assert out["node_results"][1]["output"]["message_id"] == "m1"


def test_condition_takes_one_path():
    nodes = [trigger(), cond(), slack("yes"), slack("no")]
    edges = [wire("t", "c"), wire("c", "yes", "true"), wire("c", "no", "false")]
    out = execute({"nodes": nodes, "edges": edges}, action_runner=FakeSlack())
    assert statuses(out) == {"t": "success", "c": "success", "yes": "success", "no": "skipped"}


def test_merge_after_branch_runs_once():
    nodes = [trigger(), cond(), slack("yes"), slack("no"), slack("after")]
    edges = [
        wire("t", "c"),
        wire("c", "yes", "true"),
        wire("c", "no", "false"),
        wire("yes", "after"),
        wire("no", "after"),
    ]
    fake = FakeSlack()
    out = execute({"nodes": nodes, "edges": edges}, action_runner=fake)
    assert statuses(out)["after"] == "success" and len(fake.calls) == 2


def test_failure_stops_run_with_plain_summary():
    nodes = [trigger(), slack("a"), slack("b")]
    out = execute(
        {"nodes": nodes, "edges": [wire("t", "a"), wire("a", "b")]},
        action_runner=FakeSlack(fail=("not_found", "That channel doesn't exist.")),
    )
    assert out["status"] == "failed" and out["error_category"] == "not_found"
    assert out["error_summary"] == "Send a message to a channel failed: That channel doesn't exist."
    assert statuses(out) == {"t": "success", "a": "failed", "b": "skipped"}


def test_skip_on_failure_continues():
    a = slack("a")
    a["config"]["on_failure"] = "skip"
    out = execute(
        {"nodes": [trigger(), a, slack("b")], "edges": [wire("t", "a"), wire("a", "b")]},
        action_runner=FakeSlack(fail=("network", "Slack didn't answer."), fail_times=1),
    )
    assert out["status"] == "success"
    assert statuses(out) == {"t": "success", "a": "failed", "b": "success"}


def test_timeout():
    now = [0.0]

    def slow_slack(provider, action_name, config, connection_id):
        now[0] += 500  # this step takes over 3 minutes
        return {}

    nodes = [trigger(), slack("a"), slack("b")]
    out = execute(
        {"nodes": nodes, "edges": [wire("t", "a"), wire("a", "b")]},
        action_runner=slow_slack,
        clock=lambda: now[0],
    )
    assert out["status"] == "timed_out" and out["error_category"] == "timeout"
    assert statuses(out) == {"t": "success", "a": "success", "b": "skipped"}


def test_bad_condition_value_fails_the_step():
    nodes = [trigger(), cond(rules=[rule("number", "abc", "gt", "1")]), slack()]
    out = execute(
        {"nodes": nodes, "edges": [wire("t", "c"), wire("c", "s", "true")]},
        action_runner=FakeSlack(),
    )
    assert out["status"] == "failed" and out["error_category"] == "invalid_input"

def test_a_new_step_is_a_calm_todo_not_an_error():
    empty = {"node_id": "s", "node_type": "action", "provider": "slack", "action_name": "send_channel_message", "config": {}}
    r = check([trigger(), empty], [])
    assert codes(r) == []
    assert set(codes(r, "todo")) == {"orphan", "field"}
    assert not r["is_valid"]
    fill = [p["message"] for p in r["problems"] if p["code"] == "field"]
    assert all(m.startswith("Fill in ") and "“Send a message to a channel”" in m for m in fill)


def test_messages_name_the_step_and_say_what_to_do():
    r = check([trigger(), slack("a"), slack("lonely")], [wire("t", "a")])
    (orphan,) = [p for p in r["problems"] if p["code"] == "orphan"]
    assert "“Send a message to a channel”" in orphan["message"]
    assert "Drag a wire" in orphan["message"]