"""Alembic environment configuration for prod-factory.

Wired to the async SQLAlchemy engine defined in
:mod:`prod_factory.persistence.database`.  Supports both:
- ``alembic upgrade head`` (offline: generates SQL without connecting)
- ``alembic upgrade head`` (online: applies migrations to the live SQLite DB)

Because our engine is async (aiosqlite), the online path uses
``AsyncEngine.begin()`` via :func:`run_async_migrations` wrapped by
``asyncio.run()``.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# ── Alembic Config object ─────────────────────────────────────────────────────
# Gives access to the values within the .ini file.
config = context.config

# ── Logging ───────────────────────────────────────────────────────────────────
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Target metadata ───────────────────────────────────────────────────────────
# Import Base *after* all ORM models have been imported so that
# Base.metadata contains every table definition.
#
# During Sprint 0 the ORM models are stubs, so we import a minimal Base.
# Sprint 1 will replace this with the real ORM Base after models are built.
try:
    from prod_factory.persistence.database import Base

    target_metadata = Base.metadata
except ImportError:  # pragma: no cover — models not yet built in Sprint 0
    target_metadata = None  # type: ignore[assignment]


# ── Offline migrations ────────────────────────────────────────────────────────


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Configures the context with just a URL and not an Engine.  Calls to
    context.execute() emit a SQL string to the output buffer rather than
    actually executing against the DB.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # required for SQLite ALTER TABLE support
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online migrations (async) ─────────────────────────────────────────────────


def do_run_migrations(connection: object) -> None:
    """Execute migrations against an active database connection."""
    context.configure(
        connection=connection,  # type: ignore[arg-type]
        target_metadata=target_metadata,
        render_as_batch=True,  # required for SQLite ALTER TABLE support
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations within a connection."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the async engine."""
    asyncio.run(run_async_migrations())


# ── Entry point ───────────────────────────────────────────────────────────────

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
