#!/bin/sh
# Validate BloodyTabs application/extension semantic versions and consistency.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)

EXPECTED_APP=""
EXPECTED_EXT=""
EXPECTED_TOOLCHAIN=""

usage() {
    echo "usage: $0 [--app X.Y.Z] [--extension X.Y.Z] [--toolchain X.Y.Z]"
}

while [ $# -gt 0 ]; do
    case "$1" in
        --app)
            [ $# -ge 2 ] || { usage >&2; exit 2; }
            EXPECTED_APP=$2
            shift 2
            ;;
        --extension)
            [ $# -ge 2 ] || { usage >&2; exit 2; }
            EXPECTED_EXT=$2
            shift 2
            ;;
        --toolchain)
            [ $# -ge 2 ] || { usage >&2; exit 2; }
            EXPECTED_TOOLCHAIN=$2
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "error: unknown argument: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

valid_semver() {
    printf '%s' "$1" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'
}

APP_VERSION=$(sed -n 's/^[[:space:]]*version: "\([^"]*\)".*/\1/p' "$ROOT/package.blood" | head -n 1)
MANIFEST_VERSION=$(sed -n 's/^[[:space:]]*"version": "\([^"]*\)".*/\1/p' "$ROOT/adapters/chromium/manifest.json" | head -n 1)
JS_VERSION=$(sed -n "s/^const EXTENSION_VERSION = '\\([^']*\\)';$/\\1/p" "$ROOT/adapters/chromium/background.js" | head -n 1)
FIREFOX_MANIFEST_VERSION=$(sed -n 's/^[[:space:]]*"version": "\([^"]*\)".*/\1/p' "$ROOT/adapters/firefox/manifest.json" | head -n 1)
FIREFOX_JS_VERSION=$(sed -n "s/^const EXTENSION_VERSION = '\([^']*\)';$/\\1/p" "$ROOT/adapters/firefox/background.js" | head -n 1)
TOOLCHAIN_VERSION=$(sed -n 's/^[[:space:]]*toolchain: "\([^"]*\)".*/\1/p' "$ROOT/package.blood" | head -n 1)

if ! python3 "$SCRIPT_DIR/validate-release-tag.py" "v$APP_VERSION" --package "$ROOT/package.blood" >/dev/null 2>&1; then
    echo "error: package.blood version is not strict release SemVer: '$APP_VERSION'" >&2
    exit 1
fi
if ! valid_semver "$MANIFEST_VERSION"; then
    echo "error: Chromium manifest version is not SemVer: '$MANIFEST_VERSION'" >&2
    exit 1
fi
if ! valid_semver "$TOOLCHAIN_VERSION"; then
    echo "error: package.blood toolchain pin is not SemVer: '$TOOLCHAIN_VERSION'" >&2
    exit 1
fi
if [ "$MANIFEST_VERSION" != "$JS_VERSION" ]; then
    echo "error: Chromium manifest ($MANIFEST_VERSION) != EXTENSION_VERSION ($JS_VERSION)" >&2
    exit 1
fi
if ! valid_semver "$FIREFOX_MANIFEST_VERSION"; then
    echo "error: Firefox/Zen manifest version is not SemVer: '$FIREFOX_MANIFEST_VERSION'" >&2
    exit 1
fi
if [ "$FIREFOX_MANIFEST_VERSION" != "$FIREFOX_JS_VERSION" ]; then
    echo "error: Firefox/Zen manifest ($FIREFOX_MANIFEST_VERSION) != EXTENSION_VERSION ($FIREFOX_JS_VERSION)" >&2
    exit 1
fi
if [ -n "$EXPECTED_APP" ] && [ "$APP_VERSION" != "$EXPECTED_APP" ]; then
    echo "error: expected app version $EXPECTED_APP, found $APP_VERSION" >&2
    exit 1
fi
if [ -n "$EXPECTED_EXT" ] && [ "$MANIFEST_VERSION" != "$EXPECTED_EXT" ]; then
    echo "error: expected extension version $EXPECTED_EXT, found $MANIFEST_VERSION" >&2
    exit 1
fi
if [ -n "$EXPECTED_TOOLCHAIN" ] && [ "$TOOLCHAIN_VERSION" != "$EXPECTED_TOOLCHAIN" ]; then
    echo "error: expected Blood toolchain $EXPECTED_TOOLCHAIN, found $TOOLCHAIN_VERSION" >&2
    exit 1
fi

echo "version check ok: application=$APP_VERSION chromium-extension=$MANIFEST_VERSION firefox-zen-extension=$FIREFOX_MANIFEST_VERSION toolchain=$TOOLCHAIN_VERSION"
