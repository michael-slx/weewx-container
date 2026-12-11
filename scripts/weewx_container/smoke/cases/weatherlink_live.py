"""Smoke test: the WeatherLink Live driver and its ``requests`` dependency.

There is no hardware in CI, so weewxd is expected to load and initialise the
driver and then stop with an I/O error once it fails to reach the configured
host. Anything that fails earlier, such as a missing module or a driver that
cannot be loaded, fails the test.
"""

from __future__ import annotations

import re

from ...errors import ScriptError
from ..case import Case
from ..checks import CaseResult, Check, apply_checks
from ..container import ContainerRun
from ..options import Options
from ..station import COMMON_SETTINGS, CREATE_STATION, LOGGING_SETTINGS, patch_config

# The driver is not published on PyPI; it is installed from its GitHub release
# tarball with `weectl extension install`. This release declares WeeWX 5.2 or
# later, so an older WeeWX needs an older driver.
DRIVER_PROJECT = "michael-slx/weewx-weatherlink-live"
DEFAULT_DRIVER_VERSION = "1.1.8"
DRIVER_VERSION_PATTERN = re.compile(r"\d+(?:\.\d+)+")
DRIVER_URL = "https://github.com/{project}/releases/download/v{version}/weewx-weatherlink-live-v{version}.tar.xz"

# Nothing listens on port 80 inside the container, so the driver fails fast
# instead of waiting for hardware that is not there.
UNREACHABLE_HOST = "127.0.0.1"

DRIVER_SETTINGS = f"""\
# Switch the station over to the WeatherLink Live driver.
config['Station']['station_type'] = 'WeatherLinkLive'
config['WeatherLinkLive']['host'] = '{UNREACHABLE_HOST}'
"""

REQUIRED = [
    Check("the entrypoint installed requirements.txt", r"Installing requirements from"),
    Check(
        "requests was installed",
        r"Successfully installed[^\n]*\brequests\b|Requirement already satisfied: requests",
    ),
    Check(
        "the WeatherLink Live driver was loaded",
        r"Loading station type WeatherLinkLive \(user\.weatherlink_live\)",
    ),
    Check(
        "the driver initialised, so its imports resolved",
        r"Initializing driver: WeatherLinkLive",
    ),
    Check("weewxd entered the main loop", r"Starting main packet loop"),
    Check("weewxd reported the expected I/O error", r"Caught WeeWxIOError"),
    Check(
        "the error was the unreachable device",
        r"Connection refused|Failed to establish a new connection|Max retries exceeded|"
        r"Name or service not known|Temporary failure in name resolution|No route to host",
    ),
]

FORBIDDEN = [
    Check("missing Python module", r"ModuleNotFoundError|No module named"),
    Check("import error", r"ImportError"),
    Check("driver load failure", r"Unable to load driver"),
    Check("failure to load user extensions", r"Cannot load user extensions"),
    Check(
        "logging or configuration setup failure",
        r"Unable to set up logger|Error parsing config file",
    ),
]


def setup_script(driver_version: str) -> str:
    """Return the shell script that installs the driver and configures it."""
    if not DRIVER_VERSION_PATTERN.fullmatch(driver_version):
        raise ScriptError(
            f"--driver-version must be a release version such as {DEFAULT_DRIVER_VERSION}"
        )

    url = DRIVER_URL.format(project=DRIVER_PROJECT, version=driver_version)
    return "\n".join(
        [
            CREATE_STATION,
            # Patch the logging first: `weectl extension install` reads the
            # configuration and would otherwise fail to log without syslog.
            patch_config(LOGGING_SETTINGS),
            f'weectl extension install "{url}" --config "$WEEWX_CONFIG" --yes',
            patch_config(LOGGING_SETTINGS, COMMON_SETTINGS, DRIVER_SETTINGS),
            # The driver needs `requests`; the entrypoint installs this at start-up.
            "printf 'requests\\n' > \"$WEEWX_REQUIREMENTS\"",
        ]
    )


def run(options: Options, result: CaseResult) -> None:
    container = ContainerRun(options, "weatherlink-live")
    try:
        container.setup(setup_script(options.driver_version))
        container.start()

        container.wait_until(
            lambda logs, running: (
                all(check.matches(logs) for check in REQUIRED) and not running
            )
        )

        logs = container.logs()
        apply_checks(result, logs, REQUIRED, FORBIDDEN)
        result.check(
            container.state() != "running", "weewxd exited instead of retrying forever"
        )
    except ScriptError as exc:
        result.check(False, "the station could be prepared and started", str(exc))
    finally:
        if result.failures:
            container.dump()
        container.stop()


CASE = Case(
    name="weatherlink-live",
    description="the WeatherLink Live driver and its requests dependency install and load",
    run=run,
)
