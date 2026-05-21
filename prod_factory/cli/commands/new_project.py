"""``prod-factory new`` command — create a new project from a brief."""
from __future__ import annotations

import typer


def new_project(
    name: str = typer.Argument(..., help="Unique project name."),
    brief: str = typer.Option(..., "--brief", "-b", help="One-line project brief."),
    brief_file: str = typer.Option(None, "--brief-file", help="Path to a brief .md file."),
) -> None:
    """Create a new prod-factory project."""
    raise NotImplementedError("Sprint 1")
