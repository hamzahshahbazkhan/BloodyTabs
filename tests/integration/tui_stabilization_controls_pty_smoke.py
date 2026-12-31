#!/usr/bin/env python3
"""Deterministic mock PTY coverage for post-M20 stabilization controls.

Covers is:idle filtering and filter composition, Search Enter focus (first
Enter, no browser activation) versus explicit second-Enter activation, mark vs
one marked/unmarked marker (●), toggleable visual marks, bulk close+undo restoration while keeping the active tab,
and Ctrl+Tab / Ctrl+Shift+Tab plus bracket recent-tab cycling.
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

        # GitHub is selected; query "blood" still matches it, but the focused
        # pre-query tab is lower-ranked than the prefix match. First Enter must
        # focus top-ranked Blood Language Guide without activating it.
        selected_before = line_containing(s, "▸")
        assert "GitHub" in selected_before, s.text()
        s.send(b"/")
        type_text(s, "blood")
        s.wait_for("Blood Language Guide")
        assert any("▸" in line and "GitHub" in line for line in s.text().splitlines()), s.text()
        s.send(b"\r")
        s.wait_for("Search result focused")
        assert any("▸" in line and "Blood Language Guide" in line for line in s.text().splitlines()), s.text()
        assert "Activated Blood Language Guide" not in s.text()
        s.send(b"\r")
        s.wait_for("Activated Blood Language Guide")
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
        s.wait_for("1 marked")
        assert "●" in line_containing(s, "Blood Language Guide"), s.text()
        s.send(b"\x1b")
        s.wait_until(lambda t: "1 marked" not in t, "mark cleared")

        s.send(b"gg")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 2 marked")
        for title in ("Blood Language Guide", "GitHub · anomalyco/blood"):
            row = line_containing(s, title)
            assert "●" in row, row
        s.send(b"v")
        s.wait_until(lambda t: "VISUAL" not in t, "visual committed")
        assert "●" in line_containing(s, "Blood Language Guide")
        assert "●" in line_containing(s, "GitHub · anomalyco/blood")
        # A second visual pass over the already-marked range unmarks it.
        s.send(b"v")
        s.send(b"k")
        s.send(b"v")
        s.wait_until(lambda t: "●" not in line_containing(s, "Blood Language Guide"), "visual unmarked")
        assert "●" not in line_containing(s, "Blood Language Guide")
        assert "●" not in line_containing(s, "GitHub · anomalyco/blood")

        # Close two marked tabs, then bulk undo restores both in the background.
        s.send(b"gg")
        s.send(b"j")
        s.send(b" ")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("2 marked")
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


def recent_tab_cycling_scenario():
    s = Session(rows=24, cols=120)
    try:
        s.wait_for("12 tabs")
        # Make Hacker News the newest used tab without keyboard navigation
        # ambiguity: search focus, then explicit second-Enter activation.
        s.send(b"/")
        type_text(s, "hacker news")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_for("Search result focused")
        s.send(b"\r")
        s.wait_for("Activated Hacker News")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        # Ctrl+Tab cycles recent TABS (not windows): Hacker News -> Blood
        # Language Guide -> Localhost across the two mock windows.
        s.send(b"\x1b[9;5u")
        s.wait_for("Activated Blood Language Guide")
        s.send(b"\x1b[9;5u")
        s.wait_for("Activated Localhost")
        # Ctrl+Shift+Tab reverses through the stable recency ring.
        s.send(b"\x1b[9;6u")
        s.wait_for("Activated Blood Language Guide")
        # Bracket fallback mirrors both directions in legacy terminals.
        s.send(b"]")
        s.wait_for("Activated Localhost")
        s.send(b"[")
        s.wait_for("Activated Blood Language Guide")
        # Plain Tab remains unused in normal view and must not activate tabs.
        before = s.text()
        s.send(b"\t")
        s.drain(0.1)
        after = s.text()
        assert "Activated" not in after.replace("Activated Blood Language Guide", ""), after
        assert "Localhost" in after and "Blood Language Guide" in after
        s.finish()
    finally:
        s.cleanup()

def sort_view_consistency_scenario():
    s = Session(rows=30, cols=130)
    try:
        s.wait_for("12 tabs")
        s.wait_for("Manual order")
        # Domain Tree Count -> Flat must normalize to Manual and drop count label.
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.send(b"n")
        s.wait_for("Tab count ↓")
        s.send(b"t")
        s.wait_for("Idx")
        s.wait_until(
            lambda t: "Manual order" in t and "Tab count" not in t,
            "Count normalized on Flat",
        )
        # Flat-only Domain mode -> Domain Tree must normalize to Manual.
        s.send(b"n")
        s.wait_for("Name A-Z")
        s.send(b"n")
        s.wait_for("Name Z-A")
        s.send(b"n")
        s.wait_for("Domain ↑")
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.wait_until(
            lambda t: "Manual order" in t and "Domain ↑" not in t,
            "Domain normalized on Domain Tree",
        )
        # Domain Tree Count -> Native Groups must normalize to Manual.
        s.send(b"n")
        s.wait_for("Tab count ↓")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.wait_until(
            lambda t: "Manual order" in t and "Tab count" not in t,
            "Count normalized on Native Groups",
        )
        # Native cycle contains only supported shared modes.
        for label in ("Name A-Z", "Name Z-A", "Recently used ↓", "Oldest first ↑", "Pinned first", "Active first", "Manual order"):
            s.send(b"n")
            s.wait_for(label)
            assert "Tab count" not in s.text() and "Domain ↑" not in s.text(), s.text()
        # Repeated view switches do not resurrect unsupported modes.
        s.send(b"T")
        s.wait_for("Idx")
        s.wait_for("Manual order")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.wait_for("Manual order")
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.wait_for("Manual order")
        s.finish()
    finally:
        s.cleanup()


def main():
    search_is_idle_and_enter_scenario()
    markers_and_bulk_undo_scenario()
    recent_tab_cycling_scenario()
    sort_view_consistency_scenario()
    print("TUI stabilization controls PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
