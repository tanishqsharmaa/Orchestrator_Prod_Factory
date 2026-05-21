"""``prod-factory logs`` command — tail the JSONL event log."""
from __future__ import annotations

import typer


def logs(
    project: str = typer.Argument(..., help="Project name."),
    tail: int = typer.Option(50, "--tail", "-n", help="Number of recent events to show."),
) -> None:
    """Display recent events from the project event log."""
    raise NotImplementedError("Sprint 1")
