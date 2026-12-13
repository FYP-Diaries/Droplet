"""If / Else evaluation (Baseline 2.5).

The form stores up to 5 rules, joined by "all" (AND) or "any" (OR):
  {"value_type": "text" | "number" | "yes_no",
   "left": pieces, "operator": "...", "right": pieces}
Both sides are filled with chips first, then compared by value type.
"""

from typing import Any

from app.services.engine.chips import Outputs, resolve

YES_WORDS = {"yes", "true", "1", "y", "on"}
NO_WORDS = {"no", "false", "0", "n", "off", ""}


class ConditionError(Exception):
    """A rule could not be checked, e.g. a value that should be a number isn't."""


def _text(value: Any) -> str:
    resolved = resolve(value, {}) if not isinstance(value, str) else value
    return "" if resolved is None else str(resolved)


def _number(value: str, rule_no: int) -> float:
    try:
        return float(value.strip())
    except ValueError:
        raise ConditionError(f'Rule {rule_no}: "{value}" is not a number.') from None


def _yes_no(value: str, rule_no: int) -> bool:
    word = value.strip().lower()
    if word in YES_WORDS:
        return True
    if word in NO_WORDS:
        return False
    raise ConditionError(f'Rule {rule_no}: "{value}" is not yes or no.')


def check_rule(rule: dict[str, Any], outputs: Outputs, rule_no: int) -> bool:
    left = _text(resolve(rule.get("left"), outputs))
    right = _text(resolve(rule.get("right"), outputs))
    op = rule.get("operator")
    kind = rule.get("value_type")

    if kind == "text":
        a, b = left.strip(), right.strip()
        ops = {
            "equals": lambda: a == b,
            "not_equals": lambda: a != b,
            "contains": lambda: b in a,
            "not_contains": lambda: b not in a,
            "is_empty": lambda: a == "",
            "is_not_empty": lambda: a != "",
        }
    elif kind == "number":
        ops = {
            "eq": lambda: _number(left, rule_no) == _number(right, rule_no),
            "ne": lambda: _number(left, rule_no) != _number(right, rule_no),
            "gt": lambda: _number(left, rule_no) > _number(right, rule_no),
            "gte": lambda: _number(left, rule_no) >= _number(right, rule_no),
            "lt": lambda: _number(left, rule_no) < _number(right, rule_no),
            "lte": lambda: _number(left, rule_no) <= _number(right, rule_no),
        }
    elif kind == "yes_no":
        ops = {
            "is_true": lambda: _yes_no(left, rule_no) is True,
            "is_false": lambda: _yes_no(left, rule_no) is False,
        }
    else:
        raise ConditionError(f"Rule {rule_no}: unknown kind of value.")

    if op not in ops:
        raise ConditionError(f"Rule {rule_no}: unknown way to compare.")
    return ops[op]()


def evaluate(config: dict[str, Any], outputs: Outputs) -> bool:
    """True sends the run down the Yes path, False down the No path."""
    rules = config.get("rules") or []
    results = [check_rule(r, outputs, i) for i, r in enumerate(rules, start=1)]
    if config.get("match", "all") == "any":
        return any(results)
    return all(results)