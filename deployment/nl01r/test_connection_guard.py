import unittest
from types import SimpleNamespace
from test_attestation import Cursor, ENV
from connection_guard import verify_connection

class ConnectionGuardTests(unittest.TestCase):
    def setUp(self):
        cfg = {'ENGINE':'django.db.backends.postgresql','HOST':'db','PORT':'5432','NAME':'nl01r_'+'a'*16,'USER':'nl01r_app','PASSWORD':'b'*48,'OPTIONS':{}}
        identity = (cfg['NAME'], cfg['USER'], False, False, False, False)
        self.connection = SimpleNamespace(alias='default', settings_dict=cfg,
            connection=SimpleNamespace(cursor=lambda: Cursor(identity, [('c'*64,)])))
    def test_accepted_same_connection(self):
        verify_connection(ENV, self.connection)
    def test_alternate_hosts_or_options_rejected(self):
        for key, value in [('HOST','::1'), ('PORT','1111'), ('NAME','app'), ('OPTIONS',{'hostaddr':'127.0.0.1'})]:
            old = self.connection.settings_dict[key]; self.connection.settings_dict[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): verify_connection(ENV, self.connection)
            self.connection.settings_dict[key] = old
    def test_alias_rejected(self):
        self.connection.alias = 'other'
        with self.assertRaises(RuntimeError): verify_connection(ENV, self.connection)

if __name__ == '__main__': unittest.main()
