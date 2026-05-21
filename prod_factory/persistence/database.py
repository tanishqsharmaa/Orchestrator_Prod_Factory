"""Async SQLAlchemy engine factory and declarative Base.

This module is the single source of truth for the database engine.
All other modules import ``Base`` and ``get_async_session`` from here.

WAL mode is applied via a ``@event.listens_for(engine, "connect")`` hook
so every new connection immediately enables ``PRAGMA journal_mode=WAL``.
This allows concurrent reads while a write is in progress, which is
essential for ``prod-factory status`` running alongside ``generate``.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy ORM models.

    Every ORM model in ``prod_factory.persistence.models`` must subclass
    this ``Base`` so that ``Base.metadata`` is populated when Alembic's
    ``env.py`` imports it.
    """


def _apply_wal_mode(dbapi_conn: Any, _connection_record: Any) -> None:
    """Enable WAL journal mode on every new SQLite connection.

    Called synchronously by SQLAlchemy's ``connect`` event before the
    connection is handed to the async layer.
    """
    dbapi_conn.execute("PRAGMA journal_mode=WAL")
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


def create_engine(database_url: str) -> AsyncEngine:
    """Create and return a configured async SQLAlchemy engine.

    Args:
        database_url: SQLAlchemy-style async URL, e.g.
            ``sqlite+aiosqlite:///~/.prod-factory/state.db``

    Returns:
        A ready-to-use :class:`AsyncEngine` with WAL mode enabled.

    """
    engine = create_async_engine(
        database_url,
        echo=False,
        future=True,
    )
    event.listen(engine.sync_engine, "connect", _apply_wal_mode)
    return engine


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Return a configured async session factory bound to ``engine``.

    Usage::

        async_session = create_session_factory(engine)
        async with async_session() as session:
            async with session.begin():
                ...

    Args:
        engine: The :class:`AsyncEngine` to bind sessions to.

    Returns:
        An :class:`async_sessionmaker` that produces :class:`AsyncSession`
        instances with ``expire_on_commit=False`` (safe for async use).

    """
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


async def get_async_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """Async generator that yields a single :class:`AsyncSession`.

    Intended as a dependency-injection helper.  Use as::

        async for session in get_async_session(factory):
            ...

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
