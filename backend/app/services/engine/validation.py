"""Workflow validation (Baseline 2.4).

A workflow is valid when:
  1. every node is configured (same rules as the form drawer: node_config);
  2. every node after the trigger is reachable from it, and there are no
     orphan nodes;
  3. there are no circular wires (repeating only through a loop node);
  4. every app node has a connected account;
  5. the node count is within the limit (a setting, 7 for now).
Also: one trigger, as the first node. An unwired No path on an If / Else
is a warning, not an error.

Each problem names its node_id (or None for whole-workflow problems), so
the bottom row can list them and jump to the node on the canvas.

Levels (shared with the frontend, see plan/demo-eve-15dec.md):
  "todo"    a step that simply isn't finished yet: not wired in, or a
            required field still empty. Normal while building; shown calmly.
  "error"   a real mistake to fix. Both "todo" and "error" stop a run.
  "warning" worth knowing, but the workflow can still run.
Every message is written for someone who has never automated anything:
it names the step in quotes and says what to do.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from app.core.config import settings
from app.services.engine.graph import Graph
from app.services.engine.loops import check_loops
from app.services.node_catalogue import get_definition
from app.services.node_config import validate_config

AccountCheck = Callable[[str, str | None], bool]


@dataclass
class Problem:
    level: str  # "todo", "error" or "warning"
    code: str
    message: str
    node_id: str | None = None
    field: str | None = None


def _label(node: dict[str, Any]) -> str:
    defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))
    return f"“{defn.label}”" if defn else "This step"


REQUIRED = "This is required."


def validate_workflow(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    *,
    account_ready: AccountCheck,
    max_nodes: int | None = None,
) -> dict[str, Any]:
    """Check a workflow. Returns {is_valid, problems, node_validity}."""
    max_nodes = settings.MAX_NODES_PER_WORKFLOW if max_nodes is None else max_nodes
    g = Graph.build(nodes, edges)
    problems: list[Problem] = []

    def error(code, message, node_id=None, field=None):
        problems.append(Problem("error", code, message, node_id, field))

    def todo(code, message, node_id=None, field=None):
        problems.append(Problem("todo", code, message, node_id, field))

    if not g.nodes:
        todo("empty", "Your workflow is empty. Add “Run by hand” from Add a step to begin.")
        return _result(problems, g)

    # 5. node limit
    if len(g.nodes) > max_nodes:
        error(
            "too_many_nodes",
            f"A workflow can have up to {max_nodes} steps. Delete {len(g.nodes) - max_nodes} to continue.",
        )

    # wires that point at missing steps or leave from an output the step doesn't have
    for e in g.edges:
        if e["source"] not in g.nodes or e["target"] not in g.nodes:
            error(
                "broken_wire",
                "A wire points to a step that was deleted. Click the wire and press Delete.",
                e.get("source") if e["source"] in g.nodes else None,
            )
            continue
        src = g.nodes[e["source"]]
        defn = get_definition(src.get("node_type"), src.get("provider"), src.get("action_name"))
        if defn and e["sourceHandle"] not in defn.output_handles:
            error(
                "bad_wire",
                f"A wire leaves {_label(src)} from an exit it doesn't have. Delete the wire and draw it again.",
                e["source"],
            )

    # one trigger, as the first node
    triggers = g.triggers()
    if not triggers:
        error("no_trigger", "Every workflow needs a start step. Add “Run by hand” from Add a step.")
    elif len(triggers) > 1:
        for t in triggers[1:]:
            error("extra_trigger", "A workflow can only start one way. Delete this extra start step.", t)
    for t in triggers[:1]:
        if any(e["source"] in g.nodes for e in g.incoming.get(t, [])):
            error(
                "trigger_not_first",
                f"Nothing can come before the start step. Delete the wire going into {_label(g.nodes[t])}.",
                t,
            )

    # 2. reachable, no orphans
    if triggers:
        reachable = g.reachable_from(triggers[0])
        for nid, node in g.nodes.items():
            if nid in reachable or node.get("node_type") == "trigger":
                continue
            linked = g.incoming.get(nid) or g.outgoing.get(nid)
            if linked:
                error(
                    "unreachable",
                    f"{_label(node)} isn't linked to the start step. Draw a wire into it from an earlier step.",
                    nid,
                )
            else:
                todo(
                    "orphan",
                    f"{_label(node)} isn't connected yet. Drag a wire into it from the step that should run before it.",
                    nid,
                )

    # 3. no circular wires
    cycle = g.find_cycle()
    if cycle:
        error(
            "cycle",
            "These steps loop back on themselves, so the workflow would never finish. Delete one of the red wires.",
            cycle[0],
        )

    for loop_id, message in check_loops(g):
        error("loop", message, loop_id)

    # 1. configured, and 4. accounts
    for nid, node in g.nodes.items():
        defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))
        if defn is None:
            error("unknown_step", "Droplet doesn't recognise this step. Delete it.", nid)
            continue
        if not defn.available:
            error(
                "not_available", f"“{defn.label}” is coming soon and can't run yet. Delete it for now.", nid
            )
            continue
        upstream = {
            a: {o.key for o in (_defn_of(g.nodes[a]).outputs if _defn_of(g.nodes[a]) else [])}
            for a in g.ancestors(nid)
        }
        field_labels = {f.key: f.label for f in defn.fields}
        for field_key, message in validate_config(defn, node.get("config") or {}, upstream).items():
            where = field_labels.get(field_key)
            step = f"“{defn.label}”"
            if message == REQUIRED:
                what = where or "the missing setting"
                todo("field", f"Fill in {what} in {step}.", nid, field_key)
            else:
                where_text = f"{where} in {step}" if where else step
                error("field", f"Check {where_text}: {message}", nid, field_key)
        provider = node.get("provider")
        if provider and node.get("node_type") in ("action", "trigger"):
            if not account_ready(provider, node.get("connection_id")):
                error(
                    "no_account",
                    f"Connect your {provider.replace('_', ' ').title()} account before using “{defn.label}”.",
                    nid,
                    "connection_id",
                )

        # a schedule must be one of the presets Droplet runs (D-18)
        if node.get("node_type") == "trigger" and node.get("action_name") == "schedule":
            config = node.get("config") or {}
            if config.get("frequency"):
                from app.services.engine.schedules import ScheduleError, check_config

                try:
                    check_config(config)
                except ScheduleError as exc:
                    error("schedule", exc.message, nid, "frequency")

        # warning: If / Else with nothing on its No path
        if node.get("node_type") == "condition":
            handles = {e["sourceHandle"] for e in g.outgoing.get(nid, [])}
            if "false" not in handles:
                problems.append(
                    Problem(
                        "warning",
                        "no_false_path",
                        "Nothing happens when the answer is No. That's fine if you only need the Yes path.",
                        nid,
                    )
                )

    return _result(problems, g)


def _defn_of(node):
    return get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))


def _result(problems: list[Problem], g: Graph) -> dict[str, Any]:
    blocking = ("error", "todo")
    bad_nodes = {p.node_id for p in problems if p.level in blocking and p.node_id}
    return {
        "is_valid": not any(p.level in blocking for p in problems),
        "problems": [asdict(p) for p in problems],
        "node_validity": {nid: nid not in bad_nodes for nid in g.nodes},
    }