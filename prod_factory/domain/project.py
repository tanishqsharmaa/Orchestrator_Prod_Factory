"""Pydantic domain models for Project entities."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from prod_factory.domain.enums import ProjectState


class Project(BaseModel):
    """Domain representation of a prod-factory project.

    This model maps 1-to-1 to the ``projects`` table in SQLite.
    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    name: str
    brief_text: str
    brief_file_path: str | None = None
    language: str | None = None
    framework: str | None = None
    brief_quality_flags: dict[str, Any] = Field(default_factory=dict)
    architecture_plan: dict[str, Any] | None = None
    state: ProjectState = ProjectState.CREATED
    workspace_path: str = ""
    output_location: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ProjectSummary(BaseModel):
    """Lightweight project summary returned by list and status commands."""

    id: uuid.UUID
    name: str
    state: ProjectState
    created_at: datetime
    task_total: int = 0
    task_completed: int = 0
    task_failed: int = 0


class ProjectStatus(BaseModel):
    """Full project status including all task summaries."""

    project: ProjectSummary
    tasks: list[Any] = Field(default_factory=list)  # list[TaskSummary] — forward ref


class BriefQualityFlags(BaseModel):
    """Structured result of the brief validation heuristic.

    Stored as JSON in ``projects.brief_quality_flags``.
    Serialise with ``.model_dump()``; deserialise with
    ``BriefQualityFlags.model_validate(json.loads(raw_json))``.
    """

    min_length_passed: bool
    intent_keyword_found: bool
    matched_keyword: str | None
    char_count: int
    warnings: list[str] = Field(default_factory=list)
