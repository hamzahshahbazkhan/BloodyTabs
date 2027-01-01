#!/bin/sh
# Unified user-local Linux installer for checkout and extracted release bundles.
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ACTION=install
CHROMIUM=0
FIREFOX=0
ZEN=0
PREFIX=""
DRY_RUN=0
HOST="$ROOT_DIR/bloodytabs-host"

usage() {
  cat <<'EOF'
usage: ./install.sh --chromium|--firefox|--zen [browser ...] [options]

Register/check/remove BloodyTabs' native messaging host for selected Linux
browsers. Chromium uses its selected user profile; Firefox and Zen share the
user's Gecko manifest. Extensions are loaded separately (see README.md).

Browser selection (required):
  --chromium       Chromium or Chrome
  --firefox        Firefox
  --zen            Zen Browser (shares Firefox's Gecko manifest)
  --all            Chromium, Firefox and Zen

Actions:
  --check          Validate registrations without modifying them
  --uninstall      Remove recognized BloodyTabs registrations only
  --dry-run        Print install commands without building or writing files

Options:
  --prefix DIR     Use DIR as HOME and XDG_CONFIG_HOME for isolated installs
  --host PATH      Executable host binary (default: <bundle>/bloodytabs-host)
  -h, --help       Show this help

From a source checkout, install builds missing application/host binaries.
An extracted release bundle already contains them. Existing unrelated files
and symlinks are never overwritten or removed.
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --chromium) CHROMIUM=1; shift ;;
    --firefox) FIREFOX=1; shift ;;
    --zen) ZEN=1; shift ;;
    --all) CHROMIUM=1; FIREFOX=1; ZEN=1; shift ;;
    --check) ACTION=check; shift ;;
    --uninstall) ACTION=uninstall; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --prefix)
      [ $# -ge 2 ] || { printf 'error: --prefix requires a directory\n' >&2; exit 2; }
      PREFIX=$2; shift 2 ;;
    --prefix=*) PREFIX=${1#--prefix=}; shift ;;
    --host)
      [ $# -ge 2 ] || { printf 'error: --host requires a path\n' >&2; exit 2; }
      HOST=$2; shift 2 ;;
    --host=*) HOST=${1#--host=}; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'error: unknown argument: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ "$CHROMIUM$FIREFOX$ZEN" = "000" ]; then
  printf 'error: choose at least one browser (--chromium, --firefox, --zen, --all)\n' >&2
  exit 2
fi
if [ "$ACTION" != install ] && [ "$DRY_RUN" -eq 1 ]; then
  printf 'error: --dry-run applies only to installation\n' >&2
  exit 2
fi

if [ -n "$PREFIX" ]; then
  if [ "$DRY_RUN" -eq 0 ]; then
    PREFIX=$(mkdir -p -- "$PREFIX" && CDPATH= cd -- "$PREFIX" && pwd -P)
  else
    case "$PREFIX" in
      /*) ;;
      *) PREFIX="$(pwd -P)/$PREFIX" ;;
    esac
  fi
  HOME=$PREFIX
  XDG_CONFIG_HOME=$PREFIX/.config
  export HOME XDG_CONFIG_HOME
  unset BLOODYTABS_CHROMIUM_PROFILE BLOODYTABS_FIREFOX_HOME
  printf 'Using isolated install prefix: %s\n' "$PREFIX"
fi

run() {
  LABEL=$1
  shift
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '  %s' "$LABEL"
    for arg do printf ' %s' "$arg"; done
    printf '\n'
  else
    "$@"
  fi
}

if [ "$ACTION" = install ]; then
  if [ "$HOST" != "$ROOT_DIR/bloodytabs-host" ] && [ ! -x "$HOST" ] && [ "$DRY_RUN" -eq 0 ]; then
    printf 'error: host binary missing or not executable: %s\n' "$HOST" >&2
    exit 1
  fi
  if { [ ! -x "$HOST" ] || [ ! -x "$ROOT_DIR/bloodytabs" ]; } && [ -f "$ROOT_DIR/package.blood" ]; then
    if [ ! -f "$ROOT_DIR/package.blood" ] || ! command -v blood >/dev/null 2>&1; then
      printf 'error: application or host binary missing and Blood is unavailable\n' >&2
      printf 'Install Blood, then run: blood build && blood build bloodytabs.host.main -o bloodytabs-host\n' >&2
      exit 1
    fi
    if [ ! -x "$ROOT_DIR/bloodytabs" ]; then
      if [ "$DRY_RUN" -eq 1 ]; then
        printf '  (cd %s && blood build)\n' "$ROOT_DIR"
      else
        (cd "$ROOT_DIR" && blood build)
      fi
    fi
    if [ ! -x "$HOST" ]; then
      if [ "$DRY_RUN" -eq 1 ]; then
        printf '  (cd %s && blood build bloodytabs.host.main -o bloodytabs-host)\n' "$ROOT_DIR"
      else
        (cd "$ROOT_DIR" && blood build bloodytabs.host.main -o bloodytabs-host)
      fi
    fi
  elif [ ! -x "$HOST" ] && [ "$DRY_RUN" -eq 0 ]; then
    printf 'error: host binary missing: %s\n' "$HOST" >&2
    exit 1
  fi
fi

if [ "$CHROMIUM" -eq 1 ]; then
  case "$ACTION" in
    install) run "$ROOT_DIR/scripts/install-chromium-host.sh" "$ROOT_DIR/scripts/install-chromium-host.sh" --host "$HOST" ;;
    check) run "$ROOT_DIR/scripts/install-chromium-host.sh" "$ROOT_DIR/scripts/install-chromium-host.sh" --check ;;
    uninstall) run "$ROOT_DIR/scripts/install-chromium-host.sh" "$ROOT_DIR/scripts/install-chromium-host.sh" --uninstall ;;
  esac
fi
if [ "$FIREFOX" -eq 1 ] || [ "$ZEN" -eq 1 ]; then
  case "$ACTION" in
    install) run "$ROOT_DIR/scripts/install-firefox-host.sh" "$ROOT_DIR/scripts/install-firefox-host.sh" --host "$HOST" ;;
    check) run "$ROOT_DIR/scripts/install-firefox-host.sh" "$ROOT_DIR/scripts/install-firefox-host.sh" --check ;;
    uninstall) run "$ROOT_DIR/scripts/install-firefox-host.sh" "$ROOT_DIR/scripts/install-firefox-host.sh" --uninstall ;;
  esac
fi

if [ "$ACTION" = install ]; then
  printf '\nNext: load the matching extension from adapters/chromium or adapters/firefox.\n'
  printf 'For Chromium open chrome://extensions and enable Developer mode.\n'
  printf 'For Firefox use about:debugging to load the temporary add-on; permanent\n'
  printf 'Firefox installation requires a signed XPI. Then run ./install.sh --check with\n'
  printf 'the same browser selection.\n'
fi
