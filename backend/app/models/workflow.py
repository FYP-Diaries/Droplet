from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class PositionSchema(BaseModel):
    x: float = 0.0
    y: float = 0.0


class NodeSchema(BaseModel):
    node_id: str = Field(min_length=1)
    node_type: Literal["trigger", "action", "ai_agent", "condition", "loop"]
    provider: str | None = None
    action_name: str | None = None
    connection_id: str | None = None  # empty = use the default account
    position: PositionSchema = Field(default_factory=PositionSchema)
    config: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = False


class EdgeSchema(BaseModel):
    id: str
    source: str
    target: str
    # Which output the wire leaves from: main, true, false, each, done
    sourceHandle: str | None = "main"
    targetHandle: str | None = None


class WorkflowCreate(BaseModel):
    title: str = "Untitled automation"
    description: str | None = None
    source_template_id: str | None = None
    nodes: list[NodeSchema] = Field(default_factory=list)
    edges: list[EdgeSchema] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    """Save from the canvas. The graph (nodes + edges) is always saved as a
    whole, in one step, so both must be sent together."""

    title: str | None = None
    description: str | None = None
    is_active: bool | None = None
    nodes: list[NodeSchema] | None = None
    edges: list[EdgeSchema] | None = None

    @model_validator(mode="after")
    def graph_sent_whole(self):
        if (self.nodes is None) != (self.edges is None):
            raise ValueError("Send nodes and edges together.")
        return self