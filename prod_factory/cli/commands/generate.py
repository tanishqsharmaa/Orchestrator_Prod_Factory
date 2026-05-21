"""``prod-factory generate`` command — run the code generation pipeline."""
from __future__ import annotations

import typer


def generate(
    project: str = typer.Argument(..., help="Project name."),
) -> None:
    """Run the full code-generation pipeline for an approved project."""
    raise NotImplementedError("Sprint 1")
