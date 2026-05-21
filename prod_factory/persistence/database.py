"""Async SQLAlchemy engine factory and declarative Base.

This module is the single source of truth for the database engine.
All other modules import ``Base``, ``create_engine``, and ``create_session_factory``
from here — never construct engines or sessions directly.

WAL mode is applied via a ``@event.listens_for(engine.sync_engine, "connect")``
hook so that every new SQLite connection immediately enables:
    PRAGMA journal_mode = WAL       — concurrent reads during writes
    PRAGMA synchronous = NORMAL     — safe flush strategy for WAL (SQLite docs)
    PRAGMA foreign_keys = ON        — enforce FK constraints at the DB level

These pragmas are the recommended production settings for WAL-mode SQLite.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

# ── Declarative base ──────────────────────────────────────────────────────────


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy ORM models.

    Every ORM model in ``prod_factory.persistence.models`` must subclass
    this ``Base`` so that ``Base.metadata`` is populated when Alembic's
    ``env.py`` imports it.
    """


# ── WAL pragma hook ───────────────────────────────────────────────────────────


def _apply_sqlite_pragmas(dbapi_conn: Any, _connection_record: Any) -> None:
    """Apply production-grade SQLite pragmas on every new connection.

    Called synchronously by SQLAlchemy's ``connect`` event before the
    connection is handed to the async layer.  The three pragmas are:

    - ``journal_mode=WAL``: enables concurrent reads while a write is in
      progress.  Essential so ``prod-factory status`` can run alongside
      ``prod-factory generate``.
    - ``synchronous=NORMAL``: safe flush strategy recommended by the SQLite
      docs for WAL mode.  Slightly reduces fsync frequency vs FULL with
      no practical durability loss for our workload.
    - ``foreign_keys=ON``: enforces referential integrity at the driver
      level (SQLite does not enforce FKs by default).
    """
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# ── Engine factory ────────────────────────────────────────────────────────────


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """Create and return a configured async SQLAlchemy engine.

    Args:
        database_url: SQLAlchemy-style async URL, e.g.
            ``sqlite+aiosqlite:///~/.prod-factory/state.db``
        echo:  If ``True``, SQL statements are logged to stdout.
               Enabled when ``AppSettings.log_level == "DEBUG"``.

    Returns:
        A ready-to-use :class:`AsyncEngine` with WAL mode and FK
        enforcement applied on every connection.

    """
    engine = create_async_engine(
        database_url,
        echo=echo,
        future=True,
    )
    event.listen(engine.sync_engine, "connect", _apply_sqlite_pragmas)
    return engine


# ── Session factory ───────────────────────────────────────────────────────────


def create_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Return a configured async session factory bound to *engine*.

    The factory is configured with ``expire_on_commit=False`` so that ORM
    objects remain accessible after a ``commit()`` without triggering
    additional lazy-load queries — a requirement for async SQLAlchemy.

    Usage::

        async_session = create_session_factory(engine)
        async with async_session() as session:
            async with session.begin():
                ...

    Args:
        engine: The :class:`AsyncEngine` to bind sessions to.

    Returns:
        An :class:`async_sessionmaker` that produces :class:`AsyncSession`
        instances with ``expire_on_commit=False``.

    """
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


# ── Session context manager ───────────────────────────────────────────────────


@asynccontextmanager
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Async context manager that yields a single :class:`AsyncSession`.

    Wraps the session in a transaction that is automatically rolled back
    on exception and committed on clean exit.  Intended as a thin helper
    for repository methods — repositories call this instead of managing
    sessions directly.

    Usage::

        async with db_session(factory) as session:
            result = await session.execute(select(ProjectORM))

    Args:
        session_factory: The factory created by :func:`create_session_factory`.

    Yields:
        An :class:`AsyncSession` scoped to a single unit of work.

    """
    async with session_factory() as session:
        async with session.begin():
            yield session


# ── Generator-style helper (for dependency injection) ─────────────────────────


async def get_async_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """Async generator that yields a single :class:`AsyncSession`.

    Compatibility shim for code that needs an async generator rather than
    a context manager.  Prefer :func:`db_session` in new code.

    Args:
        session_factory: The factory created by :func:`create_session_factory`.

    Yields:
        An :class:`AsyncSession` scoped to a single request/operation.

    """
    async with session_factory() as session:
        yield session


# ── Health-check helper ───────────────────────────────────────────────────────


async def check_connection(engine: AsyncEngine) -> bool:
    """Return ``True`` if the database is reachable.

    Executes ``SELECT 1`` against the engine.  Used at startup to surface
    permission or path errors before any migration or query runs.

    Args:
        engine: Engine to test.

    Returns:
        ``True`` on success, ``False`` on any exception.

    """
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


# ── Public API ────────────────────────────────────────────────────────────────

__all__ = [
    "Base",
    "AsyncSession",
    "async_sessionmaker",
    "check_connection",
    "create_engine",
    "create_session_factory",
    "db_session",
    "get_async_session",
]
