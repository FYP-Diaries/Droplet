"""Chips: results of earlier steps placed inside a form value.

A chip-capable value is either a plain string, or a list of pieces:
  {"text": "Run started at "}
  {"chip": {"node_id": "trigger", "output": "started_at"}}
To fill it, each chip is replaced by that step's output and the pieces
are joined into one string.
"""

import json
from typing import Any

# node_id -> that step's output dict
Outputs = dict[str, dict[str, Any]]


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def chip_value(chip: dict[str, Any], outputs: Outputs) -> Any:
    return outputs.get(chip.get("node_id"), {}).get(chip.get("output"))


def resolve(value: Any, outputs: Outputs) -> Any:
    """Fill the chips in one value. Plain values pass through unchanged."""
    if not isinstance(value, list) or not all(isinstance(p, dict) for p in value):
        return value
    if not any("chip" in p or "text" in p for p in value):
        return value
    parts = []
    for piece in value:
        if "chip" in piece:
            parts.append(_to_text(chip_value(piece["chip"], outputs)))
        else:
            parts.append(str(piece.get("text", "")))
    return "".join(parts)


def resolve_config(
    config: dict[str, Any], outputs: Outputs, skip: set[str] = frozenset()
) -> dict[str, Any]:
    """Fill the chips in every field of a node's form, except the keys in skip."""
    return {k: (v if k in skip else resolve(v, outputs)) for k, v in config.items()}