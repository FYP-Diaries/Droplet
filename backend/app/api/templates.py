"""Templates (Baseline 2.3): a JSON file in the repo, not a table.

GET  /api/templates              the list, with each template's graph for a preview
                                 (public: the landing page shows it before login; no user data)
POST /api/templates/{id}/use     copy a template into a new workflow of the user's (login needed)
"""

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from postgrest import SyncPostgrestClient

from app.api.workflows import _rpc
from app.core.database import user_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/templates", tags=["Templates"])

TEMPLATES_FILE = Path(__file__).resolve().parents[1] / "templates" / "templates.json"


@lru_cache(maxsize=1)
def load_templates() -> list[dict]:
    return json.loads(TEMPLATES_FILE.read_text(encoding="utf-8"))


@router.get("")
def list_templates():
    return load_templates()


@router.post(
    "/{template_id}/use",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_current_user)],
)
def use_template(template_id: str, db: SyncPostgrestClient = Depends(user_db)):
    template = next((t for t in load_templates() if t["template_id"] == template_id), None)
    if template is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that template.")
    return _rpc(
        db,
        "save_workflow",
        {
            "p_workflow_id": None,
            "p_title": template["name"],
            "p_description": template.get("description"),
            "p_source_template_id": template_id,
            "p_nodes": template["graph"]["nodes"],
            "p_edges": template["graph"]["edges"],
        },
    )