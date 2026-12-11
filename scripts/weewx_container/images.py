"""Image references and the tags that follow a WeeWX release."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from packaging.version import Version

from .errors import ScriptError
from .pypi import Release, latest_stable

DEFAULT_IMAGE = "weewx"


def split_image_ref(ref: str) -> tuple[str, str | None]:
    """Split ``repository[:tag]`` into its parts, honouring registry ports."""
    repository, separator, tag = ref.rpartition(":")
    if separator and "/" not in tag:
        return repository, tag
    return ref, None


def image_ref(repository: str, tag: str) -> str:
    return f"{repository}:{tag}"


def is_registry_qualified(repository: str) -> bool:
    """Whether ``repository`` names a registry, e.g. ``ghcr.io/owner/weewx``."""
    first_component = repository.split("/", 1)[0]
    return (
        "." in first_component
        or ":" in first_component
        or first_component == "localhost"
    )


def arch_tag(version: Version, platform: str) -> str:
    """Return the tag of one platform's image of ``version``, e.g. ``5.6.0-arm64``.

    This is the tag that ``scripts/build.py`` applies with ``--extra-tag`` and
    ``scripts/push.py`` pushes with ``--tag``, and that ``scripts/manifest.py``
    joins into one multi-architecture image.
    """
    system, _, arch = platform.partition("/")
    if system != "linux" or not arch or "/" in arch:
        raise ScriptError(
            f"'{platform}' is not a supported platform; use one such as linux/amd64"
        )
    return f"{version}-{arch}"


def rolling_tags(version: Version, *, is_latest: bool) -> list[str]:
    """Return the tags that follow a release: major, major.minor and latest.

    Pre-releases never move those tags, so they get none of them.
    """
    if version.is_prerelease:
        return []
    tags = [str(version.major), f"{version.major}.{version.minor}"]
    if is_latest:
        tags.append("latest")
    return tags


def plan_tags(
    release: Release, releases: Sequence[Release], extra_tags: Iterable[str] = ()
) -> list[str]:
    """Return all tags to apply to ``release``, including ``extra_tags``."""
    is_latest = release.version == latest_stable(releases).version
    tags = rolling_tags(release.version, is_latest=is_latest)
    for tag in extra_tags:
        if tag not in tags:
            tags.append(tag)
    return tags


def release_tags(
    release: Release,
    releases: Sequence[Release],
    extra_tags: Iterable[str] = (),
    *,
    allow_prerelease: bool = False,
    action: str = "build",
) -> list[str]:
    """Return the tags for ``release``, refusing pre-releases unless allowed.

    ``action`` names what the caller wants to do with the image and is only
    used in the error messages.
    """
    if release.is_prerelease and not allow_prerelease:
        raise ScriptError(
            f"weewx {release.version} is a pre-release; pass --allow-prerelease to {action} it anyway"
        )

    tags = plan_tags(release, releases, extra_tags)
    if not tags:
        raise ScriptError(
            f"weewx {release.version} is a pre-release and gets no major, major.minor or latest tag; "
            f"pass --extra-tag to {action} it"
        )
    return tags
