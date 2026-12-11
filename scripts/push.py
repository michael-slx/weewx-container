#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "packaging>=24",
#   "requests>=2.31",
# ]
# ///
"""Push the WeeWX container image built by ``scripts/build.py`` to a registry.

The tags are derived from the WeeWX version exactly as in ``build.py``: the
major version, the major.minor version and, when the version is still the
latest release on PyPI, ``latest``. Every tag is checked to exist locally
before anything is pushed, so a newer WeeWX release appearing between build
and push cannot make this script publish an outdated ``latest``.

Examples:

    uv run scripts/push.py --image ghcr.io/owner/weewx
    uv run scripts/push.py --image ghcr.io/owner/weewx --version 5.5 --dry-run
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from weewx_container.console import detail, info, warn
from weewx_container.docker import DEFAULT_DOCKER, image_exists
from weewx_container.errors import ScriptError
from weewx_container.images import image_ref, release_tags, split_image_ref
from weewx_container.push import plan_push, push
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
        help="WeeWX version that was built, e.g. 5.6.0, or a line such as 5.6 "
        "(default: the latest release on PyPI)",
    )
    parser.add_argument(
        "--extra-tag",
        action="append",
        default=[],
        metavar="TAG",
        help="additional tag to push; must match the tags used for the build (repeatable)",
    )
    parser.add_argument(
        "--allow-prerelease",
        action="store_true",
        help="allow pushing a pre-release; it has no major, major.minor or latest tag",
    )
    parser.add_argument(
        "--docker", default=DEFAULT_DOCKER, help="docker binary (default: %(default)s)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the docker commands instead of running them",
    )
    return parser.parse_args(argv)


def run_push(args: argparse.Namespace) -> int:
    releases = fetch_releases()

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
        action="push",
    )

    plan = plan_push(
        docker=args.docker, repository=repository, version=release.version, tags=tags
    )

    info(f"pushing weewx {plan.version}")
    for ref in plan.refs:
        detail(ref)

    latest_ref = image_ref(repository, "latest")
    if latest_ref not in plan.refs and image_exists(args.docker, latest_ref):
        detail(
            f"note: {latest_ref} exists locally but is not pushed, because weewx "
            f"{plan.version} is not the latest release on PyPI"
        )

    if args.dry_run:
        detail("dry run, not executing:")
        for ref in plan.refs:
            detail(f"{plan.docker} push {ref}")
        return 0

    push(plan)
    info(f"pushed weewx {plan.version} as {', '.join(plan.refs)}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run_push(args)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
