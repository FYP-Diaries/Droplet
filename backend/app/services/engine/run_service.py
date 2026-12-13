"""Queues and stores runs (execution_logs is the queue, Baseline 2.6).

* start_run() checks the daily limit, then adds a "queued" row holding the
  exact graph the run will use (graph_snapshot).
* process_queue() runs the queued rows of one workflow, oldest first, one at
  a time, so two runs of the same workflow never overlap.
* After each run only the latest 50 runs of that workflow are kept.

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
from app.services.engine.runner import execute

KEEP_RUNS_PER_WORKFLOW = 50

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


def runs_today(user_id: str) -> int:
    db = _db()
    profile = (
        db.table("profiles").select("timezone").eq("user_id", user_id).maybe_single().execute()
    )
    tz = (profile.data or {}).get("timezone") if profile is not None else None
    since = start_of_today_utc(tz).isoformat()
    res = (
        db.table("execution_logs")
        .select("log_id", count="exact")
        .eq("user_id", user_id)
        .gte("queued_at", since)
        .execute()
    )
    return res.count or 0


def start_run(workflow: dict[str, Any], user_id: str) -> dict[str, Any]:
    """Queue a manual run. Raises DailyLimitReached when the user is at the limit."""
    if runs_today(user_id) >= settings.DAILY_RUN_LIMIT:
        raise DailyLimitReached
    trigger = next((n for n in workflow["nodes"] if n.get("node_type") == "trigger"), None)
    row = {
        "workflow_id": workflow["workflow_id"],
        "workflow_title": workflow.get("title") or "",
        "user_id": user_id,
        "status": "queued",
        "trigger_type": "manual",
        "trigger_node_id": trigger["node_id"] if trigger else None,
        "graph_snapshot": {
            "version": workflow.get("version"),
            "nodes": workflow["nodes"],
            "edges": workflow.get("edges") or [],
        },
    }
    return _db().table("execution_logs").insert(row).execute().data[0]


def _lock_for(workflow_id: str) -> threading.Lock:
    with _locks_guard:
        return _locks[workflow_id]


def process_queue(workflow_id: str, action_runner: ActionRunner | None = None) -> None:
    """Run every queued run of this workflow, oldest first. Safe to call twice:
    a second caller returns at once while the first is still working."""
    lock = _lock_for(workflow_id)
    if not lock.acquire(blocking=False):
        return
    try:
        runner = action_runner or default_action_runner()
        db = _db()
        while True:
            res = (
                db.table("execution_logs")
                .select("log_id,user_id,graph_snapshot")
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

            outcome = RunOutcome.model_validate(
                execute(run["graph_snapshot"], action_runner=runner)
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
        .range(KEEP_RUNS_PER_WORKFLOW, KEEP_RUNS_PER_WORKFLOW + 500)
        .execute()
    )
    ids = [r["log_id"] for r in old.data or []]
    if ids:
        db.table("execution_logs").delete().in_("log_id", ids).eq("user_id", user_id).execute()