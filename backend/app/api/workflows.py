from fastapi import APIRouter, HTTPException
from app.core.config import settings
from app.core.database import supabase
from app.models.workflow import WorkflowCreate, WorkflowUpdate

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])


@router.get("")
def list_workflows():
    res = (
        supabase.table("workflows")
        .select("*")
        .eq("user_id", settings.DEMO_USER_ID)
        .order("updated_at", desc=True)
        .execute()
    )
    return res.data


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str):
    wf_res = (
        supabase.table("workflows")
        .select("*")
        .eq("workflow_id", workflow_id)
        .eq("user_id", settings.DEMO_USER_ID)
        .single()
        .execute()
    )
    if not wf_res.data:
        raise HTTPException(status_code=404, detail="Workflow not found")

    nodes_res = (
        supabase.table("nodes")
        .select("*")
        .eq("workflow_id", workflow_id)
        .execute()
    )
    return {**wf_res.data, "nodes": nodes_res.data}


@router.post("")
def create_or_save_workflow(payload: WorkflowCreate):
    wf_res = (
        supabase.table("workflows")
        .insert(
            {
                "user_id": settings.DEMO_USER_ID,
                "title": payload.title,
                "description": payload.description,
                "edges": [edge.model_dump() for edge in payload.edges],
            }
        )
        .execute()
    )
    workflow = wf_res.data[0]
    workflow_id = workflow["workflow_id"]

    if payload.nodes:
        node_rows = [
            {
                "workflow_id": workflow_id,
                **node.model_dump(),
            }
            for node in payload.nodes
        ]
        supabase.table("nodes").insert(node_rows).execute()

    return {**workflow, "nodes": [n.model_dump() for n in payload.nodes]}


@router.put("/{workflow_id}")
def update_workflow(workflow_id: str, payload: WorkflowUpdate):
    updates = {}
    if payload.title is not None:
        updates["title"] = payload.title
    if payload.description is not None:
        updates["description"] = payload.description
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    if payload.edges is not None:
        updates["edges"] = [edge.model_dump() for edge in payload.edges]

    if updates:
        supabase.table("workflows").update(updates).eq("workflow_id", workflow_id).execute()

    if payload.nodes is not None:
        supabase.table("nodes").delete().eq("workflow_id", workflow_id).execute()
        if payload.nodes:
            node_rows = [
                {"workflow_id": workflow_id, **node.model_dump()}
                for node in payload.nodes
            ]
            supabase.table("nodes").insert(node_rows).execute()

    return get_workflow(workflow_id)