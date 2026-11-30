"""Database-free checks of the guarded CI package allowlist."""
import unittest

from ci_scope import CI_PACKAGE_LABELS, validate_ci_labels


class TestCIScope(unittest.TestCase):
    def test_full_scope_preserves_package_labels_and_order(self):
        self.assertEqual(CI_PACKAGE_LABELS, tuple(
            f'apps.{name}.tests' for name in (
                'academics', 'accounts', 'attempts', 'economy', 'exams',
                'institutes', 'parents', 'question_bank', 'reports', 'results',
            )
        ))
        self.assertEqual(validate_ci_labels(CI_PACKAGE_LABELS), list(CI_PACKAGE_LABELS))

    def test_scoped_selection_and_rejections(self):
        self.assertEqual(validate_ci_labels(['apps.accounts.tests']), ['apps.accounts.tests'])
        for labels in ([], ['apps.accounts.tests'] * 2, ['apps.other.tests'],
                       ['apps.accounts.tests.test_auth_access']):
            with self.subTest(labels=labels), self.assertRaises(RuntimeError):
                validate_ci_labels(labels)

    def test_family_labels_are_exactly_allowlisted(self):
        from ci_scope import FAMILY_TEST_LABELS
        self.assertEqual(validate_ci_labels(FAMILY_TEST_LABELS), list(FAMILY_TEST_LABELS))
        with self.assertRaises(RuntimeError):
            validate_ci_labels([FAMILY_TEST_LABELS[0] + '_unexpected'])
