"""Notion connector.

For now every user works in one shared Notion workspace through the developer
token in NOTION_API_KEY (the lead's answer to Baseline v1, Section 7, item 3).
Per-user Notion sign-in later only changes how `_token()` finds the token.

The Notion integration must be shared with each database and page Droplet
should see (in Notion: the page's ... menu > Connections > add the integration).

Notion API version 2026-03-11: databases hold "data sources", and rows are
pages whose parent is a data source. The Database dropdown therefore lists
data sources, and "Add a row" creates a page in the chosen one.
"""

from typing import Any, ClassVar

import httpx

from app.core.config import settings
from app.services.connectors.base import Connector, ConnectorError

NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2026-03-11"
TIMEOUT = httpx.Timeout(20.0)
TEXT_LIMIT = 2000  # Notion's limit for one piece of rich text
MAX_BLOCKS = 100  # Notion's limit for children in one request

NOTION_ERRORS: dict[str, tuple[str, str]] = {
    "unauthorized": ("auth", "Droplet's Notion connection is no longer valid."),
    "restricted_resource": ("permission", "Droplet isn't allowed to use that Notion page. Share it with the Droplet integration."),
    "object_not_found": ("not_found", "That Notion page or database no longer exists, or isn't shared with Droplet."),
    "validation_error": ("invalid_input", "Notion didn't accept the values in this step."),
    "rate_limited": ("rate_limit", "Notion asked Droplet to slow down."),
    "conflict_error": ("app_server", "Notion was busy saving something else. Try again."),
    "internal_server_error": ("app_server", "Notion had a problem on its side."),
    "service_unavailable": ("app_server", "Notion is unavailable right now."),
}


def _token(connection_id: str | None) -> str:
    # connection_id is ignored while every user shares the developer token.
    if not settings.NOTION_API_KEY:
        raise ConnectorError("auth", "Droplet's Notion connection is not set up.")
    return settings.NOTION_API_KEY


def _call(method: str, path: str, token: str, json: dict | None = None) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            res = client.request(method, f"{NOTION_API}{path}", headers=headers, json=json)
    except httpx.TimeoutException as exc:
        raise ConnectorError("timeout", "Notion took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise ConnectorError("network", "Droplet could not reach Notion.") from exc

    try:
        body = res.json()
    except ValueError as exc:
        raise ConnectorError("app_server", "Notion sent back an answer Droplet couldn't read.") from exc
    if res.status_code >= 400 or body.get("object") == "error":
        code = body.get("code", "")
        if res.status_code == 429:
            code = "rate_limited"
        default = ("app_server", "Notion had a problem on its side.") if res.status_code >= 500 else ("unknown", "Notion refused the request.")
        category, message = NOTION_ERRORS.get(code, default)
        raise ConnectorError(category, message)
    return body


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _rich_text(text: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": {"content": text[i : i + TEXT_LIMIT]}} for i in range(0, len(text), TEXT_LIMIT)] or []


def _plain(rich: list[dict[str, Any]] | None) -> str:
    return "".join(part.get("plain_text", "") for part in rich or [])


def _page_title(page: dict[str, Any]) -> str:
    for prop in (page.get("properties") or {}).values():
        if prop.get("type") == "title":
            return _plain(prop.get("title"))
    return ""


def _title_property(data_source_id: str, token: str) -> str:
    """Each data source has exactly one title property; its name varies ("Name", "Task", ...)."""
    source = _call("GET", f"/data_sources/{data_source_id}", token)
    for name, prop in (source.get("properties") or {}).items():
        if prop.get("type") == "title":
            return name
    raise ConnectorError("invalid_input", "That Notion database has no title column.")


def _search(kind: str, token: str) -> list[dict[str, Any]]:
    """Everything of one kind ("page" or "data_source") shared with the integration."""
    found: list[dict[str, Any]] = []
    cursor = None
    for _ in range(10):  # at most 1,000 results
        body: dict[str, Any] = {"filter": {"property": "object", "value": kind}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        res = _call("POST", "/search", token, json=body)
        found.extend(r for r in res.get("results", []) if not r.get("in_trash") and not r.get("archived"))
        if not res.get("has_more"):
            break
        cursor = res.get("next_cursor")
    return found


# ---------------------------------------------------------------- actions


def add_database_row(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    source_id = _text(config.get("database")).strip()
    title = _text(config.get("title")).strip()
    if not source_id:
        raise ConnectorError("invalid_input", "No database was chosen.")
    if not title:
        raise ConnectorError("invalid_input", "The row title is empty.")
    token = _token(connection_id)
    title_prop = _title_property(source_id, token)
    page = _call(
        "POST",
        "/pages",
        token,
        json={"parent": {"data_source_id": source_id}, "properties": {title_prop: {"title": _rich_text(title)}}},
    )
    return {"url": page.get("url", "")}


def create_page(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    parent = _text(config.get("parent_page")).strip()
    title = _text(config.get("title")).strip()
    content = _text(config.get("content"))
    if not parent:
        raise ConnectorError("invalid_input", "No page was chosen to put the new page in.")
    if not title:
        raise ConnectorError("invalid_input", "The page title is empty.")
    # One paragraph per line, as the user typed it. Notion takes at most 100 at once.
    lines = content.split("\n") if content.strip() else []
    children = [{"object": "block", "type": "paragraph", "paragraph": {"rich_text": _rich_text(line)}} for line in lines]
    children = children[:MAX_BLOCKS]
    body: dict[str, Any] = {
        "parent": {"page_id": parent},
        "properties": {"title": {"title": _rich_text(title)}},
    }
    if children:
        body["children"] = children
    page = _call("POST", "/pages", _token(connection_id), json=body)
    return {"url": page.get("url", "")}


# ---------------------------------------------------------------- dropdowns


def list_databases(connection_id: str | None) -> list[dict[str, str]]:
    options = []
    for source in _search("data_source", _token(connection_id)):
        name = _plain(source.get("title")) or "Untitled database"
        options.append({"value": source["id"], "label": name})
    return sorted(options, key=lambda o: o["label"].lower())


def list_pages(connection_id: str | None) -> list[dict[str, str]]:
    """Pages a new page can go inside. Rows of databases are left out."""
    options = []
    for page in _search("page", _token(connection_id)):
        parent_type = (page.get("parent") or {}).get("type")
        if parent_type in ("data_source_id", "database_id"):
            continue
        options.append({"value": page["id"], "label": _page_title(page) or "Untitled page"})
    return sorted(options, key=lambda o: o["label"].lower())


class NotionConnector(Connector):
    provider = "notion"
    label = "Notion"
    actions: ClassVar = {"add_database_row": add_database_row, "create_page": create_page}
    options: ClassVar = {"databases": list_databases, "pages": list_pages}

    def is_ready(self, connection_id: str | None) -> bool:
        return bool(settings.NOTION_API_KEY)