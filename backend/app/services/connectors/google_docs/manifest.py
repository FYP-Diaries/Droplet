"""Google Docs: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import ActionSpec, AppManifest, Picker, SignIn

MANIFEST = AppManifest(
    id="google_docs",
    name="Google Docs",
    description="Create documents from earlier results and add text to documents you have.",
    category="Google",
    color="#4285F4",
    logo="M14.727 6.727H14V0H4.91c-.905 0-1.637.732-1.637 1.636v20.728c0 .904.732 1.636 1.636 1.636h14.182c.904 0 1.636-.732 1.636-1.636V6.727h-6zm-.545 10.455H7.09v-1.364h7.09v1.364zm2.727-3.273H7.091v-1.364h9.818v1.364zm0-3.273H7.091V9.273h9.818v1.363zM14.727 6h6l-6-6v6z",
    sign_in=SignIn(
        provider="google",
        # Docs to write; Drive to list your documents and save into your folders.
        scopes=["https://www.googleapis.com/auth/documents", "https://www.googleapis.com/auth/drive"],
    ),
    actions=[
        ActionSpec(
            name="create_document",
            label="Create a document",
            description="Makes a new Google Doc with a title and text, in My Drive or a folder you pick.",
            fields=[
                FieldDef(key="title", label="Document title", kind="text", required=True, accepts_chips=True, max=200),
                FieldDef(key="content", label="Text", kind="long_text", accepts_chips=True, help="Optional. Each line becomes a paragraph."),
                FieldDef(
                    key="folder",
                    label="Folder",
                    kind="remote_select",
                    options_source="google_drive.folders",
                    default="root",
                    help="Pick one of your folders, or leave it on My Drive.",
                    loading_text="Loading your folders…",
                    fallback_text="We couldn't load your Drive folders. The document will go to My Drive.",
                ),
            ],
            outputs=[
                OutputDef(key="url", label="Document link", type="text"),
                OutputDef(key="document_id", label="Document ID", type="text"),
                OutputDef(key="title", label="Document title", type="text"),
            ],
        ),
        ActionSpec(
            name="append_text",
            label="Add text to a document",
            description="Adds text at the end of a Google Doc you already have.",
            fields=[
                FieldDef(
                    key="document",
                    label="Document",
                    kind="remote_select",
                    required=True,
                    options_source="google_docs.documents",
                    help="Documents in your Google Drive, by name.",
                ),
                FieldDef(key="content", label="Text to add", kind="long_text", required=True, accepts_chips=True),
            ],
            outputs=[
                OutputDef(key="url", label="Document link", type="text"),
                OutputDef(key="document_id", label="Document ID", type="text"),
            ],
        ),
    ],
    pickers=[Picker(name="documents", label="Documents")],
    help_url="https://support.google.com/docs",
)