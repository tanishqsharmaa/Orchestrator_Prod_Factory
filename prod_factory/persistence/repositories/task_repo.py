"""Repository providing CRUD access to the ``tasks`` and ``task_dependencies`` tables."""  # noqa: E501

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from prod_factory.domain.enums import ModelTier, TaskState, VerificationStatus
from prod_factory.domain.task import Task, VerificationError
from prod_factory.exceptions import ProjectNotFoundError
from prod_factory.persistence.models.task import TaskDependencyORM, TaskORM


class TaskRepository:
    """Data-access layer for :class:`~prod_factory.persistence.models.task.TaskORM`.

    All public methods are ``async`` and accept an :class:`AsyncSession` as
    their first argument.  They do **not** manage transactions.
    """

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _to_domain(orm: TaskORM, dep_ids: list[uuid.UUID] | None = None) -> Task:
        """Convert an ORM row to a domain :class:`~prod_factory.domain.task.Task`."""
        from prod_factory.domain.enums import AgentRole, TaskType

        return Task(
            id=uuid.UUID(orm.id),
            project_id=uuid.UUID(orm.project_id),
            name=orm.name,
            description=orm.description,
            type=TaskType(orm.type),
            agent_role=AgentRole(orm.agent_role),
            assigned_model=orm.assigned_model,
            current_model_tier=ModelTier(orm.current_model_tier),
            state=TaskState(orm.state),
            retry_count=orm.retry_count,
            revision_count=orm.revision_count,
            max_retries=orm.max_retries,
            max_revisions=orm.max_revisions,
            output_path=orm.output_path,
            output_content=orm.output_content,
            verification_status=VerificationStatus(orm.verification_status),
            verification_errors=[
                VerificationError.model_validate(e)
                for e in (orm.verification_errors or [])
            ],
            error_message=orm.error_message,
            started_at=orm.started_at,
            completed_at=orm.completed_at,
            created_at=orm.created_at,
            dependency_ids=dep_ids or [],
        )

    # ── Write operations ──────────────────────────────────────────────────────

    async def create_batch(
        self, session: AsyncSession, tasks: list[Task]
    ) -> list[Task]:
        """Persist a batch of tasks and their dependency edges atomically.

        Dependency edges are written to ``task_dependencies`` after all task
        rows are flushed so FK constraints are satisfied.

        Args:
            session: Active async session.
            tasks: List of domain :class:`~prod_factory.domain.task.Task` objects.
                ``task.id`` is used as-is.

        Returns:
            The same list of tasks (unchanged — persisted as given).

        """
        # (name_to_id lookup reserved for future dependency-name resolution)

        for task in tasks:
            orm = TaskORM(
                id=str(task.id),
                project_id=str(task.project_id),
                name=task.name,
                description=task.description,
                type=task.type.value,
                agent_role=task.agent_role.value,
                assigned_model=task.assigned_model,
                current_model_tier=task.current_model_tier.value,
                state=task.state.value,
                retry_count=task.retry_count,
                revision_count=task.revision_count,
                max_retries=task.max_retries,
                max_revisions=task.max_revisions,
                output_path=task.output_path,
                output_content=task.output_content,
                verification_status=task.verification_status.value,
                verification_errors=[
                    ve.model_dump()  # type: ignore[attr-defined]
                    for ve in task.verification_errors
                ],


                error_message=task.error_message,
                started_at=task.started_at,
                completed_at=task.completed_at,
                created_at=task.created_at,
            )
            session.add(orm)

        await session.flush()

        # Write dependency edges
        for task in tasks:
            for dep_id in task.dependency_ids:
                dep_orm = TaskDependencyORM(
                    task_id=str(task.id),
                    depends_on_task_id=str(dep_id),
                )
                session.add(dep_orm)

        await session.flush()
        return tasks

    async def update_state(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        new_state: TaskState,
    ) -> Task:
        """Transition a task to a new state.

        Also sets ``started_at`` when transitioning to ``IN_PROGRESS`` and
        ``completed_at`` when transitioning to ``COMPLETED``, ``FAILED``, or
        ``SKIPPED``.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        from datetime import datetime

        orm = await session.get(TaskORM, str(task_id))
        if orm is None:
            raise ProjectNotFoundError(f"Task {task_id} not found")
        orm.state = new_state.value
        if new_state == TaskState.IN_PROGRESS and orm.started_at is None:
            orm.started_at = datetime.utcnow()
        if new_state in (TaskState.COMPLETED, TaskState.FAILED, TaskState.SKIPPED):
            orm.completed_at = datetime.utcnow()
        await session.flush()
        return self._to_domain(orm)

    async def update_output(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        output_content: str,
        output_path: str,
        verification_status: VerificationStatus,
        verification_errors: list[VerificationError] | None = None,
    ) -> Task:
        """Persist task artifact output and verification result.

        Per C-5: ``output_content`` is set to ``output_content`` on the first
        attempt and **overwritten only on a successful revision**.  The caller
        is responsible for only calling this method when appropriate.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(TaskORM, str(task_id))
        if orm is None:
            raise ProjectNotFoundError(f"Task {task_id} not found")
        orm.output_content = output_content
        orm.output_path = output_path
        orm.verification_status = verification_status.value
        orm.verification_errors = [
            e.model_dump() for e in (verification_errors or [])
        ]
        await session.flush()
        return self._to_domain(orm)

    async def update_retry(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        retry_count: int,
        current_model_tier: ModelTier,
        error_message: str | None = None,
    ) -> Task:
        """Persist incremented retry counter and tier after a gateway failure.

        Args:
            session: Active async session.
            task_id: UUID of the failing task.
            retry_count: New ``retry_count`` value (already incremented by caller).
            current_model_tier: New tier computed by RetryController.
            error_message: Most recent error description for display at escalation gate.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(TaskORM, str(task_id))
        if orm is None:
            raise ProjectNotFoundError(f"Task {task_id} not found")
        orm.retry_count = retry_count
        orm.current_model_tier = current_model_tier.value
        if error_message is not None:
            orm.error_message = error_message
        await session.flush()
        return self._to_domain(orm)

    async def increment_revision_count(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> Task:
        """Increment ``revision_count`` by 1 when a revision cycle begins.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(TaskORM, str(task_id))
        if orm is None:
            raise ProjectNotFoundError(f"Task {task_id} not found")
        orm.revision_count += 1
        await session.flush()
        return self._to_domain(orm)

    async def reset_in_progress(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> int:
        """Reset all ``IN_PROGRESS`` tasks to ``PENDING`` for crash recovery.

        Called at the start of OrchestratorEngine.run_generate
        to handle tasks that were mid-flight when the process crashed.

        Returns:
            The number of tasks reset.

        """
        raw = await session.execute(
            update(TaskORM)
            .where(
                TaskORM.project_id == str(project_id),
                TaskORM.state == TaskState.IN_PROGRESS.value,
            )
            .values(state=TaskState.PENDING.value)
        )
        # rowcount is always present on SQLAlchemy CursorResult for UPDATE
        return raw.rowcount  # type: ignore[no-any-return, attr-defined]

    # ── Read operations ───────────────────────────────────────────────────────

    async def get_by_id(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> Task:
        """Fetch a task by UUID including its dependency IDs.

        Raises:
            :exc:`~prod_factory.exceptions.ProjectNotFoundError`: If not found.

        """
        orm = await session.get(TaskORM, str(task_id))
        if orm is None:
            raise ProjectNotFoundError(f"Task {task_id} not found")
        dep_ids = await self._get_dependency_ids(session, task_id)
        return self._to_domain(orm, dep_ids)

    async def get_by_project(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> Sequence[Task]:
        """Fetch all tasks for a project, each populated with dependency IDs.

        Returns tasks ordered by ``created_at`` ascending (plan order).
        """
        result = await session.execute(
            select(TaskORM)
            .where(TaskORM.project_id == str(project_id))
            .order_by(TaskORM.created_at.asc())
        )
        orms = result.scalars().all()
        tasks = []
        for orm in orms:
            dep_ids = await self._get_dependency_ids(session, uuid.UUID(orm.id))
            tasks.append(self._to_domain(orm, dep_ids))
        return tasks

    async def _get_dependency_ids(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> list[uuid.UUID]:
        """Return dependency task IDs for a given task."""
        result = await session.execute(
            select(TaskDependencyORM.depends_on_task_id).where(
                TaskDependencyORM.task_id == str(task_id)
            )
        )
        return [uuid.UUID(row) for row in result.scalars().all()]

    async def get_counts_by_state(
        self, session: AsyncSession, project_id: uuid.UUID
    ) -> dict[str, int]:
        """Return a mapping of state → count for all tasks in a project.

        Used to build :class:`~prod_factory.domain.project.ProjectSummary`
        task counts without loading all task rows.
        """
        result = await session.execute(
            select(TaskORM.state, TaskORM.id)
            .where(TaskORM.project_id == str(project_id))
        )
        rows = result.all()
        counts: dict[str, int] = {}
        for state, _ in rows:
            counts[state] = counts.get(state, 0) + 1
        return counts
