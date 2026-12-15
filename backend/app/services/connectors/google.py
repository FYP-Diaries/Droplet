"""Google Drive and Google Sheets connectors.

For the 16 Dec review every user works through one developer Google account
(the lead's choice on 14 Dec). Its refresh token is GOOGLE_REFRESH_TOKEN in
backend/.env, made once with scripts/google_refresh_token.py. Per-user Google
sign-in later only changes how `_access_token()` finds the token.

Steps:
  Google Sheets  add_row        Add a row        (one value per line, in column order)
  Google Sheets  read_rows      Read rows        (rows from the top of a sheet)
  Google Drive   upload_file    Create a file    (a Google Doc or a .txt file in a folder)
  Google Drive   create_folder  Create a folder
"""

import json
import time
import urllib.parse
from typing import Any, ClassVar

import httpx

from app.core.config import settings
from app.services.connectors.base import Connector, ConnectorError

TOKEN_URL = "https://oauth2.googleapis.com/token"
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
TIMEOUT = httpx.Timeout(20.0)

FOLDER = "application/vnd.google-apps.folder"
SPREADSHEET = "application/vnd.google-apps.spreadsheet"
DOCUMENT = "application/vnd.google-apps.document"
MY_DRIVE = "root"  # Drive's name for the top level of My Drive

MAX_READ_ROWS = 200
EXPIRED = "Droplet's Google sign-in has expired or was removed. Run the Google sign-in script again (docs/google-setup.md)."

# The access token lasts about an hour; it is kept in memory and renewed a minute early.
_cached: dict[str, Any] = {"token": "", "expires_at": 0.0}


def _ready() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET and settings.GOOGLE_REFRESH_TOKEN)


def _access_token(connection_id: str | None) -> str:
    # connection_id is ignored while every user shares the developer account.
    if not _ready():
        raise ConnectorError("auth", "Droplet's Google connection is not set up.")
    if _cached["token"] and time.time() < _cached["expires_at"] - 60:
        return _cached["token"]
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            res = client.post(
                TOKEN_URL,
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "refresh_token": settings.GOOGLE_REFRESH_TOKEN,
                    "grant_type": "refresh_token",
                },
            )
    except httpx.TimeoutException as exc:
        raise ConnectorError("timeout", "Google took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise ConnectorError("network", "Droplet could not reach Google.") from exc
    body = _json(res)
    if res.status_code >= 400 or "access_token" not in body:
        if body.get("error") in ("invalid_grant", "invalid_client", "unauthorized_client"):
            raise ConnectorError("auth", EXPIRED)
        raise ConnectorError("app_server", "Google had a problem signing Droplet in.")
    _cached["token"] = body["access_token"]
    _cached["expires_at"] = time.time() + float(body.get("expires_in", 3600))
    return _cached["token"]


def _json(res: httpx.Response) -> dict[str, Any]:
    try:
        body = res.json()
    except ValueError as exc:
        raise ConnectorError("app_server", "Google sent back an answer Droplet couldn't read.") from exc
    return body if isinstance(body, dict) else {}


def _raise_for(res: httpx.Response, app: str) -> None:
    """Turns a Google error answer into a plain ConnectorError."""
    body = _json(res)
    error = body.get("error") if isinstance(body.get("error"), dict) else {}
    reasons = {e.get("reason") for e in error.get("errors", []) if isinstance(e, dict)}
    code = res.status_code
    if code == 429 or reasons & {"rateLimitExceeded", "userRateLimitExceeded"}:
        raise ConnectorError("rate_limit", f"{app} asked Droplet to slow down.")
    if code == 401:
        _cached["token"] = ""
        raise ConnectorError("auth", EXPIRED)
    if code == 403:
        if "accessNotConfigured" in reasons or "has not been used" in error.get("message", ""):
            raise ConnectorError("permission", f"The {app} API isn't turned on in Droplet's Google project.")
        raise ConnectorError("permission", f"Droplet's Google account isn't allowed to use that {app} item. Share it with that account.")
    if code == 404:
        raise ConnectorError("not_found", f"That {app} item no longer exists, or isn't shared with Droplet's Google account.")
    if code == 400:
        raise ConnectorError("invalid_input", f"{app} didn't accept the values in this step.")
    raise ConnectorError("app_server", f"{app} had a problem on its side.")


def _call(method: str, url: str, app: str, token: str, **kwargs: Any) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=TIMEOUT) as client:
            res = client.request(method, url, headers={"Authorization": f"Bearer {token}", **kwargs.pop("headers", {})}, **kwargs)
    except httpx.TimeoutException as exc:
        raise ConnectorError("timeout", f"{app} took too long to answer.") from exc
    except httpx.HTTPError as exc:
        raise ConnectorError("network", f"Droplet could not reach {app}.") from exc
    if res.status_code >= 400:
        _raise_for(res, app)
    return _json(res)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


# ---------------------------------------------------------------- Sheets


def _sheet_range(spreadsheet_id: str, sheet: str, token: str) -> str:
    """A1 range for a whole sheet. An empty sheet name means the first sheet."""
    name = sheet.strip()
    if not name:
        info = _call("GET", f"{SHEETS_API}/{spreadsheet_id}", "Google Sheets", token, params={"fields": "sheets.properties.title"})
        sheets = info.get("sheets") or []
        if not sheets:
            raise ConnectorError("not_found", "That spreadsheet has no sheets.")
        name = sheets[0]["properties"]["title"]
    return "'" + name.replace("'", "''") + "'"


def _row_number(updated_range: str) -> int | None:
    # "'Sheet1'!A5:C5" -> 5
    cell = updated_range.rsplit("!", 1)[-1].split(":")[0]
    digits = "".join(ch for ch in cell if ch.isdigit())
    return int(digits) if digits else None


def add_row(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    spreadsheet_id = _text(config.get("spreadsheet")).strip()
    if not spreadsheet_id:
        raise ConnectorError("invalid_input", "No spreadsheet was chosen.")
    values = _text(config.get("values")).split("\n")
    while values and not values[-1].strip():  # ignore empty lines at the end
        values.pop()
    if not values:
        raise ConnectorError("invalid_input", "The row is empty. Add at least one value.")
    token = _access_token(connection_id)
    target = _sheet_range(spreadsheet_id, _text(config.get("sheet")), token)
    res = _call(
        "POST",
        f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(target)}:append",
        "Google Sheets",
        token,
        params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
        json={"values": [values]},
    )
    updated = (res.get("updates") or {}).get("updatedRange", "")
    return {
        "row_number": _row_number(updated),
        "url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit",
    }


def read_rows(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    spreadsheet_id = _text(config.get("spreadsheet")).strip()
    if not spreadsheet_id:
        raise ConnectorError("invalid_input", "No spreadsheet was chosen.")
    try:
        limit = int(config.get("max_rows") or 20)
    except (TypeError, ValueError) as exc:
        raise ConnectorError("invalid_input", "How many rows must be a number.") from exc
    limit = max(1, min(limit, MAX_READ_ROWS))
    skip_header = config.get("skip_header", True) not in (False, "false", "False", 0)
    token = _access_token(connection_id)
    target = _sheet_range(spreadsheet_id, _text(config.get("sheet")), token)
    res = _call(
        "GET",
        f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(target)}",
        "Google Sheets",
        token,
        params={"majorDimension": "ROWS"},
    )
    rows: list[list[str]] = [[_text(v) for v in row] for row in res.get("values", [])]
    if skip_header and rows:
        rows = rows[1:]
    rows = [r for r in rows if any(v.strip() for v in r)][:limit]
    lines = [", ".join(r) for r in rows]
    return {
        "rows": rows,
        "rows_text": "\n".join(lines),
        "row_count": len(rows),
        "first_row": lines[0] if lines else "",
        "last_row": lines[-1] if lines else "",
    }


def _list_files(mime_type: str, connection_id: str | None, app: str) -> list[dict[str, Any]]:
    token = _access_token(connection_id)
    found: list[dict[str, Any]] = []
    page_token = None
    for _ in range(5):  # at most 1,000 items
        params = {
            "q": f"mimeType='{mime_type}' and trashed=false",
            "fields": "nextPageToken, files(id, name)",
            "orderBy": "name",
            "pageSize": "200",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        res = _call("GET", DRIVE_API, app, token, params=params)
        found.extend(res.get("files", []))
        page_token = res.get("nextPageToken")
        if not page_token:
            break
    return found


def list_spreadsheets(connection_id: str | None) -> list[dict[str, str]]:
    return [{"value": f["id"], "label": f.get("name") or "Untitled spreadsheet"} for f in _list_files(SPREADSHEET, connection_id, "Google Sheets")]


# ---------------------------------------------------------------- Drive


def list_folders(connection_id: str | None) -> list[dict[str, str]]:
    folders = [{"value": f["id"], "label": f.get("name") or "Untitled folder"} for f in _list_files(FOLDER, connection_id, "Google Drive")]
    return [{"value": MY_DRIVE, "label": "My Drive (top level)"}, *folders]


def _drive_link(file: dict[str, Any]) -> dict[str, Any]:
    file_id = file.get("id", "")
    return {"id": file_id, "file_id": file_id, "name": file.get("name", ""), "url": file.get("webViewLink", "")}


def upload_file(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    folder = _text(config.get("folder")).strip() or MY_DRIVE
    name = _text(config.get("file_name")).strip()
    content = _text(config.get("content"))
    as_doc = _text(config.get("file_type") or "doc") != "txt"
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
    file = _call(
        "POST",
        DRIVE_UPLOAD,
        "Google Drive",
        _access_token(connection_id),
        params={"uploadType": "multipart", "fields": "id, name, webViewLink", "supportsAllDrives": "true"},
        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
        content=body,
    )
    return _drive_link(file)


def create_folder(config: dict[str, Any], connection_id: str | None) -> dict[str, Any]:
    parent = _text(config.get("folder")).strip() or MY_DRIVE
    name = _text(config.get("folder_name")).strip()
    if not name:
        raise ConnectorError("invalid_input", "The folder name is empty.")
    folder = _call(
        "POST",
        DRIVE_API,
        "Google Drive",
        _access_token(connection_id),
        params={"fields": "id, name, webViewLink", "supportsAllDrives": "true"},
        json={"name": name, "mimeType": FOLDER, "parents": [parent]},
    )
    return _drive_link(folder)


class GoogleSheetsConnector(Connector):
    provider = "google_sheets"
    label = "Google Sheets"
    actions: ClassVar = {"add_row": add_row, "read_rows": read_rows}
    options: ClassVar = {"spreadsheets": list_spreadsheets}

    def is_ready(self, connection_id: str | None) -> bool:
        return _ready()


class GoogleDriveConnector(Connector):
    provider = "google_drive"
    label = "Google Drive"
    actions: ClassVar = {"upload_file": upload_file, "create_folder": create_folder}
    options: ClassVar = {"folders": list_folders}

    def is_ready(self, connection_id: str | None) -> bool:
        return _ready()