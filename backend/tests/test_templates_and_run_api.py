"""Templates file, the run endpoint's checks, and the daily-limit clock."""

from datetime import UTC, datetime

from app.api.templates import load_templates
from app.services.engine.run_service import start_of_today_utc
from app.services.engine.validation import validate_workflow
from app.services.node_catalogue import get_definition


def test_every_template_uses_known_steps_and_wires():
    for t in load_templates():
        nodes, edges = t["graph"]["nodes"], t["graph"]["edges"]
        for n in nodes:
            assert get_definition(n["node_type"], n.get("provider"), n.get("action_name")), n
        r = validate_workflow(nodes, edges, account_ready=lambda p, c: True)
        # templates leave the channel for the user to pick, so only form fields may be missing
        assert {p["code"] for p in r["problems"] if p["level"] in ("error", "todo")} <= {"field"}, (
            t["template_id"],
            r["problems"],
        )


def test_midnight_in_users_timezone():
    now = datetime(2026, 12, 10, 20, 30, tzinfo=UTC)  # 01:30 on the 11th in Karachi
    assert start_of_today_utc("Asia/Karachi", now) == datetime(2026, 12, 10, 19, 0, tzinfo=UTC)
    assert start_of_today_utc("UTC", now) == datetime(2026, 12, 10, 0, 0, tzinfo=UTC)
    assert start_of_today_utc("Not/AZone", now) == datetime(2026, 12, 10, 0, 0, tzinfo=UTC)


def test_practice_template_is_valid_and_runs_without_apps():
    from app.services.engine.runner import execute

    t = next(t for t in load_templates() if t["template_id"] == "practice-run")
    r = validate_workflow(
        t["graph"]["nodes"], t["graph"]["edges"], account_ready=lambda p, c: False
    )
    assert r["is_valid"], r["problems"]
    out = execute(t["graph"], action_runner=lambda *a: {})
    assert out["status"] == "success"
    assert out["node_results"][1]["output"] == {"path": "yes"}


def test_template_list_is_public_but_using_one_needs_login():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    assert client.get("/api/templates").status_code == 200
    assert client.post("/api/templates/practice-run/use").status_code == 401


def test_drive_report_template_is_ready_and_fills_in_the_start_time():
    from app.services.engine.runner import execute

    t = next(t for t in load_templates() if t["template_id"] == "drive-run-report")
    r = validate_workflow(t["graph"]["nodes"], t["graph"]["edges"], account_ready=lambda p, c: True)
    assert r["is_valid"], r["problems"]
    calls = []

    def fake(provider, action, config, connection_id):
        calls.append((provider, action, config))
        return {"url": "https://docs.google.com/document/d/x", "name": "Droplet run report"}

    out = execute(t["graph"], action_runner=fake)
    assert out["status"] == "success"
    provider, action, config = calls[0]
    assert (provider, action, config["folder"]) == ("google_drive", "upload_file", "root")
    assert "The run started at 20" in config["content"]


def test_sheet_templates_leave_only_the_spreadsheet_and_channel_to_pick():
    for template_id in ("sheet-log-and-slack", "sheet-summary-to-slack"):
        t = next(t for t in load_templates() if t["template_id"] == template_id)
        r = validate_workflow(t["graph"]["nodes"], t["graph"]["edges"], account_ready=lambda p, c: True)
        assert not [p for p in r["problems"] if p["level"] == "error"], (template_id, r["problems"])
        missing = {p.get("field") for p in r["problems"] if p["level"] == "todo"}
        assert missing <= {"spreadsheet", "channel"}, (template_id, r["problems"])