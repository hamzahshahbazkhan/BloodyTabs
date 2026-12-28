#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
HOST_BIN=${1:-"$REPO_DIR/bloodytabs-host"}
EXTENSION_ID="hbifdeolpkkkidgfmiolfhppbjnjjbeb"
EXTENSION_VERSION=$(sed -n 's/.*"version": "\([^"]*\)".*/\1/p' "$REPO_DIR/adapters/chromium/manifest.json" | head -n 1)
PROFILE_DIR=${BLOODYTABS_CHROMIUM_PROFILE:-"${XDG_CONFIG_HOME:-$HOME/.config}/chromium"}
MANIFEST_DIR="$PROFILE_DIR/NativeMessagingHosts"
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

cat > "$MANIFEST" <<EOF
{
  "name": "com.bloodytabs.host",
  "description": "BloodyTabs Native Messaging Host",
  "path": "$HOST_BIN",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://$EXTENSION_ID/"
  ]
}
EOF
chmod 0644 "$MANIFEST"
echo "Registered com.bloodytabs.host at $MANIFEST"
echo "Host binary: $HOST_BIN"
echo "Allowed origin: chrome-extension://$EXTENSION_ID/"
echo
echo "NOTE: this updates only the native-host manifest; it does NOT reload the"
echo "unpacked Chromium extension. After extension changes open chrome://extensions,"
echo "click Reload on BloodyTabs Chromium Adapter, and verify version $EXTENSION_VERSION and the"
echo "sessions permission."
