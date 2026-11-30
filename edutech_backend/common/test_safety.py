"""Temporary fail-closed default for Django's database test runner.

This does not sandbox arbitrary code or prevent an explicitly overridden runner.
Remove only when the persistent Test database workflow is independently qualified.
"""
from django.test.runner import DiscoverRunner


class BlockedDatabaseTestRunner(DiscoverRunner):
    def run_tests(self, test_labels, **kwargs):
        raise SystemExit(
            'Backend database tests are disabled until the persistent Test '
            'database and isolation boundary are qualified. See '
            'docs/release-readiness/EDU-01D/REPORT.md.'
        )
