#!/usr/bin/env python3
"""Disposable Docker network probe. Never touches host databases or volumes."""
import http.server
import signal

def _terminate(_signum, _frame):
    raise KeyboardInterrupt("SIGTERM requested launcher cleanup")

signal.signal(signal.SIGTERM, _terminate)
import json
import ipaddress
import os
import platform
import socket
import threading
import secrets
import subprocess
import sys
import time
import tempfile
from pathlib import Path
from source_context import stage, fingerprint

if not __debug__:
    raise RuntimeError('Optimized Python disables mandatory safety checks')

ci_labels = [arg.split('=', 1)[1] for arg in sys.argv[1:] if arg.startswith('--ci-label=')]
if ci_labels:
    from ci_scope import validate_ci_labels
    validate_ci_labels(ci_labels)
    if not all(flag in sys.argv for flag in ('--runner', '--lifecycle', '--app-migrate')):
        raise SystemExit('CI regression labels require the complete guarded lifecycle')
runid = secrets.token_hex(8)
network = 'nl01r-' + runid
outside = network + '-outside'
db = network + '-db'
canary = network + '-canary'
password = secrets.token_urlsafe(24)
canary_password = secrets.token_urlsafe(24)
role_password = secrets.token_hex(24)
name = 'nl01r_' + runid
created = []
ipv6_server = None
server = http.server.HTTPServer(('0.0.0.0', 0), http.server.BaseHTTPRequestHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()

def call(*args, check=True):
    return subprocess.run(['docker', *args], text=True, capture_output=True, check=check)

def start(container, net, user, dbname, secret):
    created.append(('container', container))
    result = call('run', '-d', '--name', container, '--label', 'nl01r.owner=' + runid, '--network', net,
        '--tmpfs', '/var/lib/postgresql/data:rw,noexec,nosuid,size=512m',
        '--network-alias', 'db' if container == db else 'canary', '-e', 'POSTGRES_USER=' + user, '-e', 'POSTGRES_DB=' + dbname,
        '-e', 'POSTGRES_PASSWORD=' + secret, '-e', 'POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256', 'postgres:16-alpine')
    for _ in range(60):
        logs = call('logs', container, check=False)
        if (logs.stdout + logs.stderr).count('database system is ready to accept connections') >= 2:
            return
        time.sleep(1)
    raise RuntimeError('PostgreSQL readiness timeout')

try:
    for net in (network, outside):
        created.append(('network', net))
        args = ['network', 'create', '--internal', '--label', 'nl01r.owner=' + runid]
        if net == network:
            args += ['--opt', 'com.docker.network.bridge.gateway_mode_ipv4=isolated']
        call(*args, net)
        if net == network and sys.platform.startswith('linux'):
            created_spec = json.loads(call('network', 'inspect', network).stdout)[0]
            if (created_spec.get('Labels', {}).get('nl01r.owner') != runid
                    or not created_spec.get('Internal')
                    or created_spec.get('Driver') != 'bridge'
                    or created_spec.get('Options', {}).get('com.docker.network.bridge.gateway_mode_ipv4') != 'isolated'):
                raise RuntimeError('Refusing to configure an unowned or unexpected bridge')
            owned_bridge = created_spec.get('Options', {}).get('com.docker.network.bridge.name', 'br-' + created_spec['Id'][:12])
            if owned_bridge != 'br-' + created_spec['Id'][:12]:
                raise RuntimeError('Unexpected bridge interface name')
            if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
                raise RuntimeError('Bridge configuration is restricted to disposable GitHub-hosted runners')
            link = subprocess.run(['ip', '-j', '-d', 'link', 'show', 'dev', owned_bridge], text=True, capture_output=True, check=True)
            link_details = json.loads(link.stdout)
            if len(link_details) != 1 or link_details[0].get('linkinfo', {}).get('info_kind') != 'bridge':
                raise RuntimeError('Owned network interface is not a bridge')
            subprocess.run(['sudo', '-n', 'sysctl', '-w', 'net.ipv6.conf.' + owned_bridge + '.disable_ipv6=1'], text=True, capture_output=True, check=True)
            if (Path('/proc/sys/net/ipv6/conf') / owned_bridge / 'disable_ipv6').read_text().strip() != '1':
                raise RuntimeError('Owned bridge IPv6 disablement not effective')
    start(db, network, 'probe_owner', name, password)
    start(canary, outside, 'canary_owner', 'canary', canary_password)
    if '--interrupt-launcher' in sys.argv:
        import os, signal
        os.kill(os.getpid(), signal.SIGINT)
    details = json.loads(call('inspect', db).stdout)[0]
    db_container_id, db_image_id = details['Id'], details['Image']
    assert not any((details['NetworkSettings']['Ports'] or {}).values()), 'Published ports found'
    assert all(m['Type'] != 'volume' and m['Type'] != 'bind' for m in details['Mounts']), 'Persistent mount found'
    assert list(details['NetworkSettings']['Networks']) == [network], 'Unexpected network'
    assert json.loads(call('network', 'inspect', network).stdout)[0]['Internal'], 'Network is not internal'
    canary_ip = json.loads(call('inspect', canary).stdout)[0]['NetworkSettings']['Networks'][outside]['IPAddress']
    # Positive TCP control proves the synthetic target really listens.
    assert call('exec', canary, 'sh', '-c', 'nc -z -w 2 127.0.0.1 5432', check=False).returncode == 0
    assert call('exec', db, 'sh', '-c', 'nc -z -w 3 "$1" 5432', 'sh', canary_ip, check=False).returncode != 0, 'Unauthorized network reachable'
    # Positive control proves the host listener is reachable from Docker's
    # bridge. On Linux Docker does not supply Desktop's special hostname.
    host_port = str(server.server_port)
    if sys.platform.startswith('linux'):
        bridge_spec = json.loads(call('network', 'inspect', 'bridge').stdout)[0]
        host_address = bridge_spec['IPAM']['Config'][0]['Gateway']
    else:
        host_address = 'host.docker.internal'
    control = call('run', '--rm', '--network', 'bridge', 'postgres:16-alpine', 'sh', '-c', 'nc -z -w 3 "$1" "$2"', 'sh', host_address, host_port, check=False)
    assert control.returncode == 0, 'Host canary positive control failed'
    internal = call('exec', db, 'sh', '-c', 'nc -z -w 3 "$1" "$2"', 'sh', host_address, host_port, check=False)
    assert internal.returncode != 0, 'Host canary reachable from isolated network'
    private_spec = json.loads(call('network', 'inspect', network).stdout)[0]
    if private_spec.get('Options', {}).get('com.docker.network.bridge.gateway_mode_ipv4') != 'isolated':
        raise RuntimeError('Private network gateway isolation is not enabled')
    if private_spec.get('EnableIPv6'):
        raise RuntimeError('IPv6 private host isolation is not qualified')
    if private_spec.get('Driver') != 'bridge' or not private_spec.get('Internal'):
        raise RuntimeError('Private network is not an internal bridge')
    subnets = [ipaddress.ip_network(item['Subnet']) for item in private_spec['IPAM']['Config'] if item.get('Subnet')]
    if len(subnets) != 1 or subnets[0].version != 4:
        raise RuntimeError('Expected one IPv4 private subnet')
    configured_gateways = [ipaddress.ip_address(item['Gateway']) for item in private_spec['IPAM']['Config'] if item.get('Gateway')]
    if len(configured_gateways) > 1 or any(gateway not in subnets[0] for gateway in configured_gateways):
        raise RuntimeError('Unexpected private network gateway')
    # Isolated mode may omit a gateway; probe the conventional first address
    # as well as verifying the actual Linux bridge has no addresses.
    private_gateways = [str(gateway) for gateway in configured_gateways] or [str(subnets[0].network_address + 1)]
    if sys.platform.startswith('linux'):
        bridge_name = private_spec.get('Options', {}).get('com.docker.network.bridge.name', 'br-' + private_spec['Id'][:12])
        bridge = subprocess.run(['ip', '-j', 'addr', 'show', 'dev', bridge_name], text=True, capture_output=True, check=True)
        interfaces = json.loads(bridge.stdout)
        # Only report non-secret operating-system and owned-network metadata.
        print('DIAGNOSTIC docker:', call('version', '--format', '{{.Server.Version}} API {{.Server.APIVersion}}', check=False).stdout.strip(), flush=True)
        print('DIAGNOSTIC kernel:', platform.release(), 'runner image:', os.environ.get('ImageOS', 'unknown'), os.environ.get('ImageVersion', 'unknown'), flush=True)
        print('DIAGNOSTIC owned network:', json.dumps({key: private_spec.get(key) for key in ('Id', 'Driver', 'Internal', 'EnableIPv6', 'Options', 'IPAM')}), flush=True)
        print('DIAGNOSTIC bridge:', bridge.stdout.strip(), flush=True)
        for family in ('-4', '-6'):
            route = subprocess.run(['ip', '-j', family, 'route', 'show', 'dev', bridge_name], text=True, capture_output=True)
            print('DIAGNOSTIC routes', family, route.stdout.strip(), flush=True)
        for setting in ('disable_ipv6', 'accept_ra', 'autoconf'):
            path = Path('/proc/sys/net/ipv6/conf') / bridge_name / setting
            print('DIAGNOSTIC bridge IPv6', setting, path.read_text().strip() if path.exists() else 'unavailable', flush=True)
        print('DIAGNOSTIC container interfaces:', call('exec', db, 'ip', '-j', 'addr', 'show', check=False).stdout.strip(), flush=True)
        for info in interfaces[0].get('addr_info', []) if len(interfaces) == 1 else []:
            address = info.get('local')
            if info.get('family') == 'inet6' and address:
                class IPv6Server(http.server.HTTPServer):
                    address_family = socket.AF_INET6
                ipv6_server = IPv6Server(('::', 0), http.server.BaseHTTPRequestHandler)
                threading.Thread(target=ipv6_server.serve_forever, daemon=True).start()
                try:
                    target = address + ('%eth0' if info.get('scope') == 'link' else '')
                    probe = call('exec', db, 'nc', '-6', '-z', '-w', '3', target, str(ipv6_server.server_port), check=False)
                    print('DIAGNOSTIC IPv6 host-listener reachable:', probe.returncode == 0, 'probe exit:', probe.returncode, flush=True)
                finally:
                    ipv6_server.shutdown()
                    ipv6_server.server_close()
        if len(interfaces) != 1 or interfaces[0].get('addr_info'):
            raise RuntimeError('Isolated host bridge has an assigned IP address')
        print('PASS: isolated Linux host bridge has no assigned IP address')
    if sys.platform.startswith('linux'):
        # Demonstrate that a normal internal gateway can reach the host, then
        # require the isolated-mode gateway to fail the same synthetic probe.
        outside_spec = json.loads(call('network', 'inspect', outside).stdout)[0]
        outside_gateways = [item['Gateway'] for item in outside_spec['IPAM']['Config'] if item.get('Gateway')]
        if len(outside_gateways) != 1:
            raise RuntimeError('Expected one positive-control gateway')
        positive = call('exec', canary, 'sh', '-c', 'nc -z -w 3 "$1" "$2"', 'sh', outside_gateways[0], host_port, check=False)
        if positive.returncode != 0:
            raise RuntimeError('Internal gateway host positive control failed')
    for gateway in private_gateways:
        assert call('exec', db, 'sh', '-c', 'nc -z -w 3 "$1" "$2"', 'sh', gateway, host_port, check=False).returncode != 0, 'Host reachable via private network gateway'
    # Use TCP, not the trust-authenticated local Unix socket.
    def login(database, secret):
        return call('exec', '-e', 'PGPASSWORD=' + secret, db, 'psql', '-h', '127.0.0.1', '-U', 'probe_owner', '-d', database, '-At', '-c', 'select current_database(), current_user', check=False)
    good = login(name, password)
    assert good.returncode == 0 and good.stdout.strip() == name + '|probe_owner', 'Identity mismatch'
    bad = login(name, 'incorrect_' + password)
    assert bad.returncode != 0, 'Incorrect credential accepted'
    assert login('wrong_' + name, password).returncode != 0, 'Incorrect database name accepted'
    sql = ("CREATE ROLE probe_app LOGIN PASSWORD '" + role_password + "' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; "
           + "REVOKE CONNECT ON DATABASE postgres FROM PUBLIC; "
           + "REVOKE CONNECT ON DATABASE template1 FROM PUBLIC; "
           + "GRANT CONNECT ON DATABASE " + name + " TO probe_app; GRANT ALL ON SCHEMA public TO probe_app;")
    assert call('exec', '-e', 'PGPASSWORD=' + password, db, 'psql', '-h', '127.0.0.1', '-U', 'probe_owner', '-d', name, '-v', 'ON_ERROR_STOP=1', '-c', sql, check=False).returncode == 0
    role = call('exec', '-e', 'PGPASSWORD=' + role_password, db, 'psql', '-h', '127.0.0.1', '-U', 'probe_app', '-d', name, '-At', '-c', "SELECT current_database(), current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname=current_user", check=False)
    assert role.returncode == 0 and role.stdout.strip() == name + '|probe_app|f|f|f|f', 'Restricted role mismatch'
    assert call('exec', '-e', 'PGPASSWORD=' + role_password, db, 'psql', '-h', '127.0.0.1', '-U', 'probe_app', '-d', 'postgres', '-c', 'select 1', check=False).returncode != 0, 'Application role reached administrative database'
    if '--runner' in sys.argv:
        marker = secrets.token_hex(32)
        runner_password = secrets.token_hex(24)
        runner_sql = ("CREATE ROLE nl01r_app LOGIN PASSWORD '" + runner_password + "' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; "
            + "GRANT CONNECT ON DATABASE " + name + " TO nl01r_app; "
            + "CREATE SCHEMA nl01r_guard; CREATE TABLE nl01r_guard.identity(marker text NOT NULL); "
            + "INSERT INTO nl01r_guard.identity VALUES ('" + marker + "'); "
            + "GRANT ALL ON SCHEMA public TO nl01r_app; GRANT USAGE ON SCHEMA nl01r_guard TO nl01r_app; GRANT SELECT ON nl01r_guard.identity TO nl01r_app;")
        assert call('exec', '-e', 'PGPASSWORD=' + password, db, 'psql', '-h', '127.0.0.1', '-U', 'probe_owner', '-d', name, '-v', 'ON_ERROR_STOP=1', '-c', runner_sql, check=False).returncode == 0
        image = 'nl01r-runner-candidate:local'
        image_spec = json.loads(call('image', 'inspect', image).stdout)[0]
        image_id = image_spec['Id']
        with tempfile.TemporaryDirectory(prefix='nl01r-verify-') as directory:
            context = Path(directory)
            stage(context)
            source_hash = fingerprint(context)
        assert (image_spec['Config'].get('Labels') or {}).get('nl01r.source-sha256') == source_hash, 'Candidate image source fingerprint mismatch'
        print('PASS: exact staged-source fingerprint matches inspected image')
        db_ip = details['NetworkSettings']['Networks'][network]['IPAddress']
        def runner(env, command='attest'):
            runner_name = network + '-runner-' + secrets.token_hex(4)
            args = ['create', '--name', runner_name, '--label', 'nl01r.owner=' + runid, '--network', network, '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=16m']
            for key, value in env.items(): args += ['-e', key + '=' + value]
            created.append(('container', runner_name))
            made = call(*args, image, command)
            ident = runner_name
            spec = json.loads(call('inspect', ident).stdout)[0]
            assert spec['Image'] == image_id, 'Unexpected runner image'
            assert list(spec['NetworkSettings']['Networks']) == [network], 'Unexpected runner network'
            host_config = spec['HostConfig']
            assert not host_config['Privileged'] and not host_config.get('Binds') and not host_config.get('ExtraHosts'), 'Unexpected runner privileges or host mounts'
            assert host_config['ReadonlyRootfs'] and 'ALL' in host_config['CapDrop'] and 'no-new-privileges' in host_config['SecurityOpt'], 'Runner hardening missing'
            assert not spec['Mounts'] and not any((spec['NetworkSettings']['Ports'] or {}).values()), 'Runner mount or port exposure'
            assert spec['Config']['User'] == '10001:10001', 'Runner not unprivileged'
            result = call('start', '-a', ident, check=False)
            removed = call('rm', ident, check=False)
            if removed.returncode or call('container', 'inspect', ident, check=False).returncode == 0:
                raise RuntimeError('Runner container was not removed')
            created.remove(('container', runner_name))
            return result
        env = {'NL01R_RUN_ID': runid, 'NL01R_DB_PASSWORD': runner_password, 'NL01R_MARKER': marker}
        bridge_ip = (host_address if sys.platform.startswith('linux') else call('run', '--rm', '--network', 'bridge', '--entrypoint', 'python', image, '-c', 'import socket; print(socket.gethostbyname("host.docker.internal"))').stdout.strip())
        net_env = {'CANARY_EXPECTED_DB_IP': db_ip, 'CANARY_UNAUTHORIZED_IP': canary_ip, 'CANARY_HOST_PORT': host_port, 'CANARY_HOST_IP': bridge_ip, 'CANARY_PRIVATE_GATEWAYS': ','.join(private_gateways)}
        if sys.platform.startswith('linux'):
            # Separate non-isolated bridge and host listener: the positive
            # control and guarded runner probe exactly the same endpoint.
            control_net = network + '-ipv6-control'
            created.append(('network', control_net))
            call('network', 'create', '--ipv6', '--label', 'nl01r.owner=' + runid, control_net)
            control_spec = json.loads(call('network', 'inspect', control_net).stdout)[0]
            if control_spec.get('Labels', {}).get('nl01r.owner') != runid or not control_spec.get('EnableIPv6') or control_spec.get('Internal'):
                raise RuntimeError('IPv6 control network identity mismatch')
            gateways6 = [str(ipaddress.ip_address(item['Gateway'])) for item in control_spec['IPAM']['Config'] if item.get('Gateway') and ipaddress.ip_address(item['Gateway']).version == 6]
            if len(gateways6) != 1:
                raise RuntimeError('Expected one IPv6 control gateway')
            class IPv6Server(http.server.HTTPServer):
                address_family = socket.AF_INET6
            ipv6_server = IPv6Server((gateways6[0], 0), http.server.BaseHTTPRequestHandler)
            threading.Thread(target=ipv6_server.serve_forever, daemon=True).start()
            port6 = str(ipv6_server.server_port)
            control_name = network + '-ipv6-control-client'
            created.append(('container', control_name))
            call('create', '--name', control_name, '--label', 'nl01r.owner=' + runid, '--network', control_net,
                 '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--read-only',
                 '--entrypoint', 'python', image_id, '-c',
                 'import socket,sys; s=socket.create_connection((sys.argv[1],int(sys.argv[2])),timeout=3); s.close()', gateways6[0], port6)
            control_details = json.loads(call('inspect', control_name).stdout)[0]
            control_host = control_details['HostConfig']
            if (control_details['Image'] != image_id or control_details['Config']['User'] != '10001:10001'
                    or control_details['Config']['Labels'].get('nl01r.owner') != runid
                    or list(control_details['NetworkSettings']['Networks']) != [control_net]
                    or control_details['Mounts'] or control_host.get('Binds') or control_host.get('Privileged')
                    or not control_host.get('ReadonlyRootfs') or 'ALL' not in control_host.get('CapDrop', [])
                    or 'no-new-privileges' not in control_host.get('SecurityOpt', [])
                    or any((control_details['NetworkSettings']['Ports'] or {}).values())):
                raise RuntimeError('IPv6 control client identity or hardening mismatch')
            def control6():
                result = call('start', '-a', control_name, check=False)
                if result.returncode != 0:
                    raise RuntimeError('IPv6 host-listener positive control failed')
            control6()
            net_env.update({'CANARY_HOST_IPV6': gateways6[0], 'CANARY_HOST_IPV6_PORT': port6})
        net_result = runner({**env, **net_env}, 'qualify')
        assert net_result.returncode == 0, 'Runner network probe failed: ' + net_result.stderr[-500:]
        if sys.platform.startswith('linux'):
            control6()
            print('PASS: same IPv6 host listener reachable from control before and after guarded runner rejection')
        print('PASS: inspected runner image, isolated network, no host mounts, unprivileged execution, and runner-origin DNS/network canaries')
        good = runner(env)
        assert good.returncode == 0, 'Live runner identity attestation failed: ' + good.stderr[-500:]
        for changes in ({'NL01R_MARKER':'0'*64}, {'NL01R_DB_PASSWORD':'0'*48}, {'NL01R_RUN_ID':'0'*16}, {'PGHOST':'::1'}, {'NL01R_DB_HOST':'127.0.0.1'}, {'DATABASE_URL':'postgresql://127.0.0.1/postgres'}):
            assert runner({**env, **changes}).returncode != 0, 'Runner accepted invalid identity or override'
        assert runner(env, 'test').returncode != 0, 'Runner test safety stop failed'
        print('PASS: live runner attestation, bad identity/credentials/marker and configuration overrides rejected; tests remain blocked')
        if '--lifecycle' in sys.argv:
            failed_migration = runner(env, 'migration-fail')
            assert failed_migration.returncode != 0 and 'nl01r_intentionally_missing_table' in failed_migration.stderr, 'Injected migration did not fail as expected'
            print('PASS: injected real Django migration failed and its runner container was removed')
            if '--abort-after-migration-failure' in sys.argv:
                raise RuntimeError('Intentional outer launcher abort after migration failure')
            interrupted_name = network + '-interrupted'
            args = ['create', '--name', interrupted_name, '--label', 'nl01r.owner=' + runid, '--network', network, '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,size=16m']
            for key, value in env.items(): args += ['-e', key + '=' + value]
            created.append(('container', interrupted_name))
            call(*args, image, 'interrupt')
            interrupted_id = interrupted_name
            call('start', interrupted_id)
            for _ in range(40):
                if 'SYNTHETIC_TEST_ACTIVE' in call('logs', interrupted_id, check=False).stdout:
                    break
                time.sleep(.25)
            else:
                raise RuntimeError('Interrupted runner did not connect')
            if '--term-during-test' in sys.argv:
                import os
                os.kill(os.getpid(), signal.SIGTERM)
            call('kill', interrupted_id)
            call('rm', interrupted_id)
            assert call('container', 'inspect', interrupted_id, check=False).returncode != 0, 'Interrupted runner remains'
            created.remove(('container', interrupted_id))
            print('PASS: guarded runner interrupted during active test and container removed')
            retry = runner(env, 'marker-retry')
            assert retry.returncode == 0, 'Live marker retry failed: ' + retry.stderr[-500:]
            print(retry.stdout.strip())
            lifecycle = runner(env, 'lifecycle')
            print(lifecycle.stdout[-5000:])
            print(lifecycle.stderr[-5000:])
            assert lifecycle.returncode == 0, 'Synthetic Django lifecycle failed'
            print('PASS: fixed synthetic Django lifecycle completed')
            if '--app-migrate' in sys.argv:
                app_migration = runner(env, 'app-migrate')
                print(app_migration.stdout[-5000:])
                print(app_migration.stderr[-5000:])
                assert app_migration.returncode == 0, 'Application migration qualification failed'
                print('PASS: guarded disposable application migration')
                app_lifecycle = runner(env, 'app-lifecycle')
                print(app_lifecycle.stdout[-3000:])
                print(app_lifecycle.stderr[-3000:])
                assert app_lifecycle.returncode == 0, 'Guarded application-settings synthetic test lifecycle failed'
                print('PASS: application-settings synthetic test lifecycle completed')
                if '--app-regressions' in sys.argv or ci_labels:
                    # TransactionTestCase canaries flush data migrations. Recreate
                    # only this invocation's attested disposable public schema.
                    spec = json.loads(call('container', 'inspect', db).stdout)[0]
                    if (spec['Id'] != db_container_id or spec['Image'] != db_image_id
                        or spec['Name'].lstrip('/') != db
                        or spec['Config']['Labels'].get('nl01r.owner') != runid
                        or list(spec['NetworkSettings']['Networks']) != [network]
                        or spec['Mounts'] or spec['HostConfig'].get('Binds')
                        or '/var/lib/postgresql/data' not in (spec['HostConfig'].get('Tmpfs') or {})
                        or any((spec['NetworkSettings']['Ports'] or {}).values())):
                        raise RuntimeError('Disposable database container identity or storage mismatch')
                    reset_sql = ("DO $$ BEGIN IF current_database() <> '" + name
                        + "' OR current_user <> 'probe_owner' OR (SELECT count(*) FROM nl01r_guard.identity WHERE marker = '" + marker
                        + "') <> 1 OR (SELECT count(*) FROM nl01r_guard.identity) <> 1 THEN RAISE EXCEPTION 'Disposable identity mismatch'; END IF; END $$; "
                        + "DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION probe_owner; "
                        + "GRANT ALL ON SCHEMA public TO nl01r_app;")
                    bad_marker = ('1' if marker[0] != '1' else '2') + marker[1:]
                    bad_sql = reset_sql.replace(marker, bad_marker)
                    reset_args = ('exec', '-e', 'PGPASSWORD=' + password, db_container_id, 'psql', '-h', '127.0.0.1', '-U', 'probe_owner', '-d', name, '-At', '-v', 'ON_ERROR_STOP=1', '-c')
                    rejected = call(*reset_args, bad_sql, check=False)
                    intact = call(*reset_args, "SELECT to_regclass('public.django_migrations') IS NOT NULL", check=False)
                    if rejected.returncode == 0 or intact.returncode != 0 or intact.stdout.strip() != 't':
                        raise RuntimeError('Invalid reset identity was not rejected with schema intact')
                    reset = call(*reset_args, reset_sql, check=False)
                    if reset.returncode != 0:
                        raise RuntimeError('Attested disposable schema reset failed')
                    fresh_migration = runner(env, 'app-migrate')
                    if fresh_migration.returncode != 0:
                        raise RuntimeError('Fresh disposable application migration failed')
                    seed_check = call('exec', '-e', 'PGPASSWORD=' + password, db_container_id, 'psql', '-h', '127.0.0.1', '-U', 'probe_owner', '-d', name, '-At', '-c', "SELECT EXISTS(SELECT 1 FROM public.academics_assessmentfamily), EXISTS(SELECT 1 FROM public.institutes_instituteonboardingprofile), EXISTS(SELECT 1 FROM public.academics_optioncatalogentry), EXISTS(SELECT 1 FROM public.django_migrations WHERE app='academics')", check=False)
                    if seed_check.returncode != 0 or seed_check.stdout.strip() != 't|t|t|t':
                        raise RuntimeError('Recreated database is missing migrated reference data')
                    print('PASS: rejected bad reset identity; disposable schema recreated and reference data migrated')
                    command = 'ci-regressions' if ci_labels else 'app-regressions'
                    application_env = {**env, 'CI_TEST_LABELS': ','.join(ci_labels)} if ci_labels else env
                    application = runner(application_env, command)
                    print(application.stdout)
                    print(application.stderr)
                    assert application.returncode == 0, 'Application regressions failed'
                    print('PASS: guarded application regression label set')
    print('PASS: restricted role identity, privileges and administrative database denial')
    print('PASS: internal network, no published ports or persistent mounts')
    print('PASS: owned database identity and authentication; wrong credentials and name rejected')
    print('PASS: external synthetic PostgreSQL listener and host canary unreachable; positive controls passed')
    print('LIMITATION: application test lifecycle and attestation-to-connection TOCTOU remain unqualified')
finally:
    if ipv6_server is not None:
        ipv6_server.shutdown()
        ipv6_server.server_close()
    server.shutdown()
    server.server_close()
    cleanup_failed = []
    for kind, ident in reversed(created):
        exists = call(kind, 'inspect', ident, check=False).returncode == 0
        if exists:
            spec = json.loads(call(kind, 'inspect', ident).stdout)[0]
            labels = (spec['Config'].get('Labels') or {}) if kind == 'container' else (spec.get('Labels') or {})
            if labels.get('nl01r.owner') != runid:
                cleanup_failed.append(kind + ':' + ident + ':ownership-mismatch')
                continue
        result = (call('rm', '-f', ident, check=False) if kind == 'container' else call('network', 'rm', ident, check=False)) if exists else None
        check = call(kind, 'inspect', ident, check=False)
        if (result is not None and result.returncode) or check.returncode == 0:
            cleanup_failed.append(kind + ':' + ident[:12])
    if cleanup_failed:
        raise RuntimeError('Owned resources require cleanup: ' + ', '.join(cleanup_failed))
    print('Owned probe containers and networks removed and absence verified')
