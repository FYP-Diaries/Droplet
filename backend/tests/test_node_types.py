"""Tests for the node-type catalogue, the form checks and the API."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import node_types as node_types_api
from app.services.node_catalogue import ALL_NODE_TYPES, NODE_TYPES_BY_ID, get_definition
from app.services.node_config import is_configured, validate_config

SLACK = NODE_TYPES_BY_ID["action.slack.send_channel_message"]
CONDITION = NODE_TYPES_BY_ID["condition"]


def client() -> TestClient:
    app = FastAPI()
    app.include_router(node_types_api.router)
    return TestClient(app)


# ---------------------------------------------------------------- catalogue


def test_type_ids_are_unique():
    ids = [d.type_id for d in ALL_NODE_TYPES]
    assert len(ids) == len(set(ids))


def test_demo_nodes_are_available():
    available = {d.type_id for d in ALL_NODE_TYPES if d.available}
    assert available == {
        "trigger.manual",
        "condition",
        "action.slack.send_channel_message",
        "action.slack.send_direct_message",
        "action.google_sheets.add_row",
        "action.google_sheets.read_rows",
        "action.google_drive.upload_file",
        "action.google_drive.create_folder",
        "action.notion.add_database_row",
        "action.notion.create_page",
        "action.discord.send_message",
        "action.microsoft_teams.send_channel_message",
        "action.gmail.send_email",
        "action.google_calendar.create_event",
        "action.google_calendar.list_upcoming_events",
        "action.google_docs.create_document",
        "action.google_docs.append_text",
        "action.google_classroom.post_announcement",
        "action.google_classroom.list_coursework_due_soon",
        "action.trello.create_card",
        "action.trello.move_card",
        "action.github.create_issue",
        "action.github.comment_on_issue",
        "trigger.gmail.new_email",
        "trigger.google_sheets.new_row",
        "trigger.google_calendar.event_starts_soon",
        "trigger.google_classroom.new_coursework",
        "trigger.notion.new_database_page",
        "trigger.github.new_issue",
        "trigger.slack.new_channel_message",
        "trigger.schedule",
        "loop",
        "ai_agent",
    }


def test_field_keys_unique_and_show_if_points_at_real_field():
    for d in ALL_NODE_TYPES:
        keys = [f.key for f in d.fields]
        assert len(keys) == len(set(keys)), d.type_id
        for f in d.fields:
            if f.show_if:
                assert f.show_if.field in keys, (d.type_id, f.key)


def test_output_handles_match_node_kind():
    for d in ALL_NODE_TYPES:
        expected = {"condition": ["true", "false"], "loop": ["each", "done"]}.get(d.node_type, ["main"])
        assert d.output_handles == expected, d.type_id


def test_saved_node_maps_back_to_definition():
    assert get_definition("action", "slack", "send_channel_message") is SLACK
    assert get_definition("trigger", None, "manual").type_id == "trigger.manual"
    assert get_definition("trigger", None, None).type_id == "trigger.manual"
    assert get_definition("condition", None, None) is CONDITION
    assert get_definition("action", "slack", "nope") is None


def test_the_word_copilot_never_appears():
    import json

    blob = json.dumps([d.model_dump() for d in ALL_NODE_TYPES]).lower()
    assert "copilot" not in blob


# ---------------------------------------------------------------- slack form


def test_empty_slack_form_flags_required_fields_but_not_account():
    errors = validate_config(SLACK, {})
    assert errors == {"channel": "This is required.", "message": "This is required."}


def test_slack_form_with_text_and_chip_is_valid():
    config = {
        "channel": "C123",
        "message": [{"text": "New row: "}, {"chip": {"node_id": "n1", "output": "started_at"}}],
    }
    assert is_configured(SLACK, config, upstream={"n1": {"started_at"}})


def test_chip_from_step_not_before_this_one_is_flagged():
    config = {"channel": "C123", "message": [{"chip": {"node_id": "gone", "output": "text"}}]}
    errors = validate_config(SLACK, config, upstream={"n1": {"started_at"}})
    assert "no longer before" in errors["message"]


def test_chip_output_that_step_does_not_give_is_flagged():
    config = {"channel": "C123", "message": [{"chip": {"node_id": "n1", "output": "zzz"}}]}
    errors = validate_config(SLACK, config, upstream={"n1": {"started_at"}})
    assert "no longer gives" in errors["message"]


def test_whitespace_only_message_counts_as_empty():
    errors = validate_config(SLACK, {"channel": "C1", "message": [{"text": "   "}]})
    assert errors == {"message": "This is required."}


def test_retry_fields_hidden_until_switched_on():
    config = {"channel": "C1", "message": "hi", "retry_times": "9"}
    assert is_configured(SLACK, config)  # retry_times hidden, so not checked
    config["retry_enabled"] = True
    assert validate_config(SLACK, config) == {"retry_times": "Choose one of the options."}


# ---------------------------------------------------------------- condition


def rule(**over):
    base = {"value_type": "text", "left": [{"chip": {"node_id": "n1", "output": "text"}}], "operator": "contains", "right": "urgent"}
    return {**base, **over}


def test_condition_valid_rule():
    assert is_configured(CONDITION, {"match": "all", "rules": [rule()]})


def test_condition_needs_a_rule_and_at_most_five():
    assert validate_config(CONDITION, {"match": "all", "rules": []}) == {"rules": "This is required."}
    errors = validate_config(CONDITION, {"match": "all", "rules": [rule()] * 6})
    assert errors == {"rules": "You can have at most 5 rules."}


def test_condition_operator_must_suit_value_type():
    errors = validate_config(CONDITION, {"match": "any", "rules": [rule(value_type="number")]})
    assert errors == {"rules": "Rule 1: choose how to compare."}


def test_condition_unary_operator_needs_no_value():
    assert is_configured(CONDITION, {"match": "all", "rules": [rule(operator="is_empty", right=None)]})


def test_condition_number_rule_needs_a_number():
    errors = validate_config(CONDITION, {"match": "all", "rules": [rule(value_type="number", operator="gt", right="ten")]})
    assert errors == {"rules": "Rule 1: enter a number."}


# ---------------------------------------------------------------- other kinds


def test_schedule_fields_follow_frequency():
    schedule = NODE_TYPES_BY_ID["trigger.schedule"]
    # D-18: only the three presets. "Every few minutes" and custom patterns are gone.
    assert [o.value for o in next(f for f in schedule.fields if f.key == "frequency").options] == ["hourly", "daily", "weekly"]
    assert validate_config(schedule, {"frequency": "every_minutes"}) == {"frequency": "Choose one of the options."}
    assert validate_config(schedule, {"frequency": "weekly", "days": [], "at_time": "25:00"}) == {
        "days": "This is required.",
        "at_time": "Enter a time like 09:30.",
    }
    assert is_configured(schedule, {"frequency": "daily", "at_time": "09:30"})


def test_ai_choices_only_needed_for_choice_answers():
    ai = NODE_TYPES_BY_ID["ai_agent"]
    assert is_configured(ai, {"instructions": "Summarise", "answer_type": "text"})
    errors = validate_config(ai, {"instructions": "Pick", "answer_type": "choice", "choices": ["a", " "]})
    assert errors == {"choices": "Add at least 2 options."}


# ---------------------------------------------------------------- API


def test_list_endpoint_shape():
    res = client().get("/api/node-types")
    assert res.status_code == 200
    body = res.json()
    assert {n["type_id"] for n in body["node_types"]} >= {"trigger.manual", "condition"}
    assert body["limits"] == {"condition_rules": 5, "loop_items": 50}
    assert "is_empty" in body["operators_without_value"]


def test_validate_endpoint():
    c = client()
    res = c.post("/api/node-types/action.slack.send_channel_message/validate", json={"config": {"channel": "C1"}})
    assert res.json() == {"is_valid": False, "errors": {"message": "This is required."}}
    assert c.post("/api/node-types/nope/validate", json={}).status_code == 404