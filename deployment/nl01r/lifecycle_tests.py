"""Only synthetic tests; verify migration, rollback and new connections."""
from concurrent.futures import ThreadPoolExecutor
from django.contrib.auth.models import Group
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase

class LifecycleCanary(TransactionTestCase):
    def test_migration_and_transaction_rollback(self):
        with transaction.atomic():
            Group.objects.create(name='nl01r_rollback_only')
            transaction.set_rollback(True)
        self.assertFalse(Group.objects.filter(name='nl01r_rollback_only').exists())

    def test_new_and_concurrent_connections(self):
        def fetch(_):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT current_database()')
                    return cursor.fetchone()[0]
            finally:
                connection.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            identities = list(pool.map(fetch, range(2)))
        self.assertEqual(identities, [connection.settings_dict['NAME']] * 2)
        connection.close()
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            self.assertEqual(cursor.fetchone(), (1,))

    def test_failed_attestation_closes_socket_and_retry_fails(self):
        import os
        marker = os.environ['NL01R_MARKER']
        try:
            connection.close()
            os.environ['NL01R_MARKER'] = '0' * 64
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    connection.ensure_connection()
                self.assertIsNone(connection.connection)
        finally:
            os.environ['NL01R_MARKER'] = marker
        connection.ensure_connection()

    def test_host_override_rejected_before_connection(self):
        import socket
        host = connection.settings_dict['HOST']
        for family, address in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
            with socket.socket(family, socket.SOCK_STREAM) as listener:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind((address, 5432))
                listener.listen(2)
                listener.settimeout(0.5)
                with socket.create_connection((address, 5432), timeout=1):
                    accepted, _ = listener.accept()
                    accepted.close()
                try:
                    connection.close()
                    connection.settings_dict['HOST'] = address
                    with self.assertRaises(RuntimeError):
                        connection.ensure_connection()
                    self.assertIsNone(connection.connection)
                    with self.assertRaises(socket.timeout):
                        listener.accept()
                finally:
                    connection.settings_dict['HOST'] = host
        connection.ensure_connection()
