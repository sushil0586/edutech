"""Synthetic attestation canaries, no database or network access."""
import unittest
from attestation import attest

ENV = {'NL01R_RUN_ID': 'a'*16, 'NL01R_DB_PASSWORD': 'b'*48, 'NL01R_MARKER': 'c'*64}

class Cursor:
    def __init__(self, identity, markers): self.identity, self.markers = identity, markers
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute(self, query): pass
    def fetchone(self): return self.identity
    def fetchall(self): return self.markers
class Connection:
    def __init__(self, identity, markers): self.c = Cursor(identity, markers)
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def cursor(self): return self.c

class AttestationTests(unittest.TestCase):
    def setUp(self): self.identity = ('nl01r_'+'a'*16, 'nl01r_app', False, False, False, False)
    def connect(self, identity, markers):
        return lambda **kwargs: Connection(identity, markers)
    def test_exact_identity_and_marker(self):
        self.assertTrue(attest(ENV, self.connect(self.identity, [('c'*64,)])))
    def test_unexpected_identity_or_privileges_rejected(self):
        for i in [0, 1, 2, 3, 4, 5]:
            bad = list(self.identity); bad[i] = not bad[i] if isinstance(bad[i], bool) else 'unexpected'
            with self.subTest(i=i), self.assertRaises(RuntimeError):
                attest(ENV, self.connect(tuple(bad), [('c'*64,)]))
    def test_marker_missing_wrong_or_duplicated_rejected(self):
        for bad in [[], [('wrong',)], [('c'*64,), ('c'*64,)]]:
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                attest(ENV, self.connect(self.identity, bad))

if __name__ == '__main__': unittest.main()
