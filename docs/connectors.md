# How apps are added to Droplet (connector manifests)

Every app is one folder in `backend/app/services/connectors/`:

```
connectors/
  __init__.py      run_action, check_trigger, connector_ready, list_options, apps, get_app
  manifest.py      the AppManifest shape (below)
  registry.py      finds the folders, checks them, builds the step catalogue
  signin.py        per-user sign-in: start, callback, refresh, revoke
  connections.py   the user's accounts (app_connections), tokens encrypted
  base.py          ConnectorError, Connection, call()
  _google.py       helpers shared by the six Google apps
  slack/           manifest.py (data) + actions.py (code)
  google_sheets/
  google_drive/
  notion/
  gmail/           new email start on; sending comes next
  google_calendar/ event start on; creating and listing come next
  discord/
  microsoft_teams/
```

To add an app: add a folder with `__init__.py`, `manifest.py` and `actions.py`.
Nothing else changes. The step list, the form, the Apps page and the engine all
read from the registry.

## The manifest (data)

```python
MANIFEST = AppManifest(
    id="slack",                       # = folder name = `provider` on saved nodes
    name="Slack",
    description="Send messages to channels and people in your Slack workspace.",
    category="Messaging",             # heading on the Apps page
    color="#4A154B",
    logo="M5.042 15.165...",          # SVG path, 24x24 (Simple Icons)
    sign_in=SignIn(provider="slack", scopes=["chat:write", "channels:read", "users:read"]),
    actions=[ActionSpec(name="send_channel_message", label=..., description=..., fields=[FieldDef...], outputs=[OutputDef...])],
    triggers=[TriggerSpec(name="new_channel_message", kind="event" | "poll", poll_minutes=5, fields=..., outputs=..., available=False)],
    pickers=[Picker(name="channels", label="Channels")],   # a field uses options_source="slack.channels"
    errors={"not_in_channel": AppError(category="permission", message="...")},
    help_url="https://...",
)
```

`sign_in.provider` is one of: google, microsoft, slack, notion, discord, trello,
github, none. Apps with the same provider share one connected account.
A step with `available=False` shows as "coming soon", and its app asks for no
permissions until one of its steps is switched on.

The registry adds the **Account** field to every app step and the **If it fails**
retry fields to every action, so manifests don't repeat them.

## The code (actions.py)

```python
def send_channel_message(config: dict, conn: Connection) -> dict: ...   # one per action
def check_new_email(config: dict, conn: Connection, since: dict) -> {"items": [...], "since": {...}}  # one per trigger
def list_channels(conn: Connection) -> [{"value": ..., "label": ...}]  # one per picker
```

`conn.access_token` is the user's fresh token (renewed automatically).
Raise `ConnectorError(category, message)` with a plain sentence; anything else
becomes an "unknown" error. The registry refuses to start if a switched-on step
has no function.

## What the engine calls

```python
run_action(provider, action_name, config, connection_id=None, *, user_id)
check_trigger(provider, trigger_name, config, connection_id, since, *, user_id)
connector_ready(provider, connection_id=None, *, user_id=None) -> bool
```

`user_id` is the workflow's owner. With no `connection_id`, the owner's default
account for the app's sign-in is used. A `connection_id` that belongs to someone
else is refused.