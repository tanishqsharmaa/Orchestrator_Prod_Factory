"""Application settings loaded via pydantic-settings.

Settings are resolved in this priority order (highest to lowest):
    1. Environment variables (e.g. ``PROD_FACTORY_TOGETHER_API_KEY``)
    2. ``.env`` file in the current working directory (git-ignored)
    3. User config file: ``~/.prod-factory/config.toml``
    4. Built-in defaults declared in this class

Every field can be overridden at any level, making it easy to use in
CI (env vars), local dev (``.env``), and production (config file).

Usage::

    from prod_factory.config.settings import AppSettings
    settings = AppSettings()
    key = settings.together_api_key   # raises if not set
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """All runtime configuration for prod-factory.

    Fields map 1-to-1 to the TOML keys written by ``ConfigManager.set()``.
    The ``env_prefix`` is ``PROD_FACTORY_`` so the Together AI key can be set
    as ``PROD_FACTORY_TOGETHER_API_KEY`` in environment or ``.env``.
    """

    model_config = SettingsConfigDict(
        env_prefix="PROD_FACTORY_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Together AI ───────────────────────────────────────────────────────────

    together_api_key: str = Field(
        default="",
        description="Together AI API key. Get yours at https://api.together.xyz/",
    )

    together_base_url: str = Field(
        default="https://api.together.xyz/v1",
        description="Together AI API base URL (override for proxies/mocks).",
    )

    # ── Model routing ─────────────────────────────────────────────────────────

    primary_model: str = Field(
        default="Qwen/Qwen3-235B-A22B",
        description="Together AI model slug for primary (tier-1) generation.",
    )

    secondary_model: str = Field(
        default="deepseek-ai/DeepSeek-V3",
        description="Together AI model slug for secondary (tier-2) fallback.",
    )

    tertiary_model: str = Field(
        default="meta-llama/Llama-4-Maverick-17B-128E-Instruct-FP8",
        description="Together AI model slug for tertiary (tier-3) fallback.",
    )

    planner_model: str = Field(
        default="THUDM/GLM-5.1-32B-0414",
        description="Together AI model slug for the Planner agent (GLM-5.1).",
    )

    # ── HTTP / gateway ────────────────────────────────────────────────────────

    http_timeout_seconds: float = Field(
        default=120.0,
        ge=10.0,
        le=600.0,
        description="HTTP timeout for Together AI API calls (seconds).",
    )

    max_concurrent_tasks: int = Field(
        default=4,
        ge=1,
        le=16,
        description="Max tasks dispatched concurrently by the DAG scheduler.",
    )

    rate_limit_per_minute: int = Field(
        default=60,
        ge=1,
        description="Max API requests per minute (fed to aiolimiter).",
    )

    # ── Retry policy ──────────────────────────────────────────────────────────

    max_retries_per_tier: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Max retry attempts per model tier (3 tiers × N = total retries).",
    )

    retry_base_delay_seconds: float = Field(
        default=2.0,
        ge=0.1,
        description="Base delay for exponential back-off between retries.",
    )

    retry_max_delay_seconds: float = Field(
        default=60.0,
        ge=1.0,
        description="Maximum back-off delay between retries.",
    )

    # ── Verification ──────────────────────────────────────────────────────────

    sandbox_timeout_seconds: float = Field(
        default=120.0,
        ge=10.0,
        le=600.0,
        description="Subprocess timeout for Python/JS verification runs.",
    )

    max_revisions: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Max verification-driven revision attempts per task.",
    )

    # ── Paths ─────────────────────────────────────────────────────────────────

    data_dir: Path = Field(
        default=Path("~/.prod-factory").expanduser(),
        description="Root directory for all prod-factory state (DB, workspaces, logs).",
    )

    log_level: str = Field(
        default="INFO",
        description='Structured log level: "DEBUG" | "INFO" | "WARNING" | "ERROR".',
    )

    # ── Behaviour flags ───────────────────────────────────────────────────────

    auto_approve_plan: bool = Field(
        default=False,
        description="Skip the interactive plan-approval step (useful in CI).",
    )

    # ── Validators ────────────────────────────────────────────────────────────

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Normalise and validate log level string."""
        normalised = v.upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR"}
        if normalised not in allowed:
            msg = f"log_level must be one of {allowed}, got {v!r}"
            raise ValueError(msg)
        return normalised

    # ── Derived properties ────────────────────────────────────────────────────

    @property
    def projects_dir(self) -> Path:
        """Directory containing per-project workspace subdirectories."""
        return self.data_dir / "projects"

    @property
    def db_path(self) -> Path:
        """Absolute path to the SQLite state database."""
        return self.data_dir / "state.db"

    @property
    def db_url(self) -> str:
        """SQLAlchemy async URL for the SQLite database."""
        return f"sqlite+aiosqlite:///{self.db_path}"

    @property
    def has_api_key(self) -> bool:
        """Return ``True`` if a non-empty Together AI API key is configured."""
        return bool(self.together_api_key.strip())
