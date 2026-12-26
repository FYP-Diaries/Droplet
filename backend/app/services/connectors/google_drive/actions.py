"""Google Drive: the code behind the manifest."""

import json
from typing import Any

from app.services.connectors._google import (
    DOCUMENT,
    DRIVE_API,
    FOLDER,
    MY_DRIVE,
    call_google,
    list_drive_files,
)
from app.services.connectors.base import Connection, ConnectorError, text

DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
APP = "Google Drive"


def _link(file: dict[str, Any]) -> dict[str, Any]:
    file_id = file.get("id", "")
    return {"id": file_id, "file_id": file_id, "name": file.get("name", ""), "url": file.get("webViewLink", "")}


def upload_file(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    folder = text(config.get("folder")).strip() or MY_DRIVE
    name = text(config.get("file_name")).strip()
    content = text(config.get("content"))
    as_doc = text(config.get("file_type") or "doc") != "txt"
    if not name:
        raise ConnectorError("invalid_input", "The file name is empty.")
    if not as_doc and not name.lower().endswith(".txt"):
        name += ".txt"
    metadata: dict[str, Any] = {"name": name, "parents": [folder]}
    if as_doc:
        metadata["mimeType"] = DOCUMENT  # Drive turns the text into a Google Doc
    boundary = "droplet-file-boundary"
    body = (
        f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(metadata)}\r\n"
        f"--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n{content}\r\n"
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
    return _link(file)


def create_folder(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    parent = text(config.get("folder")).strip() or MY_DRIVE
    name = text(config.get("folder_name")).strip()
    if not name:
        raise ConnectorError("invalid_input", "The folder name is empty.")
    folder = call_google(
        "POST",
        DRIVE_API,
        APP,
        conn,
        params={"fields": "id, name, webViewLink", "supportsAllDrives": "true"},
        json={"name": name, "mimeType": FOLDER, "parents": [parent]},
    )
    return _link(folder)


def list_folders(conn: Connection) -> list[dict[str, str]]:
    folders = [{"value": f["id"], "label": f.get("name") or "Untitled folder"} for f in list_drive_files(conn, FOLDER, APP)]
    return [{"value": MY_DRIVE, "label": "My Drive (top level)"}, *folders]