"""Google Sheets: the code behind the manifest."""

import urllib.parse
from typing import Any

from app.services.connectors._google import SPREADSHEET, call_google, list_drive_files
from app.services.connectors.base import Connection, ConnectorError, text
from app.services.connectors.google_sheets.manifest import MAX_READ_ROWS

SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
APP = "Google Sheets"


def _sheet_range(spreadsheet_id: str, sheet: str, conn: Connection) -> str:
    """A1 range for a whole sheet. An empty sheet name means the first sheet."""
    name = sheet.strip()
    if not name:
        info = call_google("GET", f"{SHEETS_API}/{spreadsheet_id}", APP, conn, params={"fields": "sheets.properties.title"})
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


def add_row(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    spreadsheet_id = text(config.get("spreadsheet")).strip()
    if not spreadsheet_id:
        raise ConnectorError("invalid_input", "No spreadsheet was chosen.")
    values = text(config.get("values")).split("\n")
    while values and not values[-1].strip():  # ignore empty lines at the end
        values.pop()
    if not values:
        raise ConnectorError("invalid_input", "The row is empty. Add at least one value.")
    target = _sheet_range(spreadsheet_id, text(config.get("sheet")), conn)
    res = call_google(
        "POST",
        f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(target)}:append",
        APP,
        conn,
        params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
        json={"values": [values]},
    )
    updated = (res.get("updates") or {}).get("updatedRange", "")
    return {"row_number": _row_number(updated), "url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"}


def read_rows(config: dict[str, Any], conn: Connection) -> dict[str, Any]:
    spreadsheet_id = text(config.get("spreadsheet")).strip()
    if not spreadsheet_id:
        raise ConnectorError("invalid_input", "No spreadsheet was chosen.")
    try:
        limit = int(config.get("max_rows") or 20)
    except (TypeError, ValueError) as exc:
        raise ConnectorError("invalid_input", "How many rows must be a number.") from exc
    limit = max(1, min(limit, MAX_READ_ROWS))
    skip_header = config.get("skip_header", True) not in (False, "false", "False", 0)
    target = _sheet_range(spreadsheet_id, text(config.get("sheet")), conn)
    res = call_google(
        "GET", f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(target)}", APP, conn, params={"majorDimension": "ROWS"}
    )
    rows: list[list[str]] = [[text(v) for v in row] for row in res.get("values", [])]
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


def list_spreadsheets(conn: Connection) -> list[dict[str, str]]:
    files = list_drive_files(conn, SPREADSHEET, APP)
    return [{"value": f["id"], "label": f.get("name") or "Untitled spreadsheet"} for f in files]


def check_new_row(config: dict[str, Any], conn: Connection, since: dict[str, Any]) -> dict[str, Any]:
    """Rows added below the last one since the last check.

    Droplet remembers how many rows the sheet had. Editing a row doesn't count,
    and deleting rows only lowers the number it counts from.
    """
    spreadsheet_id = text(config.get("spreadsheet")).strip()
    if not spreadsheet_id:
        raise ConnectorError("invalid_input", "No spreadsheet was chosen.")
    target = _sheet_range(spreadsheet_id, text(config.get("sheet")), conn)
    res = call_google(
        "GET", f"{SHEETS_API}/{spreadsheet_id}/values/{urllib.parse.quote(target)}", APP, conn, params={"majorDimension": "ROWS"}
    )
    rows: list[list[str]] = [[text(v) for v in row] for row in res.get("values", [])]
    if not since:
        return {"items": [], "since": {"rows": len(rows)}}
    items = [
        {"row_text": ", ".join(row), "row": row, "row_number": number}
        for number, row in enumerate(rows, start=1)
        if number > int(since["rows"]) and any(v.strip() for v in row)
    ]
    return {"items": items, "since": {"rows": len(rows)}}