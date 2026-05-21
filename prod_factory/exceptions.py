"""Custom exception hierarchy for prod-factory.

All exceptions raised by the prod-factory package are subclasses of
:class:`ProdFactoryError`. This makes it easy to catch any library-specific
error with a single ``except ProdFactoryError`` clause while preserving the
ability to catch narrower subtypes.
"""

from __future__ import annotations

# ── Base ──────────────────────────────────────────────────────────────────────


class ProdFactoryError(Exception):
    """Base class for all prod-factory errors."""


# ── Config ────────────────────────────────────────────────────────────────────


class ConfigError(ProdFactoryError):
    """Configuration file is malformed, missing, or unreadable."""


class MissingAPIKeyError(ConfigError):
    """The Together AI API key was not found in env or config.

    User message:
        Error: Together AI API key not found. Set TOGETHER_API_KEY or run:
        prod-factory config set together_api_key <key>
    """


# ── Project lifecycle ─────────────────────────────────────────────────────────


class ProjectNotFoundError(ProdFactoryError):
    """No project with the given name exists in the state database.

    User message:
        Error: Project "<name>" not found. Run: prod-factory list
    """


class ProjectAlreadyExistsError(ProdFactoryError):
    """A project with this name already exists.

    User message:
        Error: Project "<name>" already exists. Use a different name or run:
        prod-factory list
    """


class InvalidProjectStateError(ProdFactoryError):
    """A command was invoked while the project is in an incompatible state.

    Example: calling ``generate`` before the plan has been approved.

    User message:
        Error: Cannot run "<cmd>" while project is in state <state>.
        Expected: <expected_state>
    """


# ── Planning ──────────────────────────────────────────────────────────────────


class PlanGenerationError(ProdFactoryError):
    """The Planner agent failed to produce a valid plan after all retries.

    User message:
        Error: Plan generation failed after 3 attempts. Check logs with:
        prod-factory logs --project <name>
    """


class PlanValidationError(ProdFactoryError):
    """The plan returned by the Planner is not valid per the schema.

    User message:
        Error: Planner returned an invalid plan structure. Details in ai_trace.log
    """


class CyclicDependencyError(PlanValidationError):
    """The task dependency graph contains a cycle.

    Raised at :meth:`DAGScheduler.load` time before any task is dispatched.

    User message:
        Error: The plan contains a cyclic dependency: <task A> → <task B> → <task A>.
        Export and fix the plan.
    """


# ── Model Gateway ─────────────────────────────────────────────────────────────


class ModelGatewayError(ProdFactoryError):
    """Base class for errors originating from the Model Gateway.

    ``ModelGateway.complete()`` raises immediately on the first failure and
    performs no internal retry.  All retry logic lives in
    :class:`~prod_factory.orchestrator.retry.RetryController`.
    """


class ModelRateLimitError(ModelGatewayError):
    """Together AI responded with HTTP 429 (rate limit exceeded).

    User message:
        Warning: Rate limit hit on all model tiers for task "<name>".
        Retrying after <n>s...
    """


class ModelTimeoutError(ModelGatewayError):
    """The HTTP request to Together AI exceeded the configured timeout.

    User message:
        Warning: Model timed out on task "<name>" (tier <tier>). Retrying...
    """


class ModelGatewayExhaustedError(ModelGatewayError):
    """All three model tiers have failed after the maximum number of retries.

    Raised after exactly 9 total failed attempts (3 per tier × 3 tiers).

    User message:
        Error: Task "<name>" failed on all model tiers after 9 attempts.
        Options: [R]etry [S]kip [A]bort
    """


# ── Agent ─────────────────────────────────────────────────────────────────────


class AgentOutputParseError(ProdFactoryError):
    """The model response could not be parsed into the expected schema.

    ``AgentHarness.run_task()`` makes one correction-prompt retry before
    raising this error to :class:`~prod_factory.orchestrator.engine.OrchestratorEngine`.
    The single correction retry does **not** increment ``Task.retry_count``.

    User message:
        Warning: Task "<name>" returned unparseable output. Retrying with
        correction prompt...
    """


# ── Verification ──────────────────────────────────────────────────────────────


class VerificationSubsystemError(ProdFactoryError):
    """An internal error occurred inside the verification subsystem.

    This is distinct from a lint/test *failure* (which is a normal workflow
    event). This exception signals an unexpected problem in the verifier itself
    (e.g., ruff binary crash, filesystem permission error).

    User message:
        Error: Verification subsystem error on task "<name>": <reason>
    """


class SandboxTimeoutError(VerificationSubsystemError):
    """A test subprocess exceeded the configured sandbox timeout.

    User message:
        Warning: Test run for task "<name>" timed out after 120s.
    """


# ── Persistence ───────────────────────────────────────────────────────────────


class DatabaseError(ProdFactoryError):
    """An unexpected error occurred in the persistence layer."""


class WorkspaceError(ProdFactoryError):
    """A workspace filesystem operation failed (disk full, permission denied).

    User message:
        Error: Cannot write to workspace at <path>: <OS error>.
        Free disk space or check permissions.
    """
