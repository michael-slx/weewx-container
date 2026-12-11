"""Settings shared by the smoke test cases."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_TIMEOUT = 180.0


@dataclass
class Options:
    """How to run the smoke tests."""

    docker: str
    image: str
    driver_version: str
    timeout: float = DEFAULT_TIMEOUT
    keep: bool = False
    verbose: bool = False
