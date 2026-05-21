"""Repository package — re-exports ProjectRepository and TaskRepository."""

from prod_factory.persistence.repositories.project_repo import ProjectRepository
from prod_factory.persistence.repositories.task_repo import TaskRepository

__all__ = ["ProjectRepository", "TaskRepository"]
