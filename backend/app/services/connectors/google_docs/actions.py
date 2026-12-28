"""Google Docs: the code behind the manifest.

New documents are made through Drive, which turns plain text into a Google
Doc and puts it in the chosen folder in one request. Adding text uses the
Docs API, writing at the end of the document.
"""

import json
import re
from typing import Any
from urllib.parse import quote

from app.services.connectors._google import (
    DOCUMENT,
    MY_DRIVE,
    call_google,
    list_drive_files,
)
from app.services.connectors.base import Connection, ConnectorError, text

DOCS_API = "https://docs.googleapis.com/v1/documents"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
APP = "Google Docs"
LINK_ID = re.compile(r"/document/d/([A-Za-z0-9_-]+)")


def _doc_link(document_id: str) -> str:
    return f"https://docs.google.com/document/d/{document_id}/edit"


def document_id(value: Any) -> str:
    """A document ID from an ID or a docs.google.com link."""
    raw = text(value).strip()
    match = LINK_ID.search(raw)
    return match.group(1) if match else raw


def create_document(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    title = text(config.get("title")).strip()
    if not title:
        raise ConnectorError("invalid_input", "The document title is empty.")
    folder = text(config.get("folder")).strip() or MY_DRIVE
    metadata = {"name": title, "parents": [folder], "mimeType": DOCUMENT}
    boundary = "droplet-doc-boundary"
    body = (
        f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(metadata)}\r\n"
        f"--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n{text(config.get('content'))}\r\n"
        f"--{boundary}--"
    ).encode()
    file = call_google(
        "POST",
        DRIVE_UPLOAD,
        APP,
        conn,
        params={"uploadType": "multipart", "fields": "id, name, webViewLink", "supportsAllDrives": "true"},
        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
        content=body,
    )
    new_id = text(file.get("id"))
    return {"url": text(file.get("webViewLink")) or _doc_link(new_id), "document_id": new_id, "title": text(file.get("name")) or title}


def append_text(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    doc = document_id(config.get("document"))
    content = text(config.get("content"))
    if not doc:
        raise ConnectorError("invalid_input", "No document was chosen.")
    if not content.strip():
        raise ConnectorError("invalid_input", "There's no text to add.")
    call_google(
        "POST",
        f"{DOCS_API}/{quote(doc, safe='')}:batchUpdate",
        APP,
        conn,
        json={"requests": [{"insertText": {"endOfSegmentLocation": {}, "text": "\n" + content.rstrip("\n")}}]},
    )
    return {"url": _doc_link(doc), "document_id": doc}


def list_documents(conn: Connection) -> list[dict[str, str]]:
    return [{"value": f["id"], "label": f.get("name") or "Untitled document"} for f in list_drive_files(conn, DOCUMENT, APP)]