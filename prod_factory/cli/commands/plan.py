"""``prod-factory plan`` command — generate or update the architecture plan."""
from __future__ import annotations

import typer


def plan(
    project: str = typer.Argument(..., help="Project name."),
    update: bool = typer.Option(False, "--update", help="Regenerate plan for existing project."),
) -> None:
    """Generate (or regenerate) the architecture plan for a project."""
    raise NotImplementedError("Sprint 1")
