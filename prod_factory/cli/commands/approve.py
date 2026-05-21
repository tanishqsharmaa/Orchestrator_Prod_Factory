"""``prod-factory approve`` command — approve the plan and start generation."""
from __future__ import annotations

import typer


def approve(
    project: str = typer.Argument(..., help="Project name."),
    auto: bool = typer.Option(False, "--auto", help="Auto-approve without interactive review."),
) -> None:
    """Approve the architecture plan and start code generation."""
    raise NotImplementedError("Sprint 1")
