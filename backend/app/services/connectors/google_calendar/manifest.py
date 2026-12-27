"""Google Calendar: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

_CALENDAR = FieldDef(
    key="calendar", label="Calendar", kind="remote_select", required=True, options_source="google_calendar.calendars"
)

MANIFEST = AppManifest(
    id="google_calendar",
    name="Google Calendar",
    description="Add events to your calendar and use your upcoming events in automations.",
    category="Google",
    color="#4285F4",
    logo="M18.316 5.684H24v12.632h-5.684V5.684zM5.684 24h12.632v-5.684H5.684V24zM18.316 5.684V0H1.895A1.894 1.894 0 0 0 0 1.895v16.421h5.684V5.684h12.632zm-7.207 6.25v-.065c.272-.144.5-.349.687-.617s.279-.595.279-.982c0-.379-.099-.72-.3-1.025a2.05 2.05 0 0 0-.832-.714 2.703 2.703 0 0 0-1.197-.257c-.6 0-1.094.156-1.481.467-.386.311-.65.671-.793 1.078l1.085.452c.086-.249.224-.461.413-.633.189-.172.445-.257.767-.257.33 0 .602.088.816.264a.86.86 0 0 1 .322.703c0 .33-.12.589-.36.778-.24.19-.535.284-.886.284h-.567v1.085h.633c.407 0 .748.109 1.02.327.272.218.407.499.407.843 0 .336-.129.614-.387.832s-.565.327-.924.327c-.351 0-.651-.103-.897-.311-.248-.208-.422-.502-.521-.881l-1.096.452c.178.616.505 1.082.977 1.401.472.319.984.478 1.538.477a2.84 2.84 0 0 0 1.293-.291c.382-.193.684-.458.902-.794.218-.336.327-.72.327-1.149 0-.429-.115-.797-.344-1.105a2.067 2.067 0 0 0-.881-.689zm2.093-1.931l.602.913L15 10.045v5.744h1.187V8.446h-.827l-2.158 1.557zM22.105 0h-3.289v5.184H24V1.895A1.894 1.894 0 0 0 22.105 0zm-3.289 23.5l4.684-4.684h-4.684V23.5zM0 22.105C0 23.152.848 24 1.895 24h3.289v-5.184H0v3.289z",
    sign_in=SignIn(provider="google", scopes=["https://www.googleapis.com/auth/calendar.events", "https://www.googleapis.com/auth/calendar.readonly"]),
    actions=[
        ActionSpec(
            name="create_event",
            label="Create an event",
            description="Adds an event to your calendar.",
            fields=[
                _CALENDAR,
                FieldDef(key="title", label="Event title", kind="text", required=True, accepts_chips=True, max=250),
                FieldDef(
                    key="starts_at",
                    label="Starts",
                    kind="date_time",
                    required=True,
                    accepts_chips=True,
                    help="In the calendar's own time zone.",
                ),
                FieldDef(key="duration_minutes", label="Length in minutes", kind="number", required=True, min=5, max=1440, default=30),
                FieldDef(key="description", label="Details", kind="long_text", accepts_chips=True),
                FieldDef(key="location", label="Place", kind="text", accepts_chips=True),
                FieldDef(
                    key="attendees",
                    label="Invite (emails)",
                    kind="text",
                    accepts_chips=True,
                    help="Optional. Separate addresses with commas. Google emails them the invitation.",
                ),
            ],
            outputs=[
                OutputDef(key="url", label="Event link", type="text"),
                OutputDef(key="event_id", label="Event ID", type="text"),
                OutputDef(key="starts_at", label="Start time", type="date_time"),
            ],
        ),
        ActionSpec(
            name="list_upcoming_events",
            label="List upcoming events",
            description="Gets your next events, for later steps to use.",
            fields=[
                _CALENDAR,
                FieldDef(key="how_many", label="How many events, at most", kind="number", required=True, min=1, max=50, default=10),
                FieldDef(key="days_ahead", label="Look this many days ahead", kind="number", required=True, min=1, max=60, default=7),
            ],
            outputs=[
                OutputDef(key="events_text", label="All events as text", type="text"),
                OutputDef(key="event_count", label="Number of events", type="number"),
                OutputDef(key="first_event", label="Next event", type="text"),
                OutputDef(key="events", label="Events", type="list"),
            ],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="event_starts_soon",
            label="Calendar event starts soon",
            description="Starts a set time before an event on your calendar.",
            kind="poll",
            poll_minutes=5,
            fields=[_CALENDAR, FieldDef(key="minutes_before", label="Minutes before it starts", kind="number", required=True, min=5, max=1440, default=15)],
            outputs=[
                OutputDef(key="title", label="Event title", type="text"),
                OutputDef(key="starts_at", label="Start time", type="date_time"),
            ],
            available=True,
        ),
    ],
    pickers=[Picker(name="calendars", label="Calendars")],
    help_url="https://support.google.com/calendar",
)