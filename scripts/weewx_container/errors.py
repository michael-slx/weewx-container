"""Errors shared by the WeeWX container tooling."""

from __future__ import annotations


class ScriptError(RuntimeError):
    """An expected failure that should abort a script with a readable message."""
