#!/usr/bin/env python3
"""Deterministic mock PTY coverage for post-M20 stabilization controls.

Covers is:idle filtering and filter composition, Search Enter focus (first
Enter, no browser activation) versus explicit second-Enter activation, mark vs
one marked/unmarked marker (●), toggleable visual marks, bulk close+undo restoration while keeping the active tab,
and Ctrl+Tab / Ctrl+Shift+Tab plus bracket recent-window cycling.
"""

import os
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


def line_containing(s, needle):
    for line in s.text().splitlines():
        if needle in line:
            return line
    return ""


def search_is_idle_and_enter_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"/")
        type_text(s, "is:idle")
        s.wait_for("6 of 12 tabs")
        assert "Wikipedia" not in s.text(), s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        s.send(b"/")
        type_text(s, "is:idle is:pinned")
        s.wait_for("1 of 12 tabs")
        s.wait_for("GitHub · anomalyco/blood")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # First Enter focuses the search result without browser activation;
        # a second Enter in the normal list explicitly activates it.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_for("FILTER github")
        s.wait_for("Search result focused")
        assert "Activated GitHub" not in s.text(), s.text()
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        assert "FILTER github" in s.text(), s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def markers_and_bulk_undo_scenario():
    s = Session(rows=24, cols=120)
    try:
        s.wait_for("12 tabs")
        s.send(b" ")
        s.wait_for("SEL 1")
        assert "●" in line_containing(s, "Blood Language Guide"), s.text()
        s.send(b"\x1b")
        s.wait_for("Selection cleared")

        s.send(b"gg")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 2 selected")
        for title in ("Blood Language Guide", "GitHub · anomalyco/blood"):
            row = line_containing(s, title)
            assert "●" in row, row
        s.send(b"v")
        s.wait_for("Visual selection kept")
        assert "●" in line_containing(s, "Blood Language Guide")
        assert "●" in line_containing(s, "GitHub · anomalyco/blood")
        # A second visual pass over the already-marked range unmarks it.
        s.send(b"v")
        s.send(b"k")
        s.send(b"v")
        s.wait_for("Visual selection unmarked")
        assert "●" not in line_containing(s, "Blood Language Guide")
        assert "●" not in line_containing(s, "GitHub · anomalyco/blood")

        # Close two marked tabs, then bulk undo restores both in the background.
        s.send(b"gg")
        s.send(b"j")
        s.send(b" ")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("SEL 2")
        s.send(b"x")
        s.wait_for("Close 2 selected tabs?")
        s.send(b"\r")
        s.wait_for("Closed 2 tabs")
        s.wait_for("10 tabs")
        s.send(b"u")
        s.wait_for("Restored 2 closed tabs")
        s.wait_for("12 tabs")
        s.wait_for("GitHub · anomalyco/blood")
        s.wait_for("Hacker News")
        active_row = line_containing(s, "Blood Language Guide")
        assert "●" not in active_row, active_row
        assert "Active" in line_containing(s, "Blood Language Guide"), s.text()
        s.finish()
    finally:
        s.cleanup()


def recent_window_cycling_scenario():
    s = Session(rows=24, cols=120)
    try:
        s.wait_for("12 tabs")
        # Kitty-modified Tab events distinguish Ctrl+Tab / Ctrl+Shift+Tab.
        s.send(b"\x1b[9;5u")
        s.wait_for("Focused WINDOW 2 (local)")
        s.wait_until(lambda _t: "WINDOW 2 (local) ACTIVE" in s.text(), "window 2 focused")
        s.send(b"\x1b[9;6u")
        s.wait_for("Focused WINDOW 1 (local)")
        s.wait_until(lambda _t: "WINDOW 1 (local) ACTIVE" in s.text(), "window 1 focused")
        # Bracket fallback works with plain terminals where Ctrl+Tab is Tab.
        s.send(b"]")
        s.wait_for("Focused WINDOW 2 (local)")
        s.send(b"[")
        s.wait_for("Focused WINDOW 1 (local)")
        # Plain Tab remains unused in normal list mode and does not change focus.
        s.send(b"\t")
        s.drain(0.1)
        assert "WINDOW 1 (local) ACTIVE" in s.text(), s.text()
        s.finish()
    finally:
        s.cleanup()


def main():
    search_is_idle_and_enter_scenario()
    markers_and_bulk_undo_scenario()
    recent_window_cycling_scenario()
    print("TUI stabilization controls PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
