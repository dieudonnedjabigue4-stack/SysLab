#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
 
 
def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')
    # Valeurs réservées au développement : desktop.py crée sa propre clé.
    os.environ.setdefault(
        'SYSLAB_SECRET_KEY',
        'cle-de-developpement-syslab-a-ne-jamais-utiliser-en-production')
    os.environ.setdefault('SYSLAB_DEBUG', '1')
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
 