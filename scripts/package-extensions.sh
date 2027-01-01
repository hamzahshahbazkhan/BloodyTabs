#!/bin/sh
# Build deterministic unsigned extension archives for local release tooling.
# These are not signed store packages; Firefox/Zen permanent install still needs
# a signed XPI from an appropriate distribution channel.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
OUT_DIR="$REPO_DIR/dist"

usage() {
  cat <<'EOF'
usage: package-extensions.sh [--out DIR]

Package the Chromium and shared Firefox/Zen extension source directories into
deterministic unsigned ZIP archives under DIR (default: <repo>/dist).

Each archive contains the manifest, background script and PNG icons, with
fixed entry order, timestamps, and permissions. Development/test files and
unrelated repository files are never included. This script validates manifest
JSON, manifest/extension version consistency, and archive contents. It does
not sign, tag, publish, or upload anything.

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
if ! command -v python3 >/dev/null 2>&1; then
  printf 'error: python3 is required for local extension packaging\n' >&2
  exit 1
fi

"$REPO_DIR/scripts/check-version.sh" >/dev/null
mkdir -p -- "$OUT_DIR"

python3 - "$REPO_DIR" "$OUT_DIR" <<'PY'
import json
import base64
import hashlib
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
out_dir = Path(sys.argv[2]).resolve()
icons = {str(size): f"icon-{size}.png" for size in (16, 32, 48, 64, 96, 128)}
allowed = ("background.js", "manifest.json", *icons.values())
adapters = (
    ("chromium", "bloodytabs-chromium-extension"),
    ("firefox", "bloodytabs-firefox-zen-extension"),
)

def fail(message):
    raise SystemExit(f"error: {message}")

def read_text(path):
    if not path.exists() or path.is_symlink() or not path.is_file():
        fail(f"expected regular source file not found: {path}")
    return path.read_text(encoding="utf-8")

for folder, archive_prefix in adapters:
    adapter_dir = repo / "adapters" / folder
    if not adapter_dir.is_dir() or adapter_dir.is_symlink():
        fail(f"adapter directory not found: {adapter_dir}")
    unexpected = sorted(p.name for p in adapter_dir.iterdir() if p.name not in allowed)
    if unexpected:
        fail(
            f"unexpected entries in {adapter_dir}: {', '.join(unexpected)}; "
            "update the explicit packaging allowlist if they are intentional"
        )
    manifest_path = adapter_dir / "manifest.json"
    background_path = adapter_dir / "background.js"
    manifest_text = read_text(manifest_path)
    background_text = read_text(background_path)
    try:
        manifest = json.loads(manifest_text)
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {manifest_path}: {exc}")
    if manifest.get("icons") != icons:
        fail(f"unexpected icon map in {manifest_path}")
    for size, filename in icons.items():
        icon = adapter_dir / filename
        if icon.is_symlink() or not icon.is_file():
            fail(f"missing or symlinked icon: {icon}")
        with icon.open("rb") as stream:
            header = stream.read(24)
        if header != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + int(size).to_bytes(4, "big") * 2:
            fail(f"expected {size}x{size} PNG: {icon}")
    version = manifest.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        fail(f"manifest version is not SemVer in {manifest_path}: {version!r}")
    version_match = re.search(r"const EXTENSION_VERSION = '([^']+)';", background_text)
    if not version_match or version_match.group(1) != version:
        fail(f"EXTENSION_VERSION does not match manifest version {version} in {background_path}")
    if manifest.get("manifest_version") != 3:
        fail(f"manifest_version must be 3 in {manifest_path}")
    if folder == "chromium":
        if manifest.get("background", {}).get("service_worker") != "background.js":
            fail(f"Chromium background.service_worker must be background.js in {manifest_path}")
        try:
            key = base64.b64decode(manifest.get("key", ""), validate=True)
        except (ValueError, TypeError):
            fail(f"Chromium manifest key is missing or invalid in {manifest_path}")
        digest = hashlib.sha256(key).digest()[:16]
        extension_id = "".join(chr(97 + (byte >> 4)) + chr(97 + (byte & 15)) for byte in digest)
        installer_text = read_text(repo / "scripts" / "install-chromium-host.sh")
        installer_match = re.search(r'^EXTENSION_ID="([a-p]{32})"$', installer_text, re.MULTILINE)
        if not installer_match or installer_match.group(1) != extension_id:
            fail("Chromium manifest key ID does not match the native-host installer allowlist")
    else:
        if manifest.get("background", {}).get("scripts") != ["background.js"]:
            fail(f"Firefox/Zen background.scripts must be ['background.js'] in {manifest_path}")
        gecko = manifest.get("browser_specific_settings", {}).get("gecko", {})
        if gecko.get("id") != "bloodytabs@bloodytabs.dev":
            fail(f"unexpected Gecko extension id in {manifest_path}: {gecko.get('id')!r}")
        min_version = gecko.get("strict_min_version", "")
        if not isinstance(min_version, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", min_version):
            fail(f"Firefox/Zen minimum version is missing or invalid in {manifest_path}")
        min_parts = tuple(int(part) for part in min_version.split("."))
        if min_parts < (140, 0):
            fail(f"Firefox/Zen minimum must be 140.0 or later for built-in data consent in {manifest_path}")
        if gecko.get("data_collection_permissions", {}).get("required") != ["browsingActivity"]:
            fail(f"Firefox/Zen required data declaration must be browsingActivity in {manifest_path}")

    archive_name = f"{archive_prefix}-{version}.zip"
    archive_path = out_dir / archive_name
    temp_path = out_dir / f".{archive_name}.tmp.{os.getpid()}"
    try:
        with zipfile.ZipFile(temp_path, "w", compression=zipfile.ZIP_STORED) as archive:
            for name in allowed:
                data = (adapter_dir / name).read_bytes()
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.create_system = 3
                info.external_attr = (0o100644 & 0xFFFF) << 16
                archive.writestr(info, data)
        with zipfile.ZipFile(temp_path, "r") as archive:
            names = archive.namelist()
            if names != list(allowed):
                fail(f"archive entries mismatch in {archive_name}: {names}")
            if archive.testzip() is not None:
                fail(f"archive CRC check failed for {archive_name}")
            for name in allowed:
                if archive.read(name) != (adapter_dir / name).read_bytes():
                    fail(f"archive content mismatch for {archive_name}:{name}")
        os.replace(temp_path, archive_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()
    print(f"packaged {archive_path} (version {version})")
PY
