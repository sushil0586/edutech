#!/usr/bin/env python3
"""Database-free checks of the institute write guard; not API qualification."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock
from uuid import uuid4

backend = Path(__file__).resolve().parents[2] / 'edutech_backend'
sys.path.insert(0, str(backend))
os.environ.update(DJANGO_SETTINGS_MODULE='config.settings.base', DJANGO_SECRET_KEY='synthetic-local-qa-secret-not-for-deployment', DJANGO_DEBUG='true', DB_NAME='not-used', DB_HOST='not-used', DB_USER='not-used', DB_PASSWORD='not-used')
import django
django.setup()
from apps.accounts.models import AccountRole
from common.viewsets import InstituteWriteScopeMixin
from rest_framework.exceptions import PermissionDenied

own, foreign = uuid4(), uuid4()
def check(role, active, submitted, instance=None, profile_institute=own):
    profile=Obj(role=role,is_active=active,institute_id=profile_institute)
    view=InstituteWriteScopeMixin(); view.request=Obj(user=Obj(account_profile=profile))
    serializer=Obj(validated_data={} if submitted is None else {'institute':Obj(pk=submitted)},instance=instance)
    view._check_write_institute(serializer)

def denied(*args, **kwargs):
    try: check(*args,**kwargs)
    except PermissionDenied: return
    raise AssertionError('Unauthorized write was accepted')

check(AccountRole.INSTITUTE_ADMIN,True,own)
denied(AccountRole.INSTITUTE_ADMIN,True,foreign)
denied(AccountRole.INSTITUTE_ADMIN,True,None)
check(AccountRole.INSTITUTE_ADMIN,True,None,Obj(institute_id=own))
denied(AccountRole.INSTITUTE_ADMIN,True,None,Obj(institute_id=foreign))
denied(AccountRole.INSTITUTE_ADMIN,False,own)
check(AccountRole.PLATFORM_ADMIN,True,foreign)
print('Seven DB-free institute write guard cases passed; no API or database was exercised.')
