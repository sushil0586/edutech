"""Prepare and fingerprint the exact Docker build context."""
import hashlib
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
NAMES = ('ci_scope.py', 'runner.Dockerfile', 'config_guard.py', 'isolated_settings.py', 'attestation.py', 'runner.py', 'connection_guard.py', 'lifecycle_settings.py', 'lifecycle_runner.py', 'lifecycle_tests.py', 'interrupt_tests.py', 'application_candidate_settings.py', 'application_candidate_runner.py', 'failed_setup_settings.py')

def stage(target):
    def ignore(_dir, names):
        return {n for n in names if n.startswith('.') or n == '__pycache__' or n.endswith(('.pyc', '.pem', '.key'))}
    for part in ('apps', 'common', 'config', 'question_blueprints'):
        shutil.copytree(ROOT / 'edutech_backend' / part, target / 'edutech_backend' / part, ignore=ignore, symlinks=False)
    shutil.copyfile(ROOT / 'edutech_backend/requirements.txt', target / 'edutech_backend/requirements.txt')
    dest = target / 'deployment/nl01r'
    dest.mkdir(parents=True)
    for name in NAMES:
        shutil.copyfile(ROOT / 'deployment/nl01r' / name, dest / name)

def fingerprint(target):
    h = hashlib.sha256()
    for path in sorted(p for p in target.rglob('*') if p.is_file()):
        name = path.relative_to(target).as_posix().encode()
        contents = path.read_bytes()
        h.update(len(name).to_bytes(8, 'big')); h.update(name)
        h.update(len(contents).to_bytes(8, 'big')); h.update(contents)
    return h.hexdigest()
