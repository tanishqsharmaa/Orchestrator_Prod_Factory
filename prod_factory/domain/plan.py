"""Pydantic domain models for the Architecture Plan produced by the Planner."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field

from prod_factory.domain.enums import AgentRole, TaskType


class TaskSpec(BaseModel):
    """One task node in the plan as returned by the Planner agent (GLM-5.1).

    Task IDs are **not** assigned by the model — they are assigned by the
    orchestrator after validating the plan to guarantee uniqueness.
    """

    name: str
    description: str
    type: TaskType
    agent_role: AgentRole
    dependencies: list[str] = Field(default_factory=list)  # upstream task names
    complexity: Literal["S", "M", "L", "XL"]
    output_filename: str  # e.g. "api/auth.py"


class ArchitecturePlan(BaseModel):
    """Full plan returned by GLM-5.1. Validated against this schema.

    The complete JSON schema for this model is injected into every Planner
    system prompt so the model knows exactly what structure to return.
    """

    project_name: str
    summary: str
    tech_stack: dict[str, str] = Field(
        default_factory=dict,
        description='e.g. {"language": "python", "framework": "fastapi"}',
    )
    tasks: list[TaskSpec]


class PlanResult(BaseModel):
    """Return value of :meth:`OrchestratorEngine.run_plan`."""

    project_name: str
    plan: ArchitecturePlan
    task_count: int
    approved: bool


class GenerateResult(BaseModel):
    """Return value of :meth:`OrchestratorEngine.run_generate`."""

    project_name: str
    total_tasks: int
    completed: int
    failed: int
    skipped: int
    duration_seconds: float


class DAGResult(BaseModel):
    """Internal result returned by :meth:`DAGScheduler.run`.

    Not exposed to the CLI.
    """

    total_tasks: int
    completed: int
    failed: int
    skipped: int
    has_failures: bool
    duration_seconds: float


class AssembleResult(BaseModel):
    """Return value of :meth:`OrchestratorEngine.run_assemble`."""

    model_config = {"arbitrary_types_allowed": True}

    project_name: str
    output_dir: str  # Path serialised as str for JSON compatibility
    modules_assembled: int
    has_readme: bool
    has_skipped_dependencies: bool
    """True when any task in the project is FAILED or SKIPPED."""
    manifest_path: str  # Path serialised as str for JSON compatibility

    # internal IDs for cross-referencing in tests
    assembled_task_ids: list[uuid.UUID] = Field(default_factory=list)

