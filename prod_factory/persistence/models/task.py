"""SQLAlchemy ORM model for the ``tasks`` and ``task_dependencies`` tables."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, VARCHAR, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from prod_factory.persistence.database import Base

if TYPE_CHECKING:
    from prod_factory.persistence.models.project import ProjectORM


class TaskORM(Base):
    """ORM representation of the ``tasks`` table.

    Maps to the domain model :class:`~prod_factory.domain.task.Task`.

    Counter semantics:
        - ``retry_count`` — gateway/model retries only (max 9 = 3 per tier × 3 tiers).
          Incremented by :class:`~prod_factory.orchestrator.retry.RetryController`.
        - ``revision_count`` — verification-driven revisions only (max 2).
          Incremented by :class:`~prod_factory.orchestrator.engine.OrchestratorEngine`
          when :meth:`~prod_factory.agents.harness.AgentHarness.run_revision` is called.
          These two counters are completely independent.

    Output content rules (C-5):
        - ``output_content`` starts as ``None``.
        - Set to initial model output on the first generation attempt.
        - Overwritten **only** when a revision passes verification.
        - Never changed on a failed revision attempt.

    Dependency tracking:
        - ``dependency_ids`` is a property (not a column) that queries the
          ``task_dependencies`` join table.  Repositories use
          ``TaskDependencyORM`` directly for bulk inserts/reads to avoid the
          overhead of loading full ``TaskORM`` objects for dependency checks.
    """

    __tablename__ = "tasks"

    # ── Columns ───────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        VARCHAR(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    project_id: Mapped[str] = mapped_column(
        VARCHAR(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(VARCHAR(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    agent_role: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    assigned_model: Mapped[str] = mapped_column(VARCHAR(128), nullable=False)
    current_model_tier: Mapped[str] = mapped_column(
        VARCHAR(16), nullable=False, default="PRIMARY"
    )
    state: Mapped[str] = mapped_column(VARCHAR(16), nullable=False, default="PENDING")
    retry_count: Mapped[int] = mapped_column(nullable=False, default=0)
    revision_count: Mapped[int] = mapped_column(nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(nullable=False, default=9)
    max_revisions: Mapped[int] = mapped_column(nullable=False, default=2)
    output_path: Mapped[str | None] = mapped_column(VARCHAR(1024), nullable=True)
    output_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        VARCHAR(16), nullable=False, default="PENDING"
    )
    verification_errors: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, default=list
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    project: Mapped[ProjectORM] = relationship(
        "ProjectORM",
        back_populates="tasks",
        lazy="joined",
    )
    """Parent project.  Loaded via JOIN so no extra query is needed when
    a task is fetched by its project's context."""

    # ── Constraints & Indexes ─────────────────────────────────────────────────

    __table_args__ = (
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_state", "state"),
        # Composite index for the common query: all tasks for a project in a
        # given state (e.g. get all PENDING tasks for project X).
        Index("ix_tasks_project_state", "project_id", "state"),
    )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return f"<TaskORM id={self.id!r} name={self.name!r} state={self.state!r}>"


class TaskDependencyORM(Base):
    """ORM representation of the ``task_dependencies`` join table.

    Stores directed edges in the task dependency graph.  An entry
    ``(task_id=A, depends_on_task_id=B)`` means task A requires task B to be
    in state ``COMPLETED`` (or ``SKIPPED``) before it can be dispatched.

    Design notes:
        - Both columns carry ``CASCADE`` deletes so that removing a task
          automatically cleans up all of its dependency edges.
        - This table is queried directly by ``TaskRepository`` using raw
          ``SELECT`` statements rather than ORM relationship loading to keep
          batch reads efficient.  The ORM class exists primarily so Alembic
          can manage the table via ``Base.metadata``.
    """

    __tablename__ = "task_dependencies"

    task_id: Mapped[str] = mapped_column(
        VARCHAR(36),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        primary_key=True,
    )
    depends_on_task_id: Mapped[str] = mapped_column(
        VARCHAR(36),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        primary_key=True,
    )

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return (
            f"<TaskDependencyORM {self.task_id!r} → {self.depends_on_task_id!r}>"
        )
