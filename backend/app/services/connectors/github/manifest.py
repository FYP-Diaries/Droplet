"""GitHub: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

_REPO = FieldDef(
    key="repo",
    label="Repository",
    kind="remote_select",
    required=True,
    options_source="github.repos",
    help="Repositories you own or work on, most recently updated first.",
)

MANIFEST = AppManifest(
    id="github",
    name="GitHub",
    description="Open issues, comment on them, and start automations when a new issue arrives.",
    category="Projects and code",
    color="#181717",
    logo="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12",
    sign_in=SignIn(provider="github", scopes=["repo"]),
    actions=[
        ActionSpec(
            name="create_issue",
            label="Create an issue",
            description="Opens a new issue in a repository.",
            fields=[
                _REPO,
                FieldDef(key="title", label="Issue title", kind="text", required=True, accepts_chips=True, max=256),
                FieldDef(key="body", label="Description", kind="long_text", accepts_chips=True),
                FieldDef(key="labels", label="Labels", kind="text", accepts_chips=True, help="Optional. Separate labels with commas."),
            ],
            outputs=[
                OutputDef(key="url", label="Issue link", type="text"),
                OutputDef(key="issue_number", label="Issue number", type="number"),
                OutputDef(key="title", label="Issue title", type="text"),
            ],
        ),
        ActionSpec(
            name="comment_on_issue",
            label="Comment on an issue",
            description="Adds a comment to an issue or pull request.",
            fields=[
                _REPO,
                FieldDef(
                    key="issue_number",
                    label="Issue number",
                    kind="text",
                    required=True,
                    accepts_chips=True,
                    help="The number after # (or the issue link), often from an earlier step.",
                ),
                FieldDef(key="comment", label="Comment", kind="long_text", required=True, accepts_chips=True),
            ],
            outputs=[
                OutputDef(key="url", label="Comment link", type="text"),
                OutputDef(key="comment_id", label="Comment ID", type="text"),
            ],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_issue",
            label="New issue in GitHub",
            description="Starts when someone opens an issue in the repository. Droplet checks every few minutes.",
            kind="poll",
            poll_minutes=5,
            fields=[_REPO],
            outputs=[
                OutputDef(key="title", label="Issue title", type="text"),
                OutputDef(key="body", label="Issue description", type="text"),
                OutputDef(key="author", label="Opened by", type="text"),
                OutputDef(key="url", label="Issue link", type="text"),
                OutputDef(key="issue_number", label="Issue number", type="number"),
            ],
            available=True,
        ),
    ],
    pickers=[Picker(name="repos", label="Repositories")],
    help_url="https://docs.github.com/issues",
)