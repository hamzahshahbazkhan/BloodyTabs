#!/bin/sh
# Register the BloodyTabs native messaging host for Firefox and Zen Browser on Linux.
# Both Gecko browsers resolve user manifests from $HOME/.mozilla/native-messaging-hosts.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
HOST_BIN=${1:-"$REPO_DIR/bloodytabs-host"}
EXTENSION_ID="bloodytabs@bloodytabs.dev"
MANIFEST_DIR="${BLOODYTABS_FIREFOX_HOME:-$HOME}/.mozilla/native-messaging-hosts"
MANIFEST="$MANIFEST_DIR/com.bloodytabs.host.json"

if [ ! -f "$HOST_BIN" ]; then
    echo "error: native host binary not found: $HOST_BIN" >&2
    echo "build it first: blood build bloodytabs.host.main -o bloodytabs-host" >&2
    exit 1
fi
if [ ! -x "$HOST_BIN" ]; then
    echo "error: native host binary is not executable: $HOST_BIN" >&2
    exit 1
fi
HOST_DIR=$(CDPATH= cd -- "$(dirname -- "$HOST_BIN")" && pwd)
HOST_BIN="$HOST_DIR/$(basename -- "$HOST_BIN")"
mkdir -p "$MANIFEST_DIR"

cat > "$MANIFEST" <<JSON
{
  "name": "com.bloodytabs.host",
  "description": "BloodyTabs Native Messaging Host (Firefox/Zen)",
  "path": "$HOST_BIN",
  "type": "stdio",
  "allowed_extensions": [
    "$EXTENSION_ID"
  ]
}
JSON
chmod 0644 "$MANIFEST"
echo "Registered com.bloodytabs.host at $MANIFEST"
echo "Host binary: $HOST_BIN"
echo "Allowed extension: $EXTENSION_ID"
echo
echo "NOTE: the same manifest serves Firefox and Zen Browser profiles under HOME."
echo "The Firefox/Zen extension must be loaded as a temporary add-on for unsigned"
echo "development, or packaged as a signed XPI for permanent release installation."
