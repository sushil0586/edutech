"""Candidate application lifecycle with a fixed, narrow label set."""
from lifecycle_runner import SyntheticRunner

# Fixed labels for the reviewed application regression entrypoint.
PENDING_APPLICATION_LABELS = (
    'apps.accounts.tests.test_public_registration',
    'apps.accounts.tests.test_public_signup_boundary_api',
    'apps.accounts.tests.test_onboarding_concurrency',
    'apps.accounts.tests.test_token_lifecycle',
    'apps.accounts.tests.test_auth_access',
)

from ci_scope import validate_ci_labels

class ApplicationCandidateRunner(SyntheticRunner):
    def run_tests(self, test_labels, **kwargs):
        if list(test_labels) not in (['lifecycle_tests'], list(PENDING_APPLICATION_LABELS)):
            validate_ci_labels(test_labels)
        return super().run_tests(test_labels, **kwargs)
