# AGENTS.md

Container images for WeeWX, published to `ghcr.io/michael-slx/weewx-container`. WeeWX itself is not in this
repo: the image installs it from PyPI at build time through the `WEEWX_VERSION` build argument.

## Layout

- `Dockerfile`, `entrypoint.sh` — the image: Alpine, WeeWX in `/weewx/venv`, runs as user `weewx` (uid/gid 1000),
  no web server, no syslog.
- `scripts/*.py` — release tooling. `scripts/weewx_container/` is the package they import.
- `.github/workflows/container.yml` — the only CI, and the release process.
- `README.md` — the user-facing contract (tags, paths, log lines, setup steps). Update it whenever
  `Dockerfile`, `entrypoint.sh` or the tag rules change.

## Commands

There is no `pyproject.toml`, no lockfile and no test suite. Each `scripts/*.py` carries PEP 723 metadata
(`packaging`, `requests`, Python >= 3.11), so run them with uv, from any directory:

```bash
uv run scripts/plan.py --version 5.6 --github-output "$GITHUB_OUTPUT"   # resolve version + tags only
uv run scripts/build.py --image ghcr.io/michael-slx/weewx-container --version 5.6.0
uv run scripts/smoke_test.py --image ghcr.io/michael-slx/weewx-container --version 5.6.0
uv run scripts/push.py --image ghcr.io/michael-slx/weewx-container --tag 5.6.0-amd64
uv run scripts/manifest.py --image ghcr.io/michael-slx/weewx-container --version 5.6.0
```

- `build.py --list` shows the releases on PyPI, `--dry-run` prints the `docker build` command.
- `smoke_test.py --case simulator` or `--case weatherlink-live` runs one case; `--keep` leaves the container and
  its temporary directories for inspection, `--verbose` prints the station setup output.
- `plan.py`, `build.py` and `manifest.py` always query PyPI; `push.py --tag` and `smoke_test.py` with an explicit
  tag (`--tag`, or a tag in `--image`) do not. Keep network access in mind when running them.
- `scripts/weewx_container/build.py` derives the build context from its own location, so the scripts work from any
  working directory.

## Verification

Build, then smoke test: `smoke_test.py` refuses to run when the image is missing locally, and without a tag it
picks the `major.minor` tag that `build.py` applied. Both need a running Docker daemon; the `weatherlink-live` case
additionally needs PyPI (the entrypoint installs its `requirements.txt`) and a GitHub release download.

The smoke tests bind-mount temporary host directories and `chmod 0o777` them, because the container writes as uid
1000. A failing case prints the last 60 container log lines and the station setup output.

No lint or type-check configuration is committed. `ruff check scripts` and `ruff format --check scripts` pass with
default settings; `ty check` is not usable as a gate because it cannot resolve `packaging` and `requests`, which
exist only in uv's ephemeral environment.

## Tag rules

`scripts/weewx_container/images.py` is the single source for build, push and manifest:

- a stable release gets `<major>`, `<major>.<minor>`, and `latest` only while it is the newest stable release on PyPI
- pre-releases get no rolling tag; they need `--allow-prerelease` and `--extra-tag`
- per-architecture images use `<version>-<arch>` (`arch_tag`), which `manifest.py` joins into the multi-arch tags
- `pypi.py` resolves `5` or `5.6` to the newest stable release of that line, and prefers a literal version match over
  PEP 440 equality

## CI

Weekly cron plus `workflow_dispatch` with an optional `version` input. `plan` resolves the version once, `build`
builds and smoke tests `linux/amd64` on `ubuntu-latest` and `linux/arm64` on `ubuntu-24.04-arm`, `manifest`
publishes. Only the default branch logs in, pushes or publishes; a manual run from another branch builds and tests
but publishes nothing. Actions are pinned by commit SHA.

## Gotchas

- The `Dockerfile` uses heredocs (`RUN <<SHELL`) and `--mount=type=cache`, so it needs BuildKit. The legacy builder
  fails with `the --mount option requires BuildKit`.
- The `Dockerfile` is a multi-stage build. The builder stage compiles the C extensions of WeeWX's dependencies
  against the image's Python (needed because Alpine's musl libc cannot use the prebuilt manylinux wheels, and because
  some extensions have no wheel for the current Python). In particular Cheetah must be built from source with
  `--no-binary CT3` so its C `_namemapper` extension is compiled; a cached pure-Python wheel would silently skip it
  and WeeWX would emit `You don't have the C version of NameMapper installed!` at every report. The build stage needs
  `build-base` and `python3-dev`; the runtime stage copies the ready-made venv and does not ship them.
- Line endings must stay LF. `.gitattributes` (`* text=auto eol=lf`) normalizes on commit, but `docker build` copies
  the working tree, so a CRLF `entrypoint.sh` breaks the image before it is ever committed: the container dies with
  `env: can't execute 'sh\r'`. Check with `git ls-files --eol entrypoint.sh` (want `w/lf`). For the same reason
  `scripts/weewx_container/process.py` pipes stdin into `sh -s` as bytes rather than text.
- `entrypoint.sh` and the `WEEWX_*` environment variables are a contract with the smoke tests and the README:
  `scripts/weewx_container/smoke/station.py` hardcodes `/weewx/data`, `/weewx/data/weewx.conf` and
  `/weewx/public_html`, and `smoke/cases/weatherlink_live.py` matches the entrypoint's
  `Installing requirements from` line. Changing them means updating the checks and the README.
- With no arguments the entrypoint runs `weewxd --config "$WEEWX_CONFIG" --exit`; any arguments are executed instead,
  after installing dependencies: it runs `pip lock -r "$WEEWX_REQUIREMENTS" -o "$WEEWX_PYLOCK"` if no lock file
  exists, then `pip install -r "$WEEWX_PYLOCK"`. The lock file lives in the base directory
  (`WEEWX_PYLOCK=$WEEWX_BASE_DIR/pylock.toml`), not the data volume. `docker exec` bypasses the entrypoint, so use
  `/weewx/venv/bin/weectl` there.
- A station created by `weectl station create` logs to syslog, which the image lacks. The README's
  `[Logging] [[root]] handlers = console,` section (trailing comma required) is what makes `docker logs` work; the
  smoke cases patch `weewx.conf` with `configobj` instead.
- The devcontainer installs Docker-in-Docker and shellcheck, but not uv.
