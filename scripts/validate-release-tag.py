#!/usr/bin/env python3
"""Validate a BloodyTabs release tag and its package.blood version."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


SEMVER = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-((?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*))*))?$"
)


def package_version(path: Path) -> str:
    match = re.search(r'^\s*version:\s*"([^"]+)"\s*$', path.read_text(), re.M)
    if not match:
        raise ValueError(f"could not read package version from {path}")
    return match.group(1)


def validate(tag: str, version: str) -> None:
    if not tag.startswith("v"):
        raise ValueError("release tag must start with v")
    tag_version = tag[1:]
    match = SEMVER.fullmatch(tag_version)
    if not match:
        raise ValueError("release tag must be strict SemVer: vMAJOR.MINOR.PATCH[-PRERELEASE]")
    if tag_version != version:
        raise ValueError(f"release tag version {tag_version} does not match package.blood version {version}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="v-prefixed application release tag")
    parser.add_argument("--package", type=Path, default=Path("package.blood"))
    args = parser.parse_args()
    try:
        version = package_version(args.package)
        validate(args.tag, version)
    except (OSError, ValueError) as error:
        print(f"release tag check failed: {error}", file=sys.stderr)
        return 1
    print(f"release tag check ok: tag={args.tag} application={version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
