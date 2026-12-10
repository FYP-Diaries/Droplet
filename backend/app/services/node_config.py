"""Checks a node's form values against its node-type definition.

The same rules run in two places:
  * the form drawer, to show a plain message under a field as the user types;
  * workflow validation (Baseline 2.4, "every node is configured"), which
    calls `is_configured` for each node.

How values are stored in nodes.config (the user never sees this):
  * plain fields: the value itself (str, number, bool, list of str);
  * fields with accepts_chips: either a plain string, or a list of pieces,
    each {"text": "..."} or {"chip": {"node_id": "n1", "output": "text"}};
  * the condition's "rules" field: a list of
    {"value_type": "text"|"number"|"yes_no", "left": pieces,
     "operator": "<operator value>", "right": pieces}.
"""

import re
from typing import Any

from app.models.node_types import FieldDef, NodeTypeDef
from app.services.node_catalogue import CONDITION_OPERATORS, UNARY_OPERATORS

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# upstream: node_id -> set of output keys that node offers (only nodes that come
# before this one). None skips the chip check, e.g. when the canvas isn't known.
Upstream = dict[str, set[str]] | None


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, list):
        return len(value) == 0 or all(_is_blank_piece(p) for p in value)
    return False


def _is_blank_piece(piece: Any) -> bool:
    if isinstance(piece, dict):
        if "chip" in piece:
            return False
        return str(piece.get("text", "")).strip() == ""
    return _is_blank(piece)


def _is_visible(field: FieldDef, config: dict[str, Any], defn: NodeTypeDef) -> bool:
    if field.show_if is None:
        return True
    current = config.get(field.show_if.field)
    if current is None:
        parent = next((f for f in defn.fields if f.key == field.show_if.field), None)
        current = parent.default if parent else None
    return current in field.show_if.equals


def _check_pieces(value: Any, upstream: Upstream) -> str | None:
    """Check a chip-capable value. Returns a message, or None when fine."""
    if isinstance(value, str):
        return None
    if not isinstance(value, list):
        return "This value could not be read. Please re-enter it."
    for piece in value:
        if not isinstance(piece, dict) or ("text" not in piece and "chip" not in piece):
            return "This value could not be read. Please re-enter it."
        chip = piece.get("chip")
        if chip is None:
            continue
        if not isinstance(chip, dict) or not chip.get("node_id") or not chip.get("output"):
            return "One of the inserted results is broken. Remove it and add it again."
        if upstream is not None:
            outputs = upstream.get(chip["node_id"])
            if outputs is None:
                return "This uses a result from a step that is no longer before this one. Remove it."
            if chip["output"] not in outputs:
                return "This uses a result that step no longer gives. Remove it."
    return None


def _check_rules(field: FieldDef, value: Any, upstream: Upstream) -> str | None:
    if not isinstance(value, list):
        return "Add at least one rule."
    if field.min is not None and len(value) < field.min:
        return "Add at least one rule."
    if field.max is not None and len(value) > field.max:
        return f"You can have at most {int(field.max)} rules."
    for i, rule in enumerate(value, start=1):
        if not isinstance(rule, dict):
            return f"Rule {i} could not be read. Please set it again."
        value_type = rule.get("value_type")
        if value_type not in CONDITION_OPERATORS:
            return f"Rule {i}: choose what kind of value to compare."
        if _is_blank(rule.get("left")):
            return f"Rule {i}: choose what to check."
        operators = {o.value for o in CONDITION_OPERATORS[value_type]}
        operator = rule.get("operator")
        if operator not in operators:
            return f"Rule {i}: choose how to compare."
        if operator not in UNARY_OPERATORS:
            right = rule.get("right")
            if _is_blank(right):
                return f"Rule {i}: enter a value to compare with."
            if value_type == "number" and isinstance(right, str):
                try:
                    float(right)
                except ValueError:
                    return f"Rule {i}: enter a number."
        for side in ("left", "right"):
            message = _check_pieces(rule.get(side), upstream) if rule.get(side) is not None else None
            if message:
                return f"Rule {i}: {message}"
    return None


def check_field(field: FieldDef, value: Any, upstream: Upstream = None) -> str | None:
    """Check one visible field's value. Returns a plain message, or None when fine."""
    blank = (value is None or value == []) if field.kind == "rules" else _is_blank(value)
    if blank:
        if field.required and field.kind != "connection":
            return "This is required."
        return None

    kind = field.kind
    if kind == "rules":
        return _check_rules(field, value, upstream)

    if field.accepts_chips:
        message = _check_pieces(value, upstream)
        if message:
            return message
        if isinstance(value, list):
            return None  # length limits apply only to plain text

    if kind in ("text", "long_text", "remote_select", "connection", "date_time"):
        if not isinstance(value, str):
            return "This value could not be read. Please re-enter it."
        if field.max is not None and len(value) > field.max:
            return f"Keep this under {int(field.max)} characters."
        return None

    if kind == "number":
        if isinstance(value, bool):
            return "Enter a number."
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "Enter a number."
        if field.min is not None and number < field.min:
            return f"Enter {field.min:g} or more."
        if field.max is not None and number > field.max:
            return f"Enter {field.max:g} or less."
        return None

    if kind == "toggle":
        return None if isinstance(value, bool) else "Switch this on or off."

    if kind == "select":
        allowed = {o.value for o in field.options}
        return None if value in allowed else "Choose one of the options."

    if kind == "multi_select":
        allowed = {o.value for o in field.options}
        if not isinstance(value, list) or any(v not in allowed for v in value):
            return "Choose from the options."
        if field.min is not None and len(value) < field.min:
            return "Choose at least one."
        return None

    if kind == "time":
        return None if isinstance(value, str) and TIME_RE.match(value) else "Enter a time like 09:30."

    if kind == "string_list":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            return "This value could not be read. Please re-enter it."
        filled = [v for v in value if v.strip()]
        if field.min is not None and len(filled) < field.min:
            return f"Add at least {int(field.min)} options."
        return None

    return None


def validate_config(defn: NodeTypeDef, config: dict[str, Any] | None, upstream: Upstream = None) -> dict[str, str]:
    """Return {field_key: message} for every visible field that has a problem."""
    config = config or {}
    errors: dict[str, str] = {}
    for field in defn.fields:
        if not _is_visible(field, config, defn):
            continue
        message = check_field(field, config.get(field.key), upstream)
        if message:
            errors[field.key] = message
    return errors


def is_configured(defn: NodeTypeDef, config: dict[str, Any] | None, upstream: Upstream = None) -> bool:
    return not validate_config(defn, config, upstream)