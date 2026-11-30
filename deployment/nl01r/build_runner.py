#!/usr/bin/env python3
"""Build candidate from an ephemeral context and bind it to its source hash."""
from pathlib import Path
import subprocess
import tempfile
from source_context import stage, fingerprint

with tempfile.TemporaryDirectory(prefix='nl01r-build-') as directory:
    target = Path(directory)
    stage(target)
    source_hash = fingerprint(target)
    subprocess.run(['docker', 'build', '-q', '--label', 'nl01r.source-sha256=' + source_hash, '-f', str(target / 'deployment/nl01r/runner.Dockerfile'), '-t', 'nl01r-runner-candidate:local', str(target)], check=True)
    print('Candidate source SHA256:', source_hash)
