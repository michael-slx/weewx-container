"""Talking to the Docker CLI."""

from __future__ import annotations

from .process import run

DEFAULT_DOCKER = "docker"


def image_exists(docker: str, ref: str) -> bool:
    """Whether an image reference exists locally."""
    return (
        run([docker, "image", "inspect", ref], capture=True, check=False).returncode
        == 0
    )


def container_logs(docker: str, name: str) -> str:
    """Return the combined stdout and stderr a container has logged so far."""
    return run([docker, "logs", name], capture=True, check=False).stdout or ""


def container_state(docker: str, name: str) -> str:
    """Return ``running``, ``exited``, ... or ``gone`` for an unknown container."""
    proc = run(
        [docker, "inspect", "--format", "{{.State.Status}}", name],
        capture=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else "gone"


def remove_container(docker: str, name: str) -> None:
    """Remove a container and its anonymous volumes, ignoring failures."""
    run([docker, "rm", "--force", "--volumes", name], capture=True, check=False)
