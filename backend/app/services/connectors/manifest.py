"""The app manifest: what one app folder tells Droplet about itself (Module IV).

Every app lives in its own folder, app/services/connectors/<app_id>/, with two files:

  manifest.py   MANIFEST = AppManifest(...)   data only: name, sign-in, steps, fields, outputs
  actions.py    the code: one function per action, trigger and picker, named by convention

The registry (registry.py) finds the folders at start-up, checks each manifest
against its code, and builds the step catalogue from them. Adding an app means
adding a folder; nothing else in the backend or the front end changes.

Naming convention in actions.py (checked by the registry and by a test):
  action  "send_message"  ->  def send_message(config: dict, conn: Connection) -> dict
  trigger "new_email"     ->  def check_new_email(config: dict, conn: Connection, since: dict) -> TriggerResult
  picker  "channels"      ->  def list_channels(conn: Connection) -> list[{"value", "label"}]

The same shape is read by the engine (Ifra) to run steps and triggers, by the
templates (Ifra) to say which apps a template needs, and by the form (Fayzan).
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.node_types import FieldDef, OutputDef

# The sign-in each app uses. One Google sign-in covers all six Google apps, so
# the user connects Google once. "none" is for apps that need no account.
SignInProvider = Literal["google", "microsoft", "slack", "notion", "discord", "trello", "github", "none"]

ErrorCategory = Literal[
    "auth", "permission", "not_found", "invalid_input", "rate_limit", "network", "app_server", "ai", "timeout", "unknown"
]


class SignIn(BaseModel):
    """How a user connects this app, and what it asks permission for."""

    provider: SignInProvider
    # Permissions this app adds to its provider's sign-in (OAuth scopes). The
    # sign-in service asks for every scope of every app that shares the provider,
    # so one Google sign-in covers Gmail, Calendar, Drive, Sheets, Docs and Classroom.
    scopes: list[str] = Field(default_factory=list)


class Picker(BaseModel):
    """A dropdown list loaded from the user's account, e.g. Slack channels.

    A field uses it as options_source "<app_id>.<name>", e.g. "slack.channels".
    """

    name: str
    label: str


class AppError(BaseModel):
    """One of the app's own error codes, in plain words, with its category."""

    category: ErrorCategory
    message: str


class ActionSpec(BaseModel):
    name: str  # e.g. "send_channel_message"; also the function name in actions.py
    label: str  # "Send a message to a channel"
    description: str  # one plain sentence for the step list
    fields: list[FieldDef] = Field(default_factory=list)  # the account field and retry fields are added for you
    outputs: list[OutputDef] = Field(default_factory=list)
    available: bool = True  # False shows the step as "coming soon"


class TriggerSpec(BaseModel):
    name: str  # e.g. "new_email"; the function is check_<name> in actions.py
    label: str
    description: str
    # poll: the engine calls check_<name> every `poll_minutes`.
    # event: the app calls Droplet's webhook address; check_<name> reads the posted body.
    kind: Literal["poll", "event"]
    poll_minutes: int | None = None
    fields: list[FieldDef] = Field(default_factory=list)
    outputs: list[OutputDef] = Field(default_factory=list)
    available: bool = False


class AppManifest(BaseModel):
    id: str  # the folder name, e.g. "google_sheets"; also `provider` on saved nodes
    name: str  # "Google Sheets"
    description: str  # one line for the Connected apps page
    category: str  # a heading to group apps under, e.g. "Google", "Messaging"
    color: str  # brand colour, "#RRGGBB"
    logo: str  # SVG path data on a 24 x 24 grid (Simple Icons, CC0), or "" for a plain letter
    sign_in: SignIn
    actions: list[ActionSpec] = Field(default_factory=list)
    triggers: list[TriggerSpec] = Field(default_factory=list)
    pickers: list[Picker] = Field(default_factory=list)
    # The app's own error codes -> plain words. Codes the app doesn't list fall
    # back to the HTTP status (401 auth, 403 permission, 404 not found, ...).
    errors: dict[str, AppError] = Field(default_factory=dict)
    help_url: str | None = None  # the app's own docs, for the Help page

    @field_validator("id")
    @classmethod
    def _id_is_a_slug(cls, value: str) -> str:
        if not value.replace("_", "").isalnum() or not value.islower():
            raise ValueError("an app id is lowercase letters, digits and _")
        return value

    @field_validator("color")
    @classmethod
    def _color_is_hex(cls, value: str) -> str:
        if len(value) != 7 or not value.startswith("#"):
            raise ValueError('color must look like "#4A154B"')
        return value