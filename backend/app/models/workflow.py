from typing import Any, Literal
from pydantic import BaseModel, Field


class PositionSchema(BaseModel):
    x: float = 0.0
    y: float = 0.0


class NodeSchema(BaseModel):
    node_id: str
    node_type: Literal["trigger", "action", "ai_agent", "condition", "loop"]
    provider: str | None = None
    action_name: str | None = None
    position: PositionSchema = Field(default_factory=PositionSchema)
    config: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = False


class EdgeSchema(BaseModel):
    id: str
    source: str
    target: str
    sourceHandle: str | None = None
    targetHandle: str | None = None


class WorkflowCreate(BaseModel):
    title: str = "Untitled Automation"
    description: str | None = None
    nodes: list[NodeSchema] = Field(default_factory=list)
    edges: list[EdgeSchema] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    is_active: bool | None = None
    nodes: list[NodeSchema] | None = None
    edges: list[EdgeSchema] | None = None