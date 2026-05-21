"""Root pytest conftest — shared fixtures available to all test suites.

Fixtures defined here are automatically available to every test file without
importing. Add only truly-shared infrastructure here; test-specific fixtures
belong in the relevant ``tests/<suite>/conftest.py``.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_anyio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from prod_factory.config.settings import AppSettings
from prod_factory.persistence.database import Base, create_engine, create_session_factory


# ── Event loop ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Use asyncio backend for all async tests."""
    return "asyncio"


# ── Settings ──────────────────────────────────────────────────────────────────

@pytest.fixture
def test_settings(tmp_path: Path) -> AppSettings:
    """Return AppSettings pointing at a fresh tmp_path data directory.

    Using ``tmp_path`` ensures each test gets an isolated state directory
    with no shared DB, workspaces, or config files.
    """
    return AppSettings(
        together_api_key="test-key-not-real",
        data_dir=tmp_path / ".prod-factory",
        log_level="DEBUG",
        auto_approve_plan=True,
    )


# ── Database ──────────────────────────────────────────────────────────────────

@pytest.fixture
async def db_engine(test_settings: AppSettings):  # type: ignore[no-untyped-def]
    """Create a fresh async SQLite engine for one test.

    Uses ``:memory:`` for maximum isolation and speed.
    Tables are created from ``Base.metadata`` (not Alembic) so tests
    don't depend on migration history.
    """
    # Ensure all ORM models are imported so Base.metadata is populated
    import prod_factory.persistence.models  # noqa: F401

    engine = create_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:  # type: ignore[no-untyped-def]
    """Yield a single AsyncSession scoped to one test.

    Each test gets its own transaction that is rolled back after the test
    so the database stays clean.
    """
    session_factory: async_sessionmaker[AsyncSession] = create_session_factory(db_engine)
    async with session_factory() as session:
        yield session


# ── Workspace ─────────────────────────────────────────────────────────────────

@pytest.fixture
def workspace_dir(tmp_path: Path) -> Path:
    """Return a clean temporary directory to use as a project workspace."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ws
