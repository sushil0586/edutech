"""Fail-closed environment validation for the proposed disposable runner.

This is one layer only. A launcher must independently attest Docker network,
mounts, image, database server identity and lifecycle before use.
"""
import re


def validate(env):
    for key in env:
        upper = key.upper()
        if upper.startswith(('PG', 'DB_')) or upper in ('DATABASE_URL', 'DATABASES', 'DATABASE_HOST', 'DATABASE_PORT', 'NL01R_DB_HOST', 'NL01R_DB_PORT', 'NL01R_DB_NAME', 'NL01R_DB_USER', 'NL01R_DB_URL'):
            raise ValueError('External database override rejected')
    allowed = {'NL01R_RUN_ID', 'NL01R_DB_PASSWORD', 'NL01R_MARKER'}
    if any(k.startswith('NL01R_') and k not in allowed for k in env):
        raise ValueError('Unexpected runner configuration')
    rid = env.get('NL01R_RUN_ID', '')
    password = env.get('NL01R_DB_PASSWORD', '')
    marker = env.get('NL01R_MARKER', '')
    if not re.fullmatch(r'[0-9a-f]{16}', rid):
        raise ValueError('Invalid runner identity')
    if not re.fullmatch(r'[0-9a-f]{48}', password):
        raise ValueError('Invalid ephemeral credential')
    if not re.fullmatch(r'[0-9a-f]{64}', marker):
        raise ValueError('Invalid database marker')
    return {'name': 'nl01r_' + rid, 'user': 'nl01r_app', 'host': 'db',
            'port': '5432', 'password': password, 'marker': marker}
