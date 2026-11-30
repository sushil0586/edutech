"""Candidate container entry point: synthetic probes only; tests remain blocked."""
import os
import socket
import sys
from attestation import attest


def network_probe():
    expected = os.environ['CANARY_EXPECTED_DB_IP']
    resolved = {item[4][0] for item in socket.getaddrinfo('db', 5432, type=socket.SOCK_STREAM)}
    if resolved != {expected}:
        raise SystemExit('Unexpected database DNS resolution')
    # Require positive IPv4 and IPv6 loopback listeners before negative tests.
    for family, host in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
        with socket.socket(family, socket.SOCK_STREAM) as listener:
            listener.bind((host, 5432))
            listener.listen(1)
            with socket.create_connection((host, listener.getsockname()[1]), timeout=2):
                pass
    # The launcher passes the numeric address obtained by the bridge control.
    import ipaddress
    host_ip = str(ipaddress.ip_address(os.environ['CANARY_HOST_IP']))
    targets = [(os.environ['CANARY_UNAUTHORIZED_IP'], 5432), (host_ip, int(os.environ['CANARY_HOST_PORT'])), ('127.0.0.1', 5432), ('::1', 5432)]
    targets.extend((str(ipaddress.ip_address(gateway)), int(os.environ['CANARY_HOST_PORT'])) for gateway in os.environ['CANARY_PRIVATE_GATEWAYS'].split(',') if gateway)
    if 'CANARY_HOST_IPV6' in os.environ:
        ipv6 = ipaddress.ip_address(os.environ['CANARY_HOST_IPV6'])
        if ipv6.version != 6:
            raise SystemExit('Host IPv6 canary is not IPv6')
        targets.append((str(ipv6), int(os.environ['CANARY_HOST_IPV6_PORT'])))
    for host, port in targets:
        try:
            with socket.create_connection((host, port), timeout=2):
                raise SystemExit('Unexpected synthetic listener reachable')
        except OSError:
            pass
    print('Runner DNS, host and IPv4/IPv6 canaries passed')

if sys.argv[1:] == ['qualify']:
    network_probe()
    import psycopg
    attest(os.environ, psycopg.connect)
    print('Same runner database identity attested; test execution remains disabled')
elif sys.argv[1:] in (['app-regressions'], ['ci-regressions']):
    # Fixed reviewed labels only, using a dedicated isolated settings module.
    os.environ['DJANGO_SETTINGS_MODULE'] = 'application_candidate_settings'
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from application_candidate_runner import PENDING_APPLICATION_LABELS
    from ci_scope import validate_ci_labels
    from django.core.management import call_command
    labels = PENDING_APPLICATION_LABELS if sys.argv[1] == 'app-regressions' else validate_ci_labels(os.environ.get('CI_TEST_LABELS', '').split(','))
    failures = call_command('test', *labels, verbosity=1, interactive=False)
    if failures:
        raise SystemExit(1)
elif sys.argv[1:] == ['app-lifecycle']:

    os.environ['DJANGO_SETTINGS_MODULE'] = 'application_candidate_settings'
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from django.core.management import call_command
    failures = call_command('test', 'lifecycle_tests', verbosity=1, interactive=False)
    if failures:
        raise SystemExit(1)
elif sys.argv[1:] == ['app-migrate']:

    # Qualification only: application migrations on the disposable guarded DB.
    # Inherited application test runner remains blocked.
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from django.conf import settings
    if settings.TEST_RUNNER != 'common.test_safety.BlockedDatabaseTestRunner':
        raise SystemExit('Application safety stop missing')
    from django.core.management import call_command
    call_command('check')
    call_command('makemigrations', check=True, dry_run=True, interactive=False)
    call_command('migrate', verbosity=1, interactive=False)
    print('Guarded application checks and migrations completed')
elif sys.argv[1:] == ['marker-retry']:

    # Deliberately invalid marker is fixed before guard installation: the
    # identity query on each actual newly opened socket must reject it.
    os.environ['NL01R_MARKER'] = '0' * 64
    os.environ['DJANGO_SETTINGS_MODULE'] = 'lifecycle_settings'
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from django.db import connection
    for _ in range(2):
        try:
            connection.ensure_connection()
        except RuntimeError:
            if connection.connection is not None:
                raise SystemExit('Failed marker left socket open')
        else:
            raise SystemExit('Bad marker accepted')
    print('PASS: two same-wrapper invalid-marker socket attempts closed')
elif sys.argv[1:] in (['migration-fail'], ['interrupt']):
    os.environ['DJANGO_SETTINGS_MODULE'] = 'lifecycle_settings'
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from django.db import connection
    if sys.argv[1] == 'interrupt':
        from django.core.management import call_command
        failures = call_command('test', 'interrupt_tests', verbosity=1, interactive=False)
        if failures:
            raise SystemExit(1)
    else:
        os.environ['DJANGO_SETTINGS_MODULE'] = 'failed_setup_settings'
        # The runner selection is read by the command from django settings,
        # which has already been configured; set only this synthetic setting.
        from django.conf import settings
        settings.TEST_RUNNER = 'lifecycle_runner.FailedSetupRunner'
        from django.core.management import call_command
        call_command('test', 'lifecycle_tests', verbosity=1, interactive=False)
elif sys.argv[1:] == ['lifecycle']:


    # This mode only runs the fixed synthetic suite against a disposable DB.
    os.environ['DJANGO_SETTINGS_MODULE'] = 'lifecycle_settings'
    from connection_guard import register_guard
    register_guard(os.environ)
    import django
    django.setup()
    from django.core.management import call_command
    failures = call_command('test', 'lifecycle_tests', verbosity=1, interactive=False)
    if failures:
        raise SystemExit(1)
elif sys.argv[1:] == ['attest']:
    import psycopg
    attest(os.environ, psycopg.connect)
    print('Database identity attested; test execution remains disabled')
else:
    raise SystemExit('Application tests remain disabled until runner isolation is independently qualified')
