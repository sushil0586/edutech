"""Database-free checks for the public signup trust boundary.

These complement, but do not replace, database-backed API integration tests.
"""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from django.core.exceptions import ValidationError

from apps.accounts import services


class PublicSignupBoundaryUnitTests(TestCase):
    def test_anonymous_school_identifiers_never_select_a_customer_tenant(self):
        public = object()
        with patch.object(services, "get_or_create_public_registration_institute", return_value=public):
            for details in ({"school_name": "Customer School"}, {}, {"school_code": "nexora-public"}):
                with self.subTest(details=details):
                    self.assertIs(services._resolve_public_registration_institute(details), public)
            with self.assertRaises(ValidationError):
                services._resolve_public_registration_institute({"school_code": "CUSTOMER"})

    def test_public_teacher_registration_is_rejected_before_account_creation(self):
        with patch.object(services.User.objects, "create_user") as create_user:
            with self.assertRaises(ValidationError):
                services.create_public_registration_account.__wrapped__({"role": "teacher"})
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
