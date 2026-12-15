"""Workflow routes (Modules I and VII).

Every route needs a logged-in user (``get_current_user``) and talks to
the database *as that user* (``user_db``), so Row Level Security in
Supabase guarantees nobody can read or change another user's workflows.
Queries also filter by ``user_id`` as a second line of defence.

Saving goes through the ``save_workflow`` database function, which writes
the workflow, its nodes and its wires in one transaction and resets
is_valid / is_active when anything but node positions changed.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from postgrest import SyncPostgrestClient
from postgrest.exceptions import APIError

from app.core.database import supabase, user_db
from app.core.security import CurrentUser, get_current_user
from app.models.workflow import WorkflowCreate, WorkflowUpdate

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])

NOT_FOUND = "We couldn't find that workflow."
LIST_COLUMNS = (
    "workflow_id,title,description,is_valid,is_active,version,"
    "source_template_id,created_at,updated_at"
)


def _graph_payload(nodes, edges) -> dict:
    return {
        "p_nodes": [n.model_dump(mode="json") for n in nodes],
        "p_edges": [e.model_dump(mode="json") for e in edges],
    }


def _rpc(db: SyncPostgrestClient, fn: str, params: dict):
    try:
        return db.rpc(fn, params).execute().data
    except APIError as exc:
        if exc.code == "P0002" or "workflow_not_found" in (exc.message or ""):
            raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND) from None
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "We couldn't save this workflow. Please check its steps and try again.",
        ) from None


@router.get("")
def list_workflows(
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    res = (
        db.table("workflows")
        .select(LIST_COLUMNS)
        .eq("user_id", user.user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    workflows = res.data or []
    if not workflows:
        return workflows
    # Which apps each workflow uses, so the workflows home can show their logos.
    steps = (
        db.table("nodes")
        .select("workflow_id,provider")
        .in_("workflow_id", [w["workflow_id"] for w in workflows])
        .execute()
    ).data or []
    apps: dict[str, set[str]] = {}
    for step in steps:
        if step.get("provider"):
            apps.setdefault(step["workflow_id"], set()).add(step["provider"])
    for w in workflows:
        w["apps"] = sorted(apps.get(w["workflow_id"], set()))
    return workflows


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str, db: SyncPostgrestClient = Depends(user_db)):
    data = _rpc(db, "load_workflow", {"p_workflow_id": workflow_id})
    if not data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workflow(payload: WorkflowCreate, db: SyncPostgrestClient = Depends(user_db)):
    return _rpc(
        db,
        "save_workflow",
        {
            "p_workflow_id": None,
            "p_title": payload.title,
            "p_description": payload.description,
            "p_source_template_id": payload.source_template_id,
            **_graph_payload(payload.nodes, payload.edges),
        },
    )


@router.put("/{workflow_id}")
def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    current = get_workflow(workflow_id, db)

    if payload.nodes is not None:
        current = _rpc(
            db,
            "save_workflow",
            {
                "p_workflow_id": workflow_id,
                "p_title": payload.title if payload.title is not None else current["title"],
                "p_description": (
                    payload.description
                    if payload.description is not None
                    else current["description"]
                ),
                **_graph_payload(payload.nodes, payload.edges),
            },
        )
    elif payload.title is not None or payload.description is not None:
        updates = {
            k: v
            for k, v in {"title": payload.title, "description": payload.description}.items()
            if v is not None
        }
        db.table("workflows").update(updates).eq("workflow_id", workflow_id).eq(
            "user_id", user.user_id
        ).execute()
        current = get_workflow(workflow_id, db)

    if payload.is_active is not None and payload.is_active != current["is_active"]:
        if payload.is_active and not current["is_valid"]:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Fix the problems in this workflow before switching it on.",
            )
        db.table("workflows").update({"is_active": payload.is_active}).eq(
            "workflow_id", workflow_id
        ).eq("user_id", user.user_id).execute()
        current = get_workflow(workflow_id, db)

    return current


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    workflow_id: str,
    keep_history: bool = Query(True, description="Keep this workflow's run history"),
    user: CurrentUser = Depends(get_current_user),
    db: SyncPostgrestClient = Depends(user_db),
):
    get_workflow(workflow_id, db)  # 404 if it isn't the user's
    if not keep_history:
        # Run logs are written only by the backend, so the service client
        # deletes them, filtered to this user.
        supabase.table("execution_logs").delete().eq("workflow_id", workflow_id).eq(
            "user_id", user.user_id
        ).execute()
    db.table("workflows").delete().eq("workflow_id", workflow_id).eq(
        "user_id", user.user_id
    ).execute()
    return Response(status_code=status.HTTP_204_NO_CONTENT)