"""Tooling for building, smoke testing and pushing the WeeWX container image.

The entry points are the uv scripts next to this package::

    uv run scripts/plan.py
    uv run scripts/build.py
    uv run scripts/smoke_test.py
    uv run scripts/push.py
    uv run scripts/manifest.py

The modules below them each own one concern: talking to PyPI (``pypi``),
deriving image references and tags (``images``), the Docker CLI (``docker``,
``process``), the build, push and manifest plans (``build``, ``push``,
``manifest``) and the smoke tests (``smoke``).
"""

from .errors import ScriptError

__all__ = ["ScriptError"]
