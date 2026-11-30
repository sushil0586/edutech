"""Disposable candidate settings; baseline application safety stop remains untouched.

The app regression entrypoint is not invoked by the qualification launcher.
This module must only run in the inspected private runner.
"""
from isolated_settings import *  # noqa: F401,F403
TEST_RUNNER = 'application_candidate_runner.ApplicationCandidateRunner'
# Django's in-process APIClient uses HTTP unless explicitly marked secure.
# The test container has no public listener; this does not change staging.
SECURE_SSL_REDIRECT = False
# Functional tests need password verification, not production KDF timings.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Never clear a shared service while isolating test throttle state.
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'nl01r-isolated'}}

# Uploaded test media stays inside the runner's disposable tmpfs.
MEDIA_ROOT = '/tmp/nl01r-media'
