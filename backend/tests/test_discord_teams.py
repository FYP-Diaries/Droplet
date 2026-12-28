"""Discord and Microsoft Teams on the user's own account. Both are faked."""

import json

import pytest
from app.services.connectors import ConnectorError, list_options, run_action

from tests.fake_apps import USER, install

HOOK = "discord.com/api/webhooks/h1/secret-part"
TEAMS = "graph.microsoft.com/v1.0"


@pytest.fixture
def world(monkeypatch):
    return install(monkeypatch)


@pytest.fixture
def discord(world):
    world.connect("discord", token=f"https://{HOOK}")
    return world.web


@pytest.fixture
def teams(world):
    world.connect("microsoft", token="ms-1")
    return world.web


def _discord(message):
    return run_action("discord", "send_message", {"message": message}, None, user_id=USER)


def test_discord_posts_to_the_channel_and_pings_nobody(discord):
    discord.routes[("POST", HOOK)] = (200, {"id": "m1"})
    assert _discord("Hi @everyone") == {"message_id": "m1"}
    req = discord[0]
    assert req.url.params["wait"] == "true"
    assert json.loads(req.content) == {"content": "Hi @everyone", "allowed_mentions": {"parse": []}}


@pytest.mark.parametrize("message", ["  ", "x" * 2001])
def test_discord_refuses_empty_and_too_long_messages(discord, message):
    with pytest.raises(ConnectorError) as err:
        _discord(message)
    assert err.value.category == "invalid_input" and discord == []


def test_a_deleted_discord_webhook_asks_to_reconnect_without_leaking_it(discord):
    discord.routes[("POST", HOOK)] = (404, {"message": "Unknown Webhook", "code": 10015})
    with pytest.raises(ConnectorError, match="Reconnect Discord") as err:
        _discord("Hi")
    assert err.value.category == "auth" and "secret-part" not in err.value.message


def test_discord_only_ever_calls_discord(world):
    world.connect("discord", token="https://evil.test/api/webhooks/1/2")
    with pytest.raises(ConnectorError):
        _discord("Hi")
    assert world.web == []


def test_teams_posts_plain_text_to_the_chosen_channel(teams):
    path = f"{TEAMS}/teams/t1/channels/19:abc@thread.tacv2/messages"
    teams.routes[("POST", path)] = (201, {"id": "m1", "webUrl": "https://teams.example/m1"})
    config = {"channel": "t1|19:abc@thread.tacv2", "message": "<b>Hi</b>"}
    out = run_action("microsoft_teams", "send_channel_message", config, None, user_id=USER)
    assert out == {"message_id": "m1", "url": "https://teams.example/m1"}
    assert teams[0].headers["Authorization"] == "Bearer ms-1"
    assert json.loads(teams[0].content) == {"body": {"contentType": "text", "content": "<b>Hi</b>"}}


def test_teams_explains_a_refusal(teams):
    teams.fallback = (403, {"error": {"code": "Forbidden", "message": "no"}})
    with pytest.raises(ConnectorError, match="can't post in that channel") as err:
        run_action("microsoft_teams", "send_channel_message", {"channel": "t|c", "message": "Hi"}, None, user_id=USER)
    assert err.value.category == "permission"


def test_teams_lists_channels_by_team_and_skips_closed_teams(teams):
    teams.routes[("GET", f"{TEAMS}/me/joinedTeams")] = (
        200,
        {"value": [{"id": "t2", "displayName": "Staff"}, {"id": "t1", "displayName": "FYP"}, {"id": "t3", "displayName": "Closed"}]},
    )
    teams.routes[("GET", f"{TEAMS}/teams/t1/channels")] = (200, {"value": [{"id": "c1", "displayName": "General"}]})
    teams.routes[("GET", f"{TEAMS}/teams/t2/channels")] = (200, {"value": [{"id": "c2", "displayName": "IT"}]})
    teams.routes[("GET", f"{TEAMS}/teams/t3/channels")] = (403, {"error": {"code": "Forbidden"}})
    assert list_options("microsoft_teams.channels", user_id=USER) == [
        {"value": "t1|c1", "label": "FYP › General"},
        {"value": "t2|c2", "label": "Staff › IT"},
    ]