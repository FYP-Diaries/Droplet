"""Runs one workflow, step by step (minimal engine for 12 December).

execute() is pure: it takes the graph a run uses (graph_snapshot) and
returns the run's outcome. It never touches the database, so it is easy
to test; run_service.py stores the result.

How a run moves:
  * Steps run in wire order; a step runs once every step before it is done.
  * A step runs only if at least one wire into it is "live". The trigger
    makes its wires live; an If / Else makes only its Yes or its No wires
    live. Steps with no live wire in are marked "skipped".
  * Chips in a step's form are filled with outputs of earlier steps first.
  * If a step fails, the run stops (default) or, if the step's form says
    "skip this step and continue", carries on. Steps never reached are
    "skipped".
  * An AI Agent step asks the AI (agent.py). Each call uses one of the
    day's runs (D-15); with none left the step fails with a plain message.
  * A For each item step runs the steps on its Each exit once per item
    (loops.py), then makes its Done wires live. A repeated step's result
    shows how many times it ran.
  * An app or AI step whose form says "Try again if this step fails" is
    tried again (1 to 3 times, waiting 5 s, 30 s or 1 min) when the error is
    one the error catalogue marks as worth retrying (a network blip, the app
    asking to slow down). A wait that would pass the time limit isn't taken.
  * A run that goes past the time limit (3 minutes) stops as timed_out.
Limits come from core/config.py.
"""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.services.engine.actions import ActionFailed, ActionRunner
from app.services.engine.agent import AgentRunner, default_agent_runner, run_agent_step
from app.services.engine.chips import Outputs, resolve_config
from app.services.engine.conditions import ConditionError, evaluate
from app.services.engine.graph import Graph
from app.services.engine.loops import LoopError, body_of, items_from, without_back_wires
from app.services.error_catalogue import CATALOGUE
from app.services.node_catalogue import get_definition

TRIGGERS_THAT_RUN = {"manual", "schedule"}
META_KEYS = {
    "connection_id",
    "retry_enabled",
    "retry_times",
    "retry_wait",
    "on_failure",
}
RETRY_WAITS = {"5s": 5, "30s": 30, "1m": 60}
RETRY_KINDS = {"action", "ai_agent"}


def retry_plan(config: dict[str, Any]) -> tuple[int, float]:
    """(extra tries, seconds to wait between them) from a step's form."""
    if not config.get("retry_enabled"):
        return 0, 0
    try:
        times = max(1, min(3, int(config.get("retry_times") or 1)))
    except (TypeError, ValueError):
        times = 1
    return times, RETRY_WAITS.get(config.get("retry_wait") or "5s", 5)


def worth_retrying(category: str | None) -> bool:
    return bool(CATALOGUE.get(category or "", {}).get("retry"))


def _trim(value: Any) -> Any:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text.encode()) <= settings.MAX_STORED_BYTES:
        return value
    return {"trimmed": True, "preview": text[:2000]}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).isoformat()


def execute(
    snapshot: dict[str, Any],
    *,
    action_runner: ActionRunner,
    agent_runner: AgentRunner | None = None,
    ai_allowance: int | None = None,
    trigger_data: dict[str, Any] | None = None,
    clock: Callable[[], float] = time.time,
    time_limit: float | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Run a graph snapshot. ai_allowance is how many AI Agent calls are still
    allowed today (None: no limit, for tests). trigger_data is merged into the
    trigger's outputs (a schedule's planned time, a portal event's fields)."""
    time_limit = settings.RUN_TIME_LIMIT_SECONDS if time_limit is None else time_limit
    ai_calls = 0
    nodes = snapshot.get("nodes", [])
    g = Graph.build(nodes, without_back_wires(nodes, snapshot.get("edges", [])))
    order = g.run_order()
    started = clock()
    outputs: Outputs = {}
    live_edges: set[int] = set()
    results: dict[str, dict[str, Any]] = {}
    status, error_category, error_summary = "success", None, None
    stopped = False
    in_a_loop = {
        b
        for nid, n in g.nodes.items()
        if n.get("node_type") == "loop"
        for b in body_of(g, nid)
    }

    def record(
        nid, node_status, began, *, input=None, output=None, category=None, message=None
    ):
        results[nid] = {
            "node_id": nid,
            "status": node_status,
            "attempts": 1 if node_status in ("success", "failed") else 0,
            "duration_ms": int((clock() - began) * 1000) if began else 0,
            "input": _trim(input),
            "output": _trim(output),
            "error_category": category,
            "message": message,
        }

    def go_live(nid, handles):
        live_edges.update(
            id(e) for e in g.outgoing.get(nid, []) if e["sourceHandle"] in handles
        )

    def do_step(nid, node, config, label):
        """Runs one step. Returns (input, output, live exits)."""
        nonlocal ai_calls
        if node.get("node_type") == "trigger":
            if node.get("provider"):  # an app's start: its new item is in trigger_data
                if not trigger_data:
                    raise ActionFailed(
                        "invalid_input",
                        "This start needs something new from the app to run on.",
                    )
            elif (node.get("action_name") or "manual") not in TRIGGERS_THAT_RUN:
                raise ActionFailed("unknown", "This kind of trigger can't run yet.")
            return {}, {"started_at": _iso(started), **(trigger_data or {})}, {"main"}
        if node.get("node_type") == "ai_agent":
            resolved = resolve_config(config, outputs)
            if ai_allowance is not None and ai_calls >= ai_allowance:
                used_up = ActionFailed(
                    "rate_limit",
                    f"You've used all {settings.DAILY_RUN_LIMIT} runs and AI calls for today. "
                    "They reset at midnight.",
                )
                used_up.final = True  # trying again today won't help
                raise used_up
            ai_calls += 1
            params = {k: v for k, v in resolved.items() if k not in META_KEYS}
            return (
                resolved,
                run_agent_step(params, agent_runner or default_agent_runner()),
                {"main"},
            )
        if node.get("node_type") == "action":
            resolved = resolve_config(config, outputs)
            params = {k: v for k, v in resolved.items() if k not in META_KEYS}
            out = action_runner(
                node.get("provider"),
                node.get("action_name"),
                params,
                node.get("connection_id"),
            )
            return resolved, out or {}, {"main"}
        if node.get("node_type") == "condition":
            yes = evaluate(config, outputs)
            resolved = {
                "match": config.get("match", "all"),
                "rules": len(config.get("rules") or []),
            }
            return (
                resolved,
                {"path": "yes" if yes else "no"},
                {"true" if yes else "false"},
            )
        raise ActionFailed("unknown", f"{label} can't run yet.")

    def run_one(nid) -> None:
        """Runs one step if a wire into it is live, and records the result."""
        nonlocal status, error_category, error_summary, stopped
        node = g.nodes[nid]
        if stopped:
            record(nid, "skipped", None, message="Not reached because the run stopped.")
            return
        if clock() - started > time_limit:
            status, error_category = "timed_out", "timeout"
            error_summary = f"The run took longer than {int(time_limit // 60)} minutes and was stopped."
            stopped = True
            record(
                nid,
                "skipped",
                None,
                message="Not reached because the run took too long.",
            )
            return
        if node.get("node_type") != "trigger" and not any(
            id(e) in live_edges for e in g.incoming.get(nid, [])
        ):
            record(
                nid,
                "skipped",
                None,
                message="Skipped: the path to this step was not taken.",
            )
            return

        defn = get_definition(
            node.get("node_type"), node.get("provider"), node.get("action_name")
        )
        label = defn.label if defn else "A step"
        config = node.get("config") or {}
        began = clock()
        resolved: dict[str, Any] = {}
        try:
            if node.get("node_type") == "loop":
                run_loop(nid, config, began)
                return
            resolved, out, handles, tries = with_retries(nid, node, config, label)
        except (ActionFailed, ConditionError, LoopError) as exc:
            category = (
                exc.category if isinstance(exc, ActionFailed) else "invalid_input"
            )
            message = (
                exc.message if isinstance(exc, (ActionFailed, LoopError)) else str(exc)
            )
            record(
                nid, "failed", began, input=resolved, category=category, message=message
            )
            results[nid]["attempts"] = getattr(exc, "tries", 1)
            if config.get("on_failure") == "skip":
                outputs[nid] = {}
                go_live(nid, {"main"})
                return
            status, error_category = "failed", category
            error_summary = f"{label} failed: {message}"
            stopped = True
            return
        except Exception as exc:  # never let one bad step crash the worker
            record(
                nid,
                "failed",
                began,
                input=resolved,
                category="unknown",
                message="Something unexpected went wrong in this step.",
            )
            status, error_category = "failed", "unknown"
            error_summary = f"{label} failed unexpectedly ({type(exc).__name__})."
            stopped = True
            return
        outputs[nid] = out
        record(nid, "success", began, input=resolved, output=out)
        results[nid]["attempts"] = tries
        if tries > 1:
            results[nid]["message"] = f"Worked on try {tries}."
        go_live(nid, handles)

    def with_retries(nid, node, config, label):
        """do_step, tried again when the form asks for it and the error allows it."""
        extra, wait = (
            retry_plan(config) if node.get("node_type") in RETRY_KINDS else (0, 0)
        )
        tries = 0
        while True:
            tries += 1
            try:
                return (*do_step(nid, node, config, label), tries)
            except ActionFailed as exc:
                out_of_time = clock() + wait - started > time_limit
                final = getattr(exc, "final", False)
                if (
                    tries > extra
                    or final
                    or not worth_retrying(exc.category)
                    or out_of_time
                ):
                    exc.tries = tries
                    if tries > 1:
                        exc.message = f"{exc.message} (tried {tries} times)"
                    raise
                sleep(wait)

    def run_loop(nid, config, began) -> None:
        items = items_from(config.get("items"), outputs)
        body = [b for b in order if b in body_of(g, nid)]
        ran = {b: 0 for b in body}
        last: dict[str, dict[str, Any]] = {}
        for i, item in enumerate(items, start=1):
            # Each pass starts fresh: only the loop's Each wires are live.
            body_edges = {id(e) for b in body for e in g.outgoing.get(b, [])}
            live_edges.difference_update(body_edges)
            outputs[nid] = {"item": item, "index": i, "count": len(items)}
            go_live(nid, {"each"})
            for b in body:
                results.pop(b, None)
                run_one(b)
                if results[b]["status"] == "success":
                    ran[b] += 1
                last[b] = results[b]
            if stopped:
                break
        for b in body:
            if b in last:
                results[b] = {**last[b], "attempts": ran[b]}
                if len(items) > 1 and last[b]["status"] != "failed":
                    results[b]["message"] = f"Ran {ran[b]} of {len(items)} times."
            else:
                record(b, "skipped", None, message="Skipped: the list was empty.")
        out = {
            "count": len(items),
            "item": items[-1] if items else None,
            "index": len(items),
        }
        outputs[nid] = out
        if stopped:
            record(
                nid,
                "failed",
                began,
                input={"items": len(items)},
                output=out,
                category=error_category,
                message="Stopped part way through the list.",
            )
            return
        record(nid, "success", began, input={"items": len(items)}, output=out)
        go_live(nid, {"done"})

    for nid in order:
        if nid not in in_a_loop:
            run_one(nid)

    finished = clock()
    return {
        "status": status,
        "error_category": error_category,
        "error_summary": error_summary,
        "started_at": _iso(started),
        "finished_at": _iso(finished),
        "duration_ms": int((finished - started) * 1000),
        "ai_calls": ai_calls,
        # keep the canvas order: results listed in the order steps ran
        "node_results": [results[nid] for nid in order if nid in results],
    }
