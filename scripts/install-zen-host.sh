#!/bin/sh
# Zen Browser uses the same Gecko native-messaging manifest directory as Firefox.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

case "${1:-}" in
  -h|--help)
    cat <<'EOF'
usage: install-zen-host.sh [--host PATH | PATH] [--check | --uninstall]

Zen Browser and Firefox share the same Gecko native-messaging host manifest
directory and manifest schema. This script delegates to
install-firefox-host.sh with identical actions and options.
EOF
    exit 0
    ;;
esac

exec "$SCRIPT_DIR/install-firefox-host.sh" "$@"
