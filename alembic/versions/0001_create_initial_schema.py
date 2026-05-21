"""Create initial schema.

Revision ID: 0001
Revises: (none — first migration)
Create Date: 2026-05-21

Tables created:
    projects         — Project records and their state
    tasks            — Task records within a project's execution plan
    task_dependencies — Many-to-many dependency edges between tasks
    model_registry   — Static registry of Together AI model metadata

All text primary keys that represent UUIDs are stored as VARCHAR(36) for
cross-platform SQLite/PostgreSQL compatibility.  JSON columns are TEXT in
SQLite (SQLAlchemy's JSON type degrades gracefully).
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    """Create all four tables."""
    # ── projects ──────────────────────────────────────────────────────────────
    op.create_table(
        "projects",
        sa.Column("id", sa.VARCHAR(36), primary_key=True, nullable=False),
        sa.Column("name", sa.VARCHAR(64), nullable=False),
        sa.Column("brief_text", sa.Text, nullable=False),
        sa.Column("brief_file_path", sa.VARCHAR(1024), nullable=True),
        sa.Column("language", sa.VARCHAR(64), nullable=True),
        sa.Column("framework", sa.VARCHAR(64), nullable=True),
        sa.Column("brief_quality_flags", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("architecture_plan", sa.JSON, nullable=True),
        sa.Column(
            "state",
            sa.VARCHAR(32),
            nullable=False,
            server_default="CREATED",
        ),
        sa.Column("workspace_path", sa.VARCHAR(1024), nullable=False, server_default=""),
        sa.Column("output_location", sa.VARCHAR(1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime,
            nullable=False,
            server_default=sa.func.current_timestamp(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime,
            nullable=False,
            server_default=sa.func.current_timestamp(),
        ),
    )
    op.create_index("ix_projects_name", "projects", ["name"], unique=True)
    op.create_index("ix_projects_state", "projects", ["state"])

    # ── tasks ─────────────────────────────────────────────────────────────────
    op.create_table(
        "tasks",
        sa.Column("id", sa.VARCHAR(36), primary_key=True, nullable=False),
        sa.Column("project_id", sa.VARCHAR(36), nullable=False),
        sa.Column("name", sa.VARCHAR(256), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("type", sa.VARCHAR(64), nullable=False),
        sa.Column("agent_role", sa.VARCHAR(64), nullable=False),
        sa.Column("assigned_model", sa.VARCHAR(128), nullable=False),
        sa.Column(
            "current_model_tier",
            sa.VARCHAR(16),
            nullable=False,
            server_default="PRIMARY",
        ),
        sa.Column(
            "state",
            sa.VARCHAR(16),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revision_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer, nullable=False, server_default="9"),
        sa.Column("max_revisions", sa.Integer, nullable=False, server_default="2"),
        sa.Column("output_path", sa.VARCHAR(1024), nullable=True),
        sa.Column("output_content", sa.Text, nullable=True),
        sa.Column(
            "verification_status",
            sa.VARCHAR(16),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("verification_errors", sa.JSON, nullable=False, server_default="[]"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime, nullable=True),
        sa.Column("completed_at", sa.DateTime, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime,
            nullable=False,
            server_default=sa.func.current_timestamp(),
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name="fk_tasks_project_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_tasks_project_id", "tasks", ["project_id"])
    op.create_index("ix_tasks_state", "tasks", ["state"])

    # ── task_dependencies ─────────────────────────────────────────────────────
    op.create_table(
        "task_dependencies",
        sa.Column("task_id", sa.VARCHAR(36), nullable=False),
        sa.Column("depends_on_task_id", sa.VARCHAR(36), nullable=False),
        sa.PrimaryKeyConstraint("task_id", "depends_on_task_id"),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name="fk_dep_task_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["depends_on_task_id"],
            ["tasks.id"],
            name="fk_dep_depends_on_task_id",
            ondelete="CASCADE",
        ),
    )

    # ── model_registry ────────────────────────────────────────────────────────
    op.create_table(
        "model_registry",
        sa.Column("model_id", sa.VARCHAR(128), primary_key=True, nullable=False),
        sa.Column("display_name", sa.VARCHAR(256), nullable=False),
        sa.Column("provider", sa.VARCHAR(64), nullable=False, server_default="together_ai"),
        sa.Column("context_window_tokens", sa.Integer, nullable=False),
        sa.Column("input_cost_per_1k", sa.Numeric(10, 4), nullable=False),
        sa.Column("output_cost_per_1k", sa.Numeric(10, 4), nullable=False),
        sa.Column("supported_task_types", sa.JSON, nullable=False, server_default="[]"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )


def downgrade() -> None:
    """Drop all four tables in reverse dependency order."""
    op.drop_table("task_dependencies")
    op.drop_table("model_registry")
    op.drop_index("ix_tasks_state", "tasks")
    op.drop_index("ix_tasks_project_id", "tasks")
    op.drop_table("tasks")
    op.drop_index("ix_projects_state", "projects")
    op.drop_index("ix_projects_name", "projects")
    op.drop_table("projects")
