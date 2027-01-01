"""Notion: the code behind the manifest.

Notion API version 2026-03-11: databases hold "data sources", and rows are
pages whose parent is a data source. The Database list therefore shows data
sources, and "Add a row" creates a page in the chosen one.
"""

from typing import Any

from app.services.connectors.base import Connection, ConnectorError, call, text
from app.services.connectors.notion.manifest import MANIFEST

NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2026-03-11"
TEXT_LIMIT = 2000  # Notion's limit for one piece of rich text
MAX_BLOCKS = 100  # Notion's limit for children in one request
MAX_NEW = 20


def _notion(method: str, path: str, conn: Connection, json: dict | None = None) -> dict[str, Any]:
    return call(
        method,
        f"{NOTION_API}{path}",
        "Notion",
        token=conn.access_token,
        headers={"Notion-Version": NOTION_VERSION},
        json=json,
        errors=MANIFEST.errors,
        error_code=lambda body: body.get("code"),
    )


def _rich_text(value: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": {"content": value[i : i + TEXT_LIMIT]}} for i in range(0, len(value), TEXT_LIMIT)]


def _plain(rich: list[dict[str, Any]] | None) -> str:
    return "".join(part.get("plain_text", "") for part in rich or [])


def _page_title(page: dict[str, Any]) -> str:
    for prop in (page.get("properties") or {}).values():
        if prop.get("type") == "title":
            return _plain(prop.get("title"))
    return ""


def _title_property(data_source_id: str, conn: Connection) -> str:
    """Each data source has exactly one title column; its name varies ("Name", "Task", ...)."""
    source = _notion("GET", f"/data_sources/{data_source_id}", conn)
    for name, prop in (source.get("properties") or {}).items():
        if prop.get("type") == "title":
            return name
    raise ConnectorError("invalid_input", "That Notion database has no title column.")


def _search(kind: str, conn: Connection) -> list[dict[str, Any]]:
    """Everything of one kind ("page" or "data_source") the user gave Droplet."""
    found: list[dict[str, Any]] = []
    cursor = None
    for _ in range(10):  # at most 1,000 results
        body: dict[str, Any] = {"filter": {"property": "object", "value": kind}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        res = _notion("POST", "/search", conn, json=body)
        found.extend(r for r in res.get("results", []) if not r.get("in_trash") and not r.get("archived"))
        if not res.get("has_more"):
            break
        cursor = res.get("next_cursor")
    return found


def add_database_row(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    source_id = text(config.get("database")).strip()
    title = text(config.get("title")).strip()
    if not source_id:
        raise ConnectorError("invalid_input", "No database was chosen.")
    if not title:
        raise ConnectorError("invalid_input", "The row title is empty.")
    title_prop = _title_property(source_id, conn)
    page = _notion(
        "POST", "/pages", conn, json={"parent": {"data_source_id": source_id}, "properties": {title_prop: {"title": _rich_text(title)}}}
    )
    return {"url": page.get("url", "")}


def create_page(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    parent = text(config.get("parent_page")).strip()
    title = text(config.get("title")).strip()
    content = text(config.get("content"))
    if not parent:
        raise ConnectorError("invalid_input", "No page was chosen to put the new page in.")
    if not title:
        raise ConnectorError("invalid_input", "The page title is empty.")
    # One paragraph per line, as the user typed it. Notion takes at most 100 at once.
    lines = content.split("\n") if content.strip() else []
    children = [{"object": "block", "type": "paragraph", "paragraph": {"rich_text": _rich_text(line)}} for line in lines][:MAX_BLOCKS]
    body: dict[str, Any] = {"parent": {"page_id": parent}, "properties": {"title": {"title": _rich_text(title)}}}
    if children:
        body["children"] = children
    page = _notion("POST", "/pages", conn, json=body)
    return {"url": page.get("url", "")}


def check_new_database_page(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Rows added to the database since the last check, oldest first.

    `since` keeps the ids of the newest rows already seen. The first check only notes them.
    """
    source_id = text(config.get("database")).strip()
    if not source_id:
        raise ConnectorError("invalid_input", "No database was chosen.")
    res = _notion(
        "POST",
        f"/data_sources/{source_id}/query",
        conn,
        json={"sorts": [{"timestamp": "created_time", "direction": "descending"}], "page_size": 50},
    )
    pages = [p for p in res.get("results", []) if not p.get("in_trash") and not p.get("archived")]
    ids = [p["id"] for p in pages]
    if not since:
        return {"items": [], "since": {"seen": ids}}
    seen = set(since.get("seen") or [])
    fresh = [p for p in reversed(pages) if p["id"] not in seen]  # Notion listed the newest first
    items = [
        {
            "title": _page_title(p) or "Untitled",
            "url": p.get("url", ""),
            "created_by": ((p.get("created_by") or {}).get("name")) or "",
            "created_at": p.get("created_time", ""),
        }
        for p in fresh[:MAX_NEW]
    ]
    left = {p["id"] for p in fresh[MAX_NEW:]}
    # Keep every id still in the newest 50, plus the old ones, so a row is never reported twice.
    return {"items": items, "since": {"seen": [i for i in ids if i not in left] + [i for i in seen if i not in ids][:200]}}


def list_databases(conn: Connection) -> list[dict[str, str]]:
    options = [{"value": s["id"], "label": _plain(s.get("title")) or "Untitled database"} for s in _search("data_source", conn)]
    return sorted(options, key=lambda o: o["label"].lower())


def list_pages(conn: Connection) -> list[dict[str, str]]:
    """Pages a new page can go inside. Rows of databases are left out."""
    options = []
    for page in _search("page", conn):
        if (page.get("parent") or {}).get("type") in ("data_source_id", "database_id"):
            continue
        options.append({"value": page["id"], "label": _page_title(page) or "Untitled page"})
    return sorted(options, key=lambda o: o["label"].lower())