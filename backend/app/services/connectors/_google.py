"""Helpers shared by the Google apps (Gmail, Calendar, Drive, Sheets, Docs, Classroom).

All six use one Google sign-in, so they share how errors are read and how
Drive lists files. Not an app folder itself: the registry skips names that
start with "_".
"""

from typing import Any

from app.services.connectors.base import Connection, call
from app.services.connectors.manifest import AppError

DRIVE_API = "https://www.googleapis.com/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
SPREADSHEET = "application/vnd.google-apps.spreadsheet"
DOCUMENT = "application/vnd.google-apps.document"
MY_DRIVE = "root"  # Drive's name for the top level of My Drive


def _reason(body: dict[str, Any]) -> str | None:
    """Google's own reason code, e.g. "rateLimitExceeded" or "accessNotConfigured"."""
    error = body.get("error")
    if not isinstance(error, dict):
        return None
    for item in error.get("errors") or []:
        if isinstance(item, dict) and item.get("reason"):
            return item["reason"]
    details = error.get("details") or []
    for item in details:
        if isinstance(item, dict) and item.get("reason"):
            return item["reason"]
    return error.get("status")


def call_google(method: str, url: str, app: str, conn: Connection, errors: dict | None = None, **kwargs: Any) -> Any:
    return call(method, url, app, token=conn.access_token, errors={**GOOGLE_ERRORS, **(errors or {})}, error_code=_reason, **kwargs)


def list_drive_files(conn: Connection, mime_type: str, app: str) -> list[dict[str, Any]]:
    """Files of one type the user can see, by name. At most 1,000."""
    found: list[dict[str, Any]] = []
    page_token = None
    for _ in range(5):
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
        res = call_google("GET", DRIVE_API, app, conn, params=params)
        found.extend(res.get("files", []))
        page_token = res.get("nextPageToken")
        if not page_token:
            break
    return found


# Google reason codes that need their own words. Everything else falls back to
# the HTTP status (base.status_error).
GOOGLE_ERRORS: dict[str, AppError] = {
    "rateLimitExceeded": AppError(category="rate_limit", message="Google asked Droplet to slow down."),
    "userRateLimitExceeded": AppError(category="rate_limit", message="Google asked Droplet to slow down."),
    "RESOURCE_EXHAUSTED": AppError(category="rate_limit", message="Google asked Droplet to slow down."),
    "accessNotConfigured": AppError(
        category="app_server", message="This Google API isn't turned on in Droplet's Google Cloud project yet."
    ),
    "SERVICE_DISABLED": AppError(
        category="app_server", message="This Google API isn't turned on in Droplet's Google Cloud project yet."
    ),
    "insufficientPermissions": AppError(
        category="permission", message="Droplet doesn't have permission for this. Reconnect Google and allow every box."
    ),
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT": AppError(
        category="permission", message="Droplet doesn't have permission for this. Reconnect Google and allow every box."
    ),
}