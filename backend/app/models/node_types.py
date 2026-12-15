"""Schemas for node-type definitions.

A node-type definition describes, as data, everything the form drawer needs
to draw a node's settings form: which fields it has, what kind of input each
field is, which fields accept chips (outputs of earlier nodes), and which
outputs the node itself produces for later nodes.

The frontend never hard-codes a form. It asks GET /api/node-types and builds
the form from these definitions, so adding an app action means adding one
definition here, with no new screen code.
"""

from typing import Literal

from pydantic import BaseModel, Field

NodeKind = Literal["trigger", "action", "ai_agent", "condition", "loop"]

FieldKind = Literal[
    "text",  # one-line text; may hold chips when accepts_chips is true
    "long_text",  # multi-line text; may hold chips when accepts_chips is true
    "number",
    "toggle",
    "select",  # fixed options listed in `options`
    "multi_select",  # fixed options, several can be picked
    "remote_select",  # options loaded from a connected app (see `options_source`)
    "connection",  # which connected account to use; empty means the default
    "time",  # HH:MM in the user's timezone
    "date_time",  # a date and time, picked or taken from a chip
    "rules",  # the condition node's rule list
    "string_list",  # a list of short texts the user types (AI answer options)
]

ValueType = Literal["text", "number", "yes_no", "list", "date_time", "object"]


class Option(BaseModel):
    value: str
    label: str


class ShowIf(BaseModel):
    """Show the field only when another field in the same form has one of these values."""

    field: str
    equals: list[str | bool]


class FieldDef(BaseModel):
    key: str
    label: str
    kind: FieldKind
    required: bool = False
    help: str | None = None
    placeholder: str | None = None
    options: list[Option] = Field(default_factory=list)
    options_source: str | None = None  # e.g. "slack.channels", only for remote_select
    # remote_select only: what the dropdown says while it loads, and what it says
    # (instead of an error) if the list can't load but the field can stay empty.
    loading_text: str | None = None
    fallback_text: str | None = None
    accepts_chips: bool = False
    default: str | int | bool | list[str] | None = None
    min: float | None = None  # numbers: smallest value; texts and lists: shortest length
    max: float | None = None  # numbers: largest value; texts and lists: longest length
    show_if: ShowIf | None = None


class OutputDef(BaseModel):
    """One value a node hands to later nodes; later nodes offer it as a chip."""

    key: str
    label: str
    type: ValueType


class NodeTypeDef(BaseModel):
    type_id: str  # unique, e.g. "action.slack.send_channel_message"
    node_type: NodeKind
    label: str
    description: str
    provider: str | None = None  # slack, notion, gmail, google_calendar, google_drive, google_sheets
    action_name: str | None = None
    group: str  # palette group heading
    available: bool  # false means shown as "coming soon" and cannot be added yet
    fields: list[FieldDef]
    outputs: list[OutputDef] = Field(default_factory=list)
    output_handles: list[str] = Field(default_factory=lambda: ["main"])
    supports_retry: bool = False