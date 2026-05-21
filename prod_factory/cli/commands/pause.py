"""``prod-factory pause`` command — pause a running generation."""
from __future__ import annotations

import typer


def pause(project: str = typer.Argument(..., help="Project name.")) -> None:
    """Pause a running code-generation pipeline."""
    raise NotImplementedError("Sprint 1")
