"""SQLAlchemy ORM model for the ``projects`` table."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, VARCHAR, DateTime, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from prod_factory.persistence.database import Base


class ProjectORM(Base):
    """ORM representation of the ``projects`` table.

    Maps to the domain model :class:`~prod_factory.domain.project.Project`.
    All state transitions must go through
    :class:`~prod_factory.orchestrator.state_machine.ProjectStateMachine` —
    never mutate ``state`` directly on this ORM object outside a repository
    method.
    """

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(VARCHAR(36), primary_key=True)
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

    __table_args__ = (
        Index("ix_projects_name", "name", unique=True),
        Index("ix_projects_state", "state"),
    )

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return f"<ProjectORM id={self.id!r} name={self.name!r} state={self.state!r}>"
