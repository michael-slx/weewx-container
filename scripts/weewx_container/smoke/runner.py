"""Resolve the image to test and run the smoke test cases against it."""

from __future__ import annotations

from collections.abc import Sequence

from ..console import detail, info
from ..docker import image_exists
from ..errors import ScriptError
from ..images import image_ref, split_image_ref
from ..pypi import fetch_releases, resolve_version
from .cases import CASES
from .checks import CaseResult
from .options import Options


def resolve_image(
    image: str, version_spec: str | None = None, tag: str | None = None
) -> str:
    """Return the image reference to test.

    A tag in ``tag`` or in ``image`` wins. Otherwise the major.minor tag of the
    given WeeWX version (default: the latest release on PyPI) is used, which is
    what :mod:`weewx_container.build` produces.
    """
    repository, ref_tag = split_image_ref(image)
    tag = tag or ref_tag
    if tag is None:
        release = resolve_version(version_spec, fetch_releases())
        if release.is_prerelease:
            raise ScriptError(
                f"weewx {release.version} is a pre-release and has no major.minor tag; pass --tag"
            )
        tag = f"{release.version.major}.{release.version.minor}"
    return image_ref(repository, tag)


def run_smoke_tests(
    options: Options, cases: Sequence[str] | None = None
) -> list[CaseResult]:
    """Run the named cases (default: all of them) and return their results."""
    if not image_exists(options.docker, options.image):
        raise ScriptError(
            f"image {options.image} does not exist locally; build it with scripts/build.py first"
        )

    results = []
    for name in cases or list(CASES):
        case = CASES[name]
        info(f"smoke test '{case.name}' against {options.image}")
        detail(case.description)
        result = CaseResult(case.name)
        case.run(options, result)
        results.append(result)
    return results
