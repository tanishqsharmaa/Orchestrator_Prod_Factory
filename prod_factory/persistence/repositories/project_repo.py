"""Repository providing CRUD access to the ``projects`` table.

All methods run inside a caller-supplied :class:`AsyncSession` so that the
caller controls transaction boundaries.  The typical pattern is::

    async with session.begin():
        project = await repo.create(session, ...)
        await repo.update_state(session, project.id, ProjectState.PLANNING)

No method here commits or rolls back — that is the caller's responsibility.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prod_factory.domain.enums import ProjectState
from prod_factory.domain.project import Project, ProjectSummary
from prod_factory.exceptions import ProjectAlreadyExistsError, ProjectNotFoundError
from prod_factory.persistence.models.project import ProjectORM


class ProjectRepository:
    """Data-access layer for ProjectORM.

    All public methods are ``async`` and accept an :class:`AsyncSession` as
    their first argument.  They do **not** manage transactions.
    """

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _to_domain(orm: ProjectORM) -> Project:
        """Convert a ProjectORM row to a domain Project."""
        return Project(
            id=uuid.UUID(orm.id),
            name=orm.name,
            brief_text=orm.brief_text,
            brief_file_path=orm.brief_file_path,
            language=orm.language,
            framework=orm.framework,
            brief_quality_flags=orm.brief_quality_flags or {},
            architecture_plan=orm.architecture_plan,
            state=ProjectState(orm.state),
            workspace_path=orm.workspace_path,
            output_location=orm.output_location,
            created_at=orm.created_at,
            updated_at=orm.updated_at,
        )

    # ── Write operations ──────────────────────────────────────────────────────

    async def create(self, session: AsyncSession, project: Project) -> Project:
        """Persist a new project record.

        Args:
            session: Active async session (caller manages transaction).
            project: Domain model to persist. ``project.id`` is used as-is.

        Returns:
            The persisted :class:`~prod_factory.domain.project.Project`.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectAlreadyExistsError`: If a
                project with the same ``name`` already exists.

        """
        existing = await session.execute(
            select(ProjectORM).where(ProjectORM.name == project.name)
        )
        if existing.scalar_one_or_none() is not None:
            raise ProjectAlreadyExistsError(
                f'Project "{project.name}" already exists. '
                "Use a different name or run: prod-factory list"
            )
        orm = ProjectORM(
            id=str(project.id),
            name=project.name,
            brief_text=project.brief_text,
            brief_file_path=project.brief_file_path,
            language=project.language,
            framework=project.framework,
            brief_quality_flags=project.brief_quality_flags,
            architecture_plan=project.architecture_plan,
            state=project.state.value,
            workspace_path=project.workspace_path,
            output_location=project.output_location,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )
        session.add(orm)
        await session.flush()
        return project

    async def update_state(
        self,
        session: AsyncSession,
        project_id: uuid.UUID,
        new_state: ProjectState,
    ) -> Project:
        """Transition a project to a new state.

        Args:
            session: Active async session.
            project_id: UUID of the project to update.
            new_state: The target :class:`~prod_factory.domain.enums.ProjectState`.

        Returns:
            The updated :class:`~prod_factory.domain.project.Project`.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If no project
                with ``project_id`` exists.

        """
        orm = await session.get(ProjectORM, str(project_id))
        if orm is None:
            raise ProjectNotFoundError(
                f'Project "{project_id}" not found. Run: prod-factory list'
            )
        orm.state = new_state.value
        await session.flush()
        return self._to_domain(orm)

    async def update_plan(
        self,
        session: AsyncSession,
        project_id: uuid.UUID,
        architecture_plan: dict,  # type: ignore[type-arg]
    ) -> Project:
        """Persist the generated architecture plan JSON.

        Args:
            session: Active async session.
            project_id: UUID of the project.
            architecture_plan: Serialised ArchitecturePlan (as dict).

        Returns:
            The updated :class:`~prod_factory.domain.project.Project`.

        """
        orm = await session.get(ProjectORM, str(project_id))
        if orm is None:
            raise ProjectNotFoundError(str(project_id))
        orm.architecture_plan = architecture_plan
        await session.flush()
        return self._to_domain(orm)

    async def delete(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> None:
        """Delete a project record (and cascade-delete its tasks).

        Args:
            session: Active async session.
            project_id: UUID of the project to delete.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(ProjectORM, str(project_id))
        if orm is None:
            raise ProjectNotFoundError(str(project_id))
        await session.delete(orm)
        await session.flush()

    # ── Read operations ───────────────────────────────────────────────────────

    async def get_by_id(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> Project:
        """Fetch a project by UUID.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(ProjectORM, str(project_id))
        if orm is None:
            raise ProjectNotFoundError(str(project_id))
        return self._to_domain(orm)

    async def get_by_name(self, session: AsyncSession, name: str) -> Project:
        """Fetch a project by its unique name.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        result = await session.execute(
            select(ProjectORM).where(ProjectORM.name == name)
        )
        orm = result.scalar_one_or_none()
        if orm is None:
            raise ProjectNotFoundError(
                f'Project "{name}" not found. Run: prod-factory list'
            )
        return self._to_domain(orm)

    async def get_state(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> ProjectState:
        """Return only the current state of a project (lightweight DB poll).

        Used by :class:`~prod_factory.orchestrator.dag.DAGScheduler` to
        detect pause signals without loading the full project record.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(ProjectORM, str(project_id))
        if orm is None:
            raise ProjectNotFoundError(str(project_id))
        return ProjectState(orm.state)

    async def list_all(self, session: AsyncSession) -> Sequence[ProjectSummary]:
        """Return a summary of every project in the database.

        Returns:
            A sequence of :class:`~prod_factory.domain.project.ProjectSummary`
            objects ordered by ``created_at`` descending.

        """
        result = await session.execute(
            select(ProjectORM).order_by(ProjectORM.created_at.desc())
        )
        rows = result.scalars().all()
        return [
            ProjectSummary(
                id=uuid.UUID(r.id),
                name=r.name,
                state=ProjectState(r.state),
                created_at=r.created_at,
            )
            for r in rows
        ]
