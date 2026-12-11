"""Plan and run the push of a built WeeWX container image."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from packaging.version import Version

from .console import info
from .docker import DEFAULT_DOCKER, image_exists
from .errors import ScriptError
from .images import DEFAULT_IMAGE, image_ref, is_registry_qualified
from .process import run


@dataclass(frozen=True)
class PushPlan:
    """The references of one WeeWX release that are ready to be pushed."""

    docker: str
    version: Version | None
    refs: tuple[str, ...]


def plan_push(
    *,
    docker: str = DEFAULT_DOCKER,
    repository: str = DEFAULT_IMAGE,
    version: Version | None = None,
    tags: Iterable[str],
) -> PushPlan:
    """Return the references to push, after checking that they were built.

    ``version`` only labels the plan; what is pushed is decided by ``tags``.
    Checking first keeps a newer WeeWX release that appeared between build and
    push from publishing an outdated image.
    """
    if not is_registry_qualified(repository):
        raise ScriptError(
            f"'{repository}' has no registry; pass the full repository, e.g. ghcr.io/owner/weewx"
        )

    refs = tuple(image_ref(repository, tag) for tag in tags)
    missing = [ref for ref in refs if not image_exists(docker, ref)]
    if missing:
        raise ScriptError(
            f"not built locally: {', '.join(missing)}; run scripts/build.py with the same "
            "--image and --version first"
        )
    return PushPlan(docker=docker, version=version, refs=refs)


def push(plan: PushPlan) -> None:
    """Push every reference of a plan, stopping at the first failure."""
    for ref in plan.refs:
        info(f"pushing {ref}")
        run([plan.docker, "push", ref])
