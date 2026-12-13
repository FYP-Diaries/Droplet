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
  * A run that goes past the time limit (3 minutes) stops as timed_out.
Retries, loops and AI steps come after the evaluation.
"""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from app.services.engine.actions import ActionFailed, ActionRunner
from app.services.engine.chips import Outputs, resolve_config
from app.services.engine.conditions import ConditionError, evaluate
from app.services.engine.graph import Graph
from app.services.node_catalogue import get_definition

TIME_LIMIT_SECONDS = 180
MAX_STORED_BYTES = 100_000  # Baseline 2.6: trim stored input/output above 100 KB
META_KEYS = {"connection_id", "retry_enabled", "retry_times", "retry_wait", "on_failure"}


def _trim(value: Any) -> Any:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text.encode()) <= MAX_STORED_BYTES:
        return value
    return {"trimmed": True, "preview": text[:2000]}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, UTC).isoformat()


def execute(
    snapshot: dict[str, Any],
    *,
    action_runner: ActionRunner,
    clock: Callable[[], float] = time.time,
    time_limit: float = TIME_LIMIT_SECONDS,
) -> dict[str, Any]:
    g = Graph.build(snapshot.get("nodes", []), snapshot.get("edges", []))
    started = clock()
    outputs: Outputs = {}
    live_edges: set[int] = set()
    results: dict[str, dict[str, Any]] = {}
    status, error_category, error_summary = "success", None, None
    stopped = False

    def record(nid, node_status, began, *, input=None, output=None, category=None, message=None):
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

    for nid in g.run_order():
        node = g.nodes[nid]
        if stopped:
            record(nid, "skipped", None, message="Not reached because the run stopped.")
            continue
        if clock() - started > time_limit:
            status, error_category = "timed_out", "timeout"
            error_summary = (
                f"The run took longer than {int(time_limit // 60)} minutes and was stopped."
            )
            stopped = True
            record(nid, "skipped", None, message="Not reached because the run took too long.")
            continue

        is_trigger = node.get("node_type") == "trigger"
        incoming = g.incoming.get(nid, [])
        if not is_trigger and not any(id(e) in live_edges for e in incoming):
            record(nid, "skipped", None, message="Skipped: the path to this step was not taken.")
            continue

        defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))
        label = defn.label if defn else "A step"
        config = node.get("config") or {}
        began = clock()
        resolved: dict[str, Any] = {}
        try:
            if is_trigger:
                if node.get("action_name", "manual") not in (None, "manual"):
                    raise ActionFailed("unknown", "This kind of trigger can't run yet.")
                out: dict[str, Any] = {"started_at": _iso(started)}
                handles = {"main"}
            elif node.get("node_type") == "action":
                resolved = resolve_config(config, outputs)
                params = {k: v for k, v in resolved.items() if k not in META_KEYS}
                out = (
                    action_runner(
                        node.get("provider"),
                        node.get("action_name"),
                        params,
                        node.get("connection_id"),
                    )
                    or {}
                )
                handles = {"main"}
            elif node.get("node_type") == "condition":
                yes = evaluate(config, outputs)
                resolved = {
                    "match": config.get("match", "all"),
                    "rules": len(config.get("rules") or []),
                }
                out = {"path": "yes" if yes else "no"}
                handles = {"true" if yes else "false"}
            else:
                raise ActionFailed("unknown", f"{label} can't run yet.")
        except (ActionFailed, ConditionError) as exc:
            category = exc.category if isinstance(exc, ActionFailed) else "invalid_input"
            message = exc.message if isinstance(exc, ActionFailed) else str(exc)
            record(nid, "failed", began, input=resolved, category=category, message=message)
            if config.get("on_failure") == "skip":
                outputs[nid] = {}
                live_edges.update(
                    id(e) for e in g.outgoing.get(nid, []) if e["sourceHandle"] == "main"
                )
                continue
            status, error_category = "failed", category
            error_summary = f"{label} failed: {message}"
            stopped = True
            continue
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
            continue

        outputs[nid] = out
        record(nid, "success", began, input=resolved, output=out)
        live_edges.update(id(e) for e in g.outgoing.get(nid, []) if e["sourceHandle"] in handles)

    finished = clock()
    return {
        "status": status,
        "error_category": error_category,
        "error_summary": error_summary,
        "started_at": _iso(started),
        "finished_at": _iso(finished),
        "duration_ms": int((finished - started) * 1000),
        # keep the canvas order: results listed in the order steps ran
        "node_results": [results[nid] for nid in g.run_order() if nid in results],
    }