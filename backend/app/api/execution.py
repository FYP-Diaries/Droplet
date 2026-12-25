"""Validate and run workflows (Module III).

POST /api/workflows/{id}/validate  check the Baseline 2.4 rules, store the result
POST /api/workflows/{id}/run       validate, check the daily limit, queue a manual run
POST /api/workflows/{id}/activate  switch on a workflow that starts on a schedule or from an app (DFR-012)
POST /api/workflows/{id}/deactivate  switch it off (DFR-013)
GET  /api/limits                   every limit the front end shows, from core/config.py

A run executes on the server in the background; the response returns at
once with the run's log_id. Run history screens read execution_logs.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from postgrest import SyncPostgrestClient

from app.api.workflows import get_workflow
from app.core.config import settings
from app.core.database import user_db
from app.core.security import CurrentUser, get_current_user
from app.services.engine import app_triggers, run_service, schedules
from app.services.engine.actions import default_account_check
from app.services.engine.validation import validate_workflow

router = APIRouter(prefix="/api/workflows", tags=["Execution"])
limits_router = APIRouter(prefix="/api", tags=["Execution"])


@limits_router.get("/limits")
def limits():
    return settings.limits()


def _validate_and_store(workflow: dict, user_id: str, db: SyncPostgrestClient) -> dict:
    result = validate_workflow(
        workflow["nodes"], workflow.get("edges") or [], account_ready=default_account_check(user_id)
    )
    wf_update = {"is_valid": result["is_valid"]}
    if not result["is_valid"]:
        wf_update["is_active"] = False
    # Only store the result if nobody saved a newer version meanwhile.
    db.table("workflows").update(wf_update).eq("workflow_id", workflow["workflow_id"]).eq(
        "user_id", user_id
    ).eq("version", workflow["version"]).execute()
    for node in workflow["nodes"]:
        ok = result["node_validity"].get(node["node_id"], False)
        if node.get("is_valid") != ok:
            db.table("nodes").update({"is_valid": ok}).eq(
                "workflow_id", workflow["workflow_id"]
            ).eq("node_id", node["node_id"]).execute()
    return result


@router.post("/{workflow_id}/validate")
def validate(
    workflow_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    workflow = get_workflow(workflow_id, db)
    return _validate_and_store(workflow, user.user_id, db)


@router.post("/{workflow_id}/run", status_code=status.HTTP_202_ACCEPTED)
def run(
    workflow_id: str,
    background: BackgroundTasks,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    workflow = get_workflow(workflow_id, db)
    result = _validate_and_store(workflow, user.user_id, db)
    if not result["is_valid"]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "message": "Fix the problems listed below before running.",
                "problems": result["problems"],
            },
        )
    if app_triggers.trigger_of(workflow["nodes"]):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This workflow starts by itself when something new happens in the app. "
            "Press Activate to switch it on.",
        )
    try:
        log = run_service.start_run(workflow, user.user_id)
    except run_service.DailyLimitReached:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You've used all {settings.DAILY_RUN_LIMIT} runs and AI calls for today. "
            "They reset at midnight.",
        ) from None
    background.add_task(run_service.process_queue, workflow_id)
    return {"log_id": log["log_id"], "status": log["status"], "warnings": result["problems"]}

@router.post("/{workflow_id}/activate")
def activate(
    workflow_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    workflow = get_workflow(workflow_id, db)
    result = _validate_and_store(workflow, user.user_id, db)
    workflow["is_valid"] = result["is_valid"]
    try:
        if app_triggers.trigger_of(workflow["nodes"]):
            started = app_triggers.activate(workflow, user.user_id)
        else:
            app_triggers.forget(workflow_id, user.user_id)  # it may have had an app start before
            started = schedules.activate(
                workflow, user.user_id, run_service.user_timezone(user.user_id)
            )
    except schedules.ScheduleError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, exc.message) from None
    return {"is_active": True, "next_run_at": started["next_run_at"], "summary": started["summary"]}


@router.post("/{workflow_id}/deactivate")
def deactivate(
    workflow_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    get_workflow(workflow_id, db)  # 404 unless it is this user's workflow
    schedules.deactivate(workflow_id, user.user_id)
    return {"is_active": False}
