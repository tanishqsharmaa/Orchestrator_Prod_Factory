"""``prod-factory status`` command — show project and task status."""
from __future__ import annotations

import typer


def status(
    project: str = typer.Argument(..., help="Project name."),
) -> None:
    """Display the current status of a project and its tasks."""
    raise NotImplementedError("Sprint 1")
