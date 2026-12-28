"""Apps, the user's connected accounts, and dropdown lists (Module IV).

  GET    /api/apps                              every app, with the user's connection status
  GET    /api/connections                       the user's connected accounts (never tokens)
  POST   /api/connections/{provider}/start      a sign-in link for the browser to open
  GET    /api/connections/{provider}/callback   where the app sends the user back
  DELETE /api/connections/{connection_id}       disconnect an account
  GET    /api/options/{source}                  a dropdown filled from an app, e.g. slack.channels
  GET    /api/error-catalogue                   plain-words explanations of error categories
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.security import CurrentUser, get_current_user
from app.services.connectors import (
    ConnectorError,
    apps,
    connections,
    list_options,
    signin,
)
from app.services.connectors.registry import is_live
from app.services.error_catalogue import CATALOGUE, explain

router = APIRouter(prefix="/api", tags=["Connectors"])


def _http_error(exc: ConnectorError) -> HTTPException:
    status = 502 if exc.category in ("network", "app_server", "timeout") else 400
    info = explain(exc.category)
    detail = {"category": info["category"], "message": exc.message, "title": info["title"], "what_to_do": info["what_to_do"]}
    return HTTPException(status_code=status, detail=detail)


@router.get("/apps")
def list_apps(user: CurrentUser = Depends(get_current_user)):
    """Every app Droplet knows, for the step list, the Connected apps page and the form.

    `ready` is true when the user has a working account for the app.
    `sign_in_ready` is false when the server has no client id for its sign-in yet.
    """
    rows = connections.store.select(user_id=user.user_id)
    result = []
    for manifest in apps().values():
        provider = manifest.sign_in.provider
        mine = [r for r in rows if r.get("provider") == provider]
        provider_info = signin.PROVIDERS.get(provider)
        result.append(
            {
                "provider": manifest.id,  # kept for the existing front end
                "id": manifest.id,
                "label": manifest.name,
                "name": manifest.name,
                "description": manifest.description,
                "category": manifest.category,
                "color": manifest.color,
                "logo": manifest.logo,
                "sign_in": provider,
                "sign_in_name": provider_info.name if provider_info else manifest.name,
                "sign_in_ready": bool(provider_info and provider_info.configured),
                "live": is_live(manifest),
                "ready": any(connections.usable(r) for r in mine),
                "accounts": [connections.public(r) for r in mine],
                "steps": [a.label for a in manifest.actions if a.available] + [t.label for t in manifest.triggers if t.available],
                "help_url": manifest.help_url,
            }
        )
    return result


@router.get("/connections")
def list_connections(user: CurrentUser = Depends(get_current_user)):
    return connections.list_for_user(user.user_id)


class StartBody(BaseModel):
    return_to: str = "/apps"


@router.post("/connections/{provider}/start")
def start_sign_in(provider: str, body: StartBody | None = None, user: CurrentUser = Depends(get_current_user)):
    """The browser opens the returned url; the app sends the user back to the callback."""
    try:
        return {"url": signin.start(provider, user.user_id, (body or StartBody()).return_to)}
    except ConnectorError as exc:
        raise _http_error(exc) from exc


@router.get("/connections/{provider}/callback", include_in_schema=False)
def finish_sign_in(provider: str, code: str | None = None, state: str | None = None, error: str | None = None):
    """No login header here: the browser arrives from the app. The state says who it is."""
    return_to = "/apps"
    try:
        if not state:
            raise ConnectorError("auth", "The sign-in didn't come back from the app properly. Try again.")
        data = signin.read_state(provider, state)
        return_to = data.get("r") or return_to
        if error or not code:
            # "access_denied" is the user pressing Cancel on the app's page.
            message = "You cancelled the sign-in." if error == "access_denied" else "The app didn't let Droplet connect. Try again."
            raise ConnectorError("auth", message)
        signin.finish(provider, code, data)
        query = {"connected": provider}
    except ConnectorError as exc:
        query = {"error": exc.message, "provider": provider}
    return RedirectResponse(f"{settings.FRONTEND_URL.rstrip('/')}{return_to}?{urlencode(query)}", status_code=303)


class TrelloToken(BaseModel):
    state: str
    token: str


@router.post("/connections/trello/token")
def finish_trello(body: TrelloToken, user: CurrentUser = Depends(get_current_user)):
    """Trello hands its token to the browser (in the address's #fragment); the Apps page posts it here."""
    try:
        state = signin.read_state("trello", body.state)
        if state["u"] != user.user_id:
            raise ConnectorError("auth", "This sign-in was started by another account. Start again from the Apps page.")
        saved = signin.finish_trello(body.token, state)
        return {**saved, "return_to": state.get("r") or "/apps"}
    except ConnectorError as exc:
        raise _http_error(exc) from exc


@router.delete("/connections/{connection_id}")
def disconnect(connection_id: str, user: CurrentUser = Depends(get_current_user)):
    row = connections.remove(user.user_id, connection_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That connection doesn't exist.")
    signin.revoke(row)
    return {"disconnected": connection_id}


@router.get("/options/{source}")
def get_options(source: str, connection_id: str | None = None, user: CurrentUser = Depends(get_current_user)):
    """Choices for a dropdown filled from an app, e.g. /api/options/slack.channels."""
    try:
        return {"options": list_options(source, connection_id, user_id=user.user_id)}
    except ConnectorError as exc:
        raise _http_error(exc) from exc


@router.get("/error-catalogue")
def error_catalogue():
    return CATALOGUE