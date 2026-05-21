"""prod-factory — AI-driven software generation engine."""

try:
    from prod_factory._version import __version__
except ImportError:  # pragma: no cover
    __version__ = "0.0.0+unknown"

__all__ = ["__version__"]
