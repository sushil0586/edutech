"""PostgreSQL onboarding concurrency checks; requires a qualified test runner."""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache, caches
from django.core.cache.backends.locmem import LocMemCache
from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from apps.accounts.models import AccountProfile
from apps.accounts.views import create_activation_audit_log
from apps.reports.models import AuditLog
from apps.students.models import StudentProfile


class OnboardingConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if not isinstance(caches['default'], LocMemCache):
            raise RuntimeError('Tests require a local in-memory cache')
        cache.clear()
        self.assertEqual(connection.vendor, 'postgresql')

    def _exercise_competing_completions(self, fail_first):
        email = 'concurrent.onboarding@example.test'
        response = APIClient().post('/api/v1/auth/register/', {
            'role': 'student', 'first_name': 'Synthetic', 'email': email,
            'phone': '0000000000', 'password': 'Synthetic-Only-3187-Test!',
            'confirm_password': 'Synthetic-Only-3187-Test!',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        user_id = get_user_model().objects.get(email=email).pk
        first_entered, release_first, second_started = Event(), Event(), Event()
        calls_lock, calls, pids = Lock(), [], {}

        def audit_with_barrier(**kwargs):
            with calls_lock:
                calls.append(kwargs['action'])
                first = len(calls) == 1
            if first:
                first_entered.set()
                if not release_first.wait(15):
                    raise TimeoutError('First completion was not released')
                if fail_first:
                    raise RuntimeError('Synthetic audit failure')
            return create_activation_audit_log(**kwargs)

        def complete(which, interest):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids[which] = cursor.fetchone()[0]
                user = get_user_model().objects.get(pk=user_id)
                actor = APIClient()
                # Django's test exception signal is process-wide; concurrent clients
                # must not re-raise an exception recorded by the other request.
                actor.raise_request_exception = False
                actor.force_authenticate(user=user)
                if which == 'second':
                    second_started.set()
                result = actor.patch('/api/v1/onboarding/profile/', {
                    'class_level': '12', 'board': 'CBSE', 'exam_interest': interest,
                    'location_deferred': True,
                }, format='json')
                return result.status_code
            finally:
                connection.close()

        with patch('apps.accounts.views.create_activation_audit_log', side_effect=audit_with_barrier):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(complete, 'first', 'NEET')
                try:
                    self.assertTrue(first_entered.wait(15), 'First request did not reach audit')
                    second = pool.submit(complete, 'second', 'JEE')
                    self.assertTrue(second_started.wait(15), 'Second request did not start')
                    self.assertNotEqual(pids['first'], pids['second'])
                    deadline = time.monotonic() + 10
                    blocked = False
                    while time.monotonic() < deadline:
                        with connection.cursor() as cursor:
                            cursor.execute('SELECT %s = ANY(pg_blocking_pids(%s))', [pids['first'], pids['second']])
                            blocked = cursor.fetchone()[0]
                        if blocked:
                            break
                        time.sleep(0.05)
                    self.assertTrue(blocked, 'PostgreSQL did not report first request blocking second')
                finally:
                    release_first.set()
                self.assertEqual(first.result(timeout=30), 500 if fail_first else 200)
                self.assertEqual(second.result(timeout=30), 200)

        profile = AccountProfile.objects.get(user_id=user_id)
        self.assertEqual(profile.institute.code, 'NEXORA-PUBLIC')
        self.assertFalse(profile.profile_completion_required)
        self.assertEqual(profile.registration_context['exam_interest'], 'JEE')
        self.assertEqual(StudentProfile.objects.filter(email=email).count(), 1)
        self.assertEqual(profile.student_profile.institute_id, profile.institute_id)
        self.assertEqual(AuditLog.objects.filter(
            user_id=user_id, action='onboarding_profile_complete', institute=profile.institute,
        ).count(), 1 if fail_first else 2)

    def test_conflicting_completions_serialize_and_preserve_one_profile(self):
        self._exercise_competing_completions(fail_first=False)

    def test_failed_completion_rolls_back_before_competing_request(self):
        self._exercise_competing_completions(fail_first=True)
