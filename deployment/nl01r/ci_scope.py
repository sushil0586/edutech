"""Reviewed package-label allowlist for guarded CI."""
CI_PACKAGE_LABELS = tuple(f"apps.{name}.tests" for name in (
    "academics", "accounts", "attempts", "economy", "exams", "institutes",
    "parents", "question_bank", "reports", "results",
))

FAMILY_TEST_LABELS = (
    "apps.attempts.tests.test_attempt_workspace_api.AttemptWorkspaceApiTestCase.test_submit_attempt_generates_immediate_result_records",
    "apps.attempts.tests.test_attempt_workspace_api.AttemptWorkspaceApiTestCase.test_immediate_result_mode_publishes_each_retry_and_recalculates_ranks",
)

def validate_ci_labels(labels):
    labels = list(labels)
    if not labels or len(labels) != len(set(labels)) or any(label not in CI_PACKAGE_LABELS + FAMILY_TEST_LABELS for label in labels):
        raise RuntimeError("Unapproved CI test labels")
    return labels
