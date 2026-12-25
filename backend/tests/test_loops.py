"""For each item: the engine repeats the Each steps once per item, then carries on from Done."""

import pytest

from app.core.config import settings
from app.services.engine.graph import Graph
from app.services.engine.loops import LoopError, check_loops, items_from
from app.services.engine.runner import execute

ROWS = {"chip": {"node_id": "read", "output": "rows"}}
ITEM = {"chip": {"node_id": "loop", "output": "item"}}


def node(nid, node_type, config=None, **extra):
    return {"node_id": nid, "node_type": node_type, "config": config or {}, **extra}


def wire(source, target, handle="main"):
    return {"source": source, "target": target, "sourceHandle": handle}


def certificate_flow(rows, back_wire=False):
    """Read rows -> For each row: make a doc -> Done: post one Slack message."""
    nodes = [
        node("t", "trigger", action_name="manual"),
        node("read", "action", provider="google_sheets", action_name="read_rows"),
        node("loop", "loop", {"items": [ROWS]}),
        node(
            "doc",
            "action",
            {"text": [{"text": "Certificate for "}, ITEM]},
            provider="google_docs",
            action_name="create",
        ),
        node(
            "slack",
            "action",
            {"text": "All done"},
            provider="slack",
            action_name="send",
        ),
    ]
    edges = [
        wire("t", "read"),
        wire("read", "loop"),
        wire("loop", "doc", "each"),
        wire("loop", "slack", "done"),
    ]
    if back_wire:
        edges.append(wire("doc", "loop"))
    calls = []

    def runner(provider, action, params, connection_id):
        calls.append((provider, params.get("text")))
        return {"rows": rows} if action == "read_rows" else {"ok": True}

    return {"nodes": nodes, "edges": edges}, runner, calls


def test_each_item_runs_the_body_then_done_runs_once():
    snapshot, runner, calls = certificate_flow(["Ali", "Sara", "Zain"])
    out = execute(snapshot, action_runner=runner)
    assert out["status"] == "success"
    docs = [text for provider, text in calls if provider == "google_docs"]
    assert docs == [
        "Certificate for Ali",
        "Certificate for Sara",
        "Certificate for Zain",
    ]
    assert [p for p, _ in calls].count("slack") == 1
    results = {r["node_id"]: r for r in out["node_results"]}
    assert results["doc"]["message"] == "Ran 3 of 3 times."
    assert results["loop"]["output"]["count"] == 3


def test_a_wire_drawn_back_to_the_loop_is_ignored():
    snapshot, runner, calls = certificate_flow(["Ali", "Sara"], back_wire=True)
    assert execute(snapshot, action_runner=runner)["status"] == "success"
    assert [p for p, _ in calls].count("google_docs") == 2


def test_empty_list_skips_the_body_and_carries_on():
    snapshot, runner, calls = certificate_flow([])
    out = execute(snapshot, action_runner=runner)
    results = {r["node_id"]: r for r in out["node_results"]}
    assert out["status"] == "success"
    assert results["doc"]["status"] == "skipped"
    assert [p for p, _ in calls].count("slack") == 1


def test_a_failing_item_stops_the_run():
    snapshot, _, _ = certificate_flow(["Ali", "Sara"])

    def runner(provider, action, params, connection_id):
        if action == "read_rows":
            return {"rows": ["Ali", "Sara"]}
        if "Sara" in (params.get("text") or ""):
            from app.services.engine.actions import ActionFailed

            raise ActionFailed("invalid_input", "That name can't be used.")
        return {}

    out = execute(snapshot, action_runner=runner)
    results = {r["node_id"]: r for r in out["node_results"]}
    assert out["status"] == "failed"
    assert (
        results["doc"]["status"] == "failed" and results["slack"]["status"] == "skipped"
    )


def test_rows_of_values_work_as_items():
    snapshot, runner, calls = certificate_flow([["Ali", "CS"], ["Sara", "IT"]])
    assert execute(snapshot, action_runner=runner)["status"] == "success"
    assert sum(1 for p, _ in calls if p == "google_docs") == 2


@pytest.mark.parametrize(
    "value,expected",
    [
        ("Ali\nSara\n", ["Ali", "Sara"]),
        ("Ali, Sara", ["Ali", "Sara"]),
        ('["a", "b"]', ["a", "b"]),
        ("", []),
    ],
)
def test_text_lists_are_split(value, expected):
    assert items_from(value, {}) == expected


def test_too_many_items_is_a_plain_error():
    with pytest.raises(LoopError, match=str(settings.MAX_LOOP_ITEMS)):
        items_from(list(range(settings.MAX_LOOP_ITEMS + 1)), {})


def test_validation_explains_loop_mistakes():
    g = Graph.build(
        [node("t", "trigger"), node("loop", "loop"), node("a", "action")],
        [wire("t", "loop"), wire("loop", "a", "done")],
    )
    assert check_loops(g) == [
        ("loop", "Connect the steps to repeat to the Each item exit.")
    ]
    g = Graph.build(
        [
            node("t", "trigger"),
            node("l1", "loop"),
            node("l2", "loop"),
            node("a", "action"),
        ],
        [wire("t", "l1"), wire("l1", "l2", "each"), wire("l2", "a", "each")],
    )
    assert any("inside another" in m for _, m in check_loops(g))
