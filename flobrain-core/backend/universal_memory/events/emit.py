"""The one way to write a MemoryEvent (04-INTERFACES.md section 2)."""
from universal_memory.models import MemoryEvent

REFUSED_PAYLOAD_KEYS = frozenset({"value", "quote", "content", "input_text"})


def refuse_text(node, keys: frozenset[str] = REFUSED_PAYLOAD_KEYS) -> None:
    """ValueError when a text-bearing key appears at any depth. Checks key names only."""
    if isinstance(node, dict):
        for key, child in node.items():
            if str(key).lower() in keys:
                raise ValueError(f"Log payloads never carry text: {str(key).lower()!r}.")
            refuse_text(child, keys)
    elif isinstance(node, (list, tuple)):
        for child in node:
            refuse_text(child, keys)


def record_event(
    space,
    event_type: str,
    *,
    actor=None,
    memory=None,
    candidate=None,
    import_job=None,
    payload: dict | None = None,
    request_id: str = "",
) -> MemoryEvent:
    """Append one audit event, in the caller's transaction.

    Raises ValueError for an unknown ``event_type``, for a payload with a
    text-bearing key at any depth, and for a row from another space. The check
    is on key names: callers must still pass only ids, states and counts.
    """
    if event_type not in MemoryEvent.Type.values:
        raise ValueError(f"Unknown event type: {event_type!r}.")
    payload = payload or {}
    refuse_text(payload)
    for related in (memory, candidate, import_job):
        if related is not None and related.space_id != space.pk:
            raise ValueError("The event refers to a row in another memory space.")
    return MemoryEvent.objects.create(
        space=space,
        event_type=event_type,
        actor=actor,
        memory=memory,
        candidate=candidate,
        import_job=import_job,
        payload=payload,
        request_id=request_id,
    )
