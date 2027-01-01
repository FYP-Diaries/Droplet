"""Queues and stores runs (execution_logs is the queue, Baseline 2.6).

* start_run() checks the daily limit, then adds a "queued" row holding the
  exact graph the run will use (graph_snapshot) and what started it
  (trigger_type: manual, schedule or app; trigger_label: the same in words,
  such as "Every day at 09:00"; trigger_data: its fields).
* Runs and AI Agent calls share the daily allowance (D-15): usage_today()
  counts both, and the engine gets the AI calls still allowed.
* process_queue() runs the queued rows of one workflow, oldest first, one at
  a time, so two runs of the same workflow never overlap.
* After each run only the latest runs of that workflow are kept
  (KEEP_RUNS_PER_WORKFLOW in core/config.py).

Runs are written with the backend's own key (users can only read their
runs), always filtered by the run's user.
"""

import threading
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import settings
from app.models.log import RunOutcome
from app.services.engine.actions import ActionRunner, default_action_runner
from app.services.engine.agent import AgentRunner, default_agent_runner
from app.services.engine.runner import execute

_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_locks_guard = threading.Lock()


class DailyLimitReached(Exception):
    pass


def _db():
    from app.core.database import supabase

    return supabase


def start_of_today_utc(timezone_name: str | None, now: datetime | None = None) -> datetime:
    """Midnight today in the user's timezone, as a UTC time."""
    try:
        tz = ZoneInfo(timezone_name) if timezone_name and timezone_name != "UTC" else UTC
    except (ZoneInfoNotFoundError, ValueError):
        tz = UTC
    local_now = (now or datetime.now(UTC)).astimezone(tz)
    midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC)


def user_timezone(user_id: str) -> str | None:
    profile = (
        _db().table("profiles").select("timezone").eq("user_id", user_id).maybe_single().execute()
    )
    return (profile.data or {}).get("timezone") if profile is not None else None


def usage_today(user_id: str) -> int:
    """Runs started today plus AI Agent calls made today, in the user's time zone."""
    since = start_of_today_utc(user_timezone(user_id)).isoformat()
    res = (
        _db()
        .table("execution_logs")
        .select("ai_calls")
        .eq("user_id", user_id)
        .gte("queued_at", since)
        .execute()
    )
    rows = res.data or []
    return len(rows) + sum(int(r.get("ai_calls") or 0) for r in rows)


# Kept for older callers; counts AI calls too since D-15.
runs_today = usage_today


def trigger_label(trigger: dict[str, Any] | None, trigger_type: str) -> str:
    """What started a run, in words for Run history:
    "Run by hand", "Every day at 09:00", "New message in a channel (Slack)",
    "Ticket created (Demo University Portal)"."""
    if trigger_type == "manual" or not trigger:
        return "Run by hand"
    if trigger_type == "schedule":
        from app.services.engine.schedules import describe

        return describe(trigger.get("config") or {})
    from app.services.connectors import custom
    from app.services.node_catalogue import get_definition

    provider = trigger.get("provider")
    try:
        defn = get_definition("trigger", provider, trigger.get("action_name"))
        app = custom.manifest_for(provider).name if custom.is_custom(provider) else None
    except Exception:  # a custom app that was deleted, or can't be read right now
        defn, app = None, None
    if defn is None:
        return "An app event"
    return f"{defn.label} ({app})" if app else defn.label


def start_run(
    workflow: dict[str, Any],
    user_id: str,
    *,
    trigger_type: str = "manual",
    trigger_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Queue a run. Raises DailyLimitReached when the user is at the limit."""
    if usage_today(user_id) >= settings.DAILY_RUN_LIMIT:
        raise DailyLimitReached
    trigger = next((n for n in workflow["nodes"] if n.get("node_type") == "trigger"), None)
    row = {
        "workflow_id": workflow["workflow_id"],
        "workflow_title": workflow.get("title") or "",
        "user_id": user_id,
        "status": "queued",
        "trigger_type": trigger_type,
        "trigger_label": trigger_label(trigger, trigger_type),
        "trigger_data": trigger_data or {},
        "trigger_node_id": trigger["node_id"] if trigger else None,
        "graph_snapshot": {
            "version": workflow.get("version"),
            "nodes": workflow["nodes"],
            "edges": workflow.get("edges") or [],
        },
    }
    try:
        return _db().table("execution_logs").insert(row).execute().data[0]
    except Exception as exc:
        if "trigger_label" not in str(exc):
            raise
        # SQL 009 hasn't been run yet: store the run without the words.
        row.pop("trigger_label")
        return _db().table("execution_logs").insert(row).execute().data[0]


def _lock_for(workflow_id: str) -> threading.Lock:
    with _locks_guard:
        return _locks[workflow_id]


def process_queue(
    workflow_id: str,
    action_runner: ActionRunner | None = None,
    agent_runner: AgentRunner | None = None,
) -> None:
    """Run every queued run of this workflow, oldest first. Safe to call twice:
    a second caller returns at once while the first is still working."""
    lock = _lock_for(workflow_id)
    if not lock.acquire(blocking=False):
        return
    try:
        agent = agent_runner or default_agent_runner()
        db = _db()
        while True:
            res = (
                db.table("execution_logs")
                .select("log_id,user_id,graph_snapshot,trigger_data")
                .eq("workflow_id", workflow_id)
                .eq("status", "queued")
                .order("queued_at")
                .limit(1)
                .execute()
            )
            if not res.data:
                break
            run = res.data[0]
            log_id, user_id = run["log_id"], run["user_id"]
            db.table("execution_logs").update(
                {"status": "running", "started_at": datetime.now(UTC).isoformat()}
            ).eq("log_id", log_id).eq("user_id", user_id).execute()

            # This run already counts once; AI calls may use what is left.
            allowance = max(0, settings.DAILY_RUN_LIMIT - usage_today(user_id))
            # App steps use the connections of the user who owns the workflow.
            runner = action_runner or default_action_runner(user_id)
            outcome = RunOutcome.model_validate(
                execute(
                    run["graph_snapshot"],
                    action_runner=runner,
                    agent_runner=agent,
                    ai_allowance=allowance,
                    trigger_data=run.get("trigger_data") or {},
                )
            ).model_dump(mode="json")

            db.table("execution_logs").update(outcome).eq("log_id", log_id).eq(
                "user_id", user_id
            ).execute()
            _prune(workflow_id, user_id)
    finally:
        lock.release()


def _prune(workflow_id: str, user_id: str) -> None:
    db = _db()
    old = (
        db.table("execution_logs")
        .select("log_id")
        .eq("workflow_id", workflow_id)
        .eq("user_id", user_id)
        .order("queued_at", desc=True)
        .range(settings.KEEP_RUNS_PER_WORKFLOW, settings.KEEP_RUNS_PER_WORKFLOW + 500)
        .execute()
    )
    ids = [r["log_id"] for r in old.data or []]
    if ids:
        db.table("execution_logs").delete().in_("log_id", ids).eq("user_id", user_id).execute()