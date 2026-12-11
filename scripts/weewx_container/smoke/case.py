"""The shape of a smoke test case."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .checks import CaseResult
from .options import Options


@dataclass(frozen=True)
class Case:
    """A named smoke test that runs against a started container."""

    name: str
    description: str
    run: Callable[[Options, CaseResult], None]
