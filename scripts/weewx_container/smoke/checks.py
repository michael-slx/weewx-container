"""Assertions over what a container logged."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

ERROR_PATTERN = re.compile(r":\s+(?:ERROR|CRITICAL)\s")


@dataclass(frozen=True)
class Check:
    """A pattern that must, or must not, show up in the container log."""

    description: str
    pattern: str

    def matches(self, logs: str) -> bool:
        return re.search(self.pattern, logs) is not None


@dataclass
class CaseResult:
    """The outcome of one smoke test case."""

    name: str
    failures: list[str] = field(default_factory=list)

    def check(self, ok: bool, description: str, problem: str = "") -> None:
        """Record one assertion, printing it as it is evaluated."""
        print(f"    [{'PASS' if ok else 'FAIL'}] {description}", flush=True)
        if not ok:
            self.failures.append(f"{self.name}: {description}")
            for line in problem.splitlines():
                print(f"           {line}", flush=True)


def apply_checks(
    result: CaseResult, logs: str, required: Sequence[Check], forbidden: Sequence[Check]
) -> None:
    """Record the required and forbidden log patterns of a case."""
    for check in required:
        result.check(check.matches(logs), check.description)
    for check in forbidden:
        result.check(not check.matches(logs), f"no {check.description}")


def error_lines(logs: str) -> list[str]:
    """Return the log lines that weewxd reported as ERROR or CRITICAL."""
    return [line for line in logs.splitlines() if ERROR_PATTERN.search(line)]
