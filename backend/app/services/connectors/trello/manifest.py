"""Trello: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import ActionSpec, AppManifest, Picker, SignIn

_LIST = FieldDef(
    key="list",
    label="List",
    kind="remote_select",
    required=True,
    options_source="trello.lists",
    help="Lists on your open boards, as Board › List.",
)

MANIFEST = AppManifest(
    id="trello",
    name="Trello",
    description="Create cards on your boards and move them between lists.",
    category="Projects and code",
    color="#0052CC",
    logo="M21.147 0H2.853A2.86 2.86 0 000 2.853v18.294A2.86 2.86 0 002.853 24h18.294A2.86 2.86 0 0024 21.147V2.853A2.86 2.86 0 0021.147 0zM10.34 17.287a.953.953 0 01-.953.953h-4a.954.954 0 01-.954-.953V5.38a.953.953 0 01.954-.953h4a.954.954 0 01.953.953zm9.233-5.467a.944.944 0 01-.953.947h-4a.947.947 0 01-.953-.947V5.38a.953.953 0 01.953-.953h4a.954.954 0 01.953.953z",
    sign_in=SignIn(provider="trello", scopes=["read", "write"]),
    actions=[
        ActionSpec(
            name="create_card",
            label="Create a card",
            description="Adds a card to the end of a list.",
            fields=[
                _LIST,
                FieldDef(key="name", label="Card title", kind="text", required=True, accepts_chips=True, max=500),
                FieldDef(key="description", label="Description", kind="long_text", accepts_chips=True),
                FieldDef(key="due", label="Due", kind="date_time", accepts_chips=True, help="Optional."),
            ],
            outputs=[
                OutputDef(key="url", label="Card link", type="text"),
                OutputDef(key="card_id", label="Card ID", type="text"),
                OutputDef(key="name", label="Card title", type="text"),
            ],
        ),
        ActionSpec(
            name="move_card",
            label="Move a card",
            description="Moves a card to another list, for example from To do to Done.",
            fields=[
                FieldDef(
                    key="card",
                    label="Card",
                    kind="text",
                    required=True,
                    accepts_chips=True,
                    help="The card link or ID, usually from an earlier Create a card step.",
                ),
                FieldDef(
                    key="list",
                    label="Move to list",
                    kind="remote_select",
                    required=True,
                    options_source="trello.lists",
                    help="Lists on your open boards, as Board › List.",
                ),
            ],
            outputs=[
                OutputDef(key="url", label="Card link", type="text"),
                OutputDef(key="card_id", label="Card ID", type="text"),
            ],
        ),
    ],
    pickers=[Picker(name="lists", label="Lists")],
    help_url="https://support.atlassian.com/trello/",
)