"""``prod-factory config`` command — manage user configuration."""
from __future__ import annotations

import typer

config_app = typer.Typer(name="config", help="Manage prod-factory configuration.")

@config_app.command("set")
def config_set(
    key: str = typer.Argument(..., help="Config key (e.g. together_api_key)."),
    value: str = typer.Argument(..., help="Value to set."),
) -> None:
    """Set a configuration value."""
    raise NotImplementedError("Sprint 1")

@config_app.command("get")
def config_get(key: str = typer.Argument(..., help="Config key to read.")) -> None:
    """Get a configuration value."""
    raise NotImplementedError("Sprint 1")

@config_app.command("list")
def config_list() -> None:
    """List all explicitly set configuration values."""
    raise NotImplementedError("Sprint 1")
