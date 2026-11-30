"""Synthetic qualification runner for an already provisioned disposable database.

No database is created or dropped by Django. The outer launcher owns removal of
its tmpfs-backed PostgreSQL container. Application tests remain blocked.
"""
from django.core.management import call_command
from django.test.runner import DiscoverRunner

class SyntheticRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        call_command('migrate', verbosity=self.verbosity, interactive=False)
        return ()

    def teardown_databases(self, old_config, **kwargs):
        pass

class FailedSetupRunner(SyntheticRunner):
    """Inject a failing migration at Django test database setup time."""
    def setup_databases(self, **kwargs):
        from django.db import connection
        from django.db.migrations import Migration, RunSQL
        from django.db.migrations.state import ProjectState
        migration = Migration('synthetic_failure', 'contenttypes')
        migration.operations = [RunSQL('SELECT * FROM nl01r_intentionally_missing_table')]
        with connection.schema_editor() as editor:
            migration.apply(ProjectState(), editor)
        return super().setup_databases(**kwargs)
