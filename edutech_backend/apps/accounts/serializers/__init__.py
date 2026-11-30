import hashlib
import hmac
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.core.cache import cache
from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.utils import get_md5_hash_password
from rest_framework.exceptions import AuthenticationFailed

from apps.academics.models import Subject
from apps.accounts.access import ensure_account_access
from apps.accounts.models import AccountProfile, AccountSession, SupportRequest
from apps.accounts.services import (
    complete_public_onboarding,
    create_public_registration_account,
    validate_confirmed_password,
    confirm_password_reset,
)
from apps.economy.services import get_or_create_student_referral_code
from apps.geography.services import resolve_location_selection


User = get_user_model()


def issue_session_tokens(user):
    AccountSession.objects.filter(user=user, expires_at__lte=timezone.now()).delete()
    refresh = RefreshToken.for_user(user)
    session = AccountSession.objects.create(
        user=user,
        expires_at=datetime.fromtimestamp(refresh["exp"], tz=datetime_timezone.utc),
    )
    refresh["sid"] = str(session.id)
    return refresh


class PasswordResetRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    request = serializers.UUIDField()
    token = serializers.CharField(min_length=20, max_length=200)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Password confirmation does not match."})
        return attrs

    def save(self, **kwargs):
        try:
            return confirm_password_reset(
                request_id=self.validated_data["request"],
                raw_token=self.validated_data["token"],
                new_password=self.validated_data["new_password"],
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if getattr(exc, "message_dict", None) else {"new_password": exc.messages}
            raise serializers.ValidationError(detail) from exc


class SupportRequestSerializer(serializers.ModelSerializer):
    requester_username = serializers.CharField(source="requester.username", read_only=True)

    class Meta:
        model = SupportRequest
        fields = (
            "id", "requester", "requester_username", "institute", "category",
            "subject", "description", "status", "created_at", "updated_at",
            "resolution_notes", "resolved_by", "resolved_at",
        )
        read_only_fields = (
            "requester", "institute", "status", "resolution_notes", "resolved_by",
            "resolved_at", "created_at", "updated_at",
        )


class SupportRequestResolutionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=("in_progress", "resolved", "closed"))
    resolution_notes = serializers.CharField(min_length=3)


def _login_success_cache_key(*, username, password_hash):
    return f"accounts:login-success:{username.lower()}:{password_hash}"


def _login_password_digest(password):
    return hashlib.sha256(
        f"{settings.SECRET_KEY}:{password}".encode("utf-8")
    ).hexdigest()


def _profile_for_login_user(user):
    return (
        AccountProfile.objects.select_related(
            "user",
            "institute",
            "student_profile__program",
            "student_profile__academic_year",
            "student_profile__cohort",
            "teacher_profile",
            "location_profile",
            "acquisition_profile",
        )
        .filter(user=user)
        .first()
    )


class AccountProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    display_name = serializers.SerializerMethodField()
    institute_name = serializers.SerializerMethodField()
    institute_access_suspended = serializers.BooleanField(source="institute.is_suspended", read_only=True, default=False)
    student_context = serializers.SerializerMethodField()
    parent_context = serializers.SerializerMethodField()
    location_context = serializers.SerializerMethodField()
    acquisition_context = serializers.SerializerMethodField()

    def get_display_name(self, obj) -> str:
        student_profile = getattr(obj, "student_profile", None)
        if student_profile and student_profile.full_name.strip():
            return student_profile.full_name.strip()
        parent_profile = getattr(obj, "parent_profile", None)
        if parent_profile and parent_profile.full_name.strip():
            return parent_profile.full_name.strip()

        user = getattr(obj, "user", None)
        full_name = " ".join(
            part.strip()
            for part in [
                getattr(user, "first_name", ""),
                getattr(user, "last_name", ""),
            ]
            if part and part.strip()
        )
        if full_name:
            return full_name
        return getattr(user, "username", "")

    def get_institute_name(self, obj) -> str | None:
        institute = getattr(obj, "institute", None)
        if institute and getattr(institute, "name", "").strip():
            return institute.name.strip()
        return None

    def get_student_context(self, obj) -> dict | None:
        if obj.role != "student" or obj.student_profile_id is None:
            return None

        student = obj.student_profile
        subject_names = []
        seen = set()

        def add_subject_name(value):
            name = str(value or "").strip()
            normalized = name.lower()
            if not name or normalized in seen:
                return
            seen.add(normalized)
            subject_names.append(name)

        program_subject_names = Subject.objects.filter(
            institute=student.institute,
            is_active=True,
        ).filter(
            Q(program=student.program) | Q(program__isnull=True)
        ).order_by("sort_order", "name").values_list("name", flat=True)
        for subject_name in program_subject_names:
            add_subject_name(subject_name)

        result_subject_names = (
            student.topic_performances.filter(is_active=True)
            .select_related("subject")
            .order_by("subject__sort_order", "subject__name")
            .values_list("subject__name", flat=True)
            .distinct()
        )
        for subject_name in result_subject_names:
            add_subject_name(subject_name)

        registered_subjects = obj.registration_context.get("subject_interests", [])
        if isinstance(registered_subjects, list):
            for subject_name in registered_subjects:
                add_subject_name(subject_name)

        referral_code_record = get_or_create_student_referral_code(student=student)
        referral_code = referral_code_record.code if referral_code_record is not None else None

        return {
            "full_name": student.full_name,
            "program_name": student.program.name,
            "academic_year_name": student.academic_year.name,
            "cohort_name": student.cohort.name if student.cohort_id else "",
            "referral_code": referral_code,
            "subject_options": [
                {
                    "value": name,
                    "label": name,
                }
                for name in subject_names
            ],
        }

    def get_parent_context(self, obj) -> dict | None:
        if obj.role != "parent":
            return None
        parent_profile = getattr(obj, "parent_profile", None)
        if parent_profile is None:
            return {
                "parent_profile_id": None,
                "linked_children_count": 0,
                "has_active_links": False,
            }
        active_relationships = parent_profile.relationships.filter(status="active", is_active=True).count()
        return {
            "parent_profile_id": str(parent_profile.id),
            "linked_children_count": active_relationships,
            "has_active_links": active_relationships > 0,
        }

    def get_location_context(self, obj) -> dict | None:
        location_profile = getattr(obj, "location_profile", None)
        if location_profile is None:
            return None
        return {
            "detected_country": location_profile.detected_country,
            "detected_state": location_profile.detected_state,
            "detected_city": location_profile.detected_city,
            "detected_pincode": location_profile.detected_pincode,
            "detected_timezone": location_profile.detected_timezone,
            "detection_source": location_profile.detection_source,
            "detected_at": location_profile.detected_at,
            "confirmed_country": location_profile.confirmed_country,
            "confirmed_state": location_profile.confirmed_state,
            "confirmed_city": location_profile.confirmed_city,
            "confirmed_pincode": location_profile.confirmed_pincode,
            "confirmed_timezone": location_profile.confirmed_timezone,
            "confirmed_at": location_profile.confirmed_at,
        }

    def get_acquisition_context(self, obj) -> dict:
        acquisition_profile = getattr(obj, "acquisition_profile", None)
        if acquisition_profile is None:
            return None
        return {
            "signup_source": acquisition_profile.signup_source,
            "landing_variant": acquisition_profile.landing_variant,
            "platform": acquisition_profile.platform,
            "device_category": acquisition_profile.device_category,
            "app_version": acquisition_profile.app_version,
            "browser_family": acquisition_profile.browser_family,
            "utm_source": acquisition_profile.utm_source,
            "utm_medium": acquisition_profile.utm_medium,
            "utm_campaign": acquisition_profile.utm_campaign,
            "utm_term": acquisition_profile.utm_term,
            "utm_content": acquisition_profile.utm_content,
            "referral_channel": acquisition_profile.referral_channel,
            "referral_identifier": acquisition_profile.referral_identifier,
            "invite_code": acquisition_profile.invite_code,
            "school_name_text": acquisition_profile.school_name_text,
            "school_normalization_status": acquisition_profile.school_normalization_status,
            "metadata": acquisition_profile.metadata,
        }

    class Meta:
        model = AccountProfile
        fields = (
            "id",
            "username",
            "email",
            "display_name",
            "role",
            "institute",
            "institute_name",
            "institute_access_suspended",
            "student_profile",
            "teacher_profile",
            "registration_context",
            "onboarding_status",
            "profile_completion_required",
            "profile_completion_completed_at",
            "onboarding_role",
            "onboarding_version",
            "student_context",
            "parent_context",
            "location_context",
            "acquisition_context",
            "is_active",
        )


class LoginAccountProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    display_name = serializers.SerializerMethodField()
    institute_name = serializers.SerializerMethodField()
    institute_access_suspended = serializers.BooleanField(source="institute.is_suspended", read_only=True, default=False)

    def get_display_name(self, obj) -> str:
        student_profile = getattr(obj, "student_profile", None)
        if student_profile and student_profile.full_name.strip():
            return student_profile.full_name.strip()
        parent_profile = getattr(obj, "parent_profile", None)
        if parent_profile and parent_profile.full_name.strip():
            return parent_profile.full_name.strip()

        user = getattr(obj, "user", None)
        full_name = " ".join(
            part.strip()
            for part in [
                getattr(user, "first_name", ""),
                getattr(user, "last_name", ""),
            ]
            if part and part.strip()
        )
        if full_name:
            return full_name
        return getattr(user, "username", "")

    def get_institute_name(self, obj) -> str | None:
        institute = getattr(obj, "institute", None)
        if institute and getattr(institute, "name", "").strip():
            return institute.name.strip()
        return None

    class Meta:
        model = AccountProfile
        fields = (
            "id",
            "username",
            "email",
            "display_name",
            "role",
            "institute",
            "institute_name",
            "institute_access_suspended",
            "student_profile",
            "teacher_profile",
            "registration_context",
            "onboarding_status",
            "profile_completion_required",
            "profile_completion_completed_at",
            "onboarding_role",
            "onboarding_version",
            "is_active",
        )


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        username = attrs["username"]
        password = attrs["password"]
        existing_user = User.objects.only("id", "is_active", "password").filter(username=username).first()
        cache_key = None
        user = None

        if existing_user is not None:
            cache_key = _login_success_cache_key(
                username=username,
                password_hash=existing_user.password,
            )
            cached_digest = cache.get(cache_key)
            if (
                existing_user.is_active
                and cached_digest is not None
                and hmac.compare_digest(cached_digest, _login_password_digest(password))
            ):
                user = existing_user

        if user is None:
            user = authenticate(username=username, password=password)
        if user is None:
            if existing_user and not existing_user.is_active and existing_user.check_password(password):
                raise serializers.ValidationError({"detail": "User account is inactive."})
            raise serializers.ValidationError({"detail": "Invalid credentials."})

        profile = _profile_for_login_user(user)
        if profile is None or not profile.is_active:
            raise serializers.ValidationError({"detail": "Account profile is inactive or missing."})

        ensure_account_access(user)

        cache.set(
            _login_success_cache_key(
                username=username,
                password_hash=user.password,
            ),
            _login_password_digest(password),
            settings.LOGIN_SUCCESS_CACHE_TTL_SECONDS,
        )

        attrs["user"] = user
        attrs["account_profile"] = profile
        return attrs

    def create(self, validated_data):
        user = validated_data["user"]
        refresh = issue_session_tokens(user)
        profile = validated_data["account_profile"]
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": LoginAccountProfileSerializer(profile).data,
        }


class RefreshTokenSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        # Validate the token first, then re-check live account state. Token claims
        # must not retain access after a profile or tenant is disabled.
        payload = super().validate(attrs)
        token = self.token_class(attrs["refresh"])
        user = User.objects.filter(pk=token["user_id"]).first()
        session_id = token.get("sid")
        if not session_id or not AccountSession.objects.filter(
            id=session_id,
            user=user,
            is_active=True,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).exists():
            raise AuthenticationFailed("Session is no longer active.", code="session_revoked")
        ensure_account_access(user)
        if jwt_settings.CHECK_REVOKE_TOKEN and not hmac.compare_digest(
            str(token.get(jwt_settings.REVOKE_TOKEN_CLAIM, "")), get_md5_hash_password(user.password)
        ):
            raise AuthenticationFailed("Credentials changed. Please sign in again.", code="password_changed")
        return payload


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def save(self, **kwargs):
        try:
            token = RefreshToken(self.validated_data["refresh"])
        except Exception as exc:
            raise serializers.ValidationError({"refresh": "Invalid or expired refresh token."}) from exc

        session_id = token.get("sid")
        user_id = token.get("user_id")
        if not session_id or not user_id:
            raise serializers.ValidationError({"refresh": "Invalid session token."})

        session = AccountSession.objects.filter(
            id=session_id,
            user_id=user_id,
            is_active=True,
        ).first()
        if session is not None and AccountSession.objects.filter(
            id=session.id,
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now(), updated_at=timezone.now()):
            session.refresh_from_db(fields=["revoked_at", "updated_at"])
            return session
        return None


class CredentialStatusMixin(serializers.Serializer):
    has_login = serializers.SerializerMethodField()
    login_username = serializers.SerializerMethodField()
    login_is_active = serializers.SerializerMethodField()
    account_user_id = serializers.SerializerMethodField()

    def get_has_login(self, obj) -> bool:
        return hasattr(obj, "account_profile") and obj.account_profile is not None

    def get_login_username(self, obj) -> str | None:
        profile = getattr(obj, "account_profile", None)
        return getattr(getattr(profile, "user", None), "username", None)

    def get_login_is_active(self, obj) -> bool:
        profile = getattr(obj, "account_profile", None)
        user = getattr(profile, "user", None)
        return bool(user and user.is_active)

    def get_account_user_id(self, obj) -> int | None:
        profile = getattr(obj, "account_profile", None)
        user = getattr(profile, "user", None)
        return getattr(user, "id", None)


class CreateLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    confirm_password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    auto_generate = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        auto_generate = attrs.get("auto_generate", False)
        username = (attrs.get("username") or "").strip()
        password = attrs.get("password") or ""
        confirm_password = attrs.get("confirm_password") or ""

        if auto_generate:
            attrs["username"] = ""
            attrs["password"] = ""
            attrs["confirm_password"] = ""
            return attrs

        if not username:
            raise serializers.ValidationError({"username": "Username is required."})
        if User.objects.filter(username=username).exists():
            raise serializers.ValidationError({"username": "Username already exists."})
        validate_confirmed_password(password, confirm_password)
        attrs["username"] = username
        return attrs


class ResetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    confirm_password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    auto_generate = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs.get("auto_generate", False):
            return attrs
        validate_confirmed_password(
            attrs.get("new_password") or "",
            attrs.get("confirm_password") or "",
        )
        return attrs


class StudentExamAccessKeySerializer(serializers.Serializer):
    access_key = serializers.CharField()

    def validate_access_key(self, value):
        normalized = "".join(str(value or "").upper().split())
        if not normalized:
            raise serializers.ValidationError("Exam key is required.")
        return normalized


class PublicRegistrationSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=("student",))
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    school_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)
    school_name = serializers.CharField(required=False, allow_blank=True, max_length=255)

    class_level = serializers.CharField(required=False, allow_blank=True, max_length=20)
    board = serializers.CharField(required=False, allow_blank=True, max_length=50)
    exam_interest = serializers.CharField(required=False, allow_blank=True, max_length=100)
    subject_interests = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )

    child_class_level = serializers.CharField(required=False, allow_blank=True, max_length=20)
    child_board = serializers.CharField(required=False, allow_blank=True, max_length=50)
    parent_focus = serializers.CharField(required=False, allow_blank=True, max_length=100)

    teaching_focus = serializers.CharField(required=False, allow_blank=True, max_length=100)
    teaching_scope = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )
    referral_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    signup_source = serializers.CharField(required=False, allow_blank=True, max_length=50)
    landing_variant = serializers.CharField(required=False, allow_blank=True, max_length=100)
    platform = serializers.CharField(required=False, allow_blank=True, max_length=50)
    device_category = serializers.CharField(required=False, allow_blank=True, max_length=50)
    app_version = serializers.CharField(required=False, allow_blank=True, max_length=50)
    browser_family = serializers.CharField(required=False, allow_blank=True, max_length=100)
    utm_source = serializers.CharField(required=False, allow_blank=True, max_length=100)
    utm_medium = serializers.CharField(required=False, allow_blank=True, max_length=100)
    utm_campaign = serializers.CharField(required=False, allow_blank=True, max_length=150)
    utm_term = serializers.CharField(required=False, allow_blank=True, max_length=150)
    utm_content = serializers.CharField(required=False, allow_blank=True, max_length=150)
    invite_code = serializers.CharField(required=False, allow_blank=True, max_length=100)
    detected_country = serializers.CharField(required=False, allow_blank=True, max_length=100)
    detected_state = serializers.CharField(required=False, allow_blank=True, max_length=100)
    detected_city = serializers.CharField(required=False, allow_blank=True, max_length=100)
    detected_pincode = serializers.CharField(required=False, allow_blank=True, max_length=20)
    detected_timezone = serializers.CharField(required=False, allow_blank=True, max_length=100)
    detection_source = serializers.CharField(required=False, allow_blank=True, max_length=50)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        if User.objects.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate(self, attrs):
        validate_confirmed_password(attrs.get("password") or "", attrs.get("confirm_password") or "")

        if not str(attrs.get("phone") or "").strip():
            raise serializers.ValidationError({"phone": "Phone number is required."})

        return attrs

    def create(self, validated_data):
        try:
            return create_public_registration_account(validated_data)
        except DjangoValidationError as exc:
            detail = exc.message_dict if getattr(exc, "message_dict", None) else {"detail": exc.messages}
            raise serializers.ValidationError(detail) from exc


class OnboardingProfileSerializer(serializers.Serializer):
    class_level = serializers.CharField(required=False, allow_blank=True, max_length=20)
    board = serializers.CharField(required=False, allow_blank=True, max_length=50)
    exam_interest = serializers.CharField(required=False, allow_blank=True, max_length=100)
    subject_interests = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )
    child_class_level = serializers.CharField(required=False, allow_blank=True, max_length=20)
    child_board = serializers.CharField(required=False, allow_blank=True, max_length=50)
    parent_focus = serializers.CharField(required=False, allow_blank=True, max_length=100)
    teaching_focus = serializers.CharField(required=False, allow_blank=True, max_length=100)
    teaching_scope = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )
    school_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    school_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    country = serializers.CharField(required=False, allow_blank=True, max_length=100)
    state = serializers.CharField(required=False, allow_blank=True, max_length=100)
    city = serializers.CharField(required=False, allow_blank=True, max_length=100)
    pincode = serializers.CharField(required=False, allow_blank=True, max_length=20)
    location_deferred = serializers.BooleanField(required=False, default=False)
    timezone = serializers.CharField(required=False, allow_blank=True, max_length=100)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20)

    def validate(self, attrs):
        account_profile = self.context["request"].user.account_profile
        role = account_profile.role
        errors = {}

        if role not in {"student", "teacher", "parent"}:
            raise serializers.ValidationError({"role": "This account does not support public onboarding completion."})

        required_location_fields = ("country", "state", "city", "pincode")
        missing_location = [
            field for field in required_location_fields if not str(attrs.get(field) or "").strip()
        ]
        deferred = attrs.get("location_deferred", False)
        if deferred and role != "student":
            errors["location_deferred"] = "Location deferral is available to students only."
        elif deferred and getattr(getattr(account_profile, "location_profile", None), "confirmed_at", None):
            errors["location_deferred"] = "A location is already confirmed; select a valid location to update it."
        elif deferred:
            for field in required_location_fields:
                attrs[field] = ""
        elif missing_location:
            errors.update({field: f"{field.replace('_', ' ').title()} is required." for field in missing_location})
        elif not errors:
            try:
                normalized_location = resolve_location_selection(
                    country_name=attrs.get("country", ""),
                    state_name=attrs.get("state", ""),
                    city_name=attrs.get("city", ""),
                    postal_code=attrs.get("pincode", ""),
                )
                attrs["country"] = normalized_location["country"]
                attrs["state"] = normalized_location["state"]
                attrs["city"] = normalized_location["city"]
                attrs["pincode"] = normalized_location["pincode"]
            except DjangoValidationError as exc:
                detail = exc.message_dict if getattr(exc, "message_dict", None) else {"detail": exc.messages}
                raise serializers.ValidationError(detail) from exc

        if role == "student":
            if not str(attrs.get("class_level") or "").strip():
                errors["class_level"] = "Class level is required."
            if not str(attrs.get("board") or "").strip():
                errors["board"] = "Board is required."
            if not str(attrs.get("exam_interest") or "").strip():
                errors["exam_interest"] = "Exam interest is required."
        elif role == "teacher":
            if not str(attrs.get("teaching_focus") or "").strip():
                errors["teaching_focus"] = "Teaching focus is required."
        elif role == "parent":
            if not str(attrs.get("child_class_level") or "").strip():
                errors["child_class_level"] = "Child class level is required."
            if not str(attrs.get("child_board") or "").strip():
                errors["child_board"] = "Child board is required."

        if errors:
            raise serializers.ValidationError(errors)

        return attrs

    def create(self, validated_data):
        try:
            return complete_public_onboarding(self.context["request"].user.account_profile, validated_data)
        except DjangoValidationError as exc:
            detail = exc.message_dict if getattr(exc, "message_dict", None) else {"detail": exc.messages}
            raise serializers.ValidationError(detail) from exc
