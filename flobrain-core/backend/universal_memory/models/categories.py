from django.db import models
from django.db.models.functions import Upper

from .base import UUIDModel


class MemoryCategory(UUIDModel):
    """A topic such as Work or Health that an owner sorts memories into.

    The app calls this a "space". It is not a ``MemorySpace``, which says who
    owns the memories and is what every permission check uses.
    """

    space = models.ForeignKey(
        "universal_memory.MemorySpace", on_delete=models.CASCADE, related_name="categories"
    )
    name = models.CharField(max_length=64)
    description = models.CharField(max_length=500, blank=True, default="")
    # Null for the starter categories, and after the creator's account is deleted.
    created_by = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "um_memory_categories"
        verbose_name_plural = "memory categories"
        constraints = [
            # Upper, because that is how PostgreSQL compares ``name__iexact``.
            models.UniqueConstraint("space", Upper("name"), name="um_category_unique_name_per_space"),
        ]

    def __str__(self):
        # Never the name: a user may have called it anything.
        return f"category {self.id}"
