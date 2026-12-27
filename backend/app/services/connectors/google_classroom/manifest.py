"""Google Classroom: what Droplet can do there, as data."""

from app.models.node_types import FieldDef, OutputDef
from app.services.connectors.manifest import (
    ActionSpec,
    AppManifest,
    Picker,
    SignIn,
    TriggerSpec,
)

_COURSE = FieldDef(
    key="course",
    label="Class",
    kind="remote_select",
    required=True,
    options_source="google_classroom.courses",
    help="Your active classes.",
)
_WORK = [
    OutputDef(key="title", label="Coursework title", type="text"),
    OutputDef(key="due_at", label="Due", type="date_time"),
    OutputDef(key="url", label="Coursework link", type="text"),
    OutputDef(key="course", label="Class name", type="text"),
]

MANIFEST = AppManifest(
    id="google_classroom",
    name="Google Classroom",
    description="Post announcements to your classes and keep track of coursework that's due.",
    category="Google",
    color="#0F9D58",
    logo="M1.6367 1.6367C.7322 1.6367 0 2.369 0 3.2734v17.4532c0 .9045.7322 1.6367 1.6367 1.6367h20.7266c.9045 0 1.6367-.7322 1.6367-1.6367V3.2734c0-.9045-.7322-1.6367-1.6367-1.6367H1.6367zm.545 2.1817h19.6367v16.3632h-2.7266v-1.0898h-4.9102v1.0898h-12V3.8184zM12 8.1816c-.9046 0-1.6367.7322-1.6367 1.6368 0 .9045.7321 1.6367 1.6367 1.6367.9046 0 1.6367-.7322 1.6367-1.6367 0-.9046-.7321-1.6368-1.6367-1.6368zm-4.3633 1.9102c-.6773 0-1.2285.5493-1.2285 1.2266 0 .6772.5512 1.2265 1.2285 1.2265.6773 0 1.2266-.5493 1.2266-1.2265 0-.6773-.5493-1.2266-1.2266-1.2266zm8.7266 0c-.6773 0-1.2266.5493-1.2266 1.2266 0 .6772.5493 1.2265 1.2266 1.2265.6773 0 1.2285-.5493 1.2285-1.2265 0-.6773-.5512-1.2266-1.2285-1.2266zM12 12.5449c-1.179 0-2.4128.4012-3.1484 1.0059-.384-.1198-.8043-.1875-1.2149-.1875-1.3136 0-2.7285.695-2.7285 1.5586v.8965h14.1836v-.8965c0-.8637-1.4149-1.5586-2.7285-1.5586-.4106 0-.831.0677-1.2149.1875-.7356-.6047-1.9694-1.0059-3.1484-1.0059Z",
    sign_in=SignIn(
        provider="google",
        scopes=[
            "https://www.googleapis.com/auth/classroom.courses.readonly",
            "https://www.googleapis.com/auth/classroom.announcements",
            "https://www.googleapis.com/auth/classroom.coursework.students.readonly",
            "https://www.googleapis.com/auth/classroom.coursework.me.readonly",
        ],
    ),
    actions=[
        ActionSpec(
            name="post_announcement",
            label="Post an announcement",
            description="Posts an announcement to a class you teach.",
            fields=[_COURSE, FieldDef(key="text", label="Announcement", kind="long_text", required=True, accepts_chips=True)],
            outputs=[
                OutputDef(key="url", label="Announcement link", type="text"),
                OutputDef(key="announcement_id", label="Announcement ID", type="text"),
            ],
        ),
        ActionSpec(
            name="list_coursework_due_soon",
            label="List coursework due soon",
            description="Gets the class's coursework that is due within the hours you choose.",
            fields=[
                _COURSE,
                FieldDef(key="within_hours", label="Due within (hours)", kind="number", required=True, min=1, max=336, default=48),
            ],
            outputs=[
                OutputDef(key="items_text", label="All coursework as text", type="text"),
                OutputDef(key="item_count", label="Number of items", type="number"),
                OutputDef(key="first_item", label="First item", type="text"),
                OutputDef(key="items", label="Coursework", type="list"),
            ],
        ),
    ],
    triggers=[
        TriggerSpec(
            name="new_coursework",
            label="New coursework in Classroom",
            description="Starts when new coursework is posted in a class. Droplet checks every few minutes.",
            kind="poll",
            poll_minutes=5,
            fields=[_COURSE],
            outputs=_WORK,
            available=True,
        ),
    ],
    pickers=[Picker(name="courses", label="Classes")],
    help_url="https://support.google.com/edu/classroom",
)