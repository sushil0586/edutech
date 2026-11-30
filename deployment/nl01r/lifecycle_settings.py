"""Synthetic-only lifecycle qualification; never imports application settings."""
import os
from config_guard import validate
identity = validate(os.environ)
SECRET_KEY = 'synthetic-lifecycle-only'
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes']
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql',
    'NAME': identity['name'], 'USER': identity['user'], 'PASSWORD': identity['password'],
    'HOST': identity['host'], 'PORT': identity['port'], 'OPTIONS': {},
    'TEST': {'NAME': identity['name']}}}
TEST_RUNNER = 'lifecycle_runner.SyntheticRunner'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True
