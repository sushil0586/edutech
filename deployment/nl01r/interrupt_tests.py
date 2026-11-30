"""Synthetic long-running test for abrupt test-process cleanup evidence."""
import time
from django.db import connection
from django.test import TransactionTestCase

class InterruptionCanary(TransactionTestCase):
    def test_interrupt_during_active_test(self):
        connection.ensure_connection()
        print('SYNTHETIC_TEST_ACTIVE', flush=True)
        time.sleep(120)
