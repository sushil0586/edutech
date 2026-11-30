"""Candidate Django connection hook; same-connection attestation, not enabled.

A test launcher must install this before Django opens any connection and must
also prove that alternate aliases and direct driver connections cannot bypass it.
"""
from config_guard import validate


def verify_configuration(env, connection):
    cfg = validate(env)
    settings = connection.settings_dict
    expected = {'ENGINE': 'django.db.backends.postgresql', 'HOST': cfg['host'],
                'PORT': cfg['port'], 'NAME': cfg['name'], 'USER': cfg['user'],
                'PASSWORD': cfg['password']}
    if connection.alias != 'default' or any(settings.get(k) != v for k, v in expected.items()):
        raise RuntimeError('Unexpected Django database connection configuration')
    if settings.get('OPTIONS'):
        raise RuntimeError('Database connection options are forbidden')
    return cfg


def verify_connection(env, connection):
    cfg = verify_configuration(env, connection)
    # Use the underlying DB-API connection so attestation happens on the same
    # socket Django will use, not on a separate preflight connection.
    with connection.connection.cursor() as cursor:
        cursor.execute('SELECT current_database(), current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname=current_user')
        if cursor.fetchone() != (cfg['name'], cfg['user'], False, False, False, False):
            raise RuntimeError('Database connection identity mismatch')
        cursor.execute('SELECT marker FROM nl01r_guard.identity')
        if cursor.fetchall() != [(cfg['marker'],)]:
            raise RuntimeError('Database connection marker mismatch')


def register_guard(env):
    from django.db.backends.signals import connection_created
    from django.db.backends.base.base import BaseDatabaseWrapper
    expected = validate(env)
    original = BaseDatabaseWrapper.ensure_connection
    if getattr(original, '_nl01r_guarded', False):
        raise RuntimeError('Connection guard already installed')
    def guarded(self):
        try:
            if validate(env) != expected:
                raise RuntimeError('Runner environment changed after guard installation')
            verify_configuration(env, self)
            if getattr(self, '_nl01r_connecting', False):
                return original(self)
            self._nl01r_connecting = True
            try:
                result = original(self)
            finally:
                self._nl01r_connecting = False
            if getattr(self, '_nl01r_attested_connection', None) is not self.connection:
                raise RuntimeError('Unattested active database connection')
            return result
        except Exception:
            # Django assigns the socket before connection_created fires. Never
            # allow a failed attestation to leave that socket available to retry.
            if self.connection is not None:
                self.connection.close()
                self.connection = None
            raise
    guarded._nl01r_guarded = True
    BaseDatabaseWrapper.ensure_connection = guarded
    def receiver(sender, connection, **kwargs):
        try:
            verify_connection(env, connection)
            connection._nl01r_attested_connection = connection.connection
        except Exception:
            if connection.connection is not None:
                connection.connection.close()
                connection.connection = None
            raise
    connection_created.connect(receiver, weak=False, dispatch_uid='nl01r.connection_guard')
