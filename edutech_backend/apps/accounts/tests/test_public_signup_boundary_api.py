"""Database-backed regression checks; run only in a qualified test environment."""
from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.core.cache.backends.locmem import LocMemCache
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch

from apps.accounts.models import AccountProfile
from apps.institutes.models import Institute
from apps.reports.models import AuditLog


class PublicSignupBoundaryApiTests(TestCase):
    def setUp(self):
        if not isinstance(caches["default"], LocMemCache):
            raise RuntimeError("Tests require a local in-memory cache")
        cache.clear()
        self.client = APIClient()
        self.institute = Institute.objects.create(name="Customer Institute", code="CUSTOMER", email="customer@example.test")
        self.data = {
            "first_name": "Synthetic", "last_name": "Learner", "email": "signup@example.test",
            "phone": "0000000000", "password": "Synthetic-Only-3187-Test!",
            "confirm_password": "Synthetic-Only-3187-Test!",
        }

    def test_non_student_self_signup_rejected(self):
        for role in ('teacher', 'parent', 'institute_admin', 'platform_admin'):
            with self.subTest(role=role):
                response = self.client.post('/api/v1/auth/register/', {**self.data, 'role': role}, format='json')
                self.assertEqual(response.status_code, 400)
                self.assertIn('role', response.data)
                self.assertFalse(get_user_model().objects.filter(email=self.data['email']).exists())

    def test_private_code_rejected_for_student(self):
        response = self.client.post('/api/v1/auth/register/', {**self.data, 'role': 'student', 'school_code': self.institute.code}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('school_code', response.data)
        self.assertFalse(get_user_model().objects.filter(email=self.data['email']).exists())

    def test_school_name_does_not_grant_customer_membership(self):
        response = self.client.post('/api/v1/auth/register/', {**self.data, 'role': 'student', 'school_name': self.institute.name}, format='json')
        self.assertEqual(response.status_code, 201)
        profile = AccountProfile.objects.get(user__email=self.data['email'])
        self.assertEqual(profile.institute.code, 'NEXORA-PUBLIC')

    def test_duplicate_email_rejected(self):
        payload = {**self.data, 'role': 'student'}
        self.assertEqual(self.client.post('/api/v1/auth/register/', payload, format='json').status_code, 201)
        self.assertEqual(self.client.post('/api/v1/auth/register/', payload, format='json').status_code, 400)
        self.assertEqual(get_user_model().objects.filter(email=self.data['email']).count(), 1)

    def test_session_failure_rolls_back_account(self):
        with patch('apps.accounts.views.issue_session_tokens', side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                self.client.post('/api/v1/auth/register/', {**self.data, 'role': 'student'}, format='json')
        self.assertFalse(get_user_model().objects.filter(email=self.data['email']).exists())

    def test_registration_audit_failure_rolls_back_account_and_session(self):
        from apps.accounts.models import AccountSession
        with patch('apps.accounts.views.create_activation_audit_log', side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                self.client.post('/api/v1/auth/register/', {**self.data, 'role': 'student'}, format='json')
        self.assertFalse(get_user_model().objects.filter(email=self.data['email']).exists())
        self.assertEqual(AccountSession.objects.count(), 0)

    def test_neet_and_jee_deferred_onboarding_preserves_public_attribution(self):
        for exam in ('NEET', 'JEE'):
            with self.subTest(exam=exam):
                email = exam.lower() + '@example.test'
                response = self.client.post('/api/v1/auth/register/', {**self.data, 'email': email, 'role': 'student', 'institute': str(self.institute.pk)}, format='json')
                self.assertEqual(response.status_code, 201, response.data)
                user = get_user_model().objects.get(email=email)
                self.client.force_authenticate(user=user)
                result = self.client.patch('/api/v1/onboarding/profile/', {
                    'class_level': '12', 'board': 'CBSE', 'exam_interest': exam,
                    'location_deferred': True, 'school_code': self.institute.code,
                    'school_name': self.institute.name,
                }, format='json')
                self.assertEqual(result.status_code, 200, result.data)
                profile = AccountProfile.objects.get(user=user)
                self.assertEqual(profile.institute.code, 'NEXORA-PUBLIC')
                self.assertEqual(profile.registration_context['school_code'], 'NEXORA-PUBLIC')
                self.assertEqual(profile.registration_context['exam_interest'], exam)
                self.assertTrue(profile.registration_context['location_deferred'])
                self.assertFalse(profile.profile_completion_required)
                self.assertIsNotNone(profile.student_profile_id)
                self.assertTrue(AuditLog.objects.filter(user=user, institute=profile.institute, action='public_registration').exists())
                self.assertTrue(AuditLog.objects.filter(user=user, institute=profile.institute, action='onboarding_profile_complete').exists())
                self.client.force_authenticate(user=None)

    def test_onboarding_audit_failure_rolls_back_profile(self):
        response = self.client.post('/api/v1/auth/register/', {**self.data, 'role': 'student'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        user = get_user_model().objects.get(email=self.data['email'])
        self.client.force_authenticate(user=user)
        with patch('apps.accounts.views.create_activation_audit_log', side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                self.client.patch('/api/v1/onboarding/profile/', {'class_level': '12', 'board': 'CBSE', 'exam_interest': 'NEET', 'location_deferred': True}, format='json')
        profile = AccountProfile.objects.get(user=user)
        self.assertIsNone(profile.student_profile_id)
        self.assertTrue(profile.profile_completion_required)

    def test_onboarding_requires_authentication_and_cannot_target_another_user(self):
        payload = {'class_level': '12', 'board': 'CBSE', 'exam_interest': 'NEET', 'location_deferred': True}
        self.assertEqual(self.client.patch('/api/v1/onboarding/profile/', payload, format='json').status_code, 401)
        for email in ('first@example.test', 'second@example.test'):
            response = self.client.post('/api/v1/auth/register/', {**self.data, 'email': email, 'role': 'student'}, format='json')
            self.assertEqual(response.status_code, 201, response.data)
        first = get_user_model().objects.get(email='first@example.test')
        second = get_user_model().objects.get(email='second@example.test')
        self.client.force_authenticate(user=first)
        response = self.client.patch('/api/v1/onboarding/profile/', {**payload, 'user': second.pk, 'institute': str(self.institute.pk)}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNotNone(AccountProfile.objects.get(user=first).student_profile_id)
        other = AccountProfile.objects.get(user=second)
        self.assertIsNone(other.student_profile_id)
        self.assertTrue(other.profile_completion_required)
        self.assertEqual(other.institute.code, 'NEXORA-PUBLIC')
