"""Plan and run the build of the WeeWX container image."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from packaging.version import Version

from .docker import DEFAULT_DOCKER
from .images import DEFAULT_IMAGE, image_ref
from .process import run

# The repository root, which holds the Dockerfile and the build context.
DEFAULT_CONTEXT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class BuildPlan:
    """The version, references and command of one image build."""

    version: Version
    refs: tuple[str, ...]
    command: tuple[str, ...]


def plan_build(
    *,
    docker: str = DEFAULT_DOCKER,
    repository: str = DEFAULT_IMAGE,
    version: Version,
    tags: Iterable[str],
    context: Path = DEFAULT_CONTEXT,
    dockerfile: Path | None = None,
    alpine_version: str | None = None,
    platform: str | None = None,
    no_cache: bool = False,
    pull: bool = False,
) -> BuildPlan:
    """Return the ``docker build`` invocation for a WeeWX version and its tags."""
    refs = tuple(image_ref(repository, tag) for tag in tags)
    command = [
        docker,
        "build",
        "--file",
        str(dockerfile or context / "Dockerfile"),
        "--build-arg",
        f"WEEWX_VERSION={version}",
    ]
    if alpine_version:
        command += ["--build-arg", f"ALPINE_VERSION={alpine_version}"]
    if platform:
        command += ["--platform", platform]
    if no_cache:
        command.append("--no-cache")
    if pull:
        command.append("--pull")
    for ref in refs:
        command += ["--tag", ref]
    command.append(str(context))
    return BuildPlan(version=version, refs=refs, command=tuple(command))


def build(plan: BuildPlan) -> None:
    """Execute a build plan, streaming Docker's output."""
    run(plan.command)
