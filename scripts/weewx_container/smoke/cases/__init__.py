"""The smoke test cases, keyed by the name used on the command line."""

from __future__ import annotations

from ..case import Case
from .simulator import CASE as SIMULATOR
from .weatherlink_live import CASE as WEATHERLINK_LIVE
from .weatherlink_live import DEFAULT_DRIVER_VERSION

CASES: dict[str, Case] = {case.name: case for case in (SIMULATOR, WEATHERLINK_LIVE)}

__all__ = ["CASES", "DEFAULT_DRIVER_VERSION"]
