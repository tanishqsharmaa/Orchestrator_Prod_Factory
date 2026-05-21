"""Pydantic domain models for Project entities."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

from prod_factory.domain.enums import ProjectState

if TYPE_CHECKING:
    pass


class BriefQualityFlags(BaseModel):
    """Structured result of the brief validation heuristic (F-1.2).

    Stored as JSON in ``projects.brief_quality_flags``.
    Serialise with ``.model_dump()``; deserialise with
    ``BriefQualityFlags.model_validate(json.loads(raw_json))``.
    """

    min_length_passed: bool
    """True if brief >= 50 characters."""

    intent_keyword_found: bool
    """True if at least one intent keyword was matched."""

    matched_keyword: str | None
    """The keyword that triggered the pass, or None if none matched."""

    char_count: int
    """Raw character count of the brief text."""

    warnings: list[str] = Field(default_factory=list)
    """Human-readable warnings displayed at init time."""


class Project(BaseModel):
    """Domain representation of a prod-factory project.

    This model maps 1-to-1 to the ``projects`` table in SQLite.
    All fields use Python-native types; the ORM layer handles
    SQLite serialisation (UUID↔VARCHAR, dict↔JSON, Path↔VARCHAR).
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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    def workspace(self) -> Path:
        """Return ``workspace_path`` as a :class:`pathlib.Path`."""
        return Path(self.workspace_path)


class ProjectSummary(BaseModel):
    """Lightweight project summary returned by ``list`` and ``status`` commands."""

    id: uuid.UUID
    name: str
    state: ProjectState
    created_at: datetime
    task_total: int = 0
    task_completed: int = 0
    task_failed: int = 0


class ProjectStatus(BaseModel):
    """Full project status including all task summaries.

    ``tasks`` is typed as ``list[TaskSummary]`` at runtime but declared as
    ``list[Any]`` here to avoid a circular import between ``domain.project``
    and ``domain.task``.  Callers should treat the list as ``list[TaskSummary]``.
    """

    project: ProjectSummary
    tasks: list[Any] = Field(default_factory=list)  # list[TaskSummary]
