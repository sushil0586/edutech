"""Candidate test settings, not a qualified test runner."""
import os
from config_guard import validate
identity = validate(os.environ)
from config.settings.dev import *  # noqa: E402,F403
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql',
    'NAME': identity['name'], 'USER': identity['user'], 'PASSWORD': identity['password'],
    'HOST': identity['host'], 'PORT': identity['port'],
    'TEST': {'NAME': identity['name']}}}
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
# Deliberately retain the inherited BlockedDatabaseTestRunner pending review.
