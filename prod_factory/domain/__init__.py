"""Pydantic domain models shared across all layers.

Import from here rather than from individual submodules to keep
import paths stable if modules are ever reorganised.
"""

from prod_factory.domain.enums import (
    AgentRole,
    EventType,
    LogLevel,
    ModelTier,
    ProjectState,
    TaskState,
    TaskType,
    VerificationStatus,
)
from prod_factory.domain.events import EventRecord
from prod_factory.domain.messages import (
    Message,
    ModelRequest,
    ModelResponse,
    ModelTierConfig,
)
from prod_factory.domain.plan import (
    ArchitecturePlan,
    AssembleResult,
    DAGResult,
    GenerateResult,
    PlanResult,
    TaskSpec,
)
from prod_factory.domain.project import (
    BriefQualityFlags,
    Project,
    ProjectStatus,
    ProjectSummary,
)
from prod_factory.domain.task import (
    TASK_TYPE_TO_AGENT_ROLE,
    SubprocessResult,
    Task,
    TaskOutput,
    TaskResult,
    TaskSummary,
    VerificationError,
    VerificationResult,
)

__all__ = [
    # Enums
    "AgentRole",
    "EventType",
    "LogLevel",
    "ModelTier",
    "ProjectState",
    "TaskState",
    "TaskType",
    "VerificationStatus",
    # Events
    "EventRecord",
    # Messages
    "Message",
    "ModelRequest",
    "ModelResponse",
    "ModelTierConfig",
    # Plan
    "ArchitecturePlan",
    "AssembleResult",
    "DAGResult",
    "GenerateResult",
    "PlanResult",
    "TaskSpec",
    # Project
    "BriefQualityFlags",
    "Project",
    "ProjectStatus",
    "ProjectSummary",
    # Task
    "TASK_TYPE_TO_AGENT_ROLE",
    "SubprocessResult",
    "Task",
    "TaskOutput",
    "TaskResult",
    "TaskSummary",
    "VerificationError",
    "VerificationResult",
]
