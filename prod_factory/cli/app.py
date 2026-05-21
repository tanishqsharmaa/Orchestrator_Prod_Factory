"""Typer CLI application entry point for prod-factory."""

from __future__ import annotations

import typer

app = typer.Typer(
    name="prod-factory",
    help="AI-driven software generation engine.",
    add_completion=False,
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)
