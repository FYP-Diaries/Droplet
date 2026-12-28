"""Demo University Portal: a small stand-in for a university department's own
software, so Droplet's custom app connector can be shown working live.

Three departments share one portal:
  IT          helpdesk tickets
  CS          courses and assignments
  Humanities  seminars and events

Sign-in, both kinds Droplet's custom app connector supports:
  API key   header X-API-Key: <PORTAL_API_KEY>
  OAuth 2.0 authorization code: /oauth/authorize, then /oauth/token
            (and refresh_token), then Authorization: Bearer <token>

Events: when something new is created, the portal tells Droplet by posting
{"event": "<key>", "id": "...", "data": {...}} to DROPLET_EVENT_URL with the
X-Droplet-Secret header (both come from the custom app's page in Droplet).
  ticket_created       a new IT ticket
  assignment_created   a new CS assignment
  seminar_announced    a new Humanities event

Droplet imports the actions from /openapi.json: every operation below has an
operationId and a summary. Data is kept in memory and resets on restart.

Run it from the repo folder:
    uvicorn portal.main:app --port 8100
Settings (environment variables, all optional for a local demo):
    PORTAL_API_KEY, PORTAL_CLIENT_ID, PORTAL_CLIENT_SECRET,
    DROPLET_EVENT_URL, DROPLET_EVENT_SECRET
"""

import html
import itertools
import logging
import os
import secrets
import threading
import time
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from urllib.parse import urlencode

import httpx
from fastapi import Depends, FastAPI, Form, Header, HTTPException, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

log = logging.getLogger("portal")

API_KEY = os.getenv("PORTAL_API_KEY", "demo-portal-key")
CLIENT_ID = os.getenv("PORTAL_CLIENT_ID", "droplet")
CLIENT_SECRET = os.getenv("PORTAL_CLIENT_SECRET", "demo-portal-secret")
TOKEN_SECONDS = 3600

app = FastAPI(
    title="Demo University Portal",
    version="1.0.0",
    description="IT helpdesk, CS courses and assignments, and Humanities events.",
)

# ----------------------------------------------------------------- Data


class Ticket(BaseModel):
    id: int
    title: str
    description: str = ""
    requester_email: str
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    status: Literal["open", "in_progress", "resolved"] = "open"
    assignee: str | None = None
    created_at: str


class NewTicket(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    requester_email: str = Field(min_length=3, max_length=200)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"


class TicketChange(BaseModel):
    status: Literal["open", "in_progress", "resolved"] | None = None
    assignee: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] | None = None


class Course(BaseModel):
    code: str
    name: str
    instructor: str
    section: str


class Assignment(BaseModel):
    id: int
    course_code: str
    title: str
    due_date: str
    instructions: str = ""
    created_at: str


class NewAssignment(BaseModel):
    course_code: str
    title: str = Field(min_length=1, max_length=200)
    due_date: date
    instructions: str = Field("", max_length=4000)


class Seminar(BaseModel):
    id: int
    title: str
    speaker: str
    venue: str
    starts_at: str
    description: str = ""
    created_at: str


class NewSeminar(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    speaker: str = Field(min_length=1, max_length=200)
    venue: str = Field(min_length=1, max_length=200)
    starts_at: datetime
    description: str = Field("", max_length=4000)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    """Everything the portal knows, in memory. reset() brings back the samples."""

    def __init__(self):
        self.reset()

    def reset(self):
        today = date.today()
        self.ids = itertools.count(100)
        self.tickets: dict[int, Ticket] = {}
        self.assignments: dict[int, Assignment] = {}
        self.seminars: dict[int, Seminar] = {}
        self.courses = {
            c.code: c
            for c in [
                Course(
                    code="CSC102",
                    name="Programming Fundamentals",
                    instructor="Dr. Sana Malik",
                    section="BCS-1A",
                ),
                Course(
                    code="CSC241",
                    name="Data Structures",
                    instructor="Dr. Usman Tariq",
                    section="BCS-3B",
                ),
                Course(
                    code="CSC354",
                    name="Machine Learning",
                    instructor="Dr. Hira Khan",
                    section="BCS-5A",
                ),
            ]
        }
        self.codes: dict[str, float] = {}  # OAuth codes -> expiry
        self.tokens: dict[str, float] = {}  # access tokens -> expiry
        self.refresh: set[str] = set()
        for t in [
            NewTicket(
                title="Lab 3 projector not working",
                requester_email="faculty.cs@uni.edu.pk",
                priority="high",
            ),
            NewTicket(
                title="Reset my LMS password", requester_email="student42@uni.edu.pk"
            ),
        ]:
            self.add_ticket(t, notify=False)
        self.add_assignment(
            NewAssignment(
                course_code="CSC241",
                title="Linked list lab",
                due_date=today + timedelta(days=2),
            ),
            notify=False,
        )
        self.add_assignment(
            NewAssignment(
                course_code="CSC354",
                title="Regression project",
                due_date=today + timedelta(days=9),
            ),
            notify=False,
        )
        self.add_seminar(
            NewSeminar(
                title="Urdu poetry in the digital age",
                speaker="Prof. Ayesha Siddiqui",
                venue="Humanities Seminar Hall",
                starts_at=datetime.combine(
                    today + timedelta(days=5), datetime.min.time()
                ).replace(hour=11),
            ),
            notify=False,
        )

    def add_ticket(self, new: NewTicket, notify=True) -> Ticket:
        t = Ticket(id=next(self.ids), created_at=_now(), **new.model_dump())
        self.tickets[t.id] = t
        if notify:
            send_event("ticket_created", f"ticket-{t.id}", t.model_dump())
        return t

    def add_assignment(self, new: NewAssignment, notify=True) -> Assignment:
        if new.course_code not in self.courses:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, f"No course {new.course_code}."
            )
        a = Assignment(
            id=next(self.ids),
            course_code=new.course_code,
            title=new.title,
            due_date=new.due_date.isoformat(),
            instructions=new.instructions,
            created_at=_now(),
        )
        self.assignments[a.id] = a
        if notify:
            course = self.courses[a.course_code]
            send_event(
                "assignment_created",
                f"assignment-{a.id}",
                {
                    **a.model_dump(),
                    "course_name": course.name,
                    "instructor": course.instructor,
                    "section": course.section,
                },
            )
        return a

    def add_seminar(self, new: NewSeminar, notify=True) -> Seminar:
        s = Seminar(
            id=next(self.ids),
            title=new.title,
            speaker=new.speaker,
            venue=new.venue,
            starts_at=new.starts_at.isoformat(timespec="minutes"),
            description=new.description,
            created_at=_now(),
        )
        self.seminars[s.id] = s
        if notify:
            send_event("seminar_announced", f"seminar-{s.id}", s.model_dump())
        return s


# ----------------------------------------------------------------- Events to Droplet

# The events to add to the portal's custom app in Droplet (Apps page, Events).
# GET /droplet/events shows them, ready to copy. The Education templates use
# these keys and fields.
DROPLET_EVENTS = [
    {
        "key": "ticket_created",
        "label": "New IT ticket",
        "description": "Someone opened an IT helpdesk ticket.",
        "fields": [
            {"key": "id", "label": "Ticket number", "path": "id", "type": "number"},
            {"key": "title", "label": "Title", "path": "title"},
            {"key": "description", "label": "Details", "path": "description"},
            {"key": "requester_email", "label": "Sender's email", "path": "requester_email"},
            {"key": "priority", "label": "Priority", "path": "priority"},
        ],
    },
    {
        "key": "assignment_created",
        "label": "New CS assignment",
        "description": "A teacher added an assignment to a CS course.",
        "fields": [
            {"key": "id", "label": "Assignment number", "path": "id", "type": "number"},
            {"key": "course_code", "label": "Course code", "path": "course_code"},
            {"key": "course_name", "label": "Course name", "path": "course_name"},
            {"key": "title", "label": "Title", "path": "title"},
            {"key": "due_date", "label": "Due date", "path": "due_date"},
            {"key": "instructor", "label": "Teacher", "path": "instructor"},
        ],
    },
    {
        "key": "seminar_announced",
        "label": "New Humanities seminar",
        "description": "The Humanities department added a seminar or event.",
        "fields": [
            {"key": "id", "label": "Event number", "path": "id", "type": "number"},
            {"key": "title", "label": "Title", "path": "title"},
            {"key": "speaker", "label": "Speaker", "path": "speaker"},
            {"key": "venue", "label": "Venue", "path": "venue"},
            {"key": "starts_at", "label": "Starts", "path": "starts_at", "type": "date_time"},
            {"key": "description", "label": "About", "path": "description"},
        ],
    },
]

sent: list[dict] = []  # the last events sent, for the demo and the tests


def send_event(event: str, event_id: str, data: dict) -> None:
    """Tells Droplet something new happened, in the background (never slows a request)."""
    url, secret = os.getenv("DROPLET_EVENT_URL"), os.getenv("DROPLET_EVENT_SECRET")
    body = {"event": event, "id": event_id, "data": data}
    sent.append(body)
    del sent[:-20]
    if not url or not secret:
        return

    def post():
        try:
            r = httpx.post(
                url, json=body, headers={"X-Droplet-Secret": secret}, timeout=10
            )
            log.info("Sent %s to Droplet: %s", event, r.status_code)
        except httpx.HTTPError as exc:
            log.warning("Couldn't send %s to Droplet: %s", event, exc)

    threading.Thread(target=post, daemon=True).start()


store = Store()

# ----------------------------------------------------------------- Sign-in


def signed_in(
    x_api_key: str | None = Header(None, description="The portal's API key"),
    authorization: str | None = Header(None, description="Bearer <OAuth access token>"),
) -> None:
    if x_api_key and secrets.compare_digest(x_api_key, API_KEY):
        return
    if authorization and authorization.lower().startswith("bearer "):
        expires = store.tokens.get(authorization[7:].strip())
        if expires and expires > time.time():
            return
    raise HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Sign in with an API key or an OAuth token."
    )


@app.get("/oauth/authorize", include_in_schema=False, response_class=HTMLResponse)
def authorize(
    client_id: str,
    redirect_uri: str,
    response_type: str = "code",
    state: str = "",
    scope: str = "",
):
    """The page a user sees when Droplet asks to connect: one Allow button."""
    if client_id != CLIENT_ID or response_type != "code":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Unknown app or unsupported request."
        )
    fields = "".join(
        f'<input type="hidden" name="{k}" value="{html.escape(v)}">'
        for k, v in {"redirect_uri": redirect_uri, "state": state}.items()
    )
    return (
        "<!doctype html><title>Demo University Portal</title>"
        "<body style='font-family:sans-serif;max-width:28rem;margin:4rem auto'>"
        "<h1>Demo University Portal</h1><p><b>Droplet</b> wants to read and create "
        "tickets, assignments and events for you.</p>"
        f"<form method='post' action='/oauth/authorize'>{fields}<button>Allow</button></form>"
    )


@app.post("/oauth/authorize", include_in_schema=False)
def allow(redirect_uri: str = Form(...), state: str = Form("")):
    code = secrets.token_urlsafe(24)
    store.codes[code] = time.time() + 300
    joiner = "&" if "?" in redirect_uri else "?"
    return RedirectResponse(
        redirect_uri + joiner + urlencode({"code": code, "state": state}),
        status_code=303,
    )


def _issue() -> dict:
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    store.tokens[access] = time.time() + TOKEN_SECONDS
    store.refresh.add(refresh)
    return {
        "access_token": access,
        "token_type": "bearer",
        "expires_in": TOKEN_SECONDS,
        "refresh_token": refresh,
    }


@app.post("/oauth/token", include_in_schema=False)
def token(
    grant_type: str = Form(...),
    code: str | None = Form(None),
    refresh_token: str | None = Form(None),
    client_id: str = Form(...),
    client_secret: str = Form(...),
    redirect_uri: str | None = Form(None),
):
    if client_id != CLIENT_ID or not secrets.compare_digest(
        client_secret, CLIENT_SECRET
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong client id or secret.")
    if (
        grant_type == "authorization_code"
        and code
        and store.codes.pop(code, 0) > time.time()
    ):
        return _issue()
    if grant_type == "refresh_token" and refresh_token in store.refresh:
        store.refresh.discard(refresh_token)
        return _issue()
    raise HTTPException(
        status.HTTP_400_BAD_REQUEST, "That code or refresh token isn't valid."
    )


# ----------------------------------------------------------------- IT helpdesk

auth = [Depends(signed_in)]


@app.get(
    "/it/tickets",
    operation_id="listTickets",
    summary="List IT tickets",
    dependencies=auth,
    tags=["IT"],
)
def list_tickets(
    ticket_status: Literal["open", "in_progress", "resolved"] | None = Query(
        None, alias="status"
    ),
) -> list[Ticket]:
    return [t for t in store.tickets.values() if ticket_status in (None, t.status)]


@app.post(
    "/it/tickets",
    operation_id="createTicket",
    summary="Create an IT ticket",
    dependencies=auth,
    tags=["IT"],
    status_code=201,
)
def create_ticket(new: NewTicket) -> Ticket:
    return store.add_ticket(new)


@app.patch(
    "/it/tickets/{ticket_id}",
    operation_id="updateTicket",
    summary="Update an IT ticket",
    dependencies=auth,
    tags=["IT"],
)
def update_ticket(ticket_id: str, change: TicketChange) -> Ticket:
    # A string in the OpenAPI file, so a Droplet step can fill it with a chip.
    ticket_id = int(ticket_id) if ticket_id.isdigit() else -1
    ticket = store.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No ticket {ticket_id}.")
    updated = ticket.model_copy(update=change.model_dump(exclude_none=True))
    store.tickets[ticket_id] = updated
    return updated


# ----------------------------------------------------------------- CS


@app.get(
    "/cs/courses",
    operation_id="listCourses",
    summary="List CS courses",
    dependencies=auth,
    tags=["CS"],
)
def list_courses() -> list[Course]:
    return list(store.courses.values())


@app.get(
    "/cs/assignments",
    operation_id="listAssignments",
    summary="List CS assignments",
    dependencies=auth,
    tags=["CS"],
)
def list_assignments(
    course_code: str | None = None,
    due_within_days: int | None = Query(
        None, ge=0, le=365, description="Only assignments due in the next N days"
    ),
) -> list[Assignment]:
    today = date.today()
    found = [
        a for a in store.assignments.values() if course_code in (None, a.course_code)
    ]
    if due_within_days is not None:
        last = today + timedelta(days=due_within_days)
        found = [a for a in found if today <= date.fromisoformat(a.due_date) <= last]
    return sorted(found, key=lambda a: a.due_date)


@app.post(
    "/cs/assignments",
    operation_id="createAssignment",
    summary="Create a CS assignment",
    dependencies=auth,
    tags=["CS"],
    status_code=201,
)
def create_assignment(new: NewAssignment) -> Assignment:
    return store.add_assignment(new)


# ----------------------------------------------------------------- Humanities


@app.get(
    "/humanities/events",
    operation_id="listEvents",
    summary="List Humanities events",
    dependencies=auth,
    tags=["Humanities"],
)
def list_events() -> list[Seminar]:
    return sorted(store.seminars.values(), key=lambda s: s.starts_at)


@app.post(
    "/humanities/events",
    operation_id="createEvent",
    summary="Announce a Humanities event",
    dependencies=auth,
    tags=["Humanities"],
    status_code=201,
)
def create_event(new: NewSeminar) -> Seminar:
    return store.add_seminar(new)


# ----------------------------------------------------------------- Demo helpers


@app.get("/", include_in_schema=False)
def home():
    return {
        "portal": "Demo University Portal",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }


@app.get("/droplet/events", include_in_schema=False)
def droplet_events():
    """The events to add in Droplet, ready to copy (nothing secret)."""
    return DROPLET_EVENTS


@app.post("/demo/reset", include_in_schema=False, dependencies=auth)
def reset():
    """Brings back the sample data (before a demo)."""
    store.reset()
    sent.clear()
    return {"ok": True}