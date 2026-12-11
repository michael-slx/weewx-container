#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "packaging>=24",
#   "requests>=2.31",
# ]
# ///
"""Build the WeeWX container image from the Dockerfile in this repository.

The WeeWX version is taken from PyPI (the latest release unless ``--version``
says otherwise) and passed to the build as the ``WEEWX_VERSION`` build
argument. The image is tagged for the major version, the major.minor version
and, when the built version is the latest release on PyPI, ``latest``.

Examples:

    uv run scripts/build.py --list
    uv run scripts/build.py --image ghcr.io/owner/weewx
    uv run scripts/build.py --image ghcr.io/owner/weewx --version 5.5
    uv run scripts/build.py --image ghcr.io/owner/weewx --version 5.6.0 \\
        --extra-tag 5.6.0 --dry-run
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from weewx_container.build import DEFAULT_CONTEXT, build, plan_build
from weewx_container.console import detail, info, warn
from weewx_container.docker import DEFAULT_DOCKER
from weewx_container.errors import ScriptError
from weewx_container.images import DEFAULT_IMAGE, release_tags, split_image_ref
from weewx_container.pypi import Release, fetch_releases, latest_stable, resolve_version


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-i",
        "--image",
        default=DEFAULT_IMAGE,
        help="image repository without a tag (default: %(default)s)",
    )
    parser.add_argument(
        "-v",
        "--version",
        dest="weewx_version",
        help="WeeWX version to build, e.g. 5.6.0, or a line such as 5.6 "
        "(default: the latest release on PyPI)",
    )
    parser.add_argument(
        "--alpine-version",
        help="value for the ALPINE_VERSION build argument (default: the Dockerfile's own default)",
    )
    parser.add_argument("--platform", help="target platform, e.g. linux/amd64")
    parser.add_argument(
        "--extra-tag",
        action="append",
        default=[],
        metavar="TAG",
        help="additional tag to apply, e.g. the exact version (repeatable)",
    )
    parser.add_argument(
        "--allow-prerelease",
        action="store_true",
        help="allow building a pre-release; it gets no major, major.minor or latest tag",
    )
    parser.add_argument(
        "--no-cache", action="store_true", help="build without using the cache"
    )
    parser.add_argument(
        "--pull", action="store_true", help="always pull the base image"
    )
    parser.add_argument(
        "--context",
        type=Path,
        default=DEFAULT_CONTEXT,
        help="build context (default: the repository root)",
    )
    parser.add_argument(
        "--dockerfile",
        type=Path,
        help="Dockerfile to build (default: Dockerfile in the build context)",
    )
    parser.add_argument(
        "--docker", default=DEFAULT_DOCKER, help="docker binary (default: %(default)s)"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="list the WeeWX versions available on PyPI and exit",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the docker command instead of running it",
    )
    return parser.parse_args(argv)


def print_releases(releases: Sequence[Release]) -> None:
    newest = latest_stable(releases)
    info(f"{len(releases)} releases of weewx on PyPI, newest first")
    for release in reversed(releases):
        notes = []
        if release.version == newest.version:
            notes.append("latest")
        if release.is_prerelease:
            notes.append("pre-release")
        if release.yanked:
            notes.append("yanked")
        suffix = f"  ({', '.join(notes)})" if notes else ""
        detail(f"{release.version}{suffix}")


def run_build(args: argparse.Namespace) -> int:
    releases = fetch_releases()
    if args.list:
        print_releases(releases)
        return 0

    repository, tag = split_image_ref(args.image)
    if tag:
        warn(
            f"ignoring the tag '{tag}' in --image; tags are derived from the WeeWX version"
        )

    release = resolve_version(args.weewx_version, releases)
    if release.yanked:
        warn(f"weewx {release.version} is yanked on PyPI")
    tags = release_tags(
        release,
        releases,
        args.extra_tag,
        allow_prerelease=args.allow_prerelease,
        action="build",
    )

    plan = plan_build(
        docker=args.docker,
        repository=repository,
        version=release.version,
        tags=tags,
        context=args.context,
        dockerfile=args.dockerfile,
        alpine_version=args.alpine_version,
        platform=args.platform,
        no_cache=args.no_cache,
        pull=args.pull,
    )

    info(f"building weewx {plan.version}")
    for ref in plan.refs:
        detail(ref)
    if args.dry_run:
        detail("dry run, not executing:")
        detail(" ".join(plan.command))
        return 0

    build(plan)
    info(f"built weewx {plan.version} as {', '.join(plan.refs)}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run_build(args)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
