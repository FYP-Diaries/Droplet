"""The shape of a run record (execution_logs table, Baseline 2.6).

runner.execute() returns a RunOutcome; run_service checks it against this
model before writing it, so a bug in the engine can't store a malformed run.
Run history screens read the same columns straight from Supabase.
"""

from typing import Any, Literal

from pydantic import BaseModel

RunStatus = Literal["queued", "running", "success", "failed", "cancelled", "timed_out"]
StepStatus = Literal["success", "failed", "skipped"]


class NodeResult(BaseModel):
    node_id: str
    status: StepStatus
    attempts: int = 0
    duration_ms: int = 0
    input: Any = None
    output: Any = None
    error_category: str | None = None
    message: str | None = None


class RunOutcome(BaseModel):
    """What the engine writes when a run finishes."""

    status: RunStatus
    error_category: str | None = None
    error_summary: str | None = None
    started_at: str
    finished_at: str
    duration_ms: int
    node_results: list[NodeResult]
    # AI Agent calls this run made; they count toward the daily allowance (D-15).
    ai_calls: int = 0


class ExecutionLog(RunOutcome):
    """A full row, as Run history reads it."""

    log_id: str
    workflow_id: str | None = None  # None once the workflow is deleted with "keep history"
    workflow_title: str = ""
    user_id: str
    trigger_type: str = "manual"  # manual, schedule or event: what started the run
    trigger_label: str | None = None  # the same in words: "Every day at 09:00", "New row (Google Sheets)"
    trigger_data: dict[str, Any] = {}
    trigger_node_id: str | None = None
    graph_snapshot: dict[str, Any] = {}
    queued_at: str