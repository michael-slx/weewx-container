#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "packaging>=24",
#   "requests>=2.31",
# ]
# ///
"""Resolve the WeeWX version to build and the tags that follow it.

CI runs this once per workflow run and hands the resolved version to every job,
so that all architectures are built from the same release even when PyPI
publishes a newer one while the run is in progress.

With ``--github-output`` the version is appended to the given file as
``version=<version>``, the format GitHub Actions reads step outputs from.

Examples:

    uv run scripts/plan.py
    uv run scripts/plan.py --version 5.5
    uv run scripts/plan.py --github-output "$GITHUB_OUTPUT"
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from weewx_container.console import detail, info, warn
from weewx_container.errors import ScriptError
from weewx_container.images import release_tags
from weewx_container.pypi import fetch_releases, resolve_version


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-v",
        "--version",
        dest="weewx_version",
        help="WeeWX version to build, e.g. 5.6.0, or a line such as 5.6 "
        "(default: the latest release on PyPI)",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        metavar="FILE",
        help="append the resolved version to FILE, e.g. $GITHUB_OUTPUT",
    )
    return parser.parse_args(argv)


def run_plan(args: argparse.Namespace) -> int:
    releases = fetch_releases()
    # An empty --version is what a workflow input that was left blank passes,
    # and means the same as leaving the option out.
    release = resolve_version(args.weewx_version or None, releases)
    if release.yanked:
        warn(f"weewx {release.version} is yanked on PyPI")
    tags = release_tags(release, releases, action="build")

    info(f"weewx {release.version}")
    for tag in tags:
        detail(tag)

    if args.github_output:
        with args.github_output.open("a", encoding="utf-8", newline="\n") as output:
            print(f"version={release.version}", file=output)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run_plan(args)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
