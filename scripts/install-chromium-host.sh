#!/bin/sh
# Safely register the BloodyTabs native messaging host for Chromium on Linux.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
. "$SCRIPT_DIR/lib/host-install-common.sh"

EXTENSION_ID="hbifdeolpkkkidgfmiolfhppbjnjjbeb"
EXTENSION_VERSION=$(sed -n 's/^[[:space:]]*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$REPO_DIR/adapters/chromium/manifest.json" | head -n 1)

usage() {
  cat <<'EOF'
usage: install-chromium-host.sh [--host PATH | PATH] [--check | --uninstall]

Safely register, check, or remove the BloodyTabs native messaging host
manifest for Chromium on Linux. The manifest path is:
  ${BLOODYTABS_CHROMIUM_PROFILE:-${XDG_CONFIG_HOME:-$HOME/.config}/chromium}/NativeMessagingHosts/com.bloodytabs.host.json

Options:
  --host PATH   Path to the executable bloodytabs-host binary
                (default: <repo>/bloodytabs-host)
  --check       Validate the existing manifest and registered host executable
  --uninstall   Remove only a recognized BloodyTabs manifest; leave other data
  -h, --help    Show this help

Re-running the installer is idempotent and upgrades a recognized BloodyTabs
manifest atomically. Existing unrelated files and symlinks are never overwritten.
The script updates only the native-host manifest; reload the unpacked Chromium
extension separately after extension changes.
EOF
}

ACTION="install"
ACTION_SET=0
HOST_ARG=""
HOST_SET=0

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --uninstall)
      if [ "$ACTION_SET" -eq 1 ]; then
        printf 'error: specify only one of --uninstall or --check\n' >&2
        exit 2
      fi
      ACTION="uninstall"
      ACTION_SET=1
      shift
      ;;
    --check|--status)
      if [ "$ACTION_SET" -eq 1 ]; then
        printf 'error: specify only one of --uninstall or --check\n' >&2
        exit 2
      fi
      ACTION="check"
      ACTION_SET=1
      shift
      ;;
    --host)
      if [ $# -lt 2 ]; then
        printf 'error: --host requires a path argument\n' >&2
        usage >&2
        exit 2
      fi
      if [ "$HOST_SET" -eq 1 ]; then
        printf 'error: native host path was specified more than once\n' >&2
        exit 2
      fi
      HOST_ARG=$2
      HOST_SET=1
      shift 2
      ;;
    --host=*)
      if [ "$HOST_SET" -eq 1 ]; then
        printf 'error: native host path was specified more than once\n' >&2
        exit 2
      fi
      HOST_ARG=${1#--host=}
      HOST_SET=1
      shift
      ;;
    --)
      shift
      while [ $# -gt 0 ]; do
        if [ "$HOST_SET" -eq 1 ]; then
          printf 'error: unexpected extra argument: %s\n' "$1" >&2
          exit 2
        fi
        HOST_ARG=$1
        HOST_SET=1
        shift
      done
      ;;
    -*)
      printf 'error: unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [ "$HOST_SET" -eq 1 ]; then
        printf 'error: unexpected extra argument: %s\n' "$1" >&2
        exit 2
      fi
      HOST_ARG=$1
      HOST_SET=1
      shift
      ;;
  esac
done

if [ -z "$EXTENSION_VERSION" ]; then
  bt_die "cannot read Chromium extension version from adapters/chromium/manifest.json"
fi

if [ -n "${BLOODTABS_CHROMIUM_PROFILE:-}" ]; then
  CHROMIUM_PROFILE=$BLOODTABS_CHROMIUM_PROFILE
else
  if [ -z "${HOME:-}" ]; then
    bt_die "HOME is not set; set HOME or BLOODYTABS_CHROMIUM_PROFILE"
  fi
  CHROMIUM_PROFILE="${XDG_CONFIG_HOME:-$HOME/.config}/chromium"
fi
case "$CHROMIUM_PROFILE" in
  /*)
    ;;
  *)
    CHROMIUM_PROFILE="$(pwd -P)/$CHROMIUM_PROFILE"
    ;;
esac
MANIFEST="$CHROMIUM_PROFILE/NativeMessagingHosts/com.bloodytabs.host.json"

if [ "$ACTION" = "uninstall" ]; then
  if [ "$HOST_SET" -eq 1 ]; then
    bt_die "--uninstall does not take a host binary path"
  fi
  bt_uninstall_manifest "$MANIFEST" chromium || exit 1
  exit 0
fi

if [ "$ACTION" = "check" ]; then
  bt_check_manifest "$MANIFEST" chromium || exit 1
  exit 0
fi

if [ -z "$HOST_ARG" ]; then
  HOST_ARG="$REPO_DIR/bloodytabs-host"
fi
HOST_BIN=$(bt_resolve_host_path "$HOST_ARG") || exit 1
bt_assert_manifest_install_target "$MANIFEST" chromium || exit 1

BT_MANIFEST_TMP=""
cleanup_tmp() {
  if [ -n "${BT_MANIFEST_TMP:-}" ]; then
    rm -f -- "$BT_MANIFEST_TMP"
  fi
}
trap cleanup_tmp 0 1 2 3 15

bt_prepare_manifest_temp "$MANIFEST" || exit 1
ESCAPED_HOST_BIN=$(bt_json_escape "$HOST_BIN") || exit 1
cat > "$BT_MANIFEST_TMP" <<EOF
{
  "name": "com.bloodytabs.host",
  "description": "BloodyTabs Native Messaging Host",
  "path": "$ESCAPED_HOST_BIN",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://$EXTENSION_ID/"
  ]
}
EOF
bt_commit_manifest "$MANIFEST" "$BT_MANIFEST_TMP" || exit 1

if [ "$BT_MANIFEST_RESULT" = "unchanged" ]; then
  printf 'BloodyTabs native host registration already up to date: %s\n' "$MANIFEST"
else
  printf 'Registered BloodyTabs native host at %s\n' "$MANIFEST"
fi
printf 'Host binary: %s\n' "$HOST_BIN"
printf 'Allowed origin: chrome-extension://%s/\n' "$EXTENSION_ID"
printf '\n'
printf 'NOTE: this updates only the native-host manifest; it does NOT reload the\n'
printf 'unpacked Chromium extension. After extension changes open chrome://extensions,\n'
printf 'click Reload on BloodyTabs Chromium Adapter, and verify version %s and the\n' "$EXTENSION_VERSION"
printf 'required permissions (including tabGroups and sessions).\n'
