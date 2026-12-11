"""Running external commands."""

from __future__ import annotations

import shlex
import subprocess
from collections.abc import Sequence

from .errors import ScriptError


def run(
    cmd: Sequence[str],
    *,
    capture: bool = False,
    input_text: str | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a command and return the completed process.

    With ``capture`` the combined stdout and stderr end up in ``stdout``,
    otherwise the output is streamed to the terminal. ``input_text`` is written
    to the command's stdin as UTF-8 with LF line endings, whatever the platform.
    A failing command raises :class:`ScriptError` unless ``check`` is disabled.
    """
    # Text mode would translate newlines to os.linesep, which breaks scripts
    # piped into a container on Windows, so the input is passed as bytes.
    proc = subprocess.run(
        [str(part) for part in cmd],
        input=input_text.encode("utf-8") if input_text is not None else None,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
        check=False,
    )
    if capture and proc.stdout is not None:
        proc.stdout = proc.stdout.decode("utf-8", errors="replace")
    if check and proc.returncode != 0:
        message = f"command failed with exit code {proc.returncode}: {shlex.join(str(part) for part in cmd)}"
        if capture and proc.stdout:
            message = f"{message}\n{proc.stdout.rstrip()}"
        raise ScriptError(message)
    return proc
