"""SQLAlchemy ORM model for the ``projects`` table."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, VARCHAR, DateTime, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from prod_factory.persistence.database import Base

if TYPE_CHECKING:
    from prod_factory.persistence.models.task import TaskORM


class ProjectORM(Base):
    """ORM representation of the ``projects`` table.

    Maps to the domain model :class:`~prod_factory.domain.project.Project`.

    Design notes:
        - Primary key is UUID stored as ``VARCHAR(36)`` for SQLite/PostgreSQL
          portability. UUID generation happens in Python, not the DB, so it
          is visible before the first ``flush()``.
        - ``name`` has both a ``UniqueConstraint`` (DB-level enforcement) and
          a dedicated index (``ix_projects_name``) for fast lookups. The index
          is created explicitly rather than relying on the constraint's implicit
          index so that the index name is predictable.
        - State transitions must go through
          :class:`~prod_factory.orchestrator.state_machine.ProjectStateMachine`.
          Never mutate ``state`` directly on this ORM object outside a
          repository method.
        - ``tasks`` uses ``lazy="selectin"`` so awaiting a project query
          automatically loads its tasks in a single follow-up SELECT rather
          than triggering N+1 lazy loads.
    """

    __tablename__ = "projects"

    # ── Columns ───────────────────────────────────────────────────────────────

    id: Mapped[str] = mapped_column(
        VARCHAR(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    name: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    brief_text: Mapped[str] = mapped_column(Text, nullable=False)
    brief_file_path: Mapped[str | None] = mapped_column(VARCHAR(1024), nullable=True)
    language: Mapped[str | None] = mapped_column(VARCHAR(64), nullable=True)
    framework: Mapped[str | None] = mapped_column(VARCHAR(64), nullable=True)
    brief_quality_flags: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    architecture_plan: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    state: Mapped[str] = mapped_column(
        VARCHAR(32), nullable=False, default="CREATED"
    )
    workspace_path: Mapped[str] = mapped_column(
        VARCHAR(1024), nullable=False, default=""
    )
    output_location: Mapped[str | None] = mapped_column(VARCHAR(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # ── Relationships ─────────────────────────────────────────────────────────

    tasks: Mapped[list[TaskORM]] = relationship(
        "TaskORM",
        back_populates="project",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="TaskORM.created_at",
    )

    # ── Constraints & Indexes ─────────────────────────────────────────────────

    __table_args__ = (
        # DB-level UNIQUE constraint on name — raises IntegrityError on duplicate.
        # ProjectRepository.create() catches this and raises ProjectAlreadyExistsError.
        UniqueConstraint("name", name="uq_projects_name"),
    )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return f"<ProjectORM id={self.id!r} name={self.name!r} state={self.state!r}>"
