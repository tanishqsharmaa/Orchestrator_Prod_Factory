"""ProjectStateMachine — validates and applies project state transitions."""
from __future__ import annotations

from prod_factory.domain.enums import ProjectState

# Valid state transitions: (from, to)
VALID_TRANSITIONS: frozenset[tuple[ProjectState, ProjectState]] = frozenset({
    (ProjectState.CREATED,           ProjectState.PLANNING),
    (ProjectState.PLANNING,          ProjectState.AWAITING_APPROVAL),
    (ProjectState.PLANNING,          ProjectState.FAILED),
    (ProjectState.AWAITING_APPROVAL, ProjectState.GENERATING),
    (ProjectState.AWAITING_APPROVAL, ProjectState.CREATED),
    (ProjectState.AWAITING_APPROVAL, ProjectState.AWAITING_APPROVAL),
    (ProjectState.GENERATING,        ProjectState.PAUSED),
    (ProjectState.GENERATING,        ProjectState.ASSEMBLING),
    (ProjectState.GENERATING,        ProjectState.FAILED),
    (ProjectState.PAUSED,            ProjectState.GENERATING),
    (ProjectState.PAUSED,            ProjectState.FAILED),
    (ProjectState.ASSEMBLING,        ProjectState.COMPLETED),
    (ProjectState.ASSEMBLING,        ProjectState.FAILED),
    (ProjectState.FAILED,            ProjectState.PLANNING),
})


def is_valid_transition(from_state: ProjectState, to_state: ProjectState) -> bool:
    """Return True if the given state transition is valid."""
    return (from_state, to_state) in VALID_TRANSITIONS
