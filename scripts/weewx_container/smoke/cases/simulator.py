"""Smoke test: weewxd must archive simulator data and generate reports."""

from __future__ import annotations

from ...errors import ScriptError
from ..case import Case
from ..checks import CaseResult, Check, apply_checks, error_lines
from ..container import ContainerRun
from ..options import Options
from ..station import COMMON_SETTINGS, CREATE_STATION, LOGGING_SETTINGS, patch_config

REQUIRED = [
    Check(
        "the simulator driver was loaded",
        r"Loading station type Simulator \(weewx\.drivers\.simulator\)",
    ),
    Check("weewxd entered the main loop", r"Starting main packet loop"),
    Check("an archive record was written", r"Added record .* to database"),
    Check("reports were generated", r"Generated \d+ files for report"),
]


def setup_script() -> str:
    """Return the shell script that creates the simulator station."""
    return CREATE_STATION + "\n" + patch_config(LOGGING_SETTINGS, COMMON_SETTINGS)


def run(options: Options, result: CaseResult) -> None:
    container = ContainerRun(options, "simulator")
    try:
        container.setup(setup_script())
        container.start()

        database = container.data_dir / "archive" / "weewx.sdb"
        index = container.html_dir / "index.html"
        container.wait_until(
            lambda logs, running: (
                all(check.matches(logs) for check in REQUIRED)
                and database.exists()
                and index.exists()
            )
        )

        logs = container.logs()
        apply_checks(result, logs, REQUIRED, [])
        result.check(container.state() == "running", "weewxd is still running")
        result.check(
            database.exists(), "the archive database was created in the data volume"
        )
        result.check(index.exists(), "index.html was generated in the HTML volume")
        errors = error_lines(logs)
        result.check(
            not errors, "no ERROR or CRITICAL log entries", "\n".join(errors[:5])
        )
    except ScriptError as exc:
        result.check(False, "the station could be prepared and started", str(exc))
    finally:
        if result.failures:
            container.dump()
        container.stop()


CASE = Case(
    name="simulator",
    description="weewxd archives simulator data and generates reports",
    run=run,
)
