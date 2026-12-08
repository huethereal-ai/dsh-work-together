"""Task lifecycle and guarded state transitions."""
from enum import Enum

class TaskState(str, Enum):
    CREATED="CREATED"; ANALYZING="ANALYZING"; WAITING_FOR_CONTEXT="WAITING_FOR_CONTEXT"; WAITING_FOR_USER="WAITING_FOR_USER"
    READY="READY"; DISPATCHED="DISPATCHED"; EXECUTING="EXECUTING"; REPORT_SUBMITTED="REPORT_SUBMITTED"; REVIEWING="REVIEWING"
    REVISION_REQUIRED="REVISION_REQUIRED"; COMPLETED="COMPLETED"; FAILED="FAILED"; CANCELLED="CANCELLED"

class InvalidTransition(ValueError): pass

_TRANSITIONS = {
    (None,"createTask"): TaskState.CREATED,
    ("CREATED","analyze_development_request"): TaskState.ANALYZING,
    ("ANALYZING","missing_requirement"): TaskState.WAITING_FOR_USER,
    ("ANALYZING","missing_evidence"): TaskState.WAITING_FOR_CONTEXT,
    ("WAITING_FOR_USER","provideContext"): TaskState.ANALYZING,
    ("WAITING_FOR_CONTEXT","provideContext"): TaskState.ANALYZING,
    ("ANALYZING","generate_development_brief"): TaskState.READY,
    ("REVISION_REQUIRED","generate_development_brief"): TaskState.READY,
    ("READY","dispatch_task"): TaskState.DISPATCHED,
    ("DISPATCHED","acceptBrief"): TaskState.EXECUTING,
    ("EXECUTING","submitReport"): TaskState.REPORT_SUBMITTED,
    ("REPORT_SUBMITTED","requestReview"): TaskState.REVIEWING,
    ("REVIEWING","APPROVED"): TaskState.COMPLETED,
    ("REVIEWING","NEEDS_REVISION"): TaskState.REVISION_REQUIRED,
    ("REVIEWING","INSUFFICIENT_EVIDENCE"): TaskState.REVISION_REQUIRED,
    ("REVIEWING","REJECTED"): TaskState.FAILED,
}
_TERMINAL = {TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED}

def transition(current: TaskState | str | None, action: str, *, guard: str | None = None) -> TaskState:
    state = None if current is None else TaskState(current).value
    key = (state, guard if guard in {"missing_requirement","missing_evidence","APPROVED","NEEDS_REVISION","INSUFFICIENT_EVIDENCE","REJECTED"} else action)
    if action == "cancel" and state and TaskState(state) not in _TERMINAL:
        return TaskState.CANCELLED
    target = _TRANSITIONS.get(key)
    if target is None:
        raise InvalidTransition(f"invalid transition: {state!r} via {action!r}")
    return target

def is_terminal(state: TaskState | str) -> bool:
    return TaskState(state) in _TERMINAL
