#!/usr/bin/env python
"""Monkey-patch InterfaceClass for autobahn compatibility, then run Django."""

import os
import sys


def _patch_zope_interface() -> None:
    try:
        import zope.interface.interface
        InterfaceClass = zope.interface.interface.InterfaceClass

        def _or(self, other):
            return self

        InterfaceClass.__or__ = _or
    except ImportError:
        pass


_patch_zope_interface()


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Ensure it is installed and "
            "available on your PYTHONPATH environment variable."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
