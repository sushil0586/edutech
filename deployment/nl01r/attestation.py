"""Attest a synthetic database before any future test runner is enabled.

Network and mount verification must be performed separately by its launcher.
"""
from config_guard import validate


def attest(env, connect):
    cfg = validate(env)
    with connect(host=cfg['host'], port=cfg['port'], dbname=cfg['name'],
                 user=cfg['user'], password=cfg['password'], connect_timeout=3) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT current_database(), current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname=current_user')
            expected = (cfg['name'], cfg['user'], False, False, False, False)
            if cur.fetchone() != expected:
                raise RuntimeError('Database identity or privilege attestation failed')
            cur.execute('SELECT marker FROM nl01r_guard.identity')
            if cur.fetchall() != [(cfg['marker'],)]:
                raise RuntimeError('Database instance marker mismatch')
    return True
