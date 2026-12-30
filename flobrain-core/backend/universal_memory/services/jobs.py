"""Import job state machine (S1.3, M3).

The table below is ``03-CONTRACTS.md`` section 4, copied row for row. The
contract wins if the two ever differ: fix this file, not the contract.

``transition`` is pure. ``move`` is the database part: it locks the row
(``select_for_update``), asks ``transition``, sets the timestamps, blanks the
submitted text at a terminal state (ADR-007) and writes ``job.state_changed``.
Only this module changes ``ImportJob.state``.

"Re-entrant" ``review_required`` (contract section 4) is expressed as
``review_required -> committing -> review_required``; there is no self-loop.
"""
from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from django.db import transaction
from django.utils import timezone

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


def move(
    job_id: UUID,
    to: str,
    *,
    actor: str,
    actor_id: UUID | None = None,
    request_id: str = "",
    reason_code: str | None = None,
    before_save: Callable | None = None,
):
    """Move one job, under a row lock, and record it. Returns the saved job.

    ``before_save(job)`` may change other fields (attempt, error, counts) in the
    same transaction; it runs after the move was found valid.
    """
    from universal_memory.events.emit import record_event
    from universal_memory.models import ImportJob, MemoryEvent
    from users.models import User

    with transaction.atomic():
        job = ImportJob.objects.select_for_update().select_related("space").get(pk=job_id)
        current = job.state
        transition(current, to, actor=actor)
        if before_save is not None:
            before_save(job)
        now = timezone.now()
        job.state = to
        if current == "created" and to == "validating":
            job.started_at = now
        if to in TERMINAL:
            job.finished_at = now
            if not job.policy_snapshot.get("retain_raw_archive", False):
                job.input_text = ""
        job.save()
        payload = {"from": current, "to": to, "attempt": job.attempt}
        if reason_code:
            payload["reason_code"] = reason_code
        record_event(
            job.space,
            MemoryEvent.Type.JOB_STATE_CHANGED,
            actor=User.objects.filter(pk=actor_id).first() if actor_id else None,
            import_job=job,
            payload=payload,
            request_id=request_id,
        )
    return job
