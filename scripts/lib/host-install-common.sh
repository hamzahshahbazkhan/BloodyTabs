# Shared safe native-messaging manifest helpers for the Linux host installers.
# Sourced by scripts/install-*-host.sh and scripts/check-installation.sh.

bt_error() {
  printf 'error: %s\n' "$*" >&2
}

bt_die() {
  bt_error "$*"
  exit 1
}

bt_json_escape() {
  BT_JSON_VALUE=${1:-}
  if printf '%s' "$BT_JSON_VALUE" | LC_ALL=C grep -q '[[:cntrl:]]'; then
    bt_error "value contains control characters and cannot be written to JSON"
    return 1
  fi
  printf '%s' "$BT_JSON_VALUE" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

bt_resolve_host_path() {
  BT_HOST_INPUT=${1:-}
  if [ -z "$BT_HOST_INPUT" ]; then
    bt_error "native host path is empty"
    return 1
  fi
  if printf '%s' "$BT_HOST_INPUT" | LC_ALL=C grep -q '[[:cntrl:]]'; then
    bt_error "native host path contains control characters"
    return 1
  fi
  if [ ! -e "$BT_HOST_INPUT" ]; then
    bt_error "native host binary not found: $BT_HOST_INPUT"
    printf '%s\n' "build it first: blood build bloodytabs.host.main -o bloodytabs-host" >&2
    return 1
  fi
  if [ ! -f "$BT_HOST_INPUT" ]; then
    bt_error "native host path is not a regular file: $BT_HOST_INPUT"
    return 1
  fi
  if [ ! -x "$BT_HOST_INPUT" ]; then
    bt_error "native host binary is not executable: $BT_HOST_INPUT"
    return 1
  fi
  BT_HOST_DIR=$(CDPATH= cd -- "$(dirname -- "$BT_HOST_INPUT")" && pwd -P) || {
    bt_error "cannot resolve native host directory for: $BT_HOST_INPUT"
    return 1
  }
  BT_HOST_BASE=$(basename -- "$BT_HOST_INPUT") || {
    bt_error "cannot resolve native host filename for: $BT_HOST_INPUT"
    return 1
  }
  printf '%s/%s\n' "$BT_HOST_DIR" "$BT_HOST_BASE"
}

bt_manifest_is_ours() {
  BT_CHECK_MANIFEST=${1:-}
  BT_CHECK_KIND=${2:-}
  [ -f "$BT_CHECK_MANIFEST" ] || return 1
  [ -r "$BT_CHECK_MANIFEST" ] || return 1
  grep -Fq -- '"name": "com.bloodytabs.host"' "$BT_CHECK_MANIFEST" || return 1
  grep -Fq -- '"type": "stdio"' "$BT_CHECK_MANIFEST" || return 1
  case "$BT_CHECK_KIND" in
    chromium)
      grep -Fq -- '"chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/"' "$BT_CHECK_MANIFEST" || return 1
      ;;
    gecko)
      grep -Fq -- '"bloodytabs@bloodytabs.dev"' "$BT_CHECK_MANIFEST" || return 1
      ;;
    *)
      return 1
      ;;
  esac
  return 0
}

bt_assert_manifest_install_target() {
  BT_TARGET_MANIFEST=${1:?}
  BT_TARGET_KIND=${2:?}
  if [ -L "$BT_TARGET_MANIFEST" ]; then
    bt_error "refusing to overwrite symlink manifest: $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ -d "$BT_TARGET_MANIFEST" ]; then
    bt_error "refusing to overwrite directory manifest path: $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ -e "$BT_TARGET_MANIFEST" ]; then
    if [ ! -f "$BT_TARGET_MANIFEST" ]; then
      bt_error "refusing to overwrite non-regular file: $BT_TARGET_MANIFEST"
      return 1
    fi
    if [ ! -r "$BT_TARGET_MANIFEST" ]; then
      bt_error "cannot read existing manifest; refusing to modify: $BT_TARGET_MANIFEST"
      return 1
    fi
    if ! bt_manifest_is_ours "$BT_TARGET_MANIFEST" "$BT_TARGET_KIND"; then
      bt_error "existing file is not a recognized BloodyTabs native host manifest; refusing to modify: $BT_TARGET_MANIFEST"
      return 1
    fi
  fi
  return 0
}

bt_prepare_manifest_temp() {
  BT_TARGET_MANIFEST=${1:?}
  BT_MANIFEST_DIR=$(dirname -- "$BT_TARGET_MANIFEST")
  mkdir -p -- "$BT_MANIFEST_DIR" || {
    bt_error "cannot create manifest directory: $BT_MANIFEST_DIR"
    return 1
  }
  BT_MANIFEST_TMP=$(mktemp "${BT_TARGET_MANIFEST}.tmp.XXXXXX") || {
    BT_MANIFEST_TMP=""
    bt_error "cannot create temporary manifest in: $BT_MANIFEST_DIR"
    return 1
  }
  return 0
}

bt_commit_manifest() {
  BT_TARGET_MANIFEST=${1:?}
  BT_TEMP_MANIFEST=${2:?}
  BT_MANIFEST_RESULT="updated"
  chmod 0644 -- "$BT_TEMP_MANIFEST" || {
    bt_error "cannot set manifest permissions: $BT_TEMP_MANIFEST"
    return 1
  }
  if [ -f "$BT_TARGET_MANIFEST" ] && cmp -s -- "$BT_TEMP_MANIFEST" "$BT_TARGET_MANIFEST"; then
    rm -f -- "$BT_TEMP_MANIFEST"
    BT_MANIFEST_TMP=""
    BT_MANIFEST_RESULT="unchanged"
    return 0
  fi
  mv -f -- "$BT_TEMP_MANIFEST" "$BT_TARGET_MANIFEST" || {
    bt_error "cannot install manifest atomically: $BT_TARGET_MANIFEST"
    return 1
  }
  BT_MANIFEST_TMP=""
  return 0
}

bt_uninstall_manifest() {
  BT_TARGET_MANIFEST=${1:?}
  BT_TARGET_KIND=${2:?}
  if [ ! -e "$BT_TARGET_MANIFEST" ] && [ ! -L "$BT_TARGET_MANIFEST" ]; then
    printf 'BloodyTabs native host manifest not present (nothing to remove): %s\n' "$BT_TARGET_MANIFEST"
    return 0
  fi
  if [ -L "$BT_TARGET_MANIFEST" ]; then
    bt_error "refusing to remove symlink manifest: $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ ! -f "$BT_TARGET_MANIFEST" ]; then
    bt_error "refusing to remove non-regular file: $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ ! -r "$BT_TARGET_MANIFEST" ]; then
    bt_error "cannot read manifest to verify ownership; refusing to remove: $BT_TARGET_MANIFEST"
    return 1
  fi
  if ! bt_manifest_is_ours "$BT_TARGET_MANIFEST" "$BT_TARGET_KIND"; then
    bt_error "file is not a recognized BloodyTabs native host manifest; refusing to remove: $BT_TARGET_MANIFEST"
    return 1
  fi
  rm -f -- "$BT_TARGET_MANIFEST" || {
    bt_error "failed to remove manifest: $BT_TARGET_MANIFEST"
    return 1
  }
  if [ -e "$BT_TARGET_MANIFEST" ] || [ -L "$BT_TARGET_MANIFEST" ]; then
    bt_error "manifest still exists after removal: $BT_TARGET_MANIFEST"
    return 1
  fi
  printf 'Removed BloodyTabs native host manifest: %s\n' "$BT_TARGET_MANIFEST"
  printf 'Retained host binary, browser extension, browser profile, and directory: %s\n' "$(dirname -- "$BT_TARGET_MANIFEST")"
  return 0
}

bt_check_manifest() {
  BT_TARGET_MANIFEST=${1:?}
  BT_TARGET_KIND=${2:?}
  if [ ! -e "$BT_TARGET_MANIFEST" ] && [ ! -L "$BT_TARGET_MANIFEST" ]; then
    printf 'not registered: %s\n' "$BT_TARGET_MANIFEST" >&2
    return 1
  fi
  if [ -L "$BT_TARGET_MANIFEST" ]; then
    bt_error "manifest is a symlink (not accepted): $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ ! -f "$BT_TARGET_MANIFEST" ]; then
    bt_error "manifest is not a regular file: $BT_TARGET_MANIFEST"
    return 1
  fi
  if [ ! -r "$BT_TARGET_MANIFEST" ]; then
    bt_error "manifest is not readable: $BT_TARGET_MANIFEST"
    return 1
  fi
  if ! bt_manifest_is_ours "$BT_TARGET_MANIFEST" "$BT_TARGET_KIND"; then
    bt_error "manifest is not a recognized BloodyTabs $BT_TARGET_KIND manifest: $BT_TARGET_MANIFEST"
    return 1
  fi
  if command -v stat >/dev/null 2>&1; then
    BT_MANIFEST_MODE=$(stat -c '%a' "$BT_TARGET_MANIFEST" 2>/dev/null || true)
    case "$BT_MANIFEST_MODE" in
      ''|*[!0-7]*)
        ;;
      *)
        if [ $((0$BT_MANIFEST_MODE & 0022)) -ne 0 ]; then
          bt_error "manifest permissions are group/world writable (mode $BT_MANIFEST_MODE): $BT_TARGET_MANIFEST"
          return 1
        fi
        ;;
    esac
  fi
  BT_MANIFEST_HOST=$(sed -n 's/^[[:space:]]*"path"[[:space:]]*:[[:space:]]*"\(.*\)".*$/\1/p' "$BT_TARGET_MANIFEST" | head -n 1 | sed 's/\\"/"/g; s/\\\\/\\/g')
  if [ -z "$BT_MANIFEST_HOST" ]; then
    bt_error "manifest has no readable path field: $BT_TARGET_MANIFEST"
    return 1
  fi
  case "$BT_MANIFEST_HOST" in
    /*)
      ;;
    *)
      bt_error "manifest path is not absolute: $BT_MANIFEST_HOST"
      return 1
      ;;
  esac
  if printf '%s' "$BT_MANIFEST_HOST" | LC_ALL=C grep -q '[[:cntrl:]]'; then
    bt_error "manifest path contains control characters"
    return 1
  fi
  if [ ! -e "$BT_MANIFEST_HOST" ]; then
    bt_error "registered native host executable is missing: $BT_MANIFEST_HOST"
    return 1
  fi
  if [ ! -f "$BT_MANIFEST_HOST" ]; then
    bt_error "registered native host path is not a regular file: $BT_MANIFEST_HOST"
    return 1
  fi
  if [ ! -x "$BT_MANIFEST_HOST" ]; then
    bt_error "registered native host is not executable: $BT_MANIFEST_HOST"
    return 1
  fi
  printf 'ok: %s -> %s\n' "$BT_TARGET_MANIFEST" "$BT_MANIFEST_HOST"
  return 0
}
