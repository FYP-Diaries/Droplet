"""Google Sheets and Google Drive connectors. Google is faked; no network is used."""

import json
import urllib.parse

import httpx
import pytest

from app.core.config import settings
from app.services.connectors import (
    ConnectorError,
    connector_ready,
    list_options,
    run_action,
)
from app.services.connectors import google as google_mod

SHEET_ID = "sheet123"


class FakeGoogle(list):
    """Records requests; `routes` maps (method, host + path) -> (status, json) or a function(request)."""

    def __init__(self):
        super().__init__()
        self.routes = {("POST", "oauth2.googleapis.com/token"): (200, {"access_token": "ya29.test", "expires_in": 3600})}

    def handle(self, request):
        self.append(request)
        key = (request.method, request.url.host + urllib.parse.unquote(request.url.path))
        reply = self.routes.get(key)
        if reply is None:
            return httpx.Response(404, json={"error": {"code": 404, "message": "Not found", "status": "NOT_FOUND"}})
        if callable(reply):
            return reply(request)
        status, body = reply
        return httpx.Response(status, json=body)

    def to(self, host):
        return [r for r in self if r.url.host == host]


@pytest.fixture
def google(monkeypatch):
    fake = FakeGoogle()
    real = httpx.Client
    monkeypatch.setattr(google_mod.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(fake.handle), **kw))
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setattr(settings, "GOOGLE_REFRESH_TOKEN", "1//refresh")
    monkeypatch.setattr(google_mod, "_cached", {"token": "", "expires_at": 0.0})
    return fake


def _first_sheet(fake, title="Sheet1"):
    fake.routes[("GET", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}")] = (200, {"sheets": [{"properties": {"title": title}}]})


# ---------------------------------------------------------------- sign-in


def test_not_ready_without_the_refresh_token(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_REFRESH_TOKEN", "")
    assert connector_ready("google_sheets") is False
    assert connector_ready("google_drive") is False
    with pytest.raises(ConnectorError) as err:
        run_action("google_sheets", "add_row", {"spreadsheet": SHEET_ID, "values": "a"}, None)
    assert err.value.category == "auth"


def test_ready_with_all_three_settings(google):
    assert connector_ready("google_sheets") is True
    assert connector_ready("google_drive") is True


def test_access_token_is_fetched_once_and_reused(google):
    google.routes[("GET", "www.googleapis.com/drive/v3/files")] = (200, {"files": []})
    list_options("google_sheets.spreadsheets")
    list_options("google_drive.folders")
    token_calls = google.to("oauth2.googleapis.com")
    assert len(token_calls) == 1
    form = dict(urllib.parse.parse_qsl(token_calls[0].content.decode()))
    assert form["grant_type"] == "refresh_token"
    assert form["refresh_token"] == "1//refresh"
    assert all(r.headers["Authorization"] == "Bearer ya29.test" for r in google.to("www.googleapis.com"))


def test_expired_refresh_token_says_how_to_fix_it(google):
    google.routes[("POST", "oauth2.googleapis.com/token")] = (400, {"error": "invalid_grant"})
    with pytest.raises(ConnectorError) as err:
        list_options("google_sheets.spreadsheets")
    assert err.value.category == "auth"
    assert "sign-in script" in err.value.message


# ---------------------------------------------------------------- Sheets


def test_add_row_uses_the_first_sheet_and_one_value_per_line(google):
    _first_sheet(google)
    google.routes[("POST", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/'Sheet1':append")] = (
        200,
        {"updates": {"updatedRange": "'Sheet1'!A7:C7"}},
    )
    out = run_action("google_sheets", "add_row", {"spreadsheet": SHEET_ID, "sheet": "", "values": "Ali\n42\nyes\n\n"}, None)
    assert out["row_number"] == 7
    assert out["url"].endswith(f"/d/{SHEET_ID}/edit")
    append = google[-1]
    assert append.url.params["valueInputOption"] == "USER_ENTERED"
    assert append.url.params["insertDataOption"] == "INSERT_ROWS"
    assert json.loads(append.content) == {"values": [["Ali", "42", "yes"]]}


def test_add_row_uses_the_named_sheet_without_looking_it_up(google):
    google.routes[("POST", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/'Q4 leads':append")] = (
        200,
        {"updates": {"updatedRange": "'Q4 leads'!A2:B2"}},
    )
    out = run_action("google_sheets", "add_row", {"spreadsheet": SHEET_ID, "sheet": "Q4 leads", "values": "a\nb"}, None)
    assert out["row_number"] == 2
    assert not any(r.method == "GET" for r in google.to("sheets.googleapis.com"))


def test_add_row_needs_a_value(google):
    with pytest.raises(ConnectorError) as err:
        run_action("google_sheets", "add_row", {"spreadsheet": SHEET_ID, "values": "\n\n"}, None)
    assert err.value.category == "invalid_input"
    assert google == []  # nothing was sent


def test_read_rows_skips_the_header_and_blank_rows(google):
    _first_sheet(google)
    google.routes[("GET", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/'Sheet1'")] = (
        200,
        {"values": [["Name", "Age"], ["Ali", "42"], [], ["Sara", "37"], ["Omar", "29"]]},
    )
    out = run_action("google_sheets", "read_rows", {"spreadsheet": SHEET_ID, "skip_header": True, "max_rows": 2}, None)
    assert out["rows"] == [["Ali", "42"], ["Sara", "37"]]
    assert out["row_count"] == 2
    assert out["rows_text"] == "Ali, 42\nSara, 37"
    assert out["first_row"] == "Ali, 42"
    assert out["last_row"] == "Sara, 37"


def test_read_rows_can_keep_the_first_row(google):
    _first_sheet(google)
    google.routes[("GET", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/'Sheet1'")] = (200, {"values": [["Name"], ["Ali"]]})
    out = run_action("google_sheets", "read_rows", {"spreadsheet": SHEET_ID, "skip_header": False, "max_rows": "20"}, None)
    assert out["rows"] == [["Name"], ["Ali"]]


def test_read_rows_of_an_empty_sheet(google):
    _first_sheet(google)
    google.routes[("GET", f"sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/'Sheet1'")] = (200, {"range": "'Sheet1'!A1:Z1000"})
    out = run_action("google_sheets", "read_rows", {"spreadsheet": SHEET_ID}, None)
    assert out == {"rows": [], "rows_text": "", "row_count": 0, "first_row": "", "last_row": ""}


def test_spreadsheet_list_asks_drive_for_spreadsheets_only(google):
    google.routes[("GET", "www.googleapis.com/drive/v3/files")] = (200, {"files": [{"id": "s1", "name": "Leads"}]})
    assert list_options("google_sheets.spreadsheets") == [{"value": "s1", "label": "Leads"}]
    q = google.to("www.googleapis.com")[0].url.params["q"]
    assert "application/vnd.google-apps.spreadsheet" in q
    assert "trashed=false" in q


# ---------------------------------------------------------------- Drive


def test_folder_list_starts_with_my_drive(google):
    google.routes[("GET", "www.googleapis.com/drive/v3/files")] = (200, {"files": [{"id": "f1", "name": "Reports"}]})
    assert list_options("google_drive.folders") == [
        {"value": "root", "label": "My Drive (top level)"},
        {"value": "f1", "label": "Reports"},
    ]


def test_create_file_as_a_google_doc(google):
    google.routes[("POST", "www.googleapis.com/upload/drive/v3/files")] = (
        200,
        {"id": "d1", "name": "Daily notes", "webViewLink": "https://docs.google.com/document/d/d1"},
    )
    out = run_action("google_drive", "upload_file", {"folder": "f1", "file_name": "Daily notes", "file_type": "doc", "content": "Line one\nLine two"}, None)
    assert out == {"id": "d1", "file_id": "d1", "name": "Daily notes", "url": "https://docs.google.com/document/d/d1"}
    upload = google[-1]
    assert upload.url.params["uploadType"] == "multipart"
    assert upload.headers["Content-Type"].startswith("multipart/related; boundary=")
    body = upload.content.decode()
    meta = json.loads(body.split("\r\n\r\n", 1)[1].split("\r\n", 1)[0])
    assert meta == {"name": "Daily notes", "parents": ["f1"], "mimeType": "application/vnd.google-apps.document"}
    assert "Line one\nLine two" in body


def test_create_file_as_text_adds_the_extension(google):
    google.routes[("POST", "www.googleapis.com/upload/drive/v3/files")] = (200, {"id": "t1", "name": "log.txt", "webViewLink": "u"})
    run_action("google_drive", "upload_file", {"folder": "root", "file_name": "log", "file_type": "txt", "content": "x"}, None)
    meta = json.loads(google[-1].content.decode().split("\r\n\r\n", 1)[1].split("\r\n", 1)[0])
    assert meta == {"name": "log.txt", "parents": ["root"]}


def test_create_folder(google):
    google.routes[("POST", "www.googleapis.com/drive/v3/files")] = (200, {"id": "n1", "name": "Week 51", "webViewLink": "https://drive.google.com/drive/folders/n1"})
    out = run_action("google_drive", "create_folder", {"folder": "", "folder_name": "Week 51"}, None)
    assert out["url"].endswith("/n1")
    assert out["id"] == "n1"  # a later step can save into the new folder
    assert json.loads(google[-1].content) == {"name": "Week 51", "mimeType": "application/vnd.google-apps.folder", "parents": ["root"]}


def test_create_folder_needs_a_name(google):
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "create_folder", {"folder": "root", "folder_name": "  "}, None)
    assert err.value.category == "invalid_input"


# ---------------------------------------------------------------- errors


@pytest.mark.parametrize(
    ("status", "body", "category"),
    [
        (404, {"error": {"code": 404, "status": "NOT_FOUND"}}, "not_found"),
        (403, {"error": {"code": 403, "status": "PERMISSION_DENIED", "errors": [{"reason": "insufficientPermissions"}]}}, "permission"),
        (403, {"error": {"code": 403, "errors": [{"reason": "userRateLimitExceeded"}]}}, "rate_limit"),
        (429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED"}}, "rate_limit"),
        (400, {"error": {"code": 400, "status": "INVALID_ARGUMENT"}}, "invalid_input"),
        (401, {"error": {"code": 401, "status": "UNAUTHENTICATED"}}, "auth"),
        (503, {"error": {"code": 503, "status": "UNAVAILABLE"}}, "app_server"),
    ],
)
def test_google_errors_become_plain_categories(google, status, body, category):
    google.routes[("POST", "www.googleapis.com/drive/v3/files")] = (status, body)
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "create_folder", {"folder": "root", "folder_name": "x"}, None)
    assert err.value.category == category


def test_api_not_turned_on_says_so(google):
    google.routes[("POST", "www.googleapis.com/drive/v3/files")] = (
        403,
        {"error": {"code": 403, "message": "Google Drive API has not been used in project 1 before or it is disabled.", "errors": [{"reason": "accessNotConfigured"}]}},
    )
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "create_folder", {"folder": "root", "folder_name": "x"}, None)
    assert "isn't turned on" in err.value.message


def test_a_401_forgets_the_access_token(google):
    google.routes[("POST", "www.googleapis.com/drive/v3/files")] = (401, {"error": {"code": 401}})
    with pytest.raises(ConnectorError):
        run_action("google_drive", "create_folder", {"folder": "root", "folder_name": "x"}, None)
    assert google_mod._cached["token"] == ""


def test_network_failure(google, monkeypatch):
    def boom(request):
        raise httpx.ConnectError("down")

    google.routes[("POST", "www.googleapis.com/drive/v3/files")] = boom
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "create_folder", {"folder": "root", "folder_name": "x"}, None)
    assert err.value.category == "network"

# ---------------------------------------------------------------- never "create a folder first"


def test_create_a_file_without_a_folder_goes_to_my_drive(google):
    google.routes[("POST", "www.googleapis.com/upload/drive/v3/files")] = (200, {"id": "d2", "name": "Notes", "webViewLink": "u"})
    run_action("google_drive", "upload_file", {"file_name": "Notes", "content": "x"}, None)
    meta = json.loads(google[-1].content.decode().split("\r\n\r\n", 1)[1].split("\r\n", 1)[0])
    assert meta["parents"] == ["root"]


def test_drive_folder_field_is_optional_and_defaults_to_my_drive():
    from app.services.node_catalogue import get_definition
    from app.services.node_config import validate_config

    for action in ("upload_file", "create_folder"):
        definition = get_definition("action", "google_drive", action)
        folder = next(f for f in definition.fields if f.key == "folder")
        assert folder.required is False
        assert folder.default == "root"
        assert "My Drive" in (folder.fallback_text or "")
        assert "folder" not in validate_config(definition, {})

    # A Create a file step with only its own fields filled in is ready: no folder step needed.
    definition = get_definition("action", "google_drive", "upload_file")
    assert validate_config(definition, {"file_name": "Report", "file_type": "doc", "content": "Hello"}) == {}


def test_no_step_tells_users_to_create_a_folder_first():
    from app.services.node_catalogue import ALL_NODE_TYPES

    for d in ALL_NODE_TYPES:
        words = " ".join([d.description or "", *[(f.help or "") + (f.fallback_text or "") for f in d.fields]]).lower()
        assert "folder first" not in words
        assert "create a folder before" not in words