FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY edutech_backend/requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt
COPY edutech_backend/apps/ /app/apps/
COPY edutech_backend/common/ /app/common/
COPY edutech_backend/config/ /app/config/
COPY edutech_backend/question_blueprints/ /app/question_blueprints/
COPY deployment/nl01r/ci_scope.py deployment/nl01r/config_guard.py deployment/nl01r/isolated_settings.py deployment/nl01r/attestation.py deployment/nl01r/runner.py deployment/nl01r/connection_guard.py deployment/nl01r/lifecycle_settings.py deployment/nl01r/lifecycle_runner.py deployment/nl01r/lifecycle_tests.py deployment/nl01r/interrupt_tests.py deployment/nl01r/application_candidate_settings.py deployment/nl01r/application_candidate_runner.py deployment/nl01r/failed_setup_settings.py /opt/nl01r/
ENV PYTHONPATH=/opt/nl01r:/app DJANGO_SETTINGS_MODULE=isolated_settings DJANGO_SECRET_KEY=nl01r-synthetic-key
USER 10001:10001
ENTRYPOINT ["python", "/opt/nl01r/runner.py"]
