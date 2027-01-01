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
APP="$ROOT_DIR/bloodytabs"
BIN_DIR="${HOME:-}/.local/bin"
DATA_DIR="${HOME:-}/.local/share/bloodytabs"
STATE_FILE="$DATA_DIR/installed.sha256"
BTB_OWNED=0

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
An extracted release bundle already contains them. The app, host, and a stable
`bloodytabs-install` command are installed under ~/.local; native-host manifests
point to the persistent host. A `btb` symlink to `bloodytabs` is created in the
same bin directory when that name is free. Existing files or symlinks named
`btb` are preserved. The installer does not edit shell profiles or change PATH.
After install, run `bloodytabs-install --check` or `bloodytabs-install
--uninstall` even after deleting the extracted bundle.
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
  BIN_DIR="$PREFIX/.local/bin"
  DATA_DIR="$PREFIX/.local/share/bloodytabs"
  STATE_FILE="$DATA_DIR/installed.sha256"
  export HOME XDG_CONFIG_HOME
  unset BLOODYTABS_CHROMIUM_PROFILE BLOODYTABS_FIREFOX_HOME
  printf 'Using isolated install prefix: %s\n' "$PREFIX"
fi
if [ -z "${HOME:-}" ]; then
  printf 'error: HOME is not set; use --prefix DIR or set HOME\n' >&2
  exit 1
fi
for directory in "$HOME/.local" "$HOME/.local/bin" "$HOME/.local/share" "$DATA_DIR"; do
  if [ -L "$directory" ]; then
    printf 'error: refusing to follow symlink directory: %s\n' "$directory" >&2
    exit 1
  fi
done

# Installed entry point and archive entry point both use the persistent support
# files for check/uninstall once an installation receipt exists.
if [ "$ACTION" != install ] && [ -f "$STATE_FILE" ] && [ ! -L "$STATE_FILE" ]; then
  ROOT_DIR=$DATA_DIR
  HOST="$BIN_DIR/bloodytabs-host"
  APP="$BIN_DIR/bloodytabs"
fi

hash_file() {
  sha256sum -- "$1" | awk '{print $1}'
}

verify_receipt() {
  BTB_OWNED=0
  managed="bloodytabs bloodytabs-host bloodytabs-install install.sh scripts/install-chromium-host.sh scripts/install-firefox-host.sh scripts/install-zen-host.sh scripts/lib/host-install-common.sh adapters/chromium/manifest.json adapters/chromium/background.js adapters/firefox/manifest.json adapters/firefox/background.js"
  if [ ! -e "$STATE_FILE" ] && [ ! -L "$STATE_FILE" ]; then
    for name in $managed; do
      case "$name" in
        bloodytabs|bloodytabs-host|bloodytabs-install) path="$BIN_DIR/$name" ;;
        *) path="$DATA_DIR/$name" ;;
      esac
      if [ -e "$path" ] || [ -L "$path" ]; then
        printf 'error: refusing to replace unrecognized file: %s\n' "$path" >&2
        return 1
      fi
    done
    return 0
  fi
  if [ -L "$STATE_FILE" ] || [ ! -f "$STATE_FILE" ] || [ ! -r "$STATE_FILE" ]; then
    printf 'error: installation receipt is not a readable regular file: %s\n' "$STATE_FILE" >&2
    return 1
  fi
  for name in $managed; do
    expected=$(awk -v n="$name" '$2 == n { print $1; count++ } END { if (count != 1) exit 1 }' "$STATE_FILE") || {
      printf 'error: installation receipt is invalid for %s\n' "$name" >&2
      return 1
    }
    case "$name" in
      bloodytabs|bloodytabs-host|bloodytabs-install) path="$BIN_DIR/$name" ;;
      *) path="$DATA_DIR/$name" ;;
    esac
    executable=0
    case "$name" in
      bloodytabs|bloodytabs-host|bloodytabs-install|*.sh) executable=1 ;;
    esac
    if [ -L "$path" ] || [ ! -f "$path" ] || { [ "$executable" -eq 1 ] && [ ! -x "$path" ]; }; then
      printf 'error: installed file is missing, has invalid permissions, or is a symlink: %s\n' "$path" >&2
      return 1
    fi
    actual=$(hash_file "$path") || return 1
    if [ "$actual" != "$expected" ]; then
      printf 'error: installed file was changed; refusing to replace/remove it: %s\n' "$path" >&2
      return 1
    fi
  done
  btb_count=$(awk '$2 == "btb" { count++ } END { print count + 0 }' "$STATE_FILE")
  if [ "$btb_count" -gt 1 ]; then
    printf 'error: installation receipt has duplicate btb entries\n' >&2
    return 1
  fi
  if [ "$btb_count" -eq 1 ]; then
    BTB_OWNED=1
    expected=$(awk '$2 == "btb" { print $1 }' "$STATE_FILE")
    btb_path="$BIN_DIR/btb"
    if [ -e "$btb_path" ] || [ -L "$btb_path" ]; then
      if [ ! -L "$btb_path" ] || [ "$(readlink -- "$btb_path")" != bloodytabs ]; then
        printf 'error: installed btb shortcut was changed; refusing to replace/remove it: %s\n' "$btb_path" >&2
        return 1
      fi
      actual=$(hash_file "$btb_path") || return 1
      if [ "$actual" != "$expected" ]; then
        printf 'error: installed btb shortcut target changed; refusing to replace/remove it: %s\n' "$btb_path" >&2
        return 1
      fi
    fi
  fi
}

ensure_directory() {
  directory=$1
  if [ -L "$directory" ]; then
    printf 'error: refusing to use symlink directory: %s\n' "$directory" >&2
    return 1
  fi
  if [ -e "$directory" ] && [ ! -d "$directory" ]; then
    printf 'error: path is not a directory: %s\n' "$directory" >&2
    return 1
  fi
  mkdir -p -- "$directory"
}

copy_owned_file() {
  source=$1
  destination=$2
  if [ -L "$destination" ] || { [ -e "$destination" ] && [ ! -f "$destination" ]; }; then
    printf 'error: refusing to replace non-regular file or symlink: %s\n' "$destination" >&2
    return 1
  fi
  temporary="$destination.tmp.$$"
  cp -- "$source" "$temporary" || return 1
  chmod 0755 "$temporary" || { rm -f -- "$temporary"; return 1; }
  mv -f -- "$temporary" "$destination"
}

install_support_files() {
  ensure_directory "$DATA_DIR" || return 1
  for relative in install.sh scripts/install-chromium-host.sh scripts/install-firefox-host.sh scripts/install-zen-host.sh scripts/lib/host-install-common.sh adapters/chromium/manifest.json adapters/chromium/background.js adapters/firefox/manifest.json adapters/firefox/background.js; do
    source="$ROOT_DIR/$relative"
    destination="$DATA_DIR/$relative"
    if [ ! -f "$source" ] || [ -L "$source" ]; then
      printf 'error: required installer support file missing or symlinked: %s\n' "$source" >&2
      return 1
    fi
    ensure_directory "$(dirname -- "$destination")" || return 1
    if [ -L "$destination" ] || { [ -e "$destination" ] && [ ! -f "$destination" ]; }; then
      printf 'error: refusing to replace non-regular installer support file or symlink: %s\n' "$destination" >&2
      return 1
    fi
    temporary="$destination.tmp.$$"
    cp -- "$source" "$temporary" || return 1
    case "$relative" in
      *.sh) chmod 0755 "$temporary" ;;
      *) chmod 0644 "$temporary" ;;
    esac
    mv -f -- "$temporary" "$destination"
  done
}

write_receipt() {
  ensure_directory "$DATA_DIR" || return 1
  temporary="$STATE_FILE.tmp.$$"
  : > "$temporary"
  for name in bloodytabs bloodytabs-host bloodytabs-install; do
    hash_file "$BIN_DIR/$name" | awk -v n="$name" '{ print $1 "  " n }' >> "$temporary"
  done
  if [ "$BTB_OWNED" -eq 1 ]; then
    hash_file "$BIN_DIR/btb" | awk '{ print $1 "  btb" }' >> "$temporary"
  fi
  for name in install.sh scripts/install-chromium-host.sh scripts/install-firefox-host.sh scripts/install-zen-host.sh scripts/lib/host-install-common.sh adapters/chromium/manifest.json adapters/chromium/background.js adapters/firefox/manifest.json adapters/firefox/background.js; do
    hash_file "$DATA_DIR/$name" | awk -v n="$name" '{ print $1 "  " n }' >> "$temporary"
  done
  chmod 0644 "$temporary"
  mv -f -- "$temporary" "$STATE_FILE"
}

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
  verify_receipt || exit 1
  if [ "$HOST" != "$ROOT_DIR/bloodytabs-host" ] && [ ! -x "$HOST" ] && [ "$DRY_RUN" -eq 0 ]; then
    printf 'error: host binary missing or not executable: %s\n' "$HOST" >&2
    exit 1
  fi
  if { [ ! -x "$HOST" ] || [ ! -x "$APP" ]; } && [ -f "$ROOT_DIR/package.blood" ]; then
    if [ ! -f "$ROOT_DIR/package.blood" ] || ! command -v blood >/dev/null 2>&1; then
      printf 'error: application or host binary missing and Blood is unavailable\n' >&2
      printf 'Install Blood, then run: blood build && blood build bloodytabs.host.main -o bloodytabs-host\n' >&2
      exit 1
    fi
    if [ ! -x "$APP" ]; then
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
  elif { [ ! -x "$HOST" ] || [ ! -x "$APP" ]; } && [ "$DRY_RUN" -eq 0 ]; then
    printf 'error: application or host binary missing in release bundle\n' >&2
    exit 1
  fi
fi

if [ "$ACTION" != install ]; then
  verify_receipt || exit 1
fi

if [ "$ACTION" = install ] && [ "$DRY_RUN" -eq 0 ]; then
  ensure_directory "$HOME/.local" || exit 1
  ensure_directory "$BIN_DIR" || exit 1
  ensure_directory "$HOME/.local/share" || exit 1
  install_support_files || exit 1
  copy_owned_file "$APP" "$BIN_DIR/bloodytabs" || exit 1
  copy_owned_file "$HOST" "$BIN_DIR/bloodytabs-host" || exit 1
  launcher_tmp="$BIN_DIR/bloodytabs-install.tmp.$$"
  cat > "$launcher_tmp" <<'EOF'
#!/bin/sh
set -eu
launcher_path=$(command -v -- "$0")
launcher_dir=$(CDPATH= cd -- "$(dirname -- "$launcher_path")" && pwd -P)
install_home=$(CDPATH= cd -- "$launcher_dir/../.." && pwd -P)
exec "$launcher_dir/../share/bloodytabs/install.sh" --prefix "$install_home" "$@"
EOF
  chmod 0755 "$launcher_tmp"
  mv -f -- "$launcher_tmp" "$BIN_DIR/bloodytabs-install"
  btb_path="$BIN_DIR/btb"
  if [ "$BTB_OWNED" -eq 1 ]; then
    if [ ! -e "$btb_path" ] && [ ! -L "$btb_path" ]; then
      ln -s -- bloodytabs "$btb_path" || exit 1
    elif [ ! -L "$btb_path" ] || [ "$(readlink -- "$btb_path")" != bloodytabs ]; then
      printf 'error: refusing to replace changed btb shortcut: %s\n' "$btb_path" >&2
      exit 1
    fi
  elif [ ! -e "$btb_path" ] && [ ! -L "$btb_path" ]; then
    ln -s -- bloodytabs "$btb_path" || exit 1
    BTB_OWNED=1
  else
    printf 'Preserving existing btb command at %s\n' "$btb_path"
  fi
  write_receipt || exit 1
  APP="$BIN_DIR/bloodytabs"
  HOST="$BIN_DIR/bloodytabs-host"
  ROOT_DIR="$DATA_DIR"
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
  if [ "$BTB_OWNED" -eq 1 ]; then
    printf 'Optional command: %s/btb (add %s to PATH if needed)\n' "$BIN_DIR" "$BIN_DIR"
  fi
  printf '\nNext: load the matching extension from %s/adapters/chromium or\n' "$DATA_DIR"
  printf '%s/adapters/firefox.\n' "$DATA_DIR"
  printf 'For Chromium open chrome://extensions and enable Developer mode.\n'
  printf 'For Firefox use about:debugging to load the temporary add-on; permanent\n'
  printf 'Firefox installation requires a signed XPI. Then run ./install.sh --check with\n'
  printf 'the same browser selection.\n'
fi

if [ "$ACTION" = uninstall ]; then
  if [ "$BTB_OWNED" -eq 1 ] && [ -L "$BIN_DIR/btb" ] && [ "$(readlink -- "$BIN_DIR/btb")" = bloodytabs ]; then
    rm -f -- "$BIN_DIR/btb"
  fi
  rm -f -- "$BIN_DIR/bloodytabs" "$BIN_DIR/bloodytabs-host" "$BIN_DIR/bloodytabs-install" "$STATE_FILE"
  printf 'Removed BloodyTabs app, native host, installer command, and selected registrations.\n'
fi
