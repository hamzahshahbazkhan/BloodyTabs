#!/usr/bin/env python3
"""Deterministic adapter lifecycle/move reliability tests for both adapters.

Loads each adapter in a Node VM with a mocked WebExtension API. Verifies that
queued events from a replaced connection cannot leak onto the new connection
before browser_connected, and that tabs.move no-op/clamped results are reported
honestly instead of as successful moves.
"""

import os
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(REPO, "tests", "integration", "adapter_reliability_mock_smoke.js")
ADAPTERS = (
    os.path.join(REPO, "adapters", "chromium", "background.js"),
    os.path.join(REPO, "adapters", "firefox", "background.js"),
)


def main():
    node = shutil.which("node")
    if not node:
        print("adapter reliability mock smoke: skipped (node not available)")
        return 0
    for adapter in ADAPTERS:
        subprocess.run([node, SCRIPT, adapter], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
