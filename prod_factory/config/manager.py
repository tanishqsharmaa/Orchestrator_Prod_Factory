"""ConfigManager — reads and writes the user's TOML config file.

The config file lives at ``~/.prod-factory/config.toml`` (the path is
controlled by ``AppSettings.data_dir``).  It stores only the values the user
has explicitly set via ``prod-factory config set``; all other values come from
environment variables or ``AppSettings`` defaults.

TOML format::

    [prod_factory]
    together_api_key = "sk-..."
    primary_model = "Qwen/Qwen3-235B-A22B"
    log_level = "DEBUG"

Usage::

    mgr = ConfigManager()
    mgr.set("together_api_key", "sk-...")
    mgr.set("log_level", "DEBUG")
    print(mgr.get("log_level"))
    settings = mgr.load()
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import tomli_w

from prod_factory.config.settings import AppSettings

_TOML_SECTION = "prod_factory"
_DEFAULT_CONFIG_DIR = Path("~/.prod-factory").expanduser()


class ConfigManager:
    """Reads and writes ``~/.prod-factory/config.toml``.

    Designed for single-process use — no file locking.  The CLI is
    single-command so concurrent writes are not a concern.

    Args:
        config_dir: Override the default ``~/.prod-factory`` directory.
            Mainly used in tests to redirect writes to a temp dir.

    """

    def __init__(self, config_dir: Path | None = None) -> None:
        """Initialise ConfigManager with optional config directory override."""
        self._config_dir = config_dir or _DEFAULT_CONFIG_DIR
        self._config_file = self._config_dir / "config.toml"

    @property
    def config_file(self) -> Path:
        """Absolute path to the TOML config file."""
        return self._config_file

    # ── Read ──────────────────────────────────────────────────────────────────

    def _read_raw(self) -> dict[str, Any]:
        """Read the TOML file and return the ``[prod_factory]`` section.

        Returns an empty dict if the file does not yet exist.
        """
        if not self._config_file.exists():
            return {}
        with self._config_file.open("rb") as f:
            data = tomllib.load(f)
        return dict(data.get(_TOML_SECTION, {}))

    def get(self, key: str) -> str | None:
        """Return the stored value for ``key``, or ``None`` if not set.

        Args:
            key: An ``AppSettings`` field name (e.g. ``"together_api_key"``).

        Returns:
            The stored string value, or ``None`` if the key is absent.

        """
        return self._read_raw().get(key)

    def list_all(self) -> dict[str, Any]:
        """Return all explicitly-set config values as a flat dict."""
        return self._read_raw()

    def load(self) -> AppSettings:
        """Build and return an ``AppSettings`` instance.

        Values from the TOML file are injected as initial data and then
        overridden by any matching environment variables (pydantic-settings
        priority).

        Returns:
            A fully-resolved :class:`~prod_factory.config.settings.AppSettings`.

        """
        stored = self._read_raw()
        return AppSettings(**stored)

    # ── Write ─────────────────────────────────────────────────────────────────

    def set(self, key: str, value: str) -> None:
        """Persist a single key-value pair to the TOML config file.

        Creates the config directory and file if they don't exist.
        Validates that ``key`` is a recognised ``AppSettings`` field before
        writing to prevent typos from silently being ignored.

        Args:
            key: An ``AppSettings`` field name.
            value: The string value to persist.

        Raises:
            :exc:`ValueError`: If ``key`` is not a valid ``AppSettings`` field.

        """
        valid_keys = set(AppSettings.model_fields.keys())
        if key not in valid_keys:
            msg = (
                f"Unknown config key {key!r}. "
                f"Valid keys: {', '.join(sorted(valid_keys))}"
            )
            raise ValueError(msg)

        self._config_dir.mkdir(parents=True, exist_ok=True)
        data = self._read_raw()
        data[key] = value
        self._write_raw(data)

    def unset(self, key: str) -> bool:
        """Remove a key from the config file.

        Args:
            key: The key to remove.

        Returns:
            ``True`` if the key existed and was removed, ``False`` otherwise.

        """
        data = self._read_raw()
        if key not in data:
            return False
        del data[key]
        self._write_raw(data)
        return True

    def _write_raw(self, section_data: dict[str, Any]) -> None:
        """Write the ``[prod_factory]`` section to the TOML file."""
        self._config_dir.mkdir(parents=True, exist_ok=True)
        full_doc: dict[str, Any] = {_TOML_SECTION: section_data}
        with self._config_file.open("wb") as f:
            tomli_w.dump(full_doc, f)
