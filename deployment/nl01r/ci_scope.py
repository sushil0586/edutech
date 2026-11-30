"""Reviewed package-label allowlist for guarded CI."""
CI_PACKAGE_LABELS = tuple(f"apps.{name}.tests" for name in (
    "academics", "accounts", "attempts", "economy", "exams", "institutes",
    "parents", "question_bank", "reports", "results",
))

def validate_ci_labels(labels):
    labels = list(labels)
    if not labels or len(labels) != len(set(labels)) or any(label not in CI_PACKAGE_LABELS for label in labels):
        raise RuntimeError("Unapproved CI test labels")
    return labels

