"""For each item: repeating steps once per item in a list.

A loop step has two exits:
  each: the steps wired here run once for every item (the loop's "body").
  done: the steps wired here run once, after the last item.
Inside the body, the loop step's outputs are the current item and its
number (1, 2, 3 ...), so chips such as "Current item" fill in per item.

Rules kept simple for people who are new to this:
  * at most MAX_LOOP_ITEMS items (core/config.py);
  * no loop inside another loop;
  * a body step can't also be reached from "done".
"""

import json
from typing import Any

from app.core.config import settings
from app.services.engine.chips import Outputs, chip_value, resolve
from app.services.engine.graph import Graph

# Keys a list often sits under in an app's output, such as a sheet's "rows".
LIST_KEYS = ("items", "rows", "values", "list", "results", "files")


class LoopError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def body_of(g: Graph, loop_id: str) -> set[str]:
    """The steps that repeat: everything reached from the loop's Each exit."""
    body: set[str] = set()
    for e in g.outgoing.get(loop_id, []):
        if e["sourceHandle"] == "each" and e["target"] in g.nodes:
            body |= g.reachable_from(e["target"])
    body.discard(loop_id)
    return body


def after_of(g: Graph, loop_id: str) -> set[str]:
    """The steps reached from the loop's Done exit."""
    after: set[str] = set()
    for e in g.outgoing.get(loop_id, []):
        if e["sourceHandle"] == "done" and e["target"] in g.nodes:
            after |= g.reachable_from(e["target"])
    return after


def without_back_wires(nodes: list[dict], edges: list[dict]) -> list[dict]:
    """Drops wires from a loop's body back into the loop.

    People sometimes draw the last step back to the loop to show "repeat".
    The engine repeats the body anyway, so those wires are ignored.
    """
    g = Graph.build(nodes, edges)
    loops = [nid for nid, n in g.nodes.items() if n.get("node_type") == "loop"]
    bodies = {lid: body_of(g, lid) for lid in loops}
    return [
        e
        for e in edges
        if not (e.get("target") in bodies and e.get("source") in bodies[e["target"]])
    ]


def _as_list(value: Any) -> list | None:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in LIST_KEYS:
            if isinstance(value.get(key), list):
                return value[key]
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
            if isinstance(parsed, list):
                return parsed
        # One item per line, or per comma when it's all on one line.
        parts = text.splitlines() if "\n" in text else text.split(",")
        return [p.strip() for p in parts if p.strip()]
    return None


def items_from(value: Any, outputs: Outputs) -> list:
    """The list a loop goes through, from its "List to go through" field.

    A field holding just one chip keeps that output's real value (a list of
    rows stays a list). Anything else is filled in as text and split up.
    """
    if (
        isinstance(value, list)
        and len(value) == 1
        and isinstance(value[0], dict)
        and "chip" in value[0]
    ):
        raw = chip_value(value[0]["chip"], outputs)
    else:
        raw = resolve(value, outputs)
    items = _as_list(raw)
    if items is None:
        raise LoopError(
            "The list to go through isn't a list. Pick a list from an earlier step."
        )
    if len(items) > settings.MAX_LOOP_ITEMS:
        raise LoopError(
            f"The list has {len(items)} items. For each item can go through at most "
            f"{settings.MAX_LOOP_ITEMS}."
        )
    return items


def check_loops(g: Graph) -> list[tuple[str, str]]:
    """Problems with loops, as (node_id, message) pairs, for validation."""
    problems = []
    loops = [nid for nid, n in g.nodes.items() if n.get("node_type") == "loop"]
    for lid in loops:
        body = body_of(g, lid)
        if not body:
            problems.append((lid, "Connect the steps to repeat to the Each item exit."))
            continue
        if any(g.nodes[b].get("node_type") == "loop" for b in body):
            problems.append((lid, "A For each item can't sit inside another one yet."))
        if any(g.nodes[b].get("node_type") == "trigger" for b in body):
            problems.append((lid, "The start step can't be inside a For each item."))
        if body & after_of(g, lid):
            problems.append(
                (
                    lid,
                    "A step can't be both repeated (Each item) and run once after (Done).",
                )
            )
    return problems
