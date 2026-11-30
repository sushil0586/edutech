#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    # The designated local Test database has unknown retained contents. Django's
    # normal test setup may drop/recreate it, including with --noinput. Keep the
    # entry point closed until a reviewed persistent-database runner exists.
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        raise SystemExit(
            "Backend tests are temporarily disabled: the persistent Test database "
            "has not been qualified for safe execution. See "
            "docs/release-readiness/EDU-01D/REPORT.md."
        )
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    if os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings.dev":
        os.environ.setdefault("DJANGO_DEBUG", "True")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
