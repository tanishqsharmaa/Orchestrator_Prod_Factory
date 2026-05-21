"""Enumerations shared across all prod-factory layers.

All enums are string-valued so they serialise transparently via Pydantic
and SQLite (stored as TEXT columns).
"""

from __future__ import annotations

from enum import StrEnum


class ProjectState(StrEnum):
    """State machine states for a Project.

    Transitions (16 valid):
        CREATED            → PLANNING           (prod-factory plan)
        PLANNING           → AWAITING_APPROVAL  (GLM-5.1 returns valid plan)
        PLANNING           → FAILED             (plan generation fails after retries)
        AWAITING_APPROVAL  → GENERATING         (user approves / --auto-approve)
        AWAITING_APPROVAL  → CREATED            (user rejects)
        AWAITING_APPROVAL  → AWAITING_APPROVAL  (user imports edited plan)
        GENERATING         → PAUSED             (prod-factory pause)
        GENERATING         → ASSEMBLING         (all tasks terminal)
        GENERATING         → FAILED             (user aborts / unrecoverable error)
        PAUSED             → GENERATING         (prod-factory resume)
        PAUSED             → FAILED             (prod-factory cancel)
        ASSEMBLING         → COMPLETED          (assembly succeeds)
        ASSEMBLING         → FAILED             (assembly error — non-README)
        COMPLETED          → [terminal]
        FAILED             → [terminal]
        FAILED             → PLANNING           (prod-factory plan --update reset)
    """

    CREATED = "CREATED"
    PLANNING = "PLANNING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    GENERATING = "GENERATING"
    PAUSED = "PAUSED"
    ASSEMBLING = "ASSEMBLING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class TaskState(StrEnum):
    """State machine states for a Task.

    Transitions:
        PENDING      → IN_PROGRESS  (dependencies met + semaphore acquired)
        IN_PROGRESS  → COMPLETED    (AI call + verification pass)
        IN_PROGRESS  → PENDING      (retry: retry_count < max_retries)
        IN_PROGRESS  → FAILED       (all retries exhausted)
        IN_PROGRESS  → PENDING      (crash recovery: reset from IN_PROGRESS)
        FAILED       → PENDING      (prod-factory retry)
        FAILED       → SKIPPED      (user chooses [S]kip at escalation gate)
        SKIPPED      → [terminal]
        COMPLETED    → [terminal]
        FAILED       → [terminal]   (project cancelled)
    """

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class TaskType(StrEnum):
    """Typed task categories used for model routing and verification dispatch."""

    PLANNING = "planning"
    REQUIREMENTS_ANALYSIS = "requirements_analysis"
    SYSTEM_ARCHITECTURE = "system_architecture"
    UI_DESIGN = "ui_design"
    FRONTEND_CODEGEN = "frontend_codegen"
    BACKEND_CODEGEN = "backend_codegen"
    API_IMPL = "api_impl"
    BUSINESS_LOGIC = "business_logic"
    SCHEMA_DESIGN = "schema_design"
    TEST_GENERATION = "test_generation"
    SECURITY_REVIEW = "security_review"
    DEVOPS_SCRIPTS = "devops_scripts"
    DOCUMENTATION = "documentation"
    RAG_RETRIEVAL = "rag_retrieval"
    LONG_CONTEXT = "long_context"
    VERIFICATION_REVISION = "verification_revision"
    ASSEMBLY_README = "assembly_readme"


class AgentRole(StrEnum):
    """Named agent roles that map 1-to-1 to Jinja2 prompt template files."""

    PLANNER = "planner"
    FRONTEND_DEV = "frontend_dev"
    BACKEND_DEV = "backend_dev"
    TESTER = "tester"
    SECURITY_REVIEWER = "security_reviewer"
    DEVOPS_ENGINEER = "devops_engineer"
    TECHNICAL_WRITER = "technical_writer"
    REVISION_AGENT = "revision"
    ASSEMBLER = "assembler"


class ModelTier(StrEnum):
    """Model tier used for fallback escalation tracking."""

    PRIMARY = "PRIMARY"
    SECONDARY = "SECONDARY"
    TERTIARY = "TERTIARY"


class VerificationStatus(StrEnum):
    """Verification outcome for a task artifact."""

    PENDING = "PENDING"
    PASS = "PASS"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"


class EventType(StrEnum):
    """Structured event types written to the append-only JSONL event log.

    ``AI_PROMPT`` and ``AI_RESPONSE`` are emitted at DEBUG level only and
    are written to ``ai_trace.log``, not the main ``events.jsonl``.
    """

    PROJECT_CREATED = "PROJECT_CREATED"
    PROJECT_STATE_CHANGED = "PROJECT_STATE_CHANGED"
    PLAN_GENERATED = "PLAN_GENERATED"
    USER_APPROVED = "USER_APPROVED"
    USER_REJECTED = "USER_REJECTED"
    TASK_STARTED = "TASK_STARTED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_FAILED = "TASK_FAILED"
    TASK_RETRY = "TASK_RETRY"
    TASK_SKIPPED = "TASK_SKIPPED"
    MODEL_FALLBACK = "MODEL_FALLBACK"
    VERIFICATION_PASSED = "VERIFICATION_PASSED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    REVISION_STARTED = "REVISION_STARTED"
    REVISION_COMPLETED = "REVISION_COMPLETED"
    ASSEMBLY_STARTED = "ASSEMBLY_STARTED"
    ASSEMBLY_COMPLETED = "ASSEMBLY_COMPLETED"
    AI_PROMPT = "AI_PROMPT"    # DEBUG level only
    AI_RESPONSE = "AI_RESPONSE"  # DEBUG level only


class LogLevel(StrEnum):
    """Structured log levels matching structlog conventions."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
