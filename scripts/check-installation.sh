#!/bin/sh
# Diagnose BloodyTabs Linux native-host registration and optional browser presence.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

usage() {
  cat <<'EOF'
usage: check-installation.sh [--chromium] [--firefox] [--zen] [--all]

Validate existing BloodyTabs native-messaging host manifests without modifying
anything. With no selection, all registrations are checked:
  --chromium   Check the Chromium manifest under the configured profile path
  --firefox    Check the shared Firefox/Zen Gecko manifest
  --zen        Check the shared Zen/Firefox Gecko manifest
  --all        Check Chromium and the shared Gecko manifest
  -h, --help   Show this help

Exit status is 0 only when every selected registration is valid. Missing or
invalid manifests, non-executable host paths, and unrecognized files are
reported with actionable errors. Browser executable presence is informational:
the host installer registers only the native-messaging manifest and does not
require a browser binary at install time.

This script reads manifest fields and host paths; it does not inspect browser
profiles, cookies, or tab data.
EOF
}

SELECT_CHROMIUM=0
SELECT_FIREFOX=0
SELECT_ZEN=0
SELECT_ALL=0
SELECT_ANY=0

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --chromium)
      SELECT_CHROMIUM=1
      SELECT_ANY=1
      shift
      ;;
    --firefox)
      SELECT_FIREFOX=1
      SELECT_ANY=1
      shift
      ;;
    --zen)
      SELECT_ZEN=1
      SELECT_ANY=1
      shift
      ;;
    --all)
      SELECT_ALL=1
      SELECT_ANY=1
      shift
      ;;
    *)
      printf 'error: unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [ "$SELECT_ANY" -eq 0 ] || [ "$SELECT_ALL" -eq 1 ]; then
  SELECT_CHROMIUM=1
  SELECT_FIREFOX=1
  SELECT_ZEN=1
fi

report_browser() {
  BT_LABEL=$1
  BT_OVERRIDE=$2
  shift 2
  if [ -n "$BT_OVERRIDE" ]; then
    if [ -f "$BT_OVERRIDE" ] && [ -x "$BT_OVERRIDE" ]; then
      printf 'info: %s executable: %s\n' "$BT_LABEL" "$BT_OVERRIDE"
    else
      printf 'info: %s executable not found or not executable: %s\n' "$BT_LABEL" "$BT_OVERRIDE"
    fi
    return 0
  fi
  for BT_CANDIDATE in "$@"; do
    if BT_FOUND=$(command -v "$BT_CANDIDATE" 2>/dev/null); then
      printf 'info: %s executable: %s\n' "$BT_LABEL" "$BT_FOUND"
      return 0
    fi
  done
  printf 'info: %s executable not found on PATH (host registration does not require it; verify your browser installation separately)\n' "$BT_LABEL"
  return 0
}

FAILED=0
CHECKED=0

if [ "$SELECT_CHROMIUM" -eq 1 ]; then
  printf '== Chromium native-host registration ==\n'
  CHECKED=$((CHECKED + 1))
  if "$SCRIPT_DIR/install-chromium-host.sh" --check; then
    :
  else
    FAILED=$((FAILED + 1))
  fi
  report_browser "Chromium" "${CHROMIUM_BIN:-}" chromium chromium-browser google-chrome google-chrome-stable
fi

if [ "$SELECT_FIREFOX" -eq 1 ] || [ "$SELECT_ZEN" -eq 1 ]; then
  if [ "$SELECT_FIREFOX" -eq 1 ] && [ "$SELECT_ZEN" -eq 1 ]; then
    BT_GECKO_LABEL="Firefox/Zen (shared Gecko manifest)"
  elif [ "$SELECT_FIREFOX" -eq 1 ]; then
    BT_GECKO_LABEL="Firefox"
  else
    BT_GECKO_LABEL="Zen Browser"
  fi
  printf '== %s native-host registration ==\n' "$BT_GECKO_LABEL"
  CHECKED=$((CHECKED + 1))
  if "$SCRIPT_DIR/install-firefox-host.sh" --check; then
    :
  else
    FAILED=$((FAILED + 1))
  fi
  if [ "$SELECT_FIREFOX" -eq 1 ]; then
    report_browser "Firefox" "${FIREFOX_BIN:-}" firefox
  fi
  if [ "$SELECT_ZEN" -eq 1 ]; then
    report_browser "Zen Browser" "${ZEN_BIN:-}" zen-browser zen
  fi
fi

if [ "$CHECKED" -eq 0 ]; then
  printf 'error: no registration selected\n' >&2
  exit 2
fi

if [ "$FAILED" -ne 0 ]; then
  printf '\ninstallation check failed: %s of %s registration check(s) need attention\n' "$FAILED" "$CHECKED" >&2
  printf 'Run the matching scripts/install-*-host.sh after building bloodytabs-host, and see docs/TROUBLESHOOTING.md.\n' >&2
  exit 1
fi

printf '\ninstallation check ok: %s registration check(s) valid\n' "$CHECKED"
