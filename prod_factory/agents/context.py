"""ContextAssembler — builds the context window for each agent invocation."""
from __future__ import annotations


class ContextAssembler:
    """Assembles system prompt + workspace context within model token budget. Implemented in Sprint 3."""
