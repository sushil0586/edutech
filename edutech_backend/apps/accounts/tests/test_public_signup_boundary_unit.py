"""Database-free checks for the public signup trust boundary.

These complement, but do not replace, database-backed API integration tests.
"""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from django.core.exceptions import ValidationError

from apps.accounts import services
from apps.accounts.serializers import OnboardingProfileSerializer


class PublicSignupBoundaryUnitTests(TestCase):
    def test_anonymous_school_identifiers_never_select_a_customer_tenant(self):
        public = object()
        with patch.object(services, "get_or_create_public_registration_institute", return_value=public):
            for details in ({"school_name": "Customer School"}, {}, {"school_code": "nexora-public"}):
                with self.subTest(details=details):
                    self.assertIs(services._resolve_public_registration_institute(details), public)
            with self.assertRaises(ValidationError):
                services._resolve_public_registration_institute({"school_code": "CUSTOMER"})

    def test_non_student_registration_is_rejected_before_account_creation(self):
        with patch.object(services.User.objects, "create_user") as create_user:
            for role in ("teacher", "parent", "institute_admin", "platform_admin"):
                with self.subTest(role=role), self.assertRaises(ValidationError):
                    services.create_public_registration_account.__wrapped__({"role": role})
            create_user.assert_not_called()

    def test_custom_interest_catalog_includes_neet_and_jee_without_mutation(self):
        stored = ["Olympiad", "neet"]
        institute = SimpleNamespace(metadata={"registration_catalog": {"student_exam_interests": stored}})
        schools = Mock()
        schools.exclude.return_value.order_by.return_value = []
        with patch.object(services, "get_or_create_public_registration_institute", return_value=institute), \
             patch.object(services.Institute.objects, "filter", return_value=schools), \
             patch.object(services, "has_active_geography_data", return_value=False):
            catalog = services.get_public_registration_catalog()
        self.assertEqual(catalog["student_exam_interests"], ["Olympiad", "neet", "JEE"])
        self.assertEqual(stored, ["Olympiad", "neet"])

    def test_student_can_defer_location_without_creating_geography(self):
        profile = SimpleNamespace(role="student", location_profile=None)
        request = SimpleNamespace(user=SimpleNamespace(account_profile=profile))
        data = {"class_level": "12", "board": "CBSE", "exam_interest": "NEET", "location_deferred": True, "city": "untrusted"}
        serializer = OnboardingProfileSerializer(data=data, context={"request": request})
        with patch('apps.accounts.serializers.resolve_location_selection') as resolve:
            self.assertTrue(serializer.is_valid(), serializer.errors)
            resolve.assert_not_called()
        self.assertEqual(serializer.validated_data['city'], '')
        self.assertTrue(serializer.validated_data['location_deferred'])

    def test_deferral_does_not_override_confirmed_location(self):
        profile = SimpleNamespace(role="student", location_profile=SimpleNamespace(confirmed_at=object()))
        request = SimpleNamespace(user=SimpleNamespace(account_profile=profile))
        serializer = OnboardingProfileSerializer(data={"class_level": "12", "board": "CBSE", "exam_interest": "JEE", "location_deferred": True}, context={"request": request})
        self.assertFalse(serializer.is_valid())
        self.assertIn('location_deferred', serializer.errors)

    def test_location_deferral_flag_can_be_cleared(self):
        profile = SimpleNamespace(registration_context={"location_deferred": True})
        services.merge_registration_context(profile, location_deferred=False)
        self.assertIs(profile.registration_context['location_deferred'], False)
