"""Rich-based output renderers for the prod-factory CLI.

All terminal output goes through these functions so the rendering layer
is fully decoupled from business logic and can be mocked in tests.
"""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.table import Table

console = Console()
error_console = Console(stderr=True)


def print_success(message: str) -> None:
    """Print a green success message."""
    console.print(f"[bold green]✓[/bold green] {message}")


def print_error(message: str) -> None:
    """Print a red error message to stderr."""
    error_console.print(f"[bold red]Error:[/bold red] {message}")


def print_warning(message: str) -> None:
    """Print a yellow warning message."""
    console.print(f"[bold yellow]Warning:[/bold yellow] {message}")


def print_info(message: str) -> None:
    """Print a dim info message."""
    console.print(f"[dim]{message}[/dim]")


def print_project_table(projects: list[Any]) -> None:
    """Render a Rich table of project summaries."""
    table = Table(title="Projects", show_header=True, header_style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("State")
    table.add_column("Created")
    for p in projects:
        table.add_row(p.name, p.state.value, str(p.created_at)[:19])
    console.print(table)


def print_task_table(tasks: list[Any]) -> None:
    """Render a Rich table of task summaries."""
    table = Table(title="Tasks", show_header=True, header_style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("Type")
    table.add_column("State")
    table.add_column("Retries")
    for t in tasks:
        table.add_row(t.name, t.type.value, t.state.value, str(t.retry_count))
    console.print(table)
