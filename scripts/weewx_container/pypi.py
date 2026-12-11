"""Querying PyPI for the WeeWX releases that can be built."""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import requests
from packaging.version import InvalidVersion, Version

from .console import warn
from .errors import ScriptError

PYPI_PROJECT = "weewx"
PYPI_JSON_URL = "https://pypi.org/pypi/{project}/json"


@dataclass(frozen=True)
class Release:
    """A WeeWX release as published on PyPI."""

    version: Version
    yanked: bool = False

    @property
    def is_prerelease(self) -> bool:
        return self.version.is_prerelease

    @property
    def is_stable(self) -> bool:
        """Whether this release may move the rolling ``major``/``latest`` tags."""
        return not self.version.is_prerelease and not self.yanked

    def __str__(self) -> str:
        return str(self.version)


def fetch_releases(
    project: str = PYPI_PROJECT, timeout: float = 30.0, attempts: int = 3
) -> list[Release]:
    """Return every installable release of ``project``, oldest first."""
    url = PYPI_JSON_URL.format(project=project)
    payload = None
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(
                url, timeout=timeout, headers={"Accept": "application/json"}
            )
            response.raise_for_status()
            payload = response.json()
            break
        except (requests.ConnectionError, requests.Timeout) as exc:
            # PyPI occasionally drops a connection; that should not fail a build.
            if attempt == attempts:
                raise ScriptError(f"cannot query PyPI for '{project}': {exc}") from exc
            warn(f"cannot reach PyPI ({exc}); retrying in {attempt}s")
            time.sleep(attempt)
        except requests.RequestException as exc:
            raise ScriptError(f"cannot query PyPI for '{project}': {exc}") from exc
        except ValueError as exc:
            raise ScriptError(
                f"PyPI returned an unexpected response for '{project}': {exc}"
            ) from exc

    releases: list[Release] = []
    for raw_version, files in payload.get("releases", {}).items():
        if not files:
            # No distributions were ever uploaded, so there is nothing to install.
            continue
        try:
            version = Version(raw_version)
        except InvalidVersion:
            continue
        releases.append(
            Release(version=version, yanked=all(f.get("yanked", False) for f in files))
        )

    if not releases:
        raise ScriptError(f"PyPI lists no installable release for '{project}'")
    releases.sort(key=lambda release: release.version)
    return releases


def latest_stable(releases: Iterable[Release]) -> Release:
    """Return the newest release that is neither a pre-release nor yanked."""
    stable = [release for release in releases if release.is_stable]
    if not stable:
        raise ScriptError(f"PyPI lists no stable release for '{PYPI_PROJECT}'")
    return max(stable, key=lambda release: release.version)


def resolve_version(spec: str | None, releases: Sequence[Release]) -> Release:
    """Resolve a version selector against the releases published on PyPI.

    ``None`` selects the latest stable release. A line such as ``5`` or ``5.6``
    selects the newest stable release of that line. Anything else, such as
    ``5.6.0``, selects exactly that release.
    """
    if spec is None:
        return latest_stable(releases)

    parts = spec.split(".")
    if 1 <= len(parts) <= 2 and all(part.isdigit() for part in parts):
        prefix = tuple(int(part) for part in parts)
        candidates = [
            release
            for release in releases
            if release.is_stable and release.version.release[: len(prefix)] == prefix
        ]
        if candidates:
            return max(candidates, key=lambda release: release.version)

    try:
        wanted = Version(spec)
    except InvalidVersion as exc:
        raise ScriptError(f"'{spec}' is not a valid version") from exc

    # Prefer a literal match: PEP 440 compares '5.5' and '5.5.0' as equal.
    for release in releases:
        if str(release.version) == spec:
            return release
    for release in releases:
        if release.version == wanted:
            return release

    available = ", ".join(str(release.version) for release in reversed(releases))
    raise ScriptError(
        f"{PYPI_PROJECT} {spec} is not available on PyPI (available: {available})"
    )
