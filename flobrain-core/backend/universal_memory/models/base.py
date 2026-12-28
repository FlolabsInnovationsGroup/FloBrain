import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        abstract = True


class SameSpaceMixin:
    """Refuses to create a row whose related rows belong to another memory space.

    Runs on ``save()`` of a new row. ``bulk_create`` and queryset updates bypass
    it, so code that uses them must take every id from one scoped queryset.
    """

    same_space_fields: tuple[str, ...] = ()

    def save(self, *args, **kwargs):
        if self._state.adding:
            for name in self.same_space_fields:
                related = getattr(self, name)
                # A policy without a space is a global default and fits every space.
                if related is not None and related.space_id not in (None, self.space_id):
                    raise ValidationError({name: "Belongs to another memory space."})
        super().save(*args, **kwargs)
