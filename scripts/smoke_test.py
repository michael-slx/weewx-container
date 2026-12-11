#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "packaging>=24",
#   "requests>=2.31",
# ]
# ///
"""Smoke test a WeeWX container image.

Each case in ``weewx_container.smoke.cases`` prepares a station data area
inside the image, starts the container with its own entrypoint and checks what
weewxd logs and writes:

``simulator``
    weewxd must archive simulator data and generate reports into the HTML
    volume.

``weatherlink-live``
    the `weewx-weatherlink-live driver
    <https://github.com/michael-slx/weewx-weatherlink-live>`_ and its
    ``requests`` dependency must install and load. There is no hardware in CI,
    so the driver is pointed at a closed port and weewxd is expected to stop
    with an I/O error.

Examples:

    uv run scripts/smoke_test.py --image ghcr.io/owner/weewx:5.6
    uv run scripts/smoke_test.py --image ghcr.io/owner/weewx --case simulator
    uv run scripts/smoke_test.py --image weewx --tag 5.6 --keep --verbose
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from weewx_container.console import info
from weewx_container.docker import DEFAULT_DOCKER
from weewx_container.errors import ScriptError
from weewx_container.images import DEFAULT_IMAGE
from weewx_container.smoke.cases import CASES, DEFAULT_DRIVER_VERSION
from weewx_container.smoke.options import DEFAULT_TIMEOUT, Options
from weewx_container.smoke.runner import resolve_image, run_smoke_tests


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-i",
        "--image",
        default=DEFAULT_IMAGE,
        help="image to test, with or without a tag (default: %(default)s)",
    )
    parser.add_argument("--tag", help="tag to test; overrides a tag given in --image")
    parser.add_argument(
        "-v",
        "--version",
        dest="weewx_version",
        help="WeeWX version that was built; its major.minor tag is used when no tag is given "
        "(default: the latest release on PyPI)",
    )
    parser.add_argument(
        "--case",
        dest="cases",
        action="append",
        choices=sorted(CASES),
        help="smoke test to run (repeatable; default: all of them)",
    )
    parser.add_argument(
        "--driver-version",
        default=DEFAULT_DRIVER_VERSION,
        help="release of the weewx-weatherlink-live driver to install (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="seconds to wait for each container (default: %(default)s)",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="keep the containers and temporary directories for inspection",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="print the station setup output"
    )
    parser.add_argument(
        "--docker", default=DEFAULT_DOCKER, help="docker binary (default: %(default)s)"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        options = Options(
            docker=args.docker,
            image=resolve_image(args.image, args.weewx_version, args.tag),
            driver_version=args.driver_version,
            timeout=args.timeout,
            keep=args.keep,
            verbose=args.verbose,
        )
        results = run_smoke_tests(options, args.cases)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130

    failures = [failure for result in results for failure in result.failures]
    if failures:
        print(f"SMOKE TEST FAILED ({len(failures)} problem(s))", file=sys.stderr)
        for failure in failures:
            print(f"    {failure}", file=sys.stderr)
        return 1
    info(f"smoke test passed for {options.image}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
