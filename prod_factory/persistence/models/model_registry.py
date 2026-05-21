"""SQLAlchemy ORM model for the ``model_registry`` table."""

from __future__ import annotations

from sqlalchemy import JSON, VARCHAR, Boolean, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from prod_factory.persistence.database import Base


class ModelRegistryORM(Base):
    """ORM representation of the ``model_registry`` table.

    Populated at startup by
    :meth:`~prod_factory.gateway.models.ModelRegistry.seed_defaults` using
    ``INSERT OR IGNORE`` semantics so seeding is idempotent on every process
    start.  Users never manage rows in this table directly.

    Key relationships:
        - ``tasks.assigned_model`` is a soft foreign key to ``model_id``
          (not enforced at DB level to allow the registry to be updated
          independently of the tasks table).

    Field notes:
        ``context_window_tokens`` is read by
        :class:`~prod_factory.agents.context.ContextAssembler` to compute the
        character budget for each task's prompt::

            char_budget = (context_window_tokens - 4_096) * 4

        The 4,096-token reserve guarantees headroom for the model's response.

        ``input_cost_per_1k`` and ``output_cost_per_1k`` are stored as
        ``DECIMAL(10, 4)`` for precise accounting but are informational only
        in v1 — the orchestrator does not gate execution on cost.

        ``supported_task_types`` is a JSON list of
        :class:`~prod_factory.domain.enums.TaskType` string values.  It is
        used by the model routing table to validate that a task type can be
        served by the assigned model.
    """

    __tablename__ = "model_registry"

    # ── Columns ───────────────────────────────────────────────────────────────

    model_id: Mapped[str] = mapped_column(
        VARCHAR(128),
        primary_key=True,
        comment="Together AI model slug, e.g. 'glm-5.1'",
    )
    display_name: Mapped[str] = mapped_column(
        VARCHAR(256),
        nullable=False,
        comment="Human-readable name for CLI output",
    )
    provider: Mapped[str] = mapped_column(
        VARCHAR(64),
        nullable=False,
        default="together_ai",
        comment="API provider identifier",
    )
    context_window_tokens: Mapped[int] = mapped_column(
        nullable=False,
        comment="Maximum tokens the model can process in one request",
    )
    input_cost_per_1k: Mapped[float] = mapped_column(
        Numeric(10, 4),
        nullable=False,
        comment="USD cost per 1,000 input tokens",
    )
    output_cost_per_1k: Mapped[float] = mapped_column(
        Numeric(10, 4),
        nullable=False,
        comment="USD cost per 1,000 output tokens",
    )
    supported_task_types: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        comment="List of TaskType enum values this model supports",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        comment="False = model disabled; excluded from routing",
    )

    # ── Helpers ───────────────────────────────────────────────────────────────

    @property
    def char_budget(self) -> int:
        """Character budget available for context assembly.

        Computed as ``(context_window_tokens - 4_096) × 4``.
        The 4,096-token reserve guarantees headroom for the model's response.

        Note: ``Qwen3-Coder-480B`` has a 32,768-token window, yielding a
        budget of ``(32_768 - 4_096) × 4 = 114_688`` chars — significantly
        smaller than the 128K-token models (≈ 495,616 chars).
        """
        return (self.context_window_tokens - 4_096) * 4

    def __repr__(self) -> str:
        """Return a concise string representation."""
        return (
            f"<ModelRegistryORM model_id={self.model_id!r}"
            f" ctx={self.context_window_tokens}>"
        )
