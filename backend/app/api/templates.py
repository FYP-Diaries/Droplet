"""Templates (Baseline 2.3): JSON files in the repo, not a table.

One file per group in app/templates/: everyday.json (Slack, Google and the
practice run) and education.json (the university department templates).
Each template has a category, which the Templates gallery groups by.

GET  /api/templates              the list, with each template's graph for a preview
                                 (public: the landing page shows it before login; no user data)
POST /api/templates/{id}/use     copy a template into a new workflow of the user's (login needed)

Department templates use the university portal, which each user connects
themselves as a custom app. Their steps say provider "portal" and list what
they need in needs_portal ({"events": [...], "actions": [...]}). To use one,
the browser sends {"custom_app_id": "..."}: Droplet checks that app is the
user's and has those events and actions, then puts the app's provider in
place of "portal".
"""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException, status
from postgrest import SyncPostgrestClient

from app.api.workflows import _rpc
from app.core.database import user_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/templates", tags=["Templates"])

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"
FILE_ORDER = ["everyday", "education"]  # the gallery shows groups in this order
PORTAL = "portal"


@lru_cache(maxsize=1)
def load_templates() -> list[dict]:
    files = sorted(
        TEMPLATES_DIR.glob("*.json"),
        key=lambda p: (
            FILE_ORDER.index(p.stem) if p.stem in FILE_ORDER else 99,
            p.stem,
        ),
    )
    return [t for f in files for t in json.loads(f.read_text(encoding="utf-8"))]


def with_portal(template: dict, provider: str, definition: dict) -> dict:
    """The template's graph with the user's portal app in place of "portal".
    Raises 409 when that app lacks an event or action the template uses."""
    needs = template.get("needs_portal") or {}
    have_events = {e.get("key") for e in definition.get("events") or []}
    have_actions = {a.get("key") for a in definition.get("actions") or []}
    missing = [
        f"the event {k}" for k in needs.get("events", []) if k not in have_events
    ] + [f"the action {k}" for k in needs.get("actions", []) if k not in have_actions]
    if missing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "That app doesn't have "
            + ", ".join(missing)
            + " yet. Add it on the Custom apps page (see the portal setup guide), then try again.",
        )
    nodes = [
        {**n, "provider": provider} if n.get("provider") == PORTAL else n
        for n in template["graph"]["nodes"]
    ]
    return {"nodes": nodes, "edges": template["graph"]["edges"]}


@router.get("")
def list_templates():
    return load_templates()


@router.post("/{template_id}/use", status_code=status.HTTP_201_CREATED)
def use_template(
    template_id: str,
    choice: dict | None = Body(default=None),
    user=Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    template = next(
        (t for t in load_templates() if t["template_id"] == template_id), None
    )
    if template is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "We couldn't find that template."
        )
    graph = template["graph"]
    if template.get("needs_portal"):
        app_id = (choice or {}).get("custom_app_id")
        if not app_id:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "This template uses your university portal. Connect it on the Custom apps page first, "
                "then pick it here.",
            )
        from app.services.connectors import ConnectorError, custom

        try:
            row = custom.get(user.user_id, app_id)
        except ConnectorError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, exc.message) from None
        graph = with_portal(template, row["provider"], row.get("definition") or {})
    return _rpc(
        db,
        "save_workflow",
        {
            "p_workflow_id": None,
            "p_title": template["name"],
            "p_description": template.get("description"),
            "p_source_template_id": template_id,
            "p_nodes": graph["nodes"],
            "p_edges": graph["edges"],
        },
    )