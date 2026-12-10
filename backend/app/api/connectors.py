from fastapi import APIRouter, Depends, HTTPException

from app.core.security import CurrentUser, get_current_user
from app.services.connectors import (
    CONNECTORS,
    ConnectorError,
    connector_ready,
    list_options,
)
from app.services.error_catalogue import CATALOGUE, explain

router = APIRouter(prefix="/api", tags=["Connectors"])


@router.get("/apps")
def list_apps(user: CurrentUser = Depends(get_current_user)):
    """Which apps are ready to use. For the demo, Slack is ready when the developer token is set."""
    return [{"provider": p, "label": c.label, "ready": connector_ready(p)} for p, c in CONNECTORS.items()]


@router.get("/options/{source}")
def get_options(source: str, connection_id: str | None = None, user: CurrentUser = Depends(get_current_user)):
    """Choices for a dropdown filled from an app, e.g. /api/options/slack.channels."""
    try:
        return {"options": list_options(source, connection_id)}
    except ConnectorError as exc:
        status = 502 if exc.category in ("network", "app_server", "timeout") else 400
        info = explain(exc.category)
        detail = {"category": info["category"], "message": exc.message, "title": info["title"], "what_to_do": info["what_to_do"]}
        raise HTTPException(status_code=status, detail=detail) from exc


@router.get("/error-catalogue")
def error_catalogue():
    return CATALOGUE