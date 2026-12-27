"""Per-user sign-in: start, callback, refresh, disconnect, and the routes. Apps are faked."""

import json
import time
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.crypto import decrypt_token
from app.core.security import CurrentUser, get_current_user
from app.main import app
from app.services.connectors import ConnectorError, connections, run_action, signin
from tests.fake_apps import OTHER_USER, USER, install


@pytest.fixture
def apps_world(monkeypatch):
    return install(monkeypatch)

GOOGLE_TOKEN = ("POST", "oauth2.googleapis.com/token")
GOOGLE_ME = ("GET", "openidconnect.googleapis.com/v1/userinfo")


@pytest.fixture
def world(apps_world, monkeypatch):
    for name in ("GOOGLE", "SLACK", "NOTION", "DISCORD"):
        monkeypatch.setattr(signin.creds, f"{name}_CLIENT_ID", f"{name.lower()}-id")
        monkeypatch.setattr(signin.creds, f"{name}_CLIENT_SECRET", f"{name.lower()}-secret")
    monkeypatch.setattr(settings, "BACKEND_URL", "https://api.droplet.test")
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://droplet.test")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(user_id=USER, email="me@example.com", token="t")
    yield apps_world
    app.dependency_overrides.clear()


@pytest.fixture
def api(world):
    return TestClient(app)


def _params(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def _google_replies(web, refresh="1//refresh"):
    web.routes[GOOGLE_TOKEN] = (
        200,
        {"access_token": "ya29.new", "refresh_token": refresh, "expires_in": 3599, "scope": "openid email https://www.googleapis.com/auth/drive"},
    )
    web.routes[GOOGLE_ME] = (200, {"sub": "g-123", "email": "ayesha@example.com"})


# ---------------------------------------------------------------- start


def test_google_link_asks_for_every_live_google_apps_permissions_once(world):
    params = _params(signin.start("google", USER))
    assert params["client_id"] == "google-id"
    assert params["redirect_uri"] == "https://api.droplet.test/api/connections/google/callback"
    scopes = params["scope"].split()
    assert "https://www.googleapis.com/auth/spreadsheets" in scopes
    assert scopes.count("https://www.googleapis.com/auth/drive") == 1
    assert "https://www.googleapis.com/auth/gmail.readonly" in scopes  # the new email start is on
    assert params["access_type"] == "offline" and params["code_challenge_method"] == "S256"


def test_slack_link_uses_commas_and_bot_scopes(world):
    params = _params(signin.start("slack", USER))
    assert params["scope"] == "chat:write,channels:read,users:read,channels:history"


def test_an_app_without_a_client_id_says_so(world, monkeypatch):
    monkeypatch.setattr(signin.creds, "GITHUB_CLIENT_ID", "")
    with pytest.raises(ConnectorError, match="isn't set up"):
        signin.start("github", USER)


def test_unknown_provider_is_not_found(world):
    with pytest.raises(ConnectorError) as err:
        signin.start("myspace", USER)
    assert err.value.category == "not_found"


def test_start_route_returns_the_link(api):
    res = api.post("/api/connections/google/start", json={"return_to": "/editor/42"})
    assert res.status_code == 200
    state = _params(res.json()["url"])["state"]
    assert signin.read_state("google", state)["r"] == "/editor/42"


# ---------------------------------------------------------------- callback


def test_callback_saves_the_account_encrypted_and_goes_back(api, world):
    _google_replies(world.web)
    state = _params(signin.start("google", USER, "/apps"))["state"]
    res = api.get("/api/connections/google/callback", params={"code": "c-1", "state": state}, follow_redirects=False)
    assert res.status_code == 303
    assert res.headers["location"] == "https://droplet.test/apps?connected=google"

    [row] = world.store.rows
    assert row["user_id"] == USER and row["provider"] == "google" and row["is_default"]
    assert row["account_label"] == "ayesha@example.com"
    assert row["encrypted_access_token"] != "ya29.new"
    assert decrypt_token(row["encrypted_access_token"]) == "ya29.new"
    assert decrypt_token(row["encrypted_refresh_token"]) == "1//refresh"
    sent = parse_qs(world.web.to("oauth2.googleapis.com")[0].content.decode())
    assert sent["code"] == ["c-1"] and sent["code_verifier"][0]  # PKCE


def test_a_forged_state_is_refused(api, world):
    res = api.get("/api/connections/google/callback", params={"code": "c", "state": "not-ours"}, follow_redirects=False)
    assert "error=" in res.headers["location"]
    assert world.store.rows == [] and world.web == []


def test_a_state_for_another_app_is_refused(world):
    state = _params(signin.start("slack", USER))["state"]
    with pytest.raises(ConnectorError):
        signin.read_state("google", state)


def test_a_sign_in_older_than_ten_minutes_is_refused(world, monkeypatch):
    state = _params(signin.start("google", USER))["state"]
    monkeypatch.setattr(time, "time", lambda: 10**10)
    with pytest.raises(ConnectorError, match="10 minutes"):
        signin.read_state("google", state)


def test_cancel_on_the_apps_page_comes_back_with_a_message(api, world):
    state = _params(signin.start("google", USER))["state"]
    res = api.get("/api/connections/google/callback", params={"error": "access_denied", "state": state}, follow_redirects=False)
    assert "cancelled" in parse_qs(urlparse(res.headers["location"]).query)["error"][0]


def test_return_path_cannot_leave_the_site(world):
    for bad in ("https://evil.test", "//evil.test", "apps"):
        state = _params(signin.start("google", USER, bad))["state"]
        assert signin.read_state("google", state)["r"] == "/apps"


def test_signing_in_again_updates_the_same_account_and_keeps_the_refresh_token(world):
    _google_replies(world.web)
    signin.finish("google", "c1", {"u": USER, "v": "x"})
    _google_replies(world.web, refresh=None)  # Google often sends it only the first time
    world.web.routes[GOOGLE_TOKEN][1].pop("refresh_token")
    signin.finish("google", "c2", {"u": USER, "v": "x"})
    [row] = world.store.rows
    assert decrypt_token(row["encrypted_refresh_token"]) == "1//refresh"


def test_slack_keeps_the_bot_token_and_workspace_name(world):
    world.web.routes[("POST", "slack.com/api/oauth.v2.access")] = (
        200,
        {"ok": True, "access_token": "xoxb-1", "scope": "chat:write,channels:read", "team": {"id": "T1", "name": "Acme"}},
    )
    signin.finish("slack", "c", {"u": USER})
    [row] = world.store.rows
    assert row["account_label"] == "Acme" and row["external_account_id"] == "T1"
    assert row["encrypted_refresh_token"] is None and row["expires_at"] is None


def test_slack_refusal_is_an_auth_error(world):
    world.web.routes[("POST", "slack.com/api/oauth.v2.access")] = (200, {"ok": False, "error": "invalid_code"})
    with pytest.raises(ConnectorError) as err:
        signin.finish("slack", "c", {"u": USER})
    assert err.value.category == "auth"


def test_notion_sends_json_with_basic_auth(world):
    world.web.routes[("POST", "api.notion.com/v1/oauth/token")] = (
        200,
        {"access_token": "ntn-1", "workspace_id": "w1", "workspace_name": "Team space", "bot_id": "b1"},
    )
    signin.finish("notion", "c", {"u": USER})
    req = world.web[0]
    assert req.headers["Authorization"].startswith("Basic ")
    assert json.loads(req.content)["code"] == "c"
    assert world.store.rows[0]["account_label"] == "Team space"


def test_discord_keeps_the_webhook_address(world):
    world.web.routes[("POST", "discord.com/api/oauth2/token")] = (
        200,
        {"access_token": "d-1", "webhook": {"id": "h1", "name": "Droplet", "channel_id": "99887766", "url": "https://discord.com/api/webhooks/h1/tok"}},
    )
    signin.finish("discord", "c", {"u": USER})
    row = world.store.rows[0]
    assert decrypt_token(row["encrypted_access_token"]) == "https://discord.com/api/webhooks/h1/tok"
    assert row["account_label"] == "Discord channel ending 7766"


# ---------------------------------------------------------------- refresh


def test_an_access_token_about_to_run_out_is_renewed_and_saved(world):
    conn = world.connect("google", token="old", refresh_token="1//r", expires_in=30)
    world.web.routes[GOOGLE_TOKEN] = (200, {"access_token": "fresh", "expires_in": 3600})
    world.web.routes[("POST", "www.googleapis.com/drive/v3/files")] = (200, {"id": "f", "name": "x", "webViewLink": "u"})
    run_action("google_drive", "create_folder", {"folder_name": "x"}, None, user_id=USER)
    assert world.web[-1].headers["Authorization"] == "Bearer fresh"
    row = world.store.select(connection_id=conn)[0]
    assert decrypt_token(row["encrypted_access_token"]) == "fresh"


def test_a_refused_refresh_marks_the_account_expired(world):
    conn = world.connect("google", token="old", refresh_token="1//r", expires_in=30)
    world.web.routes[GOOGLE_TOKEN] = (400, {"error": "invalid_grant"})
    with pytest.raises(ConnectorError) as err:
        run_action("google_drive", "create_folder", {"folder_name": "x"}, None, user_id=USER)
    assert err.value.category == "auth"
    assert world.store.select(connection_id=conn)[0]["status"] == "expired"


def test_a_token_with_time_left_is_not_renewed(world):
    world.connect("google", token="good", refresh_token="1//r", expires_in=3600)
    world.web.routes[("POST", "www.googleapis.com/drive/v3/files")] = (200, {"id": "f", "name": "x", "webViewLink": "u"})
    run_action("google_drive", "create_folder", {"folder_name": "x"}, None, user_id=USER)
    assert world.web.to("oauth2.googleapis.com") == []


# ---------------------------------------------------------------- the routes


def test_connections_route_never_shows_tokens(api, world):
    world.connect("slack", token="xoxb-secret")
    res = api.get("/api/connections")
    assert res.status_code == 200
    assert "xoxb" not in res.text and "encrypted" not in res.text
    assert res.json()[0]["account_label"] == "me@example.com"


def test_apps_route_lists_every_app_with_the_users_status(api, world):
    world.connect("google")
    apps = {a["id"]: a for a in api.get("/api/apps").json()}
    assert apps["google_sheets"]["ready"] and apps["google_drive"]["ready"]
    assert not apps["slack"]["ready"]
    assert apps["slack"]["sign_in_ready"] is True and apps["slack"]["live"] is True
    assert apps["gmail"]["live"] is True and apps["gmail"]["steps"] == ["Send an email", "New email in Gmail"]
    assert apps["google_sheets"]["logo"].startswith("M")
    assert apps["slack"]["provider"] == "slack"  # the existing front end reads this


def test_disconnect_deletes_revokes_and_passes_on_the_default(api, world):
    first = world.connect("google", account="a1", refresh_token="1//r")
    second = world.connect("google", account="a2")
    world.web.routes[("POST", "oauth2.googleapis.com/revoke")] = (200, {})
    res = api.delete(f"/api/connections/{first}")
    assert res.status_code == 200
    assert [r["connection_id"] for r in world.store.rows] == [second]
    assert world.store.rows[0]["is_default"] is True
    assert parse_qs(world.web[-1].content.decode())["token"] == ["1//r"]


def test_disconnecting_someone_elses_account_is_not_found(api, world):
    theirs = world.connect("slack", user_id=OTHER_USER)
    assert api.delete(f"/api/connections/{theirs}").status_code == 404
    assert len(world.store.rows) == 1


def test_a_failed_revoke_still_disconnects(api, world):
    conn = world.connect("google", refresh_token="1//r")
    world.web.routes[("POST", "oauth2.googleapis.com/revoke")] = (500, {})
    assert api.delete(f"/api/connections/{conn}").status_code == 200
    assert world.store.rows == []


def test_public_columns_leave_tokens_out(world):
    conn = world.connect("slack")
    row = connections.public(world.store.select(connection_id=conn)[0])
    assert not any("token" in key for key in row)