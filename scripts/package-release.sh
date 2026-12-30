#!/bin/sh
# Build deterministic local release artifacts for verified Linux hosts.
# Refuses to package while the LICENSE copyright-holder placeholder is unresolved.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
OUT_DIR="$REPO_DIR/dist"
PLACEHOLDER='[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]'

usage() {
  cat <<'EOF'
usage: package-release.sh [--out DIR]

Validate release metadata, then build reproducible local Linux release artifacts
under DIR (default: <repo>/dist):
  bloodytabs-<version>-linux-<arch>.tar.gz
  bloodytabs-chromium-extension-<version>.zip
  bloodytabs-firefox-zen-extension-<version>.zip
  SHA256SUMS

The bundle contains the built bloodytabs/bloodytabs-host binaries, adapter
source directories, installer/check scripts, selected documentation, LICENSE,
THIRD_PARTY_NOTICES.md, and deterministic unsigned extension ZIP archives. It
contains no Git metadata, tests, profiles, caches, secrets, or user files.

The script refuses to run while LICENSE contains the unresolved copyright-holder
placeholder or while required THIRD_PARTY_NOTICES.md is missing/empty, and
requires built executable binaries in the repository root. It does not sign,
tag, publish, or upload artifacts. Firefox/Zen permanent install still requires
a signed XPI; the generated extension ZIPs are unsigned.

Options:
  --out DIR    Output directory (created if missing)
  -h, --help   Show this help
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --out)
      if [ $# -lt 2 ]; then
        printf 'error: --out requires a directory argument\n' >&2
        usage >&2
        exit 2
      fi
      OUT_DIR=$2
      shift 2
      ;;
    --out=*)
      OUT_DIR=${1#--out=}
      shift
      ;;
    *)
      printf 'error: unknown argument: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [ -z "$OUT_DIR" ]; then
  printf 'error: output directory is empty\n' >&2
  exit 2
fi
if [ ! -f "$REPO_DIR/LICENSE" ] || [ ! -r "$REPO_DIR/LICENSE" ]; then
  printf 'error: missing readable LICENSE; refusing to package release artifacts\n' >&2
  exit 1
fi
if grep -Fq -- "$PLACEHOLDER" "$REPO_DIR/LICENSE"; then
  printf 'error: release packaging blocked: LICENSE still contains the unresolved copyright-holder placeholder:\n  %s\n' "$PLACEHOLDER" >&2
  printf 'Maintainer confirmation is required before generating release artifacts.\n' >&2
  exit 1
fi
if [ ! -f "$REPO_DIR/THIRD_PARTY_NOTICES.md" ] || [ -L "$REPO_DIR/THIRD_PARTY_NOTICES.md" ] || [ ! -r "$REPO_DIR/THIRD_PARTY_NOTICES.md" ] || [ ! -s "$REPO_DIR/THIRD_PARTY_NOTICES.md" ]; then
  printf 'error: release packaging blocked: required THIRD_PARTY_NOTICES.md is missing, empty, symlinked, or unreadable.\n' >&2
  printf 'Complete the exact artifact notice audit documented in docs/LICENSING.md before generating release artifacts.\n' >&2
  exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  printf 'error: python3 is required for deterministic release packaging\n' >&2
  exit 1
fi

OS_NAME=$(uname -s)
if [ "$OS_NAME" != "Linux" ]; then
  printf 'error: release packaging currently supports Linux only (verified Linux x86-64); detected %s\n' "$OS_NAME" >&2
  exit 1
fi
ARCH_NAME=$(uname -m)

"$REPO_DIR/scripts/check-version.sh" >/dev/null
APP_VERSION=$(sed -n 's/^[[:space:]]*version:[[:space:]]*"\([^"]*\)".*/\1/p' "$REPO_DIR/package.blood" | head -n 1)
CHROMIUM_VERSION=$(sed -n 's/^[[:space:]]*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$REPO_DIR/adapters/chromium/manifest.json" | head -n 1)
GECKO_VERSION=$(sed -n 's/^[[:space:]]*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$REPO_DIR/adapters/firefox/manifest.json" | head -n 1)
if [ -z "$APP_VERSION" ] || [ -z "$CHROMIUM_VERSION" ] || [ -z "$GECKO_VERSION" ]; then
  printf 'error: could not read application or extension versions\n' >&2
  exit 1
fi

for BINARY in bloodytabs bloodytabs-host; do
  if [ ! -f "$REPO_DIR/$BINARY" ] || [ ! -x "$REPO_DIR/$BINARY" ]; then
    printf 'error: built executable missing or not executable: %s\n' "$REPO_DIR/$BINARY" >&2
    printf 'build both first: blood build && blood build bloodytabs.host.main -o bloodytabs-host\n' >&2
    exit 1
  fi
done

mkdir -p -- "$OUT_DIR"
BASE_TMP=${TMPDIR:-/tmp}
STAGE_DIR=$(mktemp -d "$BASE_TMP/bloodytabs-release.XXXXXX")
GZIP_TMP=""
cleanup_stage() {
  if [ -n "${GZIP_TMP:-}" ] && [ -f "$GZIP_TMP" ]; then
    rm -f -- "$GZIP_TMP"
  fi
  case "$STAGE_DIR" in
    "$BASE_TMP"/bloodytabs-release.*)
      if [ -d "$STAGE_DIR" ]; then
        rm -rf -- "$STAGE_DIR"
      fi
      ;;
  esac
}
trap cleanup_stage 0 1 2 3 15

BUNDLE_NAME="bloodytabs-${APP_VERSION}-linux-${ARCH_NAME}"
BUNDLE_DIR="$STAGE_DIR/$BUNDLE_NAME"
TAR_NAME="$BUNDLE_NAME.tar.gz"
mkdir -p \
  "$BUNDLE_DIR/docs" \
  "$BUNDLE_DIR/adapters/chromium" \
  "$BUNDLE_DIR/adapters/firefox" \
  "$BUNDLE_DIR/scripts/lib" \
  "$BUNDLE_DIR/extensions"

cp -- "$REPO_DIR/bloodytabs" "$BUNDLE_DIR/bloodytabs"
cp -- "$REPO_DIR/bloodytabs-host" "$BUNDLE_DIR/bloodytabs-host"
chmod 0755 "$BUNDLE_DIR/bloodytabs" "$BUNDLE_DIR/bloodytabs-host"

copy_release_file() {
  REL_PATH=$1
  DEST_PATH=$2
  if [ ! -f "$REPO_DIR/$REL_PATH" ] || [ -L "$REPO_DIR/$REL_PATH" ]; then
    printf 'error: required release file missing or symlink: %s\n' "$REL_PATH" >&2
    exit 1
  fi
  cp -- "$REPO_DIR/$REL_PATH" "$BUNDLE_DIR/$DEST_PATH"
  chmod 0644 "$BUNDLE_DIR/$DEST_PATH"
}

copy_executable_script() {
  REL_PATH=$1
  DEST_PATH=$2
  if [ ! -f "$REPO_DIR/$REL_PATH" ] || [ -L "$REPO_DIR/$REL_PATH" ]; then
    printf 'error: required script missing or symlink: %s\n' "$REL_PATH" >&2
    exit 1
  fi
  cp -- "$REPO_DIR/$REL_PATH" "$BUNDLE_DIR/$DEST_PATH"
  chmod 0755 "$BUNDLE_DIR/$DEST_PATH"
}

copy_release_file "LICENSE" "LICENSE"
copy_release_file "THIRD_PARTY_NOTICES.md" "THIRD_PARTY_NOTICES.md"
copy_release_file "README.md" "README.md"
copy_release_file "CHANGELOG.md" "CHANGELOG.md"
copy_release_file "SECURITY.md" "SECURITY.md"
copy_release_file "ROADMAP.md" "ROADMAP.md"
copy_release_file "BUGS.md" "BUGS.md"

for DOC in \
  ARCHITECTURE \
  BROWSERS \
  CHROMIUM \
  DOMAIN_TREE \
  FIREFOX \
  LICENSING \
  M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION \
  M15_ZEN_SNAPSHOT_RECONCILIATION_AUDIT \
  M16_CROSS_BROWSER_RELIABILITY_AUDIT \
  M17_END_TO_END_RELIABILITY_AUDIT \
  NATIVE_GROUPS \
  PERFORMANCE \
  PLATFORM \
  PROTOCOL \
  ROADMAP_RECONCILIATION \
  SEARCH \
  TESTING \
  TROUBLESHOOTING \
  VERSIONING \
  ZEN; do
  copy_release_file "docs/$DOC.md" "docs/$DOC.md"
done

copy_release_file "adapters/chromium/manifest.json" "adapters/chromium/manifest.json"
copy_release_file "adapters/chromium/background.js" "adapters/chromium/background.js"
copy_release_file "adapters/firefox/manifest.json" "adapters/firefox/manifest.json"
copy_release_file "adapters/firefox/background.js" "adapters/firefox/background.js"

copy_executable_script "scripts/install-chromium-host.sh" "scripts/install-chromium-host.sh"
copy_executable_script "scripts/install-firefox-host.sh" "scripts/install-firefox-host.sh"
copy_executable_script "scripts/install-zen-host.sh" "scripts/install-zen-host.sh"
copy_executable_script "scripts/check-installation.sh" "scripts/check-installation.sh"
copy_release_file "scripts/lib/host-install-common.sh" "scripts/lib/host-install-common.sh"

"$REPO_DIR/scripts/package-extensions.sh" --out "$BUNDLE_DIR/extensions" >/dev/null

cat > "$BUNDLE_DIR/RELEASE_INFO.txt" <<EOF
BloodyTabs ${APP_VERSION} (pre-release source/artifact bundle)
Application version: ${APP_VERSION}
Chromium extension version: ${CHROMIUM_VERSION}
Firefox/Zen extension version: ${GECKO_VERSION}
Browser protocol version: 1
Packaged host platform: Linux ${ARCH_NAME}
Verified release target: Linux x86-64 only; macOS and Windows are not supported.
Extension archives are unsigned source archives; Firefox/Zen permanent install requires a signed XPI.
EOF
chmod 0644 "$BUNDLE_DIR/RELEASE_INFO.txt"

python3 - "$STAGE_DIR" "$BUNDLE_NAME" "$OUT_DIR/$TAR_NAME" <<'PY'
import gzip
import os
import sys
import tarfile
import tempfile
from pathlib import Path
from stat import S_IMODE

stage_dir = Path(sys.argv[1]).resolve()
bundle_name = sys.argv[2]
tar_path = Path(sys.argv[3]).resolve()
root = stage_dir / bundle_name
entries = [root]
for current, dirs, files in os.walk(root):
    dirs.sort()
    files.sort()
    current_path = Path(current)
    for name in dirs:
        entries.append(current_path / name)
    for name in files:
        entries.append(current_path / name)
entries = sorted(set(entries), key=lambda p: p.relative_to(stage_dir).as_posix())

temp_path = tar_path.parent / f".{tar_path.name}.tmp.{os.getpid()}"
try:
    with open(temp_path, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
            with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as archive:
                for path in entries:
                    arcname = path.relative_to(stage_dir).as_posix()
                    info = tarfile.TarInfo(arcname)
                    info.mtime = 0
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    if path.is_dir():
                        info.type = tarfile.DIRTYPE
                        info.mode = 0o755
                        archive.addfile(info)
                    else:
                        data = path.read_bytes()
                        info.type = tarfile.REGTYPE
                        info.mode = 0o755 if (path.stat().st_mode & 0o111) else 0o644
                        info.size = len(data)
                        archive.addfile(info, __import__("io").BytesIO(data))
    os.replace(temp_path, tar_path)
finally:
    if temp_path.exists():
        temp_path.unlink()
PY

for EXT_ZIP in \
  "bloodytabs-chromium-extension-${CHROMIUM_VERSION}.zip" \
  "bloodytabs-firefox-zen-extension-${GECKO_VERSION}.zip"; do
  cp -- "$BUNDLE_DIR/extensions/$EXT_ZIP" "$OUT_DIR/.$EXT_ZIP.tmp.$$"
  mv -f -- "$OUT_DIR/.$EXT_ZIP.tmp.$$" "$OUT_DIR/$EXT_ZIP"
done

python3 - "$OUT_DIR" "$TAR_NAME" \
  "bloodytabs-chromium-extension-${CHROMIUM_VERSION}.zip" \
  "bloodytabs-firefox-zen-extension-${GECKO_VERSION}.zip" <<'PY'
import hashlib
import os
import sys
from pathlib import Path

out_dir = Path(sys.argv[1]).resolve()
names = sys.argv[2:]
lines = []
for name in names:
    path = out_dir / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    lines.append(f"{digest}  {name}")
checksum_path = out_dir / "SHA256SUMS"
temp_path = out_dir / f".SHA256SUMS.tmp.{os.getpid()}"
try:
    temp_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(temp_path, checksum_path)
finally:
    if temp_path.exists():
        temp_path.unlink()
for line in lines:
    print(line)
PY

printf 'Release artifacts written to %s\n' "$OUT_DIR"
printf 'License placeholder check passed. No tag, upload, or publish action was performed.\n'
