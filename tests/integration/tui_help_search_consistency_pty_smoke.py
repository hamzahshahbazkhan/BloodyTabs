#!/usr/bin/env python3
"""PTY regression test for M19 Phase 3 help/footer/search consistency.

Verifies the real TUI renders scrollable mode-specific Help with an internal
close/scroll legend, accurate Resource/Tree/Native footer/help keys, shared
search syntax hints, and the corrected Search Enter copy at multiple sizes.
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


def help_scroll_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.wait_for("[All]")
        s.wait_for("/ Find shortcut")
        s.wait_for("Tab category")
        s.wait_for("j / ↓")
        s.send(b"j")
        s.wait_absent("Navigation")
        s.send(b"k")
        s.wait_for("Navigation")
        s.send(b"\x1b[F")
        s.wait_for("Quit BloodyTabs")
        s.send(b"\x1b[H")
        s.wait_for("Navigation")
        s.send(b"x")
        s.wait_for("Keyboard shortcuts")
        assert "Close 1 tab" not in s.text()
        s.send(b"?")
        s.wait_absent("Keyboard shortcuts")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def help_search_and_categories_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        # Tab selects Navigation; underlying x remains isolated in Help.
        s.send(b"\t")
        s.wait_for("[Nav]")
        s.wait_for("Move selection down")
        assert "Close selected tab" not in s.text()
        s.send(b"x")
        s.wait_for("Keyboard shortcuts")
        assert "Close 1 tab" not in s.text()

        # Search matches descriptions case-insensitively and updates live.
        s.send(b"/")
        s.wait_for("/ ▌")
        type_text(s, "BROWSER")
        s.wait_for("Cycle browser-instance filter")
        assert "No shortcuts match" not in s.text()
        s.send(b"\x1b")
        s.wait_for("/ Find shortcut")
        s.wait_for("Keyboard shortcuts")
        # Escape exits Help search first. A second Escape closes Help.
        s.send(b"\x1b")
        s.wait_absent("Keyboard shortcuts")
        s.wait_for("12 tabs")

        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.send(b"/")
        type_text(s, "zzzz")
        s.wait_for("No shortcuts match")
        s.send(b"\x1b")
        s.wait_for("Keyboard shortcuts")
        s.send(b"\x1b")
        s.wait_absent("Keyboard shortcuts")
        s.finish()
    finally:
        s.cleanup()


def mode_help_footer_scenario():
    s = Session(rows=30, cols=150)
    try:
        s.wait_for("12 tabs")

        # Resource view: footer advertises filter; help is resource-specific.
        s.send(b"r")
        s.wait_for("RESOURCE MONITOR")
        s.wait_for("b filter")
        s.send(b"?")
        s.wait_for("Resource monitor shortcuts")
        s.wait_for("Sort by memory")
        s.wait_for("Cycle browser-instance filter")
        s.wait_for("j/k ↑↓")
        assert "Activate selected tab" not in s.text()
        assert "Toggle Domain Tree" not in s.text()
        s.send(b"\x1b")
        s.wait_absent("Resource monitor shortcuts")
        s.wait_for("RESOURCE MONITOR")
        s.send(b"r")
        s.wait_for("12 tabs")

        # Domain Tree help includes the Native Groups switch and scroll legend.
        s.send(b"t")
        s.wait_for("Domain tree")
        s.wait_for("T groups")
        s.send(b"?")
        s.wait_for("Domain Tree shortcuts")
        s.send(b"\t" * 6)
        s.wait_for("Switch to Native Groups view")
        s.wait_for("Return to the flat tab list")
        s.wait_for("j/k ↑↓")
        s.send(b"?")
        s.wait_absent("Domain Tree shortcuts")
        s.send(b"t")
        s.wait_for("Idx")

        # Native Groups footer/help expose active-selection and filter keys.
        s.send(b"T")
        s.wait_for("Native groups")
        s.wait_for("x p s m w act")
        s.wait_for("n/b sort/filter")
        s.send(b"?")
        s.wait_for("Native Groups shortcuts")
        s.send(b"\t" * 7)
        s.wait_for("Create group from selected/marked tabs")
        s.wait_for("Remove group / ungroup all tabs")
        s.wait_for("j/k ↑↓")
        s.send(b"\x1b")
        s.wait_absent("Native Groups shortcuts")
        s.finish()
    finally:
        s.cleanup()


def search_hints_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        assert "Search tabs" not in s.text()
        assert "Search  ▌" not in s.text()

        s.send(b"/")
        s.wait_for("Search  ▌")
        s.wait_for("Type to filter")
        s.wait_for("12 matches")
        s.wait_for("Enter Focus first")
        s.wait_for("Tab Actions")
        assert "Enter apply" not in s.text()
        type_text(s, "zzzz")
        s.wait_for("No tabs match")
        s.wait_for("Try a different title or domain.")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Narrow layout keeps the search bar responsive without clipping.
        s.resize(rows=20, cols=60)
        assert "Search tabs" not in s.text()
        s.send(b"/")
        s.wait_for("Search  ▌")
        s.wait_for("12 matches")
        type_text(s, "is:zzz")
        s.wait_for("Invalid filter")
        s.wait_for("Unknown filter “is:zzz”")
        s.wait_for("Syntax: is: domain: window: group:")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # First Enter focuses the search result without activation and keeps
        # the filter; a second Enter in the normal list activates explicitly.
        s.resize(rows=24, cols=100)
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.wait_for("1 match")
        s.send(b"\r")
        s.wait_for("Filter  github")
        assert "Search result focused" not in s.text()
        assert "Activated GitHub" not in s.text()
        s.wait_until(lambda t: "Enter Focus" not in t, "search Enter copy leaves search mode")
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def help_resize_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.send(b"\x1b[F")
        s.wait_for("Quit BloodyTabs")
        s.send(b"\x1b[H")
        s.wait_for("Navigation")

        # Resize while Help owns input: normal -> narrow -> compact -> normal.
        s.resize(rows=12, cols=60)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("j/k ↑↓")
        s.wait_for("Tab cat")
        s.resize(rows=12, cols=44)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("j/k ↑↓")
        s.wait_for("Tab cat")
        s.resize(rows=4, cols=80)
        s.wait_for("Shortcuts clipped")
        s.wait_for("Esc / ? close")
        s.send(b"j")
        assert "Shortcuts clipped" in s.text()
        s.resize(rows=24, cols=100)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("j/k ↑↓")
        s.send(b"\x1b[H")
        s.wait_for("Navigation")
        s.send(b"\x1b")
        s.wait_absent("Keyboard shortcuts")
        s.wait_for("12 tabs")

        # Ultra-narrow compact help stays visible and dismissible.
        s.resize(rows=5, cols=20)
        s.send(b"?")
        s.wait_for("Help")
        s.wait_for("Esc/?")
        s.send(b"\x1b")
        s.wait_absent("Esc/?")
        s.finish()
    finally:
        s.cleanup()


def main():
    if not os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bloodytabs")):
        print("error: missing executable: bloodytabs", file=sys.stderr)
        return 2
    help_scroll_scenario()
    mode_help_footer_scenario()
    search_hints_scenario()
    help_resize_scenario()
    print("TUI help/search consistency PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
