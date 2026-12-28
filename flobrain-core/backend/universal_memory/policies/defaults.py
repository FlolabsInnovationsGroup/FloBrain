"""Processing policy used when a space has none of its own (03-CONTRACTS.md 2.6, 3.2)."""
from universal_memory.models import ProcessingPolicy, Sensitivity

DEFAULT_POLICY = {
    "require_review": True,
    "allow_external_extraction": True,
    "retain_raw_archive": False,
    "default_sensitivity": Sensitivity.NORMAL.value,
}


def policy_snapshot(policy: ProcessingPolicy | None = None) -> dict:
    """The values to store on ``ImportJob.policy_snapshot``; the defaults without a policy.

    A new dict every time, so a later policy edit never changes a job's record.
    """
    if policy is None:
        return dict(DEFAULT_POLICY)
    return {name: getattr(policy, name) for name in DEFAULT_POLICY}
