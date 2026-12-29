"""Read-only FLO-LEX-001 review inside memory. No external writes or second index.

The trusted caller supplies the authorized canonical task map, approved evidence
references and a fresh access check on each run. Never accept these from an LLM.
Use one manifest per source revision. Unit IDs are stable source locators, not
model-generated task titles. A finding ID identifies a particular source span.
"""
from dataclasses import dataclass
from hashlib import sha256

from .models import MemoryNode


@dataclass(frozen=True)
class Evidence:
    task: str
    field: str
    node: str
    revision: str  # MemoryNode.updated_at.isoformat()
    source_digest: str  # SHA-256 of exact UTF-8 source at approval
    start: int     # Unicode code points, half-open
    end: int


def coverage(expected, primary, independent):
    """Map each unit to a set of finding IDs. Empty set means checked with none.
    Missing/None means incomplete. The second pass can be a human review.
    """
    units = set(expected)
    if not units or not all(isinstance(k, str) and k.strip() for k in units):
        raise ValueError("A nonempty source manifest is required")
    if (set(primary) | set(independent)) - units:
        raise ValueError("Unexpected source unit")
    rows = {}
    for key in sorted(units):
        a, b = primary.get(key), independent.get(key)
        for findings in (a, b):
            if findings is not None and (
                not isinstance(findings, (set, frozenset))
                or not all(isinstance(f, str) and f.strip() for f in findings)
            ):
                raise ValueError("Expected a set of source finding IDs")
        if a is None or b is None:
            rows[key] = {"state": "incomplete"}
        elif a != b:
            rows[key] = {"state": "review", "second_only": sorted(b - a),
                         "first_only": sorted(a - b)}
        else:
            rows[key] = {"state": "agreed" if a else "checked_empty"}
    return rows


def review(*, owner_id, query, bindings, evidence, can_read, expected,
           primary, independent, recall):
    """Bindings map authorized workflow node IDs to canonical task IDs.
    can_read(task_id, node_id) must recheck both grants in the current workspace.
    An empty recall result never confers permission to create a task.
    """
    if not owner_id or not query.strip():
        raise ValueError("Missing owner or request")
    checks = coverage(expected, primary, independent)
    hits = recall(owner_id, query, limit=30)
    eligible = MemoryNode.objects.filter(
        owner_id=owner_id, is_excluded=False, superseded_by__isnull=True
    )
    scores = {}
    for node_id, _, score in hits:
        task = bindings.get(node_id)
        if task and can_read(task, node_id):
            scores[node_id] = score
    ranked = {}
    for node_id in eligible.filter(pk__in=scores, memory_type="workflow").values_list("pk", flat=True):
        task = bindings[node_id]
        ranked[task] = max(ranked.get(task, scores[node_id]), scores[node_id])
    refs = {ref for ref in evidence if ref.task in ranked and can_read(ref.task, ref.node)}
    sources = eligible.in_bulk({ref.node for ref in refs})
    digests = {key: sha256(node.content.encode()).hexdigest() for key, node in sources.items()}
    support = {task: [] for task in ranked}
    stale = set()
    for ref in sorted(refs, key=lambda r: (r.task, r.field, r.node, r.start, r.end, r.revision, r.source_digest)):
        node = sources.get(ref.node)
        if (node is None or digests[ref.node] != ref.source_digest or
                node.updated_at.isoformat() != ref.revision or
                not 0 <= ref.start < ref.end <= len(node.content)):
            stale.add(ref.task)
            continue
        support[ref.task].append({"field": ref.field, "source": ref.node,
                                  "revision": ref.revision, "span": [ref.start, ref.end],
                                  "excerpt": node.content[ref.start:ref.end]})
    candidates = [
        {"task": key, "score": ranked[key], "evidence": support[key],
         "needs_evidence_review": key in stale or not support[key]}
        for key in sorted(ranked, key=lambda k: (-ranked[k], k))
    ]
    return {"candidates": candidates, "coverage": checks,
            "unresolved": [k for k, v in checks.items() if v["state"] in ("review", "incomplete")],
            "decision": "review" if candidates else "unverified"}
