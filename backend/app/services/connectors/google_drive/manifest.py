"""Google Drive: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, Option, OutputDef
from app.services.connectors.manifest import ActionSpec, AppManifest, Picker, SignIn


def _folder(label: str) -> FieldDef:
    """Where a Drive step saves. Never required: empty means My Drive, so no
    workflow has to create a folder first (the lead's 15 Dec bug report)."""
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


MANIFEST = AppManifest(
    id="google_drive",
    name="Google Drive",
    description="Save text as Google Docs or text files, make folders and share files.",
    category="Google",
    color="#4285F4",
    logo="M12.01 1.485c-2.082 0-3.754.02-3.743.047.01.02 1.708 3.001 3.774 6.62l3.76 6.574h3.76c2.081 0 3.753-.02 3.742-.047-.005-.02-1.708-3.001-3.775-6.62l-3.76-6.574zm-4.76 1.73a789.828 789.861 0 0 0-3.63 6.319L0 15.868l1.89 3.298 1.885 3.297 3.62-6.335 3.618-6.33-1.88-3.287C8.1 4.704 7.255 3.22 7.25 3.214zm2.259 12.653-.203.348c-.114.198-.96 1.672-1.88 3.287a423.93 423.948 0 0 1-1.698 2.97c-.01.026 3.24.042 7.222.042h7.244l1.796-3.157c.992-1.734 1.85-3.23 1.906-3.323l.104-.167h-7.249z",
    sign_in=SignIn(provider="google", scopes=["https://www.googleapis.com/auth/drive"]),
    actions=[
        ActionSpec(
            name="upload_file",
            label="Create a file",
            description="Saves text from earlier steps as a Google Doc or a text file, in a folder you have or in My Drive.",
            fields=[
                _folder("Folder"),
                FieldDef(key="file_name", label="File name", kind="text", required=True, accepts_chips=True, max=200),
                FieldDef(
                    key="file_type",
                    label="Save it as",
                    kind="select",
                    required=True,
                    options=[Option(value="doc", label="A Google Doc"), Option(value="txt", label="A text file (.txt)")],
                    default="doc",
                ),
                FieldDef(key="content", label="File content", kind="long_text", required=True, accepts_chips=True),
            ],
            outputs=[
                OutputDef(key="url", label="File link", type="text"),
                OutputDef(key="name", label="File name", type="text"),
            ],
        ),
        ActionSpec(
            name="create_folder",
            label="Create a folder",
            description="Makes a new folder inside a folder you have, or in My Drive.",
            fields=[
                _folder("Put it in"),
                FieldDef(key="folder_name", label="Folder name", kind="text", required=True, accepts_chips=True, max=200),
            ],
            outputs=[
                OutputDef(key="id", label="Folder ID", type="text"),
                OutputDef(key="url", label="Folder link", type="text"),
                OutputDef(key="name", label="Folder name", type="text"),
            ],
        ),
        ActionSpec(
            name="share_file",
            label="Share a file",
            description="Gives someone access to a file in Drive.",
            fields=[
                FieldDef(key="file", label="File", kind="text", required=True, accepts_chips=True, help="A file ID or link from an earlier step."),
                FieldDef(key="email", label="Share with (email)", kind="text", required=True, accepts_chips=True),
                FieldDef(
                    key="role",
                    label="They can",
                    kind="select",
                    required=True,
                    options=[Option(value="reader", label="View"), Option(value="commenter", label="Comment"), Option(value="writer", label="Edit")],
                    default="reader",
                ),
            ],
            outputs=[OutputDef(key="url", label="File link", type="text")],
            available=False,
        ),
    ],
    pickers=[Picker(name="folders", label="Folders")],
    help_url="https://support.google.com/drive",
)