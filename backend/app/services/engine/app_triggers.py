"""Workflows that start when something happens in an app (new email, new row).

Droplet asks the app every few minutes ("poll"). How it works:
  * Activate makes a first check, which only records where to start, so old
    emails and rows never fire. It then adds a row to `app_triggers`.
  * A background thread (start_checker) looks for rows that are due, asks the
    app for new items through check_trigger(), and queues one run per item.
    The item's fields become the start step's chips.
  * `since` is saved before the runs are queued, so a crash never runs an
    item twice.
  * Each run counts toward the daily allowance. Items that arrive when it is
    used up are skipped and logged, like a scheduled run (D-18).
  * If a check fails, the message is kept in last_error and Droplet tries
    again at the next check. Nothing is lost: `since` hasn't moved.
  * Editing the start step's form or account starts the watch afresh.

Some apps tell Droplet instead of being asked ("event" starts, such as a
new Slack message). Activate only records the watch; the app's request
reaches api/events.py, which hands it to deliver_event().

It has its own thread, so a slow app never delays a schedule. The app's own
code (check_<trigger> in its connectors folder) decides what counts as new.
"""

import logging
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.config import settings
from app.services.connectors import ConnectorError, check_trigger, get_app
from app.services.engine import schedules
from app.services.engine.schedules import ScheduleError

log = logging.getLogger(__name__)

DEFAULT_POLL_MINUTES = 5
# Event starts are never polled: their next check is "never".
NEVER = "9999-12-31T00:00:00+00:00"


def _db():
    from app.core.database import supabase

    return supabase


def trigger_of(nodes: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The start step, when it belongs to an app; otherwise None."""
    trigger = next((n for n in nodes if n.get("node_type") == "trigger"), None)
    return trigger if trigger and trigger.get("provider") else None


def _spec(provider: str, name: str):
    manifest = get_app(provider)
    return (
        next((t for t in manifest.triggers if t.name == name), None)
        if manifest
        else None
    )


def _watching(trigger: dict[str, Any]) -> dict[str, Any]:
    return {
        "config": trigger.get("config") or {},
        "connection_id": trigger.get("connection_id"),
    }


def _minutes(spec: Any) -> int:
    return (spec.poll_minutes if spec else None) or DEFAULT_POLL_MINUTES


def _check(
    trigger: dict[str, Any], since: dict[str, Any], user_id: str
) -> dict[str, Any]:
    return check_trigger(
        trigger["provider"],
        trigger["action_name"],
        trigger.get("config") or {},
        trigger.get("connection_id"),
        since,
        user_id=user_id,
    )


# ----------------------------------------------------------------- Activate


def activate(workflow: dict[str, Any], user_id: str) -> dict[str, Any]:
    """Start watching the app for a valid workflow. Raises ScheduleError with a plain message."""
    if not workflow.get("is_valid"):
        raise ScheduleError("Fix the problems in this workflow before switching it on.")
    trigger = trigger_of(workflow["nodes"])
    spec = _spec(trigger["provider"], trigger["action_name"]) if trigger else None
    if spec is None or not spec.available or spec.kind not in ("poll", "event"):
        raise ScheduleError("Droplet can't watch for this start yet.")
    event = spec.kind == "event"
    if event:
        first = {"since": {}}
    else:
        try:
            first = _check(trigger, {}, user_id)
        except ConnectorError as exc:
            raise ScheduleError(exc.message) from exc
    now = datetime.now(UTC)
    row = {
        "workflow_id": workflow["workflow_id"],
        "user_id": user_id,
        "provider": trigger["provider"],
        "trigger_name": trigger["action_name"],
        "watching": _watching(trigger),
        "since": first["since"],
        "next_check_at": NEVER
        if event
        else (now + timedelta(minutes=_minutes(spec))).isoformat(),
        "last_check_at": now.isoformat(),
        "last_error": None,
    }
    db = _db()
    # It may have started on a schedule before.
    db.table("schedules").delete().eq("workflow_id", workflow["workflow_id"]).eq(
        "user_id", user_id
    ).execute()
    db.table("app_triggers").upsert(row, on_conflict="workflow_id").execute()
    db.table("workflows").update({"is_active": True}).eq(
        "workflow_id", workflow["workflow_id"]
    ).eq("user_id", user_id).execute()
    return {
        "next_run_at": None,  # it runs when something new arrives, not at a set time
        "summary": f"{spec.label}, as soon as it happens"
        if event
        else f"{spec.label}, checked every {_minutes(spec)} minutes",
    }


def forget(workflow_id: str, user_id: str) -> None:
    """Stop watching. Leaves the workflow's own row alone."""
    _db().table("app_triggers").delete().eq("workflow_id", workflow_id).eq(
        "user_id", user_id
    ).execute()


# ----------------------------------------------------------------- Checker


def tick(now: datetime | None = None, start_worker=None) -> int:
    """Check every watch that is due. Returns how many runs were queued."""
    now = now or datetime.now(UTC)
    start_worker = start_worker or schedules._start_worker
    due = (
        _db()
        .table("app_triggers")
        .select("*")
        .lte("next_check_at", now.isoformat())
        .execute()
    ).data or []
    queued = 0
    for watch in due:
        try:
            queued += _check_one(watch, now, start_worker)
        except Exception:  # one broken watch must not stop the others
            log.exception(
                "Checking the start of workflow %s failed", watch["workflow_id"]
            )
    return queued


def _check_one(watch: dict[str, Any], now: datetime, start_worker) -> int:
    from app.services.engine import run_service

    workflow_id, user_id = watch["workflow_id"], watch["user_id"]
    workflow = schedules._load(workflow_id, user_id)
    trigger = trigger_of(workflow["nodes"]) if workflow else None
    spec = _spec(trigger["provider"], trigger["action_name"]) if trigger else None
    if (
        not workflow
        or not workflow.get("is_active")
        or not workflow.get("is_valid")
        or spec is None
        or (trigger["provider"], trigger["action_name"])
        != (watch["provider"], watch["trigger_name"])
    ):
        # Deleted, switched off, edited into something that can't run, or given another start.
        schedules.deactivate(workflow_id, user_id)
        return 0

    def save(values: dict[str, Any]) -> None:
        _db().table("app_triggers").update(values).eq("workflow_id", workflow_id).eq(
            "user_id", user_id
        ).execute()

    # Move on first, so a slow or crashing check isn't repeated straight away.
    save(
        {
            "next_check_at": (now + timedelta(minutes=_minutes(spec))).isoformat(),
            "last_check_at": now.isoformat(),
        }
    )
    watching = _watching(trigger)
    since = watch.get("since") or {} if watching == watch.get("watching") else {}
    try:
        found = _check(trigger, since, user_id)
    except ConnectorError as exc:
        save({"last_error": exc.message})
        log.info("Workflow %s: %s", workflow_id, exc.message)
        return 0
    save({"since": found["since"], "watching": watching, "last_error": None})

    queued = 0
    for item in found["items"]:
        try:
            run_service.start_run(
                workflow, user_id, trigger_type="app", trigger_data=item
            )
        except run_service.DailyLimitReached:
            log.info(
                "Workflow %s: %d new item(s) skipped, daily limit reached",
                workflow_id,
                len(found["items"]) - queued,
            )
            break
        queued += 1
    if queued:
        start_worker(workflow_id)
    return queued


# ----------------------------------------------------------------- Events


def deliver_event(
    provider: str,
    trigger_name: str,
    item: dict[str, Any],
    *,
    matches,
    event_id: str,
    start_worker=None,
) -> int:
    """An app told Droplet something happened. Queues one run per switched-on
    workflow whose start step matches. matches(config) decides, for example
    "is this the channel the start step picked?". event_id stops the same
    event running a workflow twice when the app sends it again.
    Returns how many runs were queued."""
    from app.services.engine import run_service

    start_worker = start_worker or schedules._start_worker
    watches = (
        _db()
        .table("app_triggers")
        .select("*")
        .eq("provider", provider)
        .eq("trigger_name", trigger_name)
        .execute()
    ).data or []
    queued = 0
    for watch in watches:
        workflow_id, user_id = watch["workflow_id"], watch["user_id"]
        try:
            if event_id in ((watch.get("since") or {}).get("seen") or []):
                continue
            workflow = schedules._load(workflow_id, user_id)
            trigger = trigger_of(workflow["nodes"]) if workflow else None
            if (
                not workflow
                or not workflow.get("is_active")
                or not workflow.get("is_valid")
                or not trigger
                or (trigger["provider"], trigger["action_name"])
                != (provider, trigger_name)
            ):
                schedules.deactivate(workflow_id, user_id)
                continue
            if not matches(trigger.get("config") or {}):
                continue
            seen = ([event_id] + ((watch.get("since") or {}).get("seen") or []))[:20]
            _db().table("app_triggers").update(
                {
                    "since": {"seen": seen},
                    "last_check_at": datetime.now(UTC).isoformat(),
                }
            ).eq("workflow_id", workflow_id).eq("user_id", user_id).execute()
            try:
                run_service.start_run(
                    workflow, user_id, trigger_type="app", trigger_data=item
                )
            except run_service.DailyLimitReached:
                log.info("Workflow %s: event skipped, daily limit reached", workflow_id)
                continue
            queued += 1
            start_worker(workflow_id)
        except Exception:  # one broken workflow must not stop the others
            log.exception("Delivering an event to workflow %s failed", workflow_id)
    return queued


_stop = threading.Event()


def start_checker() -> None:
    """Start the background thread that watches apps. Called once at start-up."""
    if not settings.SCHEDULER_ENABLED:
        return

    def loop():
        while not _stop.wait(settings.SCHEDULER_TICK_SECONDS):
            try:
                tick()
            except Exception:  # keep checking whatever happens
                log.exception("App trigger check failed")

    threading.Thread(target=loop, name="droplet-app-triggers", daemon=True).start()


def stop_checker() -> None:
    _stop.set()
