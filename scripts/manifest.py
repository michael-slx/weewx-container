#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "packaging>=24",
#   "requests>=2.31",
# ]
# ///
"""Create the multi-architecture tags of a WeeWX release.

Every architecture is pushed by ``scripts/push.py`` under a tag of its own,
such as ``5.6.0-amd64``. This script joins those images into one manifest list
under the tags that follow the release: the major version, the major.minor
version and, when the release is still the latest on PyPI, ``latest``. Each new
tag is then inspected to make sure it really carries every architecture.

Examples:

    uv run scripts/manifest.py --image ghcr.io/owner/weewx --version 5.6.0
    uv run scripts/manifest.py --image ghcr.io/owner/weewx --version 5.5 \\
        --platform linux/amd64 --platform linux/arm64 --dry-run
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from weewx_container.console import detail, info, warn
from weewx_container.docker import DEFAULT_DOCKER
from weewx_container.errors import ScriptError
from weewx_container.images import release_tags, split_image_ref
from weewx_container.manifest import (
    DEFAULT_PLATFORMS,
    create_manifest,
    plan_manifest,
    verify_manifest,
)
from weewx_container.pypi import fetch_releases, resolve_version


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-i",
        "--image",
        required=True,
        help="image repository including its registry, e.g. ghcr.io/owner/weewx",
    )
    parser.add_argument(
        "-v",
        "--version",
        dest="weewx_version",
        help="WeeWX version whose per-architecture images were pushed, e.g. 5.6.0, "
        "or a line such as 5.6 (default: the latest release on PyPI)",
    )
    parser.add_argument(
        "--platform",
        dest="platforms",
        action="append",
        default=[],
        metavar="PLATFORM",
        help="platform whose image to join (repeatable; default: "
        f"{' and '.join(DEFAULT_PLATFORMS)})",
    )
    parser.add_argument(
        "--extra-tag",
        action="append",
        default=[],
        metavar="TAG",
        help="additional tag to create (repeatable)",
    )
    parser.add_argument(
        "--allow-prerelease",
        action="store_true",
        help="allow publishing a pre-release; it has no major, major.minor or latest tag",
    )
    parser.add_argument(
        "--docker", default=DEFAULT_DOCKER, help="docker binary (default: %(default)s)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the docker command instead of running it",
    )
    return parser.parse_args(argv)


def run_manifest(args: argparse.Namespace) -> int:
    releases = fetch_releases()

    repository, tag = split_image_ref(args.image)
    if tag:
        warn(f"ignoring the tag '{tag}' in --image; --image names the repository only")

    release = resolve_version(args.weewx_version, releases)
    if release.yanked:
        warn(f"weewx {release.version} is yanked on PyPI")
    tags = release_tags(
        release,
        releases,
        args.extra_tag,
        allow_prerelease=args.allow_prerelease,
        action="publish",
    )

    plan = plan_manifest(
        docker=args.docker,
        repository=repository,
        version=release.version,
        tags=tags,
        platforms=args.platforms or DEFAULT_PLATFORMS,
    )

    info(f"publishing weewx {plan.version}")
    for ref in plan.refs:
        detail(ref)
    detail(f"from {', '.join(plan.sources)}")
    if args.dry_run:
        detail("dry run, not executing:")
        detail(" ".join(plan.command))
        return 0

    create_manifest(plan)
    for ref in plan.refs:
        verify_manifest(args.docker, ref, plan.platforms)
        detail(f"verified {ref} lists {', '.join(plan.platforms)}")
    info(f"published weewx {plan.version} as {', '.join(plan.refs)}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run_manifest(args)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
