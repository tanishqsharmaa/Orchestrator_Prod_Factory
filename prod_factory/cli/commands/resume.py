"""``prod-factory resume`` command — resume a paused generation."""
from __future__ import annotations

import typer


def resume(project: str = typer.Argument(..., help="Project name.")) -> None:
    """Resume a paused code-generation pipeline."""
    raise NotImplementedError("Sprint 1")
