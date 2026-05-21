"""Append-only JSONL event logger.

Writes one :class:`~prod_factory.domain.events.EventRecord` per line to
``<workspace_path>/events.jsonl``.  Each write is ``aiofiles``-backed so it
never blocks the event loop.

The event log is intentionally decoupled from SQLite — it can be
``tail -f``'d, ``grep``'d, and ``jq``'d independently of the ORM.

Usage::

    logger = EventLogger(project_workspace_path=Path("~/.prod-factory/projects/<id>"))
    await logger.append(EventRecord(
        project_id=project.id,
        event_type=EventType.TASK_COMPLETED,
        message="Task 'Create Login API' completed",
        payload={"model": "glm-5.1", "tokens": 1234},
    ))
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import aiofiles

from prod_factory.domain.events import EventRecord


class EventLogger:
    """Async, line-atomic JSONL event log writer.

    Each :meth:`append` call acquires an asyncio lock so concurrent coroutines
    never interleave partial JSON lines.  This satisfies the CON-03 concurrency
    test requirement: 20 concurrent appends must each produce a complete,
    valid JSON line.

    Args:
        project_workspace_path: The project's workspace directory.  The log
            file is created at ``<project_workspace_path>/events.jsonl``.

    """

    LOG_FILENAME = "events.jsonl"

    def __init__(self, project_workspace_path: Path) -> None:
        """Initialise the logger for a specific project workspace."""
        self._log_path = project_workspace_path / self.LOG_FILENAME
        self._lock = asyncio.Lock()

    @property
    def log_path(self) -> Path:
        """Absolute path to the JSONL event log file."""
        return self._log_path

    async def append(self, record: EventRecord) -> None:
        """Append one event record as a newline-delimited JSON line.

        The write is atomic with respect to other concurrent ``append`` calls
        on the same :class:`EventLogger` instance (protected by an
        ``asyncio.Lock``).  Across multiple processes, line-atomicity depends
        on the OS filesystem buffer — acceptable for the single-process model.

        Args:
            record: The :class:`~prod_factory.domain.events.EventRecord` to persist.

        Raises:
            :exc:`~prod_factory.exceptions.WorkspaceError`: Propagated if the
                log file cannot be written (disk full, permissions).

        """
        line = record.model_dump_json() + "\n"
        async with self._lock:
            async with aiofiles.open(self._log_path, mode="a", encoding="utf-8") as f:
                await f.write(line)

    async def read_all(self) -> list[EventRecord]:
        """Read and parse all event records from the log file.

        Returns an empty list if the log file does not yet exist.

        Returns:
            Parsed :class:`~prod_factory.domain.events.EventRecord` objects in
            append order (oldest first).

        """
        if not self._log_path.exists():
            return []
        records: list[EventRecord] = []
        async with aiofiles.open(self._log_path, encoding="utf-8") as f:
            async for line in f:
                stripped = line.strip()
                if stripped:
                    records.append(EventRecord.model_validate_json(stripped))
        return records
