#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    # The test command uses the dedicated settings module holding the only
    # deterministic SECRET_KEY. Every other command (checks, migrations,
    # runserver, WSGI/ASGI) uses normal settings and requires an env key.
    # setdefault preserves an explicitly supplied DJANGO_SETTINGS_MODULE or
    # --settings option.
    settings_module = (
        'config.test_settings'
        if 'test' in sys.argv[1:]
        else 'config.settings'
    )
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', settings_module)
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
