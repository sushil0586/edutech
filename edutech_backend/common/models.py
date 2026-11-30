import uuid

from django.db import models
from django.core.exceptions import ValidationError


def validate_active_new_relations(instance, *fields):
    """Reject new inactive parents while allowing existing historical links."""
    previous = None
    if not instance._state.adding:
        previous = type(instance)._base_manager.filter(pk=instance.pk).values(
            "is_active", *(f"{field}_id" for field in fields)
        ).first()
    reactivating = bool(previous and not previous["is_active"] and instance.is_active)
    for field in fields:
        current_id = getattr(instance, f"{field}_id", None)
        if current_id is None:
            continue
        if previous and not reactivating and previous[f"{field}_id"] == current_id:
            continue
        related = getattr(instance, field)
        if not related.is_active:
            raise ValidationError({field: "Select an active record."})


class BaseModel(models.Model):
    """Base model for shared audit fields across domain apps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
