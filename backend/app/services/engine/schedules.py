"""Workflows that start on a schedule (DFR-012, D-18).

Rules (D-18):
  * Presets only: every hour, every day at a time, every week on chosen days
    at a time. Times are in the user's time zone.
  * At most MAX_ACTIVE_SCHEDULES schedules switched on per person.
  * Each scheduled run counts toward the daily allowance.
  * A schedule missed while the server was down runs once after a restart,
    then carries on from the next planned time.

How it works: Activate adds a row to the `schedules` table with the next
planned time. A background thread (start_scheduler) wakes every
SCHEDULER_TICK_SECONDS, queues a run for each schedule that is due, and works
out the next time from the trigger's form as it is now, so editing the form
takes effect at the following run. The same thread also starts the daily
sign-in check (check_sign_ins_if_due), so ended app sign-ins show before a run fails.

next_run_after() is pure, so the timing rules are tested without a database.
"""

import logging
import threading
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import settings

log = logging.getLogger(__name__)

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class ScheduleError(Exception):
    """Activate refused; message is shown to the user as it is."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _db():
    from app.core.database import supabase

    return supabase


def _tz(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name) if name else ZoneInfo("UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _at(value: Any) -> time:
    try:
        hour, minute = str(value or "09:00").split(":")[:2]
        return time(int(hour), int(minute))
    except (ValueError, TypeError) as exc:
        raise ScheduleError("Pick a time for the schedule, such as 09:00.") from exc


def check_config(config: dict[str, Any]) -> None:
    """Raise ScheduleError unless the trigger's form is a schedule Droplet can run."""
    frequency = config.get("frequency")
    if frequency not in settings.SCHEDULE_PRESETS:
        raise ScheduleError("Choose how often it runs: every hour, every day or every week.")
    if frequency in ("daily", "weekly"):
        _at(config.get("at_time"))
    if frequency == "weekly":
        days = [d for d in config.get("days") or [] if d in DAYS]
        if not days:
            raise ScheduleError("Choose at least one day for the weekly schedule.")


def next_run_after(config: dict[str, Any], timezone: str | None, after: datetime) -> datetime:
    """The first planned time strictly after `after` (a UTC time), as UTC."""
    check_config(config)
    tz = _tz(timezone)
    local = after.astimezone(tz)
    frequency = config["frequency"]
    if frequency == "hourly":
        nxt = local.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        return nxt.astimezone(UTC)
    at = _at(config.get("at_time"))
    allowed = (
        {DAYS.index(d) for d in config.get("days") or [] if d in DAYS}
        if frequency == "weekly"
        else set(range(7))
    )
    for offset in range(8):
        day = (local + timedelta(days=offset)).date()
        if day.weekday() not in allowed:
            continue
        candidate = datetime.combine(day, at, tzinfo=tz)
        if candidate > local:
            return candidate.astimezone(UTC)
    raise ScheduleError("Droplet couldn't work out the next time for this schedule.")


def describe(config: dict[str, Any]) -> str:
    """'Every day at 09:00' and the like, for messages and Run history."""
    frequency = config.get("frequency")
    if frequency == "hourly":
        return "Every hour"
    at = str(config.get("at_time") or "09:00")[:5]
    if frequency == "daily":
        return f"Every day at {at}"
    names = {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu", "fri": "Fri", "sat": "Sat", "sun": "Sun"}
    days = ", ".join(names[d] for d in DAYS if d in (config.get("days") or []))
    return f"Every week on {days} at {at}"


def _trigger(nodes: list[dict[str, Any]]) -> dict[str, Any] | None:
    return next((n for n in nodes if n.get("node_type") == "trigger"), None)


def is_scheduled(nodes: list[dict[str, Any]]) -> bool:
    trigger = _trigger(nodes)
    return bool(trigger) and trigger.get("action_name") == "schedule"


# ----------------------------------------------------------------- Activate


def activate(workflow: dict[str, Any], user_id: str, timezone: str | None) -> dict[str, Any]:
    """Switch on a valid workflow that starts on a schedule. Returns the schedule row."""
    if not workflow.get("is_valid"):
        raise ScheduleError("Fix the problems in this workflow before switching it on.")
    trigger = _trigger(workflow["nodes"])
    if not trigger or trigger.get("action_name") != "schedule":
        raise ScheduleError(
            "Only workflows that start by themselves can be switched on. "
            "This one starts when you press Run."
        )
    config = trigger.get("config") or {}
    check_config(config)
    db = _db()
    active = (
        db.table("schedules")
        .select("workflow_id")
        .eq("user_id", user_id)
        .neq("workflow_id", workflow["workflow_id"])
        .execute()
    ).data or []
    if len(active) >= settings.MAX_ACTIVE_SCHEDULES:
        raise ScheduleError(
            f"You can have {settings.MAX_ACTIVE_SCHEDULES} scheduled workflows switched on at "
            "once. Switch one off first."
        )
    row = {
        "workflow_id": workflow["workflow_id"],
        "user_id": user_id,
        "timezone": timezone or "UTC",
        "next_run_at": next_run_after(config, timezone, datetime.now(UTC)).isoformat(),
    }
    db.table("schedules").upsert(row, on_conflict="workflow_id").execute()
    db.table("workflows").update({"is_active": True}).eq(
        "workflow_id", workflow["workflow_id"]
    ).eq("user_id", user_id).execute()
    return {**row, "summary": describe(config)}


def deactivate(workflow_id: str, user_id: str) -> None:
    db = _db()
    # A workflow has one start, so at most one of these has a row for it.
    for table in ("schedules", "app_triggers"):
        db.table(table).delete().eq("workflow_id", workflow_id).eq("user_id", user_id).execute()
    db.table("workflows").update({"is_active": False}).eq("workflow_id", workflow_id).eq(
        "user_id", user_id
    ).execute()


# ----------------------------------------------------------------- Scheduler


def _load(workflow_id: str, user_id: str) -> dict[str, Any] | None:
    db = _db()
    wf = (
        db.table("workflows")
        .select("workflow_id,title,version,is_valid,is_active,edges")
        .eq("workflow_id", workflow_id)
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    if wf is None or not wf.data:
        return None
    nodes = db.table("nodes").select("*").eq("workflow_id", workflow_id).execute().data or []
    return {**wf.data, "nodes": nodes}


def tick(now: datetime | None = None, start_worker=None) -> int:
    """Queue a run for every schedule that is due. Returns how many were queued.

    start_worker(workflow_id) runs the queue; by default a background thread.
    """
    from app.services.engine import run_service

    now = now or datetime.now(UTC)
    start_worker = start_worker or _start_worker
    db = _db()
    due = (
        db.table("schedules")
        .select("workflow_id,user_id,timezone,next_run_at")
        .lte("next_run_at", now.isoformat())
        .execute()
    ).data or []
    queued = 0
    for sched in due:
        workflow_id, user_id = sched["workflow_id"], sched["user_id"]
        planned = sched["next_run_at"]
        workflow = _load(workflow_id, user_id)
        if not workflow or not workflow.get("is_active") or not workflow.get("is_valid"):
            # Deleted, switched off, or edited into something that can't run.
            deactivate(workflow_id, user_id)
            continue
        trigger = _trigger(workflow["nodes"])
        config = (trigger or {}).get("config") or {}
        try:
            nxt = next_run_after(config, sched.get("timezone"), now)
        except ScheduleError:
            deactivate(workflow_id, user_id)
            continue
        # Move the schedule on first, so a crash below never runs it twice.
        db.table("schedules").update(
            {"next_run_at": nxt.isoformat(), "last_run_at": now.isoformat()}
        ).eq("workflow_id", workflow_id).execute()
        try:
            run_service.start_run(
                workflow,
                user_id,
                trigger_type="schedule",
                trigger_data={"scheduled_for": planned},
            )
        except run_service.DailyLimitReached:
            log.info("Schedule %s skipped: daily limit reached", workflow_id)
            continue
        queued += 1
        start_worker(workflow_id)
    return queued


def _start_worker(workflow_id: str) -> None:
    from app.services.engine import run_service

    threading.Thread(target=run_service.process_queue, args=(workflow_id,), daemon=True).start()


# ----------------------------------------------------------------- Daily sign-in check
# Google ends a test user's sign-in after 7 days. Once a day the scheduler asks every
# saved sign-in whether it still works (connections.check_everyone), so an ended one
# shows "Reconnect" on Connected apps before a run fails. The first check is a few
# minutes after start-up, so restarting the backend doesn't set off a burst of calls.

SIGN_IN_CHECK_EVERY = timedelta(hours=24)
SIGN_IN_CHECK_FIRST_AFTER = timedelta(minutes=10)
_next_sign_in_check: datetime | None = None


def check_sign_ins_if_due(now: datetime, start=None) -> bool:
    """Starts the daily sign-in check when it is due. Returns whether it started.
    start(job) runs it; by default in its own thread, so a slow app never holds up schedules."""
    global _next_sign_in_check
    if _next_sign_in_check is None:
        _next_sign_in_check = now + SIGN_IN_CHECK_FIRST_AFTER
    if now < _next_sign_in_check:
        return False
    _next_sign_in_check = now + SIGN_IN_CHECK_EVERY
    (start or _in_background)(_check_sign_ins)
    return True


def _check_sign_ins() -> None:
    try:
        from app.services.connectors import connections

        counts = connections.check_everyone()
        log.info("Daily sign-in check: %s", counts)
    except Exception:  # an app being down must never stop the scheduler
        log.exception("Daily sign-in check failed")


def _in_background(job) -> None:
    threading.Thread(target=job, name="droplet-sign-in-check", daemon=True).start()


_stop = threading.Event()


def start_scheduler() -> None:
    """Start the background thread that runs due schedules. Safe to call once at start-up."""
    if not settings.SCHEDULER_ENABLED:
        return

    def loop():
        while not _stop.wait(settings.SCHEDULER_TICK_SECONDS):
            try:
                tick()
            except Exception:  # keep the clock going whatever happens
                log.exception("Scheduler tick failed")
            try:
                check_sign_ins_if_due(datetime.now(UTC))
            except Exception:
                log.exception("Starting the daily sign-in check failed")

    threading.Thread(target=loop, name="droplet-scheduler", daemon=True).start()


def stop_scheduler() -> None:
    _stop.set()