"""Gmail: what Droplet can do there, as data. A step is switched on when its code lands."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppManifest,
    SignIn,
    TriggerSpec,
)

MANIFEST = AppManifest(
    id="gmail",
    name="Gmail",
    description="Send emails from your Gmail and start automations when new email arrives.",
    category="Google",
    color="#EA4335",
    logo="M24 5.457v13.909c0 .904-.732 1.636-1.636 1.636h-3.819V11.73L12 16.64l-6.545-4.91v9.273H1.636A1.636 1.636 0 0 1 0 19.366V5.457c0-2.023 2.309-3.178 3.927-1.964L5.455 4.64 12 9.548l6.545-4.91 1.528-1.145C21.69 2.28 24 3.434 24 5.457z",
    sign_in=SignIn(
        provider="google",
        scopes=["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"],
    ),
    actions=[
        ActionSpec(
            name="send_email",
            label="Send an email",
            description="Sends an email from your Gmail account.",
            fields=[
                FieldDef(key="to", label="To", kind="text", required=True, accepts_chips=True, placeholder="name@example.com"),
                FieldDef(key="subject", label="Subject", kind="text", required=True, accepts_chips=True),
                FieldDef(key="body", label="Email text", kind="long_text", required=True, accepts_chips=True),
            ],
            outputs=[OutputDef(key="message_id", label="Email ID", type="text")],
            available=False,
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_email",
            label="New email in Gmail",
            description="Starts when a new email arrives. Droplet checks every few minutes.",
            kind="poll",
            poll_minutes=5,
            outputs=[
                OutputDef(key="from", label="Sender", type="text"),
                OutputDef(key="subject", label="Subject", type="text"),
                OutputDef(key="body", label="Email text", type="text"),
            ],
            available=True,
        ),
    ],
    help_url="https://support.google.com/mail",
)