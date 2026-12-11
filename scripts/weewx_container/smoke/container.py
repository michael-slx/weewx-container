"""Start a container for one smoke test case and watch it."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from ..console import detail, info
from ..docker import container_logs, container_state, remove_container
from ..errors import ScriptError
from ..process import run
from .options import Options
from .station import DATA_DIR, HTML_DIR

POLL_INTERVAL = 2.0
LOG_TAIL = 60


class ContainerRun:
    """One smoke test run: prepare a station data area, start weewxd, watch it."""

    def __init__(self, options: Options, case: str) -> None:
        self.options = options
        self.case = case
        self.name = f"weewx-smoke-{case}-{os.urandom(4).hex()}"
        self.data_dir = Path(tempfile.mkdtemp(prefix=f"weewx-smoke-{case}-data-"))
        self.html_dir = Path(tempfile.mkdtemp(prefix=f"weewx-smoke-{case}-html-"))
        self.setup_output = ""
        self.started = False
        # The container runs as uid 1000 while the temporary directories belong
        # to whoever runs this script, which on Linux needs a permissive mode.
        for directory in (self.data_dir, self.html_dir):
            try:
                directory.chmod(0o777)
            except OSError:
                pass

    @property
    def mounts(self) -> list[str]:
        return [
            "--mount",
            f"type=bind,source={self.data_dir},target={DATA_DIR}",
            "--mount",
            f"type=bind,source={self.html_dir},target={HTML_DIR}",
        ]

    def setup(self, script: str) -> None:
        """Create the station data area in a throw-away container."""
        info(f"[{self.case}] preparing the station data area")
        proc = run(
            [
                self.options.docker,
                "run",
                "--rm",
                "--interactive",
                *self.mounts,
                self.options.image,
                "sh",
                "-s",
            ],
            capture=True,
            input_text=script,
            check=False,
        )
        self.setup_output = proc.stdout or ""
        if self.options.verbose and self.setup_output:
            print(self.setup_output.rstrip("\n"), flush=True)
        if proc.returncode != 0:
            raise ScriptError(
                f"[{self.case}] preparing the station data area failed with exit code {proc.returncode}"
            )

    def start(self) -> None:
        """Start the container with its own entrypoint, which runs weewxd."""
        info(f"[{self.case}] starting {self.options.image}")
        run(
            [
                self.options.docker,
                "run",
                "--detach",
                "--name",
                self.name,
                *self.mounts,
                self.options.image,
            ],
            capture=True,
        )
        self.started = True

    def logs(self) -> str:
        return container_logs(self.options.docker, self.name)

    def state(self) -> str:
        return container_state(self.options.docker, self.name)

    def wait_until(self, done: Callable[[str, bool], bool]) -> bool:
        """Poll until ``done(logs, running)`` holds, the container ends or time runs out."""
        deadline = time.monotonic() + self.options.timeout
        while True:
            logs = self.logs()
            state = self.state()
            if done(logs, state == "running"):
                return True
            if state in {"exited", "dead", "gone"}:
                return False  # nothing more will be logged
            if time.monotonic() >= deadline:
                return False
            time.sleep(POLL_INTERVAL)

    def dump(self) -> None:
        """Print the container log and the setup output to explain a failure."""
        if self.started:
            print(
                f"--- last {LOG_TAIL} lines of the log of {self.name} ---",
                file=sys.stderr,
            )
            for line in self.logs().splitlines()[-LOG_TAIL:]:
                print(f"    {line}", file=sys.stderr)
        if self.setup_output.strip():
            print("--- station setup output ---", file=sys.stderr)
            for line in self.setup_output.splitlines()[-LOG_TAIL:]:
                print(f"    {line}", file=sys.stderr)

    def stop(self) -> None:
        if self.options.keep:
            detail(
                f"kept container {self.name} and directories {self.data_dir} and {self.html_dir}"
            )
            return
        if self.started:
            remove_container(self.options.docker, self.name)
            self.started = False
        shutil.rmtree(self.data_dir, ignore_errors=True)
        shutil.rmtree(self.html_dir, ignore_errors=True)
