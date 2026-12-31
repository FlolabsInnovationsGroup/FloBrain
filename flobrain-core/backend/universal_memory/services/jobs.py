"""Import job state machine (S1.3, M3).

The table below is ``03-CONTRACTS.md`` section 4, copied row for row. The
contract wins if the two ever differ: fix this file, not the contract.

This module is pure: no ORM, no Django imports. PR 2 adds the database
wrapper (``select_for_update``, the ``job.state_changed`` event, timestamps,
the ``attempt < max_attempts`` check on retry) and calls ``transition`` here.
Only this module decides whether ``ImportJob.state`` may change.

"Re-entrant" ``review_required`` (contract section 4) is expressed as
``review_required -> committing -> review_required``; there is no self-loop.
"""
from __future__ import annotations

# Who may trigger a transition (the contract's "Triggered by" column).
WORKER = "worker"    # Celery tasks: process_import_job, extract_import_job
OWNER = "owner"      # the user, through the API (cancel, retry, approve)
SERVICE = "service"  # the review service finishing a commit
ACTORS = frozenset({WORKER, OWNER, SERVICE})

STATES = (
    "created",
    "validating",
    "parsing",
    "extracting",
    "reconciling",
    "review_required",
    "committing",
    "completed",
    "partially_completed",
    "failed",
    "cancelled",
)

TERMINAL = frozenset({"completed", "partially_completed", "failed", "cancelled"})

# (from, to) -> actors allowed to make that move. Every pair not listed is invalid.
TRANSITIONS: dict[tuple[str, str], frozenset[str]] = {
    ("created", "validating"): frozenset({WORKER}),
    ("created", "cancelled"): frozenset({OWNER}),
    ("validating", "parsing"): frozenset({WORKER}),
    ("validating", "failed"): frozenset({WORKER}),
    ("validating", "cancelled"): frozenset({OWNER}),
    ("parsing", "extracting"): frozenset({WORKER}),
    ("parsing", "failed"): frozenset({WORKER}),
    ("parsing", "cancelled"): frozenset({OWNER}),
    ("extracting", "reconciling"): frozenset({WORKER}),
    ("extracting", "partially_completed"): frozenset({WORKER}),
    ("extracting", "failed"): frozenset({WORKER}),
    ("extracting", "cancelled"): frozenset({OWNER}),
    ("reconciling", "review_required"): frozenset({WORKER}),
    ("reconciling", "committing"): frozenset({WORKER}),
    ("reconciling", "failed"): frozenset({WORKER}),
    ("review_required", "committing"): frozenset({OWNER}),
    ("review_required", "completed"): frozenset({OWNER}),
    ("review_required", "partially_completed"): frozenset({OWNER}),
    ("review_required", "cancelled"): frozenset({OWNER}),
    ("committing", "review_required"): frozenset({SERVICE}),
    ("committing", "completed"): frozenset({SERVICE}),
    ("committing", "partially_completed"): frozenset({SERVICE}),
    ("committing", "failed"): frozenset({SERVICE}),
    ("failed", "created"): frozenset({OWNER}),
    ("partially_completed", "created"): frozenset({OWNER}),
}

# from -> set of reachable states, derived from TRANSITIONS (the BRIEF's shape).
ALLOWED: dict[str, set[str]] = {state: set() for state in STATES}
for _from, _to in TRANSITIONS:
    ALLOWED[_from].add(_to)
del _from, _to


class InvalidTransition(Exception):
    """A move the contract does not allow. Maps to 409 ``invalid_state_transition``.

    Carries only state names and the actor, never job content.
    """

    code = "invalid_state_transition"

    def __init__(self, current: str, to: str, actor: str):
        self.current = current
        self.to = to
        self.actor = actor
        super().__init__(f"Cannot move an import job from '{current}' to '{to}' as '{actor}'.")


def transition(current: str, to: str, *, actor: str) -> str:
    """Return ``to`` if ``actor`` may move a job from ``current`` to ``to``; else raise."""
    allowed_actors = TRANSITIONS.get((current, to))
    if allowed_actors is None or actor not in allowed_actors:
        raise InvalidTransition(current, to, actor)
    return to
