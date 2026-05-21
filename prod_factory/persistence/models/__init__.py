"""ORM model package — re-exports all models so ``Base.metadata`` is populated.

Importing this package is sufficient to register all table definitions
with the shared :class:`~prod_factory.persistence.database.Base`.

Import order matters for SQLAlchemy relationship resolution:
    1. ``ProjectORM`` — no forward dependencies
    2. ``TaskORM`` + ``TaskDependencyORM`` — references ``projects.id``
    3. ``ModelRegistryORM`` — no dependencies on other ORM models

Alembic's ``env.py`` imports this package *before* accessing ``Base.metadata``
so that autogenerate can see every table definition.
"""

from __future__ import annotations

from prod_factory.persistence.models.model_registry import ModelRegistryORM
from prod_factory.persistence.models.project import ProjectORM
from prod_factory.persistence.models.task import TaskDependencyORM, TaskORM

__all__ = [
    "ModelRegistryORM",
    "ProjectORM",
    "TaskDependencyORM",
    "TaskORM",
]
