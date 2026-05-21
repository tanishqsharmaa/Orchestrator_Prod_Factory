"""Add project name unique constraint and task composite index.

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-22

Changes:
    projects:
        - Replace ``ix_projects_name`` unique index with a proper
          ``UniqueConstraint`` (``uq_projects_name``).  The DB-level
          constraint gives a more informative ``IntegrityError`` that
          ``ProjectRepository.create()`` can reliably detect.
        - ``ix_projects_state`` is preserved (was created in 0001).

    tasks:
        - Add composite index ``ix_tasks_project_state`` on
          ``(project_id, state)`` for the common pattern
          "get all PENDING tasks for project X".
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    """Apply schema changes."""
    # SQLite batch mode rebuilds the projects table from scratch.
    # ``recreate="always"`` ensures the new UniqueConstraint is wired in.
    # We must NOT try to create ix_projects_state again — it already exists
    # from migration 0001 and will be preserved in the rebuilt table.
    with op.batch_alter_table("projects", schema=None, recreate="always") as batch_op:
        batch_op.drop_index("ix_projects_name")
        batch_op.create_unique_constraint("uq_projects_name", ["name"])

    # Composite index for the common "all tasks in state X for project Y" query.
    with op.batch_alter_table("tasks", schema=None) as batch_op:
        batch_op.create_index(
            "ix_tasks_project_state", ["project_id", "state"], unique=False
        )


def downgrade() -> None:
    """Revert schema changes."""
    with op.batch_alter_table("tasks", schema=None) as batch_op:
        batch_op.drop_index("ix_tasks_project_state")

    with op.batch_alter_table("projects", schema=None, recreate="always") as batch_op:
        batch_op.drop_constraint("uq_projects_name", type_="unique")
        # Restore the original unique index from migration 0001.
        batch_op.create_index("ix_projects_name", ["name"], unique=True)
