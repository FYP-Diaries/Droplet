"""Slack: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppError,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

_MESSAGE = FieldDef(
    key="message",
    label="Message",
    kind="long_text",
    required=True,
    accepts_chips=True,
    placeholder="Type your message. Add results from earlier steps if you like.",
)

MANIFEST = AppManifest(
    id="slack",
    name="Slack",
    description="Send messages to channels and people in your Slack workspace.",
    category="Messaging",
    color="#4A154B",
    logo="M5.042 15.165a2.528 2.528 0 0 1-2.52 2.523A2.528 2.528 0 0 1 0 15.165a2.527 2.527 0 0 1 2.522-2.52h2.52v2.52zM6.313 15.165a2.527 2.527 0 0 1 2.521-2.52 2.527 2.527 0 0 1 2.521 2.52v6.313A2.528 2.528 0 0 1 8.834 24a2.528 2.528 0 0 1-2.521-2.522v-6.313zM8.834 5.042a2.528 2.528 0 0 1-2.521-2.52A2.528 2.528 0 0 1 8.834 0a2.528 2.528 0 0 1 2.521 2.522v2.52H8.834zM8.834 6.313a2.528 2.528 0 0 1 2.521 2.521 2.528 2.528 0 0 1-2.521 2.521H2.522A2.528 2.528 0 0 1 0 8.834a2.528 2.528 0 0 1 2.522-2.521h6.312zM18.956 8.834a2.528 2.528 0 0 1 2.522-2.521A2.528 2.528 0 0 1 24 8.834a2.528 2.528 0 0 1-2.522 2.521h-2.522V8.834zM17.688 8.834a2.528 2.528 0 0 1-2.523 2.521 2.527 2.527 0 0 1-2.52-2.521V2.522A2.527 2.527 0 0 1 15.165 0a2.528 2.528 0 0 1 2.523 2.522v6.312zM15.165 18.956a2.528 2.528 0 0 1 2.523 2.522A2.528 2.528 0 0 1 15.165 24a2.527 2.527 0 0 1-2.52-2.522v-2.522h2.52zM15.165 17.688a2.527 2.527 0 0 1-2.52-2.523 2.526 2.526 0 0 1 2.52-2.52h6.313A2.527 2.527 0 0 1 24 15.165a2.528 2.528 0 0 1-2.522 2.523h-6.313z",
    # Bot scopes. Droplet posts as its own bot user, which must be in the channel.
    sign_in=SignIn(provider="slack", scopes=["chat:write", "channels:read", "users:read", "channels:history"]),
    actions=[
        ActionSpec(
            name="send_channel_message",
            label="Send a message to a channel",
            description="Posts a message in a Slack channel.",
            fields=[
                FieldDef(
                    key="channel",
                    label="Channel",
                    kind="remote_select",
                    required=True,
                    options_source="slack.channels",
                    help="Invite the Droplet app to this channel first (type /invite @Droplet in the channel).",
                ),
                _MESSAGE,
            ],
            outputs=[
                OutputDef(key="channel_id", label="Channel", type="text"),
                OutputDef(key="message_id", label="Message ID", type="text"),
            ],
        ),
        ActionSpec(
            name="send_direct_message",
            label="Send a direct message",
            description="Sends a private message to one person in Slack.",
            fields=[
                FieldDef(key="user", label="Person", kind="remote_select", required=True, options_source="slack.users"),
                _MESSAGE,
            ],
            outputs=[OutputDef(key="message_id", label="Message ID", type="text")],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_channel_message",
            label="New Slack message in a channel",
            description="Starts when someone posts in the channel you pick.",
            kind="event",
            fields=[FieldDef(key="channel", label="Channel", kind="remote_select", required=True, options_source="slack.channels")],
            # Started by Slack calling Droplet: POST /api/events/slack (Ifra's engine).
            outputs=[
                OutputDef(key="text", label="Message text", type="text"),
                OutputDef(key="user", label="Who posted it", type="text"),
                OutputDef(key="channel", label="Channel", type="text"),
                OutputDef(key="ts", label="Message ID", type="text"),
            ],
            available=True,
        ),
    ],
    pickers=[Picker(name="channels", label="Channels"), Picker(name="users", label="People")],
    errors={
        "not_authed": AppError(category="auth", message="Your Slack sign-in is missing. Reconnect Slack on the Connected apps page."),
        "invalid_auth": AppError(category="auth", message="Your Slack sign-in is no longer valid. Reconnect Slack."),
        "token_revoked": AppError(category="auth", message="Droplet was removed from your Slack workspace. Reconnect Slack."),
        "account_inactive": AppError(category="auth", message="That Slack account is no longer active."),
        "missing_scope": AppError(category="permission", message="Droplet's Slack app is missing a permission. Reconnect Slack."),
        "not_in_channel": AppError(category="permission", message="The Droplet app isn't in that channel. Invite it, then try again."),
        "is_archived": AppError(category="not_found", message="That channel has been archived."),
        "channel_not_found": AppError(category="not_found", message="That channel no longer exists, or Droplet can't see it."),
        "no_text": AppError(category="invalid_input", message="The message is empty."),
        "msg_too_long": AppError(category="invalid_input", message="The message is too long for Slack."),
        "restricted_action": AppError(category="permission", message="Slack doesn't allow posting in that channel."),
        "ratelimited": AppError(category="rate_limit", message="Slack asked Droplet to slow down."),
        "user_not_found": AppError(category="not_found", message="That person isn't in the Slack workspace any more."),
        "cannot_dm_bot": AppError(category="invalid_input", message="Slack doesn't allow direct messages to bots."),
    },
    help_url="https://slack.com/help/articles/115005265063",
)