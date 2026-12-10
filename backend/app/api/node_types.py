from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.node_catalogue import (
    ALL_NODE_TYPES,
    CONDITION_OPERATORS,
    MAX_CONDITION_RULES,
    MAX_LOOP_ITEMS,
    NODE_TYPES_BY_ID,
    UNARY_OPERATORS,
)
from app.services.node_config import validate_config

router = APIRouter(prefix="/api/node-types", tags=["Node types"])


@router.get("")
def list_node_types():
    """Everything the palette and the form drawer need, in one call."""
    return {
        "node_types": [d.model_dump() for d in ALL_NODE_TYPES],
        "condition_operators": {k: [o.model_dump() for o in v] for k, v in CONDITION_OPERATORS.items()},
        "operators_without_value": sorted(UNARY_OPERATORS),
        "limits": {"condition_rules": MAX_CONDITION_RULES, "loop_items": MAX_LOOP_ITEMS},
    }


class ConfigCheck(BaseModel):
    config: dict[str, Any] = {}
    # node_id -> output keys of the nodes before this one; omit to skip the chip check
    upstream: dict[str, list[str]] | None = None


@router.post("/{type_id}/validate")
def validate_node_config(type_id: str, payload: ConfigCheck):
    """Check form values the same way workflow validation will."""
    defn = NODE_TYPES_BY_ID.get(type_id)
    if defn is None:
        raise HTTPException(status_code=404, detail="Unknown node type")
    upstream = None if payload.upstream is None else {k: set(v) for k, v in payload.upstream.items()}
    errors = validate_config(defn, payload.config, upstream)
    return {"is_valid": not errors, "errors": errors}