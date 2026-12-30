"""Creates memory spaces. Who may use one is decided in ``services/authz.py`` (S1.2)."""
from django.db import transaction

from universal_memory.models import MemoryCategory, MemorySpace

FALLBACK_CATEGORY = "Other"
STARTER_CATEGORIES = (
    ("About me", "Who you are and what you prefer."),
    ("Academics", "Courses, studies and research."),
    ("Work", "Jobs, projects and colleagues."),
    ("Home", "Family, household and everyday life."),
    ("Health", "Health, fitness and wellbeing."),
    ("Money", "Budgets, bills and financial plans."),
    (FALLBACK_CATEGORY, "Anything that fits nowhere else."),
)


@transaction.atomic
def ensure_personal_space(user) -> MemorySpace:
    """The user's personal space, created with the starter categories on first use.

    Safe to call on every request. The categories are only added together with
    the space, so one the user deletes later does not come back.
    """
    space, created = MemorySpace.objects.get_or_create(kind=MemorySpace.Kind.PERSONAL, owner_user=user)
    if created:
        MemoryCategory.objects.bulk_create(
            MemoryCategory(space=space, name=name, description=description)
            for name, description in STARTER_CATEGORIES
        )
    return space
