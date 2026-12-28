"""Trello: the code behind the manifest."""

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote

from app.services.connectors.base import Connection, ConnectorError, call, text

TRELLO_API = "https://api.trello.com/1"
APP = "Trello"
CARD_LINK = re.compile(r"trello\.com/c/([A-Za-z0-9]+)")
MAX_BOARDS = 50


def _trello(method: str, path: str, conn: Connection, **kwargs: Any) -> Any:
    from app.services.connectors.signin import (
        trello_header,  # signin imports the registry, which imports this
    )

    return call(method, f"{TRELLO_API}{path}", APP, headers={"Authorization": trello_header(conn.access_token)}, **kwargs)


def card_id(value: Any) -> str:
    """A card ID from an ID or a trello.com/c/... link."""
    raw = text(value).strip()
    match = CARD_LINK.search(raw)
    return match.group(1) if match else raw


def _list_id(config: dict[str, Any]) -> str:
    value = text(config.get("list")).strip()
    if not value:
        raise ConnectorError("invalid_input", "No list was chosen.")
    return value


def create_card(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    list_id = _list_id(config)
    name = " ".join(text(config.get("name")).split())
    if not name:
        raise ConnectorError("invalid_input", "The card title is empty.")
    params: dict[str, str] = {"idList": list_id, "name": name, "pos": "bottom"}
    if text(config.get("description")).strip():
        params["desc"] = text(config.get("description"))
    due = text(config.get("due")).strip()
    if due:
        try:
            params["due"] = datetime.fromisoformat(due.replace(" ", "T", 1)).isoformat()
        except ValueError as exc:
            raise ConnectorError("invalid_input", "Due must be a date and time, like 2026-12-28 09:30.") from exc
    card = _trello("POST", "/cards", conn, params=params)
    return {"url": text(card.get("shortUrl") or card.get("url")), "card_id": text(card.get("id")), "name": text(card.get("name"))}


def move_card(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    card = card_id(config.get("card"))
    if not card:
        raise ConnectorError("invalid_input", "No card was given. Use the card link from an earlier step.")
    moved = _trello("PUT", f"/cards/{quote(card, safe='')}", conn, params={"idList": _list_id(config), "pos": "top"})
    return {"url": text(moved.get("shortUrl") or moved.get("url")), "card_id": text(moved.get("id"))}


def list_lists(conn: Connection) -> list[dict[str, str]]:
    """Every open list on the user's open boards, in one request."""
    boards = _trello(
        "GET",
        "/members/me/boards",
        conn,
        params={"filter": "open", "fields": "name", "lists": "open", "list_fields": "name"},
    )
    choices = [
        {"value": lst["id"], "label": f"{board.get('name') or 'Board'} › {lst.get('name') or 'List'}"}
        for board in boards[:MAX_BOARDS]
        for lst in board.get("lists") or []
    ]
    return sorted(choices, key=lambda c: c["label"].lower())