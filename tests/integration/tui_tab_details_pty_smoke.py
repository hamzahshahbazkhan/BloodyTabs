#!/usr/bin/env python3
"""PTY coverage for the read-only tab details overlay."""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")

sys.path.insert(0, SCRIPT_DIR)
from tui_short_terminal_modal_pty_smoke import Session  # noqa: E402


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    session = Session(24, 90)
    try:
        session.send(b"i")
        session.wait_for("Tab details")
        session.wait_for("Browser")
        session.wait_for("URL")
        session.resize(7, 48)
        session.wait_for("Tab details")
        session.send(b"x")
        assert "Tab details" in session.text(), "modal leaked x to the underlying tab list"
        session.send(b"\x1b")
        session.wait_absent("Tab details")
        session.resize(24, 90)
        session.finish()
    finally:
        session.cleanup()
    print("TUI tab details PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
