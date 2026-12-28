"""Google Sheets: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

MAX_READ_ROWS = 200

_SPREADSHEET = FieldDef(
    key="spreadsheet", label="Spreadsheet", kind="remote_select", required=True, options_source="google_sheets.spreadsheets"
)
_SHEET = FieldDef(
    key="sheet",
    label="Sheet name",
    kind="text",
    placeholder="Sheet1",
    help="The tab at the bottom of the spreadsheet. Leave empty to use the first one.",
    max=100,
)

MANIFEST = AppManifest(
    id="google_sheets",
    name="Google Sheets",
    description="Add rows to your spreadsheets and read rows from them.",
    category="Google",
    color="#34A853",
    logo="M11.318 12.545H7.91v-1.909h3.41v1.91zM14.728 0v6h6l-6-6zm1.363 10.636h-3.41v1.91h3.41v-1.91zm0 3.273h-3.41v1.91h3.41v-1.91zM20.727 6.5v15.864c0 .904-.732 1.636-1.636 1.636H4.909a1.636 1.636 0 0 1-1.636-1.636V1.636C3.273.732 4.005 0 4.909 0h9.318v6.5h6.5zm-3.273 2.773H6.545v7.909h10.91v-7.91zm-6.136 4.636H7.91v1.91h3.41v-1.91z",
    sign_in=SignIn(
        provider="google",
        # Listing spreadsheets needs Drive read access; adding rows needs Sheets.
        scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"],
    ),
    actions=[
        ActionSpec(
            name="add_row",
            label="Add a row",
            description="Adds a row to the end of a sheet.",
            fields=[
                _SPREADSHEET,
                _SHEET,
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
        ),
        ActionSpec(
            name="read_rows",
            label="Read rows",
            description="Reads rows from the top of a sheet, so later steps can use them.",
            fields=[
                _SPREADSHEET,
                _SHEET,
                FieldDef(key="skip_header", label="The first row is a header", kind="toggle", default=True),
                FieldDef(
                    key="max_rows", label="How many rows, at most", kind="number", required=True, min=1, max=MAX_READ_ROWS, default=20
                ),
            ],
            outputs=[
                OutputDef(key="rows_text", label="All rows as text", type="text"),
                OutputDef(key="row_count", label="Number of rows", type="number"),
                OutputDef(key="first_row", label="First row", type="text"),
                OutputDef(key="last_row", label="Last row", type="text"),
                OutputDef(key="rows", label="Rows", type="list"),
            ],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_row",
            label="New row in Google Sheets",
            description="Starts when a row is added at the end of a sheet. Droplet checks every few minutes.",
            kind="poll",
            poll_minutes=5,
            fields=[_SPREADSHEET, _SHEET],
            outputs=[
                OutputDef(key="row_text", label="Row as text", type="text"),
                OutputDef(key="row_number", label="Row number", type="number"),
                OutputDef(key="row", label="Row values", type="list"),
            ],
            available=True,
        ),
    ],
    pickers=[Picker(name="spreadsheets", label="Spreadsheets")],
    help_url="https://support.google.com/docs/topic/9054603",
)