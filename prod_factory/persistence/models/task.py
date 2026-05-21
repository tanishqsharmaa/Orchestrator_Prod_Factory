"""SQLAlchemy ORM model for the ``tasks`` and ``task_dependencies`` tables."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, VARCHAR, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from prod_factory.persistence.database import Base


class TaskORM(Base):
    """ORM representation of the ``tasks`` table.

    Maps to the domain model :class:`~prod_factory.domain.task.Task`.

    Counter semantics:
        - ``retry_count`` — gateway/model retries only (max 9 = 3 per tier × 3 tiers).
          Incremented by :class:`~prod_factory.orchestrator.retry.RetryController`.
        - ``revision_count`` — verification-driven revisions only (max 2).
          Incremented by :class:`~prod_factory.orchestrator.engine.OrchestratorEngine`
          when :meth:`~prod_factory.agents.harness.AgentHarness.run_revision` is called.
        These counters are completely independent.

    Output content rules (C-5):
        - ``output_content`` starts as ``None``.
        - Set to initial model output on first generation attempt.
        - Overwritten **only** when a revision passes verification.
        - Never changed on a failed revision attempt.
    """

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(VARCHAR(36), primary_key=True)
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

    __table_args__ = (
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_state", "state"),
    )

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return (
            f"<TaskORM id={self.id!r} name={self.name!r} state={self.state!r}>"
        )


class TaskDependencyORM(Base):
    """ORM representation of the ``task_dependencies`` join table.

    Stores directed edges in the task dependency graph.
    An entry ``(task_id=A, depends_on_task_id=B)`` means task A requires
    task B to be ``COMPLETED`` before it can be dispatched.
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
