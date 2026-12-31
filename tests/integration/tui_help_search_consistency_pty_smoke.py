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
        s.wait_for("j/k scroll")
        s.wait_for("?/Esc close")
        assert "Search filters" not in s.text()
        assert "Quit BloodyTabs" not in s.text()

        # One-line scroll moves the visible window.
        s.send(b"j")
        s.wait_absent("Navigation")
        s.send(b"k")
        s.wait_for("Navigation")

        # Page down reveals filter syntax and lower shortcuts; second page
        # reaches the final Quit row.
        s.send(b"\x1b[6~")
        s.wait_for("Search filters")
        s.wait_for("fields")
        s.wait_for("group:title · untitled · color")
        s.wait_for("Marks and legend")
        s.wait_for("Marked tab/group/window")
        assert "Quit BloodyTabs" not in s.text()
        s.send(b"\x1b[6~")
        s.wait_for("Toggle this help")
        s.wait_for("Quit BloodyTabs")
        s.send(b"\x1b[H")
        s.wait_until(lambda t: "Navigation" in t and "Quit BloodyTabs" not in t, "Home scrolls to top")
        s.send(b"\x1b[F")
        s.wait_for("Quit BloodyTabs")
        s.wait_for("j/k scroll")
        s.send(b"?")
        s.wait_absent("Keyboard shortcuts")
        s.wait_for("12 tabs")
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
        s.wait_for("j/k scroll")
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
        s.send(b"\x1b[F")
        s.wait_for("Switch to Native Groups view")
        s.wait_for("Return to the flat tab list")
        s.wait_for("j/k scroll")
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
        s.send(b"\x1b[F")
        s.wait_for("Close (scope shown)/pin/discard/move/wake")
        s.wait_for("Cycle sort (no domain/count) / browser filter")
        s.wait_for("Sends update_tab_group collapsed state")
        s.wait_for("j/k scroll")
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
        s.wait_for("j/k scroll")
        s.wait_for("?/Esc close")
        s.resize(rows=12, cols=44)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("j/k scroll")
        s.wait_for("?/Esc close")
        s.send(b"\x1b[F")
        s.wait_for("Quit BloodyTabs")
        s.resize(rows=4, cols=80)
        s.wait_for("Shortcuts clipped")
        s.wait_for("Esc / ? close")
        s.send(b"j")
        assert "Shortcuts clipped" in s.text()
        s.resize(rows=24, cols=100)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("j/k scroll")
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
