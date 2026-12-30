#!/usr/bin/env python3
"""Deterministic Node-based adapter harness for the shared Firefox/Zen extension.

Loads adapters/firefox/background.js in a Node vm with a mocked WebExtension
API and exercises Zen-specific snapshot tracking, reconnect/restart identity,
and inactive-workspace operation guards without launching a browser.
"""

import os
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "tests", "integration", "zen_adapter_mock_smoke.js")
BACKGROUND = os.path.join(REPO, "adapters", "firefox", "background.js")


def main():
    node = shutil.which("node")
    if not node:
        print("zen adapter mock smoke: skipped (node not available)")
        return 0
    subprocess.run([node, SCRIPT, BACKGROUND], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
