"""ORM model package — re-exports all models so Base.metadata is populated.

Importing this package is sufficient to register all table definitions
with the shared :class:`~prod_factory.persistence.database.Base`.
Alembic's ``env.py`` imports ``Base`` *after* importing this package so that
autogenerate can see every table.
"""

from prod_factory.persistence.models.model_registry import ModelRegistryORM
from prod_factory.persistence.models.project import ProjectORM
from prod_factory.persistence.models.task import TaskDependencyORM, TaskORM

__all__ = [
    "ModelRegistryORM",
    "ProjectORM",
    "TaskDependencyORM",
    "TaskORM",
]
