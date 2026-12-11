"""Preparing a station data area inside the container.

The snippets are shell scripts piped into ``sh`` in a throw-away container.
They build the station with the WeeWX version that is in the image, so the
configuration always matches what was built.
"""

from __future__ import annotations

# Paths inside the image, as set by the Dockerfile.
DATA_DIR = "/weewx/data"
HTML_DIR = "/weewx/public_html"
CONFIG_PATH = "/weewx/data/weewx.conf"

CREATE_STATION = """\
set -eu

# Start from a stock station data area: configuration, skins and user directory.
weectl station create "$WEEWX_DATA_DIR" --no-prompt \\
    --driver weewx.drivers.simulator \\
    --location "WeeWX container smoke test" \\
    --altitude 0,meter \\
    --units metric
"""

LOGGING_SETTINGS = """\
# weewxd logs to syslog by default, and there is no syslog daemon in the container.
config['Logging'] = {'root': {'handlers': ['console']}}
"""

COMMON_SETTINGS = """\
# Archive every minute instead of every five, so the test does not take minutes.
config['StdArchive']['archive_interval'] = '60'
config['StdArchive']['record_generation'] = 'software'

# Generate the reports into the HTML volume declared by the image.
config['StdReport']['HTML_ROOT'] = '/weewx/public_html'

# Drop the packet printer; it logs every LOOP packet and drowns the output.
config['Engine']['Services']['report_services'] = 'weewx.engine.StdReport'
"""


def patch_config(*settings: str) -> str:
    """Return a shell snippet that rewrites weewx.conf with configobj."""
    body = "\n".join(setting.strip("\n") for setting in settings)
    return (
        "python - <<'PY'\n"
        "from configobj import ConfigObj\n"
        "\n"
        f"config = ConfigObj({CONFIG_PATH!r})\n"
        "\n"
        f"{body}\n"
        "\n"
        "config.write()\n"
        "PY\n"
    )
