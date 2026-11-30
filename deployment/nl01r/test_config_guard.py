"""Database-free synthetic override and endpoint substitution checks."""
import unittest
from config_guard import validate

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.env = {'NL01R_RUN_ID': 'a' * 16, 'NL01R_DB_PASSWORD': 'b' * 48, 'NL01R_MARKER': 'c' * 64}

    def test_identity_is_derived_and_endpoint_is_fixed(self):
        cfg = validate(self.env)
        self.assertEqual((cfg['host'], cfg['port'], cfg['name'], cfg['user']), ('db', '5432', 'nl01r_' + 'a'*16, 'nl01r_app'))

    def test_override_aliases_are_rejected(self):
        for key, value in [('DATABASE_URL', 'postgresql://127.0.0.1:5432/app'), ('PGHOST', '::1'), ('DB_HOST', '127.0.0.1'), ('NL01R_DB_HOST', '::1'), ('NL01R_DB_NAME', 'production'), ('NL01R_DB_URL', 'postgresql://db/nl01r')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**self.env, key:value})

    def test_bad_identity_rejected(self):
        for key, value in [('NL01R_RUN_ID', 'wrong'), ('NL01R_DB_PASSWORD', 'wrong'), ('NL01R_MARKER', 'wrong')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**self.env, key:value})

if __name__ == '__main__': unittest.main()
