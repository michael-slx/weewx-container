#!/usr/bin/env sh
set -e

# shellcheck disable=SC1091
. "$WEEWX_VENV_DIR"/bin/activate

if [ -f "$WEEWX_REQUIREMENTS" ]; then
    echo "Installing requirements from $WEEWX_REQUIREMENTS"
    pip install -r "$WEEWX_REQUIREMENTS"
else
    echo "No requirements file found at $WEEWX_REQUIREMENTS"
fi

if [ $# -gt 0 ]; then
    # If there are any arguments, run them as a command
    exec "$@"
else
    # Otherwise, run weewx
    exec weewxd --config "$WEEWX_CONFIG" --exit
fi
