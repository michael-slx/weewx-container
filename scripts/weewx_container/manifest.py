"""Plan, create and verify the multi-architecture tags of a WeeWX release."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from packaging.version import Version

from .docker import DEFAULT_DOCKER
from .errors import ScriptError
from .images import arch_tag, image_ref
from .process import run

DEFAULT_PLATFORMS = ("linux/amd64", "linux/arm64")


@dataclass(frozen=True)
class ManifestPlan:
    """The platforms, per-platform sources, tags and command of one manifest."""

    version: Version
    platforms: tuple[str, ...]
    sources: tuple[str, ...]
    refs: tuple[str, ...]
    command: tuple[str, ...]


def plan_manifest(
    *,
    docker: str = DEFAULT_DOCKER,
    repository: str,
    version: Version,
    tags: Iterable[str],
    platforms: Sequence[str] = DEFAULT_PLATFORMS,
) -> ManifestPlan:
    """Return the ``docker buildx imagetools create`` invocation for a release.

    The sources are the per-platform images that ``scripts/push.py`` pushed
    under their :func:`~weewx_container.images.arch_tag`; the manifest is
    created under ``tags``.
    """
    unique_platforms = tuple(dict.fromkeys(platforms))
    if not unique_platforms:
        raise ScriptError("no platform given")

    sources = tuple(
        image_ref(repository, arch_tag(version, platform))
        for platform in unique_platforms
    )
    refs = tuple(image_ref(repository, tag) for tag in tags)
    command = [docker, "buildx", "imagetools", "create"]
    for ref in refs:
        command += ["--tag", ref]
    command += sources
    return ManifestPlan(
        version=version,
        platforms=unique_platforms,
        sources=sources,
        refs=refs,
        command=tuple(command),
    )


def create_manifest(plan: ManifestPlan) -> None:
    """Execute a manifest plan, streaming Docker's output."""
    run(plan.command)


def verify_manifest(docker: str, ref: str, platforms: Iterable[str]) -> None:
    """Raise unless ``ref`` is a manifest list that holds every platform."""
    raw = run(
        [docker, "buildx", "imagetools", "inspect", "--raw", ref], capture=True
    ).stdout
    try:
        entries = json.loads(raw)["manifests"]
    except (ValueError, TypeError, KeyError) as exc:
        raise ScriptError(f"{ref} is not a manifest list: {exc}") from exc

    listed = {
        (
            entry.get("platform", {}).get("os"),
            entry.get("platform", {}).get("architecture"),
        )
        for entry in entries
    }
    missing = [
        platform
        for platform in platforms
        if tuple(platform.split("/", 1)) not in listed
    ]
    if missing:
        raise ScriptError(f"{ref} does not list {', '.join(missing)}")
