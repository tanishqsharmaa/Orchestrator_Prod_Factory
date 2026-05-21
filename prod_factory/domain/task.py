"""Pydantic domain models for Task entities."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Final

from pydantic import BaseModel, Field

from prod_factory.domain.enums import (
    AgentRole,
    ModelTier,
    TaskState,
    TaskType,
    VerificationStatus,
)

# ── Canonical TaskType → AgentRole mapping (C-2) ──────────────────────────────
# This is the SOLE authority for which AgentRole a task carries.
# OrchestratorEngine.import_plan() and run_plan() both overwrite each
# TaskSpec.agent_role using this table — the model's assignment is advisory only.

TASK_TYPE_TO_AGENT_ROLE: Final[dict[TaskType, AgentRole]] = {
    TaskType.PLANNING: AgentRole.PLANNER,
    TaskType.REQUIREMENTS_ANALYSIS: AgentRole.PLANNER,
    TaskType.SYSTEM_ARCHITECTURE: AgentRole.PLANNER,
    TaskType.UI_DESIGN: AgentRole.FRONTEND_DEV,
    TaskType.FRONTEND_CODEGEN: AgentRole.FRONTEND_DEV,
    TaskType.BACKEND_CODEGEN: AgentRole.BACKEND_DEV,
    TaskType.API_IMPL: AgentRole.BACKEND_DEV,
    TaskType.BUSINESS_LOGIC: AgentRole.BACKEND_DEV,
    TaskType.SCHEMA_DESIGN: AgentRole.BACKEND_DEV,
    TaskType.TEST_GENERATION: AgentRole.TESTER,
    TaskType.SECURITY_REVIEW: AgentRole.SECURITY_REVIEWER,
    TaskType.DEVOPS_SCRIPTS: AgentRole.DEVOPS_ENGINEER,
    TaskType.DOCUMENTATION: AgentRole.TECHNICAL_WRITER,
    TaskType.VERIFICATION_REVISION: AgentRole.REVISION_AGENT,
    TaskType.ASSEMBLY_README: AgentRole.ASSEMBLER,
}
# RAG_RETRIEVAL and LONG_CONTEXT are routing variants — they are not separate
# agent roles; they resolve to PLANNER for prompt purposes.
# They are excluded from this table so that any plan containing them at
# import time triggers PlanValidationError (the model should not generate them).


class Task(BaseModel):
    """Domain representation of a task within a project's execution plan.

    Maps 1-to-1 to the ``tasks`` table in SQLite.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    project_id: uuid.UUID
    name: str
    description: str
    type: TaskType
    agent_role: AgentRole
    assigned_model: str  # Together AI model slug (primary tier slug at plan time)
    current_model_tier: ModelTier = ModelTier.PRIMARY
    state: TaskState = TaskState.PENDING
    retry_count: int = 0
    revision_count: int = 0
    max_retries: int = 9   # 3 attempts × 3 tiers
    max_revisions: int = 2
    output_path: str | None = None
    output_content: str | None = None
    verification_status: VerificationStatus = VerificationStatus.PENDING
    verification_errors: list[Any] = Field(default_factory=list)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    # Dependencies stored as a list of task IDs (UUIDs)
    dependency_ids: list[uuid.UUID] = Field(default_factory=list)


class TaskSummary(BaseModel):
    """Lightweight task summary for CLI status display."""

    id: uuid.UUID
    name: str
    type: TaskType
    state: TaskState
    primary_model: str
    active_model: str
    current_model_tier: ModelTier
    retry_count: int
    verification_status: VerificationStatus
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None


class TaskOutput(BaseModel):
    """Structured output produced by a task's agent invocation."""

    task_id: uuid.UUID
    content: str
    output_path: str  # relative to workspace_path
    language: str | None  # "python" | "typescript" | None


class TaskResult(BaseModel):
    """Result returned by the dispatch function to the DAGScheduler."""

    task_id: uuid.UUID
    success: bool
    output: TaskOutput | None = None
    error_message: str | None = None
    retry_count: int
    model_used: str
    model_tier: ModelTier


class VerificationError(BaseModel):
    """A single lint or syntax error from the verification subsystem."""

    code: str          # e.g. "E501", "SyntaxError"
    message: str
    line: int | None = None
    col: int | None = None


class VerificationResult(BaseModel):
    """Aggregate result from a verification run on one task artifact."""

    passed: bool
    errors: list[VerificationError] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0
    skipped: bool = False  # True for non-code task types


class SubprocessResult(BaseModel):
    """Raw output from an asyncio subprocess invocation."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False
