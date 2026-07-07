#!/usr/bin/env python
"""Apply monkey-patch then launch daphne for config.asgi:application."""

import sys
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


def _patch():
    try:
        import zope.interface.interface
        zope.interface.interface.InterfaceClass.__or__ = lambda self, other: self
    except ImportError:
        pass


_patch()

from daphne.cli import CommandLineInterface  # noqa: E402

sys.argv = ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
CommandLineInterface.entrypoint()
