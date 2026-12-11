"""Console output for the WeeWX container scripts."""

from __future__ import annotations

import sys


def info(message: str) -> None:
    """Print a step headline."""
    print(f"==> {message}", flush=True)


def detail(message: str) -> None:
    """Print an indented detail below a headline."""
    print(f"    {message}", flush=True)


def warn(message: str) -> None:
    """Print a warning to stderr."""
    print(f"WARNING: {message}", file=sys.stderr, flush=True)
