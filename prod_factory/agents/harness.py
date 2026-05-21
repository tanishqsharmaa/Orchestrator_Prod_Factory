"""AgentHarness — wraps ModelGateway with prompt templating and output parsing."""
from __future__ import annotations


class AgentHarness:
    """Runs a single task through the full prompt → model → parse cycle. Implemented in Sprint 3."""
