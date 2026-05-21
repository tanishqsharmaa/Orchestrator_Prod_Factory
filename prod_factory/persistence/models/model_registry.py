"""SQLAlchemy ORM model for the ``model_registry`` table."""

from __future__ import annotations

from sqlalchemy import JSON, VARCHAR, Boolean, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from prod_factory.persistence.database import Base


class ModelRegistryORM(Base):
    """ORM representation of the ``model_registry`` table.

    Populated at startup by
    :meth:`~prod_factory.gateway.models.ModelRegistry.seed_defaults` using
    ``INSERT OR IGNORE`` semantics so seeding is idempotent on every run.

    ``context_window_tokens`` is read by
    :class:`~prod_factory.agents.context.ContextAssembler` to compute the
    character budget for each task's prompt.

    Cost fields are stored as ``DECIMAL(10,4)`` (via SQLAlchemy
    :class:`~sqlalchemy.Numeric`) for precise accounting, but are informational
    only in v1 — the orchestrator does not gate on cost.
    """

    __tablename__ = "model_registry"

    model_id: Mapped[str] = mapped_column(VARCHAR(128), primary_key=True)
    display_name: Mapped[str] = mapped_column(VARCHAR(256), nullable=False)
    provider: Mapped[str] = mapped_column(
        VARCHAR(64), nullable=False, default="together_ai"
    )
    context_window_tokens: Mapped[int] = mapped_column(nullable=False)
    input_cost_per_1k: Mapped[float] = mapped_column(
        Numeric(10, 4), nullable=False
    )
    output_cost_per_1k: Mapped[float] = mapped_column(
        Numeric(10, 4), nullable=False
    )
    supported_task_types: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return (
            f"<ModelRegistryORM model_id={self.model_id!r}"
            f" ctx={self.context_window_tokens}>"
        )

    @property
    def char_budget(self) -> int:
        """Character budget for context assembly.

        Computed as ``(context_window_tokens - 4096) × 4``.
        The 4,096-token reserve guarantees headroom for the model's response.
        """
        return (self.context_window_tokens - 4096) * 4
