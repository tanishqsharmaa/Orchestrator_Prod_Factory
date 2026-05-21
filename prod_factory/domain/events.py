"""Pydantic model for the append-only JSONL event log records."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from prod_factory.domain.enums import EventType, LogLevel


class EventRecord(BaseModel):
    """A single structured event written to the per-project JSONL event log.

    The event log is an append-only flat file at:
        ``~/.prod-factory/projects/<project_id>/events.jsonl``

    Each line is one ``EventRecord`` serialised via ``.model_dump_json()``.
    The log is intentionally decoupled from SQLite — it can be ``tail -f``'d,
    ``grep``'d, and ``jq``'d without touching the ORM.

    Notes:
        - ``task_id`` is ``None`` for project-scoped events.
        - ``payload`` carries structured context (model used, error text, etc.)
          and is kept schema-free to allow event types to evolve without
          requiring an Alembic migration.

    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )
    project_id: uuid.UUID
    task_id: uuid.UUID | None = None
    event_type: EventType
    level: LogLevel = LogLevel.INFO
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
