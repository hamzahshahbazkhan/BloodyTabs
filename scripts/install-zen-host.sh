#!/bin/sh
# Zen Browser uses the same Gecko native-messaging manifest directory as Firefox.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$SCRIPT_DIR/install-firefox-host.sh" "$@"
