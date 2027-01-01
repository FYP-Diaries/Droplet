"""Notion: what Droplet can do there, as data.

When a user connects Notion, Notion asks which pages Droplet may use. Only
those pages, and the databases inside them, show up in Droplet's lists.
"""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppError,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

_PICK_PAGES = "Only pages you allowed when you connected Notion are listed. To add more, reconnect Notion."

MANIFEST = AppManifest(
    id="notion",
    name="Notion",
    description="Add rows to your Notion databases and create pages.",
    category="Docs and notes",
    color="#000000",
    logo="M4.459 4.208c.746.606 1.026.56 2.428.466l13.215-.793c.28 0 .047-.28-.046-.326L17.86 1.968c-.42-.326-.981-.7-2.055-.607L3.01 2.295c-.466.046-.56.28-.374.466zm.793 3.08v13.904c0 .747.373 1.027 1.214.98l14.523-.84c.841-.046.935-.56.935-1.167V6.354c0-.606-.233-.933-.748-.887l-15.177.887c-.56.047-.747.327-.747.933zm14.337.745c.093.42 0 .84-.42.888l-.7.14v10.264c-.608.327-1.168.514-1.635.514-.748 0-.935-.234-1.495-.933l-4.577-7.186v6.952L12.21 19s0 .84-1.168.84l-3.222.186c-.093-.186 0-.653.327-.746l.84-.233V9.854L7.822 9.76c-.094-.42.14-1.026.793-1.073l3.456-.233 4.764 7.279v-6.44l-1.215-.139c-.093-.514.28-.887.747-.933zM1.936 1.035l13.31-.98c1.634-.14 2.055-.047 3.082.7l4.249 2.986c.7.513.934.653.934 1.213v16.378c0 1.026-.373 1.634-1.68 1.726l-15.458.934c-.98.047-1.448-.093-1.962-.747l-3.129-4.06c-.56-.747-.793-1.306-.793-1.96V2.667c0-.839.374-1.54 1.447-1.632z",
    sign_in=SignIn(provider="notion"),  # Notion has no scopes: the user picks pages instead
    actions=[
        ActionSpec(
            name="add_database_row",
            label="Add a row to a database",
            description="Adds a new row to a Notion database.",
            fields=[
                FieldDef(
                    key="database", label="Database", kind="remote_select", required=True, options_source="notion.databases", help=_PICK_PAGES
                ),
                FieldDef(key="title", label="Row title", kind="text", required=True, accepts_chips=True),
            ],
            outputs=[OutputDef(key="url", label="Row link", type="text")],
        ),
        ActionSpec(
            name="create_page",
            label="Create a page",
            description="Creates a new Notion page inside a page you pick.",
            fields=[
                FieldDef(
                    key="parent_page", label="Inside page", kind="remote_select", required=True, options_source="notion.pages", help=_PICK_PAGES
                ),
                FieldDef(key="title", label="Page title", kind="text", required=True, accepts_chips=True),
                FieldDef(key="content", label="Page text", kind="long_text", accepts_chips=True),
            ],
            outputs=[OutputDef(key="url", label="Page link", type="text")],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_database_page",
            label="New page in a Notion database",
            description="Starts when a page is added to the database you pick. It can arrive a few minutes late.",
            kind="poll",
            poll_minutes=5,
            fields=[FieldDef(key="database", label="Database", kind="remote_select", required=True, options_source="notion.databases")],
            outputs=[
                OutputDef(key="title", label="Page title", type="text"),
                OutputDef(key="url", label="Page link", type="text"),
                OutputDef(key="created_by", label="Added by", type="text"),
                OutputDef(key="created_at", label="Added at", type="date_time"),
            ],
            available=True,
        ),
    ],
    pickers=[Picker(name="databases", label="Databases"), Picker(name="pages", label="Pages")],
    errors={
        "unauthorized": AppError(category="auth", message="Your Notion sign-in is no longer valid. Reconnect Notion."),
        "restricted_resource": AppError(
            category="permission", message="Droplet isn't allowed to use that Notion page. Reconnect Notion and tick the page."
        ),
        "object_not_found": AppError(
            category="not_found", message="That Notion page or database no longer exists, or Droplet wasn't given access to it."
        ),
        "validation_error": AppError(category="invalid_input", message="Notion didn't accept the values in this step."),
        "rate_limited": AppError(category="rate_limit", message="Notion asked Droplet to slow down."),
        "conflict_error": AppError(category="app_server", message="Notion was busy saving something else. Try again."),
        "internal_server_error": AppError(category="app_server", message="Notion had a problem on its side."),
        "service_unavailable": AppError(category="app_server", message="Notion is unavailable right now."),
    },
    help_url="https://www.notion.com/help/add-and-manage-connections-with-the-api",
)