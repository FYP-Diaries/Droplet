"""The catalogue of node types Droplet offers (Baseline v1, Sections 2.5 and 3).

Every entry is data: the form drawer draws its form from `fields`, the canvas
uses `output_handles` for the wires a node can start, and later nodes offer
`outputs` as chips.

`available=True` marks what works now: the manual trigger, the If / Else
condition, both Slack actions, Google Sheets "Add a row" and "Read rows", and
Google Drive "Create a file" and "Create a folder". The two Notion actions are
built but switched off for the 16 Dec review. The
rest are listed so the palette can show them as "coming soon"; their fields
are drafts to confirm before each one is built.
"""

from app.models.node_types import FieldDef, NodeTypeDef, Option, OutputDef, ShowIf

# ---------------------------------------------------------------- shared bits


def _opts(*pairs: tuple[str, str]) -> list[Option]:
    return [Option(value=v, label=l) for v, l in pairs]


def _connection(app_label: str) -> FieldDef:
    return FieldDef(
        key="connection_id",
        label=f"{app_label} account",
        kind="connection",
        help=f"Leave as default to use your default {app_label} account.",
    )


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
        available=False,
        fields=[
            FieldDef(
                key="frequency",
                label="How often",
                kind="select",
                required=True,
                options=_opts(
                    ("every_minutes", "Every few minutes"),
                    ("hourly", "Every hour"),
                    ("daily", "Every day"),
                    ("weekly", "Every week"),
                    ("custom", "Custom pattern"),
                ),
            ),
            FieldDef(
                key="every_minutes",
                label="Every how many minutes",
                kind="number",
                required=True,
                min=15,
                default=15,
                show_if=ShowIf(field="frequency", equals=["every_minutes"]),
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
            FieldDef(
                key="custom_pattern",
                label="Custom pattern",
                kind="text",
                required=True,
                help="Limits on custom patterns are still to be decided.",
                show_if=ShowIf(field="frequency", equals=["custom"]),
            ),
        ],
        outputs=[OutputDef(key="started_at", label="Start time", type="date_time")],
    ),
    NodeTypeDef(
        type_id="trigger.slack.new_channel_message",
        node_type="trigger",
        label="New Slack message in a channel",
        description="Starts when someone posts in the channel you pick.",
        provider="slack",
        action_name="new_channel_message",
        group="Start",
        available=False,
        fields=[
            _connection("Slack"),
            FieldDef(key="channel", label="Channel", kind="remote_select", required=True, options_source="slack.channels"),
        ],
        outputs=[
            OutputDef(key="text", label="Message text", type="text"),
            OutputDef(key="author", label="Who posted it", type="text"),
            OutputDef(key="posted_at", label="When it was posted", type="date_time"),
        ],
    ),
    NodeTypeDef(
        type_id="trigger.notion.new_database_page",
        node_type="trigger",
        label="New page in a Notion database",
        description="Starts when a page is added to the database you pick. It can arrive about a minute late.",
        provider="notion",
        action_name="new_database_page",
        group="Start",
        available=False,
        fields=[
            _connection("Notion"),
            FieldDef(key="database", label="Database", kind="remote_select", required=True, options_source="notion.databases"),
        ],
        outputs=[
            OutputDef(key="title", label="Page title", type="text"),
            OutputDef(key="url", label="Page link", type="text"),
        ],
    ),
    NodeTypeDef(
        type_id="trigger.gmail.new_email",
        node_type="trigger",
        label="New email in Gmail",
        description="Starts when a new email arrives. Droplet checks for new email every few minutes.",
        provider="gmail",
        action_name="new_email",
        group="Start",
        available=False,
        fields=[_connection("Gmail")],
        outputs=[
            OutputDef(key="from", label="Sender", type="text"),
            OutputDef(key="subject", label="Subject", type="text"),
            OutputDef(key="body", label="Email text", type="text"),
        ],
    ),
    NodeTypeDef(
        type_id="trigger.google_calendar.event_starts_soon",
        node_type="trigger",
        label="Calendar event starts soon",
        description="Starts a set time before an event on your calendar.",
        provider="google_calendar",
        action_name="event_starts_soon",
        group="Start",
        available=False,
        fields=[
            _connection("Google Calendar"),
            FieldDef(key="calendar", label="Calendar", kind="remote_select", required=True, options_source="google_calendar.calendars"),
            FieldDef(key="minutes_before", label="Minutes before it starts", kind="number", required=True, min=1, default=15),
        ],
        outputs=[
            OutputDef(key="title", label="Event title", type="text"),
            OutputDef(key="starts_at", label="Start time", type="date_time"),
        ],
    ),
]

# ---------------------------------------------------------------- actions


def _drive_folder(label: str) -> FieldDef:
    """Where a Drive step saves. It is never required: empty means My Drive, so no
    step ever has to create a folder first (the lead's 15 Dec bug report)."""
    return FieldDef(
        key="folder",
        label=label,
        kind="remote_select",
        options_source="google_drive.folders",
        default="root",
        help="Pick one of your folders, or leave it on My Drive.",
        loading_text="Loading your folders…",
        fallback_text="We couldn't load your Drive folders. The file will go to My Drive.",
    )


def _action(
    provider: str,
    app_label: str,
    action_name: str,
    label: str,
    description: str,
    fields: list[FieldDef],
    outputs: list[OutputDef],
    available: bool = False,
) -> NodeTypeDef:
    return NodeTypeDef(
        type_id=f"action.{provider}.{action_name}",
        node_type="action",
        label=label,
        description=description,
        provider=provider,
        action_name=action_name,
        group=app_label,
        available=available,
        fields=[_connection(app_label), *fields, *RETRY_FIELDS],
        outputs=outputs,
        supports_retry=True,
    )


ACTIONS: list[NodeTypeDef] = [
    _action(
        "slack",
        "Slack",
        "send_channel_message",
        "Send a message to a channel",
        "Posts a message in a Slack channel.",
        fields=[
            FieldDef(
                key="channel",
                label="Channel",
                kind="remote_select",
                required=True,
                options_source="slack.channels",
                help="The Droplet app must be in this channel.",
            ),
            FieldDef(
                key="message",
                label="Message",
                kind="long_text",
                required=True,
                accepts_chips=True,
                placeholder="Type your message. Add results from earlier steps if you like.",
            ),
        ],
        outputs=[
            OutputDef(key="channel_id", label="Channel", type="text"),
            OutputDef(key="message_id", label="Message ID", type="text"),
        ],
        available=True,
    ),
    _action(
        "slack",
        "Slack",
        "send_direct_message",
        "Send a direct message",
        "Sends a private message to one person in Slack.",
        fields=[
            FieldDef(key="user", label="Person", kind="remote_select", required=True, options_source="slack.users"),
            FieldDef(key="message", label="Message", kind="long_text", required=True, accepts_chips=True),
        ],
        outputs=[OutputDef(key="message_id", label="Message ID", type="text")],
        available=True,
    ),
    _action(
        "notion",
        "Notion",
        "add_database_row",
        "Add a row to a database",
        "Adds a new row to a Notion database.",
        fields=[
            FieldDef(
                key="database",
                label="Database",
                kind="remote_select",
                required=True,
                options_source="notion.databases",
                help="Only databases shared with the Droplet integration are listed.",
            ),
            FieldDef(key="title", label="Row title", kind="text", required=True, accepts_chips=True),
        ],
        outputs=[OutputDef(key="url", label="Row link", type="text")],
        available=False,
    ),
    _action(
        "notion",
        "Notion",
        "create_page",
        "Create a page",
        "Creates a new Notion page inside a page you pick.",
        fields=[
            FieldDef(
                key="parent_page",
                label="Inside page",
                kind="remote_select",
                required=True,
                options_source="notion.pages",
                help="Only pages shared with the Droplet integration are listed.",
            ),
            FieldDef(key="title", label="Page title", kind="text", required=True, accepts_chips=True),
            FieldDef(key="content", label="Page text", kind="long_text", accepts_chips=True),
        ],
        outputs=[OutputDef(key="url", label="Page link", type="text")],
        available=False,
    ),
    _action(
        "gmail",
        "Gmail",
        "send_email",
        "Send an email",
        "Sends an email from your Gmail account.",
        fields=[
            FieldDef(key="to", label="To", kind="text", required=True, accepts_chips=True, placeholder="name@example.com"),
            FieldDef(key="subject", label="Subject", kind="text", required=True, accepts_chips=True),
            FieldDef(key="body", label="Email text", kind="long_text", required=True, accepts_chips=True),
        ],
        outputs=[OutputDef(key="message_id", label="Email ID", type="text")],
    ),
    _action(
        "google_calendar",
        "Google Calendar",
        "create_event",
        "Create an event",
        "Adds an event to your calendar.",
        fields=[
            FieldDef(key="calendar", label="Calendar", kind="remote_select", required=True, options_source="google_calendar.calendars"),
            FieldDef(key="title", label="Event title", kind="text", required=True, accepts_chips=True),
            FieldDef(key="starts_at", label="Starts", kind="date_time", required=True, accepts_chips=True),
            FieldDef(key="duration_minutes", label="Length in minutes", kind="number", required=True, min=1, default=30),
        ],
        outputs=[OutputDef(key="url", label="Event link", type="text")],
    ),
    _action(
        "google_calendar",
        "Google Calendar",
        "list_upcoming_events",
        "List upcoming events",
        "Gets your next events, for later steps to use.",
        fields=[
            FieldDef(key="calendar", label="Calendar", kind="remote_select", required=True, options_source="google_calendar.calendars"),
            FieldDef(key="how_many", label="How many events", kind="number", required=True, min=1, max=50, default=10),
        ],
        outputs=[OutputDef(key="events", label="Events", type="list")],
    ),
    _action(
        "google_drive",
        "Google Drive",
        "upload_file",
        "Create a file",
        "Saves text from earlier steps as a Google Doc or a text file. Saves into a folder you already have, or My Drive.",
        fields=[
            _drive_folder("Folder"),
            FieldDef(key="file_name", label="File name", kind="text", required=True, accepts_chips=True, max=200),
            FieldDef(
                key="file_type",
                label="Save it as",
                kind="select",
                required=True,
                options=_opts(("doc", "A Google Doc"), ("txt", "A text file (.txt)")),
                default="doc",
            ),
            FieldDef(key="content", label="File content", kind="long_text", required=True, accepts_chips=True),
        ],
        outputs=[
            OutputDef(key="url", label="File link", type="text"),
            OutputDef(key="name", label="File name", type="text"),
        ],
        available=True,
    ),
    _action(
        "google_drive",
        "Google Drive",
        "create_folder",
        "Create a folder",
        "Makes a new folder inside a folder you already have, or in My Drive. Only add this step when you want a new folder.",
        fields=[
            _drive_folder("Put it in"),
            FieldDef(key="folder_name", label="Folder name", kind="text", required=True, accepts_chips=True, max=200),
        ],
        outputs=[
            OutputDef(key="id", label="Folder ID", type="text"),
            OutputDef(key="url", label="Folder link", type="text"),
            OutputDef(key="name", label="Folder name", type="text"),
        ],
        available=True,
    ),
    _action(
        "google_drive",
        "Google Drive",
        "share_file",
        "Share a file",
        "Gives someone access to a file in Drive.",
        fields=[
            FieldDef(key="file", label="File", kind="remote_select", required=True, options_source="google_drive.files"),
            FieldDef(key="email", label="Share with (email)", kind="text", required=True, accepts_chips=True),
            FieldDef(
                key="role",
                label="They can",
                kind="select",
                required=True,
                options=_opts(("reader", "View"), ("commenter", "Comment"), ("writer", "Edit")),
                default="reader",
            ),
        ],
        outputs=[OutputDef(key="url", label="File link", type="text")],
    ),
    _action(
        "google_sheets",
        "Google Sheets",
        "add_row",
        "Add a row",
        "Adds a row to the end of a sheet.",
        fields=[
            FieldDef(key="spreadsheet", label="Spreadsheet", kind="remote_select", required=True, options_source="google_sheets.spreadsheets"),
            FieldDef(
                key="sheet",
                label="Sheet name",
                kind="text",
                placeholder="Sheet1",
                help="The tab at the bottom of the spreadsheet. Leave empty to use the first one.",
                max=100,
            ),
            FieldDef(
                key="values",
                label="Row values",
                kind="long_text",
                required=True,
                accepts_chips=True,
                help="One value per line, in column order.",
            ),
        ],
        outputs=[
            OutputDef(key="row_number", label="Row number", type="number"),
            OutputDef(key="url", label="Spreadsheet link", type="text"),
        ],
        available=True,
    ),
    _action(
        "google_sheets",
        "Google Sheets",
        "read_rows",
        "Read rows",
        "Reads rows from the top of a sheet, so later steps can use them.",
        fields=[
            FieldDef(key="spreadsheet", label="Spreadsheet", kind="remote_select", required=True, options_source="google_sheets.spreadsheets"),
            FieldDef(
                key="sheet",
                label="Sheet name",
                kind="text",
                placeholder="Sheet1",
                help="The tab at the bottom of the spreadsheet. Leave empty to use the first one.",
                max=100,
            ),
            FieldDef(key="skip_header", label="The first row is a header", kind="toggle", default=True),
            FieldDef(key="max_rows", label="How many rows, at most", kind="number", required=True, min=1, max=200, default=20),
        ],
        outputs=[
            OutputDef(key="rows_text", label="All rows as text", type="text"),
            OutputDef(key="row_count", label="Number of rows", type="number"),
            OutputDef(key="first_row", label="First row", type="text"),
            OutputDef(key="last_row", label="Last row", type="text"),
            OutputDef(key="rows", label="Rows", type="list"),
        ],
        available=True,
    ),
]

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
        available=False,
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
        ],
        output_handles=["each", "done"],
    ),
    NodeTypeDef(
        type_id="ai_agent",
        node_type="ai_agent",
        label="AI Agent",
        description="Reads earlier results and answers in the form you choose.",
        group="AI",
        available=False,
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