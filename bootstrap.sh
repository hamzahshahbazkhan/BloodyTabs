#!/bin/sh
# Download and verify a BloodyTabs Linux release before delegating to install.sh.
set -eu

REPOSITORY=${BLOODYTABS_REPOSITORY:-hamzahshahbazkhan/BloodyTabs}
VERSION=""

usage() {
  cat <<'EOF'
usage: ./bootstrap.sh [--version VERSION] [install.sh options...]

Download the latest stable BloodyTabs Linux x86_64 release, verify its exact
SHA256SUMS entry, extract it safely to a temporary directory, then pass the
remaining options to the bundle's install.sh.

Options:
  --version VERSION  Select a release explicitly (including beta/pre-release)
  -h, --help         Show this help

Examples:
  ./bootstrap.sh --chromium
  ./bootstrap.sh --version 0.2.0-beta.1 --all --dry-run
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --version)
      [ "$#" -ge 2 ] || { printf 'error: --version requires a value\n' >&2; exit 2; }
      VERSION=$2
      shift 2
      ;;
    --version=*) VERSION=${1#--version=}; shift ;;
    -h|--help) usage; exit 0 ;;
    --) shift; break ;;
    *) break ;;
  esac
done
if [ -n "$VERSION" ] && ! printf '%s\n' "$VERSION" | grep -Eq '^v?[0-9]+\.[0-9]+\.[0-9]+([-+][0-9A-Za-z.-]+)?$'; then
  printf 'error: --version must be a semantic version such as 0.2.0 or 0.2.0-beta.1\n' >&2
  exit 2
fi

case "$(uname -s):$(uname -m)" in
  Linux:x86_64|Linux:amd64) ;;
  *) printf 'error: bootstrap supports Linux x86_64 only\n' >&2; exit 1 ;;
esac
if [ "$(id -u)" -eq 0 ]; then
  printf 'error: run the installer as a regular user, not root\n' >&2
  exit 1
fi
command -v curl >/dev/null 2>&1 || { printf 'error: curl is required\n' >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { printf 'error: python3 is required\n' >&2; exit 1; }
if command -v sha256sum >/dev/null 2>&1; then
  SHA256_TOOL=sha256sum
elif command -v shasum >/dev/null 2>&1; then
  SHA256_TOOL=shasum
else
  printf 'error: sha256sum or shasum is required\n' >&2
  exit 1
fi

TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/bloodytabs-bootstrap.XXXXXX")
cleanup() {
  case "$TMP_DIR" in
    "${TMPDIR:-/tmp}"/bloodytabs-bootstrap.*) rm -rf -- "$TMP_DIR" ;;
  esac
}
trap cleanup 0
trap 'exit 1' 1 2 3 15

if [ -n "$VERSION" ]; then
  TAG=$VERSION
  case "$TAG" in v*) ;; *) TAG="v$TAG" ;; esac
  API_URL="https://api.github.com/repos/$REPOSITORY/releases/tags/$TAG"
else
  API_URL="https://api.github.com/repos/$REPOSITORY/releases/latest"
fi

curl -fsSL --proto '=https' --tlsv1.2 "$API_URL" -o "$TMP_DIR/release.json" || {
  printf 'error: could not fetch the requested GitHub release metadata\n' >&2
  exit 1
}
python3 - "$TMP_DIR/release.json" "$VERSION" <<'PY' >"$TMP_DIR/asset-urls"
import json
import re
import sys
from urllib.parse import urlsplit

with open(sys.argv[1], encoding="utf-8") as source:
    release = json.load(source)
requested = sys.argv[2]
tag = release.get("tag_name", "")
if not re.fullmatch(r"v?[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?", tag):
    raise SystemExit("error: release tag has an unsupported version format")
release_version = tag[1:] if tag.startswith("v") else tag
requested_version = requested[1:] if requested.startswith("v") else requested
if requested and release_version != requested_version:
    raise SystemExit("error: GitHub returned a different release than requested")
if not requested and release.get("prerelease"):
    raise SystemExit("error: GitHub latest release endpoint returned a pre-release")
name = f"bloodytabs-{release_version}-linux-x86_64.tar.gz"
assets = {asset.get("name"): asset.get("browser_download_url") for asset in release.get("assets", [])}
for asset_name in (name, "SHA256SUMS"):
    url = assets.get(asset_name, "")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        raise SystemExit(f"error: official release asset is missing or has an unexpected URL: {asset_name}")
    print(url)
print(name)
PY

ARCHIVE_URL=$(sed -n '1p' "$TMP_DIR/asset-urls")
SUMS_URL=$(sed -n '2p' "$TMP_DIR/asset-urls")
ARCHIVE_NAME=$(sed -n '3p' "$TMP_DIR/asset-urls")
[ -n "$ARCHIVE_URL" ] && [ -n "$SUMS_URL" ] && [ -n "$ARCHIVE_NAME" ] || {
  printf 'error: release metadata did not identify the required assets\n' >&2
  exit 1
}
curl -fsSL --proto '=https' --tlsv1.2 "$SUMS_URL" -o "$TMP_DIR/SHA256SUMS"
curl -fsSL --proto '=https' --tlsv1.2 "$ARCHIVE_URL" -o "$TMP_DIR/$ARCHIVE_NAME"

EXPECTED=$(python3 - "$TMP_DIR/SHA256SUMS" "$ARCHIVE_NAME" <<'PY'
import re
import sys

matches = []
with open(sys.argv[1], encoding="ascii") as source:
    for line in source:
        match = re.fullmatch(r"([0-9a-fA-F]{64})  (.+?)\n?", line)
        if match and match.group(2) == sys.argv[2]:
            matches.append(match.group(1).lower())
if len(matches) != 1:
    raise SystemExit("error: SHA256SUMS must contain exactly one matching archive entry")
print(matches[0])
PY
)
if [ "$SHA256_TOOL" = sha256sum ]; then
  ACTUAL=$(sha256sum "$TMP_DIR/$ARCHIVE_NAME" | awk '{print $1}')
else
  ACTUAL=$(shasum -a 256 "$TMP_DIR/$ARCHIVE_NAME" | awk '{print $1}')
fi
[ "$ACTUAL" = "$EXPECTED" ] || { printf 'error: release archive SHA-256 verification failed\n' >&2; exit 1; }

BUNDLE_DIR=$(python3 - "$TMP_DIR/$ARCHIVE_NAME" "$TMP_DIR/extracted" <<'PY'
import os
import sys
import tarfile
from pathlib import Path, PurePosixPath

archive, destination = sys.argv[1:]
root = Path(destination)
root.mkdir(mode=0o700)
expected_top = Path(archive).name.removesuffix(".tar.gz")
top = None
seen = set()
with tarfile.open(archive, "r:gz") as bundle:
    members = bundle.getmembers()
    for member in members:
        name = PurePosixPath(member.name)
        if name.is_absolute() or not name.parts or any(part in ("", ".", "..") for part in name.parts):
            raise SystemExit("error: release archive contains an unsafe path")
        if top is None:
            top = name.parts[0]
        if name.parts[0] != expected_top or member.name in seen:
            raise SystemExit("error: release archive has unexpected or duplicate paths")
        seen.add(member.name)
        if not (member.isdir() or member.isfile()):
            raise SystemExit("error: release archive contains a link or special file")
        target = root.joinpath(*name.parts)
        if member.isdir():
            target.mkdir(mode=0o755, parents=True, exist_ok=True)
        else:
            target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
            source = bundle.extractfile(member)
            if source is None:
                raise SystemExit("error: release archive contains an unreadable file")
            with source, target.open("xb") as output:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            os.chmod(target, 0o755 if member.mode & 0o111 else 0o644)
if top is None:
    raise SystemExit("error: release archive is empty")
bundle_dir = root / top
installer = bundle_dir / "install.sh"
if not installer.is_file() or not os.access(installer, os.X_OK):
    raise SystemExit("error: verified release bundle is missing executable install.sh")
print(bundle_dir)
PY
)

sh "$BUNDLE_DIR/install.sh" "$@"
