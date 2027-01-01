"""The catalogue of steps Droplet offers (Baseline v1, Sections 2.5 and 3).

Every entry is data: the form drawer draws its form from `fields`, the canvas
uses `output_handles` for the wires a step can start, and later steps offer
`outputs` as chips.

App steps are not listed here. Each app's folder in app/services/connectors/
describes its own steps in manifest.py, and the registry turns them into
entries (`available` comes from the manifest). This file keeps the steps that
belong to no app: the starts (by hand, on a schedule), If / Else, For each
item and the AI Agent.
"""

from app.models.node_types import FieldDef, NodeTypeDef, Option, OutputDef, ShowIf
from app.services.connectors.registry import node_types as app_node_types

# ---------------------------------------------------------------- shared bits


def _opts(*pairs: tuple[str, str]) -> list[Option]:
    return [Option(value=v, label=l) for v, l in pairs]


# Baseline 2.6: retries are set per node (on or off, 1 to 3 times, wait 5 s,
# 30 s or 1 min); afterwards "stop the automation" (default) or "skip this step".
RETRY_FIELDS: list[FieldDef] = [
    FieldDef(key="retry_enabled", label="Try again if this step fails", kind="toggle", default=False),
    FieldDef(
        key="retry_times",
        label="How many times",
        kind="select",
        options=_opts(("1", "Once"), ("2", "Twice"), ("3", "Three times")),
        default="1",
        show_if=ShowIf(field="retry_enabled", equals=[True]),
    ),
    FieldDef(
        key="retry_wait",
        label="Wait between tries",
        kind="select",
        options=_opts(("5s", "5 seconds"), ("30s", "30 seconds"), ("1m", "1 minute")),
        default="5s",
        show_if=ShowIf(field="retry_enabled", equals=[True]),
    ),
    FieldDef(
        key="on_failure",
        label="If it still fails",
        kind="select",
        options=_opts(("stop", "Stop the automation"), ("skip", "Skip this step and continue")),
        default="stop",
    ),
]

# Baseline 2.5: condition comparisons depend on the value type.
CONDITION_OPERATORS: dict[str, list[Option]] = {
    "text": _opts(
        ("equals", "is"),
        ("not_equals", "is not"),
        ("contains", "contains"),
        ("not_contains", "does not contain"),
        ("is_empty", "is empty"),
        ("is_not_empty", "is not empty"),
    ),
    "number": _opts(
        ("eq", "equals"),
        ("ne", "does not equal"),
        ("gt", "is more than"),
        ("gte", "is at least"),
        ("lt", "is less than"),
        ("lte", "is at most"),
    ),
    "yes_no": _opts(("is_true", "is yes"), ("is_false", "is no")),
}

# Operators that compare against nothing, so the rule needs no right-hand value.
UNARY_OPERATORS = {"is_empty", "is_not_empty", "is_true", "is_false"}

MAX_CONDITION_RULES = 5
MAX_LOOP_ITEMS = 50

# ---------------------------------------------------------------- triggers

TRIGGERS: list[NodeTypeDef] = [
    NodeTypeDef(
        type_id="trigger.manual",
        node_type="trigger",
        label="Run by hand",
        description="Starts when you press Run.",
        group="Start",
        available=True,
        fields=[],
        outputs=[OutputDef(key="started_at", label="Start time", type="date_time")],
    ),
    NodeTypeDef(
        type_id="trigger.schedule",
        node_type="trigger",
        label="On a schedule",
        description="Starts at the times you choose, in your timezone.",
        group="Start",
        available=True,
        fields=[
            FieldDef(
                key="frequency",
                label="How often",
                kind="select",
                required=True,
                # D-18: three presets only. Ifra's validation rejects anything else.
                options=_opts(("hourly", "Every hour"), ("daily", "Every day"), ("weekly", "Every week")),
                default="daily",
            ),
            FieldDef(
                key="days",
                label="On these days",
                kind="multi_select",
                required=True,
                min=1,
                options=_opts(
                    ("mon", "Monday"),
                    ("tue", "Tuesday"),
                    ("wed", "Wednesday"),
                    ("thu", "Thursday"),
                    ("fri", "Friday"),
                    ("sat", "Saturday"),
                    ("sun", "Sunday"),
                ),
                show_if=ShowIf(field="frequency", equals=["weekly"]),
            ),
            FieldDef(
                key="at_time",
                label="At",
                kind="time",
                required=True,
                show_if=ShowIf(field="frequency", equals=["daily", "weekly"]),
            ),
        ],
        outputs=[OutputDef(key="started_at", label="Start time", type="date_time")],
    ),
]

# ---------------------------------------------------------------- app steps

APP_TRIGGERS, ACTIONS = app_node_types(RETRY_FIELDS)
TRIGGERS += APP_TRIGGERS

# ---------------------------------------------------------------- logic and AI

LOGIC: list[NodeTypeDef] = [
    NodeTypeDef(
        type_id="condition",
        node_type="condition",
        label="If / Else",
        description="Sends the run down the Yes path or the No path.",
        group="Logic",
        available=True,
        fields=[
            FieldDef(
                key="match",
                label="Go down Yes when",
                kind="select",
                required=True,
                options=_opts(("all", "All rules are true"), ("any", "Any rule is true")),
                default="all",
            ),
            FieldDef(
                key="rules",
                label="Rules",
                kind="rules",
                required=True,
                min=1,
                max=MAX_CONDITION_RULES,
                accepts_chips=True,
            ),
        ],
        output_handles=["true", "false"],
    ),
    NodeTypeDef(
        type_id="loop",
        node_type="loop",
        label="For each item",
        description=f"Repeats the next steps for every item in a list, up to {MAX_LOOP_ITEMS} items.",
        group="Logic",
        available=True,
        fields=[
            FieldDef(
                key="items",
                label="List to go through",
                kind="text",
                required=True,
                accepts_chips=True,
                help="Pick a list from an earlier step.",
            ),
        ],
        outputs=[
            OutputDef(key="item", label="Current item", type="object"),
            OutputDef(key="index", label="Item number", type="number"),
            OutputDef(key="count", label="How many items", type="number"),
        ],
        output_handles=["each", "done"],
    ),
    NodeTypeDef(
        type_id="ai_agent",
        node_type="ai_agent",
        label="AI Agent",
        description="Reads earlier results and answers in the form you choose.",
        group="AI",
        available=True,
        fields=[
            FieldDef(
                key="instructions",
                label="What should the agent do?",
                kind="long_text",
                required=True,
                accepts_chips=True,
                placeholder="For example: Summarise this email in one sentence.",
            ),
            FieldDef(
                key="answer_type",
                label="Answer type",
                kind="select",
                required=True,
                options=_opts(
                    ("text", "Text"),
                    ("yes_no", "Yes or no"),
                    ("number", "A number"),
                    ("choice", "One option from a list"),
                ),
                default="text",
            ),
            FieldDef(
                key="choices",
                label="Options to choose from",
                kind="string_list",
                required=True,
                min=2,
                show_if=ShowIf(field="answer_type", equals=["choice"]),
            ),
            FieldDef(
                key="answer_length",
                label="Answer length",
                kind="select",
                options=_opts(("short", "Short"), ("medium", "Medium"), ("long", "Long")),
                default="short",
                show_if=ShowIf(field="answer_type", equals=["text"]),
            ),
            *RETRY_FIELDS,
        ],
        outputs=[OutputDef(key="answer", label="Agent's answer", type="text")],
        supports_retry=True,
    ),
]

ALL_NODE_TYPES: list[NodeTypeDef] = [*TRIGGERS, *ACTIONS, *LOGIC]
NODE_TYPES_BY_ID: dict[str, NodeTypeDef] = {d.type_id: d for d in ALL_NODE_TYPES}


def type_id_for(node_type: str, provider: str | None, action_name: str | None) -> str:
    """Map a saved node (nodes table columns) back to its catalogue entry."""
    if node_type in ("condition", "loop", "ai_agent"):
        return node_type
    if node_type == "trigger" and not provider:
        return f"trigger.{action_name or 'manual'}"
    return f"{node_type}.{provider}.{action_name}"


def get_definition(node_type: str, provider: str | None, action_name: str | None) -> NodeTypeDef | None:
    return NODE_TYPES_BY_ID.get(type_id_for(node_type, provider, action_name))