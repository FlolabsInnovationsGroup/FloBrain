"""Names shown to other people (meeting calls, waiting rooms, invitee lists).

Never falls back to the email address: other participants must not learn it.
"""

FALLBACK_NAME = "FloBrain user"


def public_name(user):
    """Return the user's name (``username`` holds the profile's full name)."""
    name = (getattr(user, "username", None) or "").strip() if user else ""
    return name or FALLBACK_NAME
