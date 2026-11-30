from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import AccountRole

from common.responses import action_response


class InstituteWriteScopeMixin:
    """Reject a submitted institute outside the authenticated account's scope."""

    def _check_write_institute(self, serializer):
        profile = getattr(self.request.user, "account_profile", None)
        if profile is None or not profile.is_active:
            raise PermissionDenied("An active account profile is required.")
        if profile.role == AccountRole.PLATFORM_ADMIN:
            return
        institute = serializer.validated_data.get("institute")
        institute_id = getattr(institute, "pk", None)
        if institute is None and serializer.instance is not None:
            institute_id = serializer.instance.institute_id
        if not profile.institute_id or institute_id != profile.institute_id:
            raise PermissionDenied("You cannot write to another institute.")

    def perform_create(self, serializer):
        self._check_write_institute(serializer)
        try:
            super().perform_create(serializer)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(getattr(exc, "message_dict", None) or exc.messages) from exc

    def perform_update(self, serializer):
        self._check_write_institute(serializer)
        try:
            super().perform_update(serializer)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(getattr(exc, "message_dict", None) or exc.messages) from exc


class RelatedInstituteWriteScopeMixin(InstituteWriteScopeMixin):
    """Check the institute of the related owner on nested records."""

    institute_owner_field = None

    def _check_write_institute(self, serializer):
        profile = getattr(self.request.user, "account_profile", None)
        if profile is None or not profile.is_active:
            raise PermissionDenied("An active account profile is required.")
        if profile.role == AccountRole.PLATFORM_ADMIN:
            return
        owner = serializer.validated_data.get(self.institute_owner_field)
        if owner is None and serializer.instance is not None:
            owner = getattr(serializer.instance, self.institute_owner_field)
        if owner is None or not profile.institute_id or owner.institute_id != profile.institute_id:
            raise PermissionDenied("You cannot write to another institute.")


class SoftDeleteModelViewSetMixin:
    archive_message = "Record archived successfully."

    def perform_destroy(self, instance):
        if hasattr(instance, "is_active"):
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
            return
        instance.delete()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return action_response(message=self.archive_message, status_code=status.HTTP_200_OK)
