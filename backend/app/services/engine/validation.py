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
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any

from app.core.config import settings
from app.services.engine.graph import Graph
from app.services.node_catalogue import get_definition
from app.services.node_config import validate_config

AccountCheck = Callable[[str, str | None], bool]


@dataclass
class Problem:
    level: str  # "error" or "warning"
    code: str
    message: str
    node_id: str | None = None
    field: str | None = None


def _label(node: dict[str, Any]) -> str:
    defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))
    return defn.label if defn else "This step"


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

    if not g.nodes:
        error("empty", "Add a trigger to start your automation.")
        return _result(problems, g)

    # 5. node limit
    if len(g.nodes) > max_nodes:
        error(
            "too_many_nodes",
            f"An automation can have at most {max_nodes} steps. Remove {len(g.nodes) - max_nodes}.",
        )

    # wires that point at missing steps or leave from an output the step doesn't have
    for e in g.edges:
        if e["source"] not in g.nodes or e["target"] not in g.nodes:
            error(
                "broken_wire",
                "A connection points to a step that no longer exists.",
                e.get("source") if e["source"] in g.nodes else None,
            )
            continue
        src = g.nodes[e["source"]]
        defn = get_definition(src.get("node_type"), src.get("provider"), src.get("action_name"))
        if defn and e["sourceHandle"] not in defn.output_handles:
            error(
                "bad_wire",
                f"{_label(src)} has a connection from an exit it doesn't have. Reconnect it.",
                e["source"],
            )

    # one trigger, as the first node
    triggers = g.triggers()
    if not triggers:
        error("no_trigger", "Add a trigger to start your automation.")
    elif len(triggers) > 1:
        for t in triggers[1:]:
            error("extra_trigger", "An automation can have only one trigger. Remove this one.", t)
    for t in triggers[:1]:
        if any(e["source"] in g.nodes for e in g.incoming.get(t, [])):
            error(
                "trigger_not_first",
                "The trigger must be the first step. Remove the connection into it.",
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
                    f"{_label(node)} can't be reached from the trigger. Connect it to an earlier step.",
                    nid,
                )
            else:
                error("orphan", f"{_label(node)} isn't connected. Connect it or remove it.", nid)

    # 3. no circular wires
    cycle = g.find_cycle()
    if cycle:
        error(
            "cycle",
            "These steps are connected in a circle. Remove one of the connections.",
            cycle[0],
        )

    # 1. configured, and 4. accounts
    for nid, node in g.nodes.items():
        defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))
        if defn is None:
            error("unknown_step", "This step type isn't recognised. Remove it.", nid)
            continue
        if not defn.available:
            error(
                "not_available", f"{defn.label} is coming soon and can't run yet. Remove it.", nid
            )
            continue
        upstream = {
            a: {o.key for o in (_defn_of(g.nodes[a]).outputs if _defn_of(g.nodes[a]) else [])}
            for a in g.ancestors(nid)
        }
        field_labels = {f.key: f.label for f in defn.fields}
        for field_key, message in validate_config(defn, node.get("config") or {}, upstream).items():
            where = field_labels.get(field_key)
            prefix = f"{defn.label}, {where}" if where else defn.label
            error("field", f"{prefix}: {message}", nid, field_key)
        provider = node.get("provider")
        if provider and node.get("node_type") in ("action", "trigger"):
            if not account_ready(provider, node.get("connection_id")):
                error(
                    "no_account",
                    f"{defn.label}: connect a {provider.replace('_', ' ').title()} account first.",
                    nid,
                    "connection_id",
                )

        # warning: If / Else with nothing on its No path
        if node.get("node_type") == "condition":
            handles = {e["sourceHandle"] for e in g.outgoing.get(nid, [])}
            if "false" not in handles:
                problems.append(
                    Problem(
                        "warning",
                        "no_false_path",
                        "Nothing happens when the answer is No. That's fine if intended.",
                        nid,
                    )
                )

    return _result(problems, g)


def _defn_of(node):
    return get_definition(node.get("node_type"), node.get("provider"), node.get("action_name"))


def _result(problems: list[Problem], g: Graph) -> dict[str, Any]:
    bad_nodes = {p.node_id for p in problems if p.level == "error" and p.node_id}
    return {
        "is_valid": not any(p.level == "error" for p in problems),
        "problems": [asdict(p) for p in problems],
        "node_validity": {nid: nid not in bad_nodes for nid in g.nodes},
    }