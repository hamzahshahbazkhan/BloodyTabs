#!/usr/bin/env python3
"""PTY regression test for M19 Phase 4 responsive layout and selection visibility.

Verifies real built TUI rendering across 150x30, 100x24, 80x24, 60x20,
44x12, 20x24, 20x5 and very short 80x7/5/4/3 terminals: whole-hint footer
priority packing (no clipped fragments), tiered summary/header/status content,
short-height feedback retention, mode-specific Resource/Tree/Native footers,
hidden-selection indicators, Search/Visual states, and live resize while a
selection is active.
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


def footer_line(s):
    lines = s.text().splitlines()
    return lines[-1] if lines else ""


def line_with(s, needle):
    for line in s.text().splitlines():
        if needle in line:
            return line
    return ""


def footer_and_layout_scenario():
    s = Session(rows=30, cols=150)
    try:
        s.wait_for("12 tabs")
        s.wait_for("LINK connected")
        s.wait_for("BloodyTabs · tab manager")
        footer = footer_line(s)
        assert "j/k move" in footer and "Space mark" in footer and "w wake" in footer
        assert "…" not in footer
        assert "TABS 12 tabs" in line_with(s, "TABS 12 tabs") and "SOURCE mock fixture" in line_with(s, "TABS 12 tabs")

        s.resize(rows=24, cols=100)
        s.wait_for("SORT manual")
        s.wait_for("Enter open")
        footer = footer_line(s)
        assert "j/k move" in footer and "/ search" in footer and "? help" in footer
        assert "q quit" in footer and "Space mark" in footer and "n sort" in footer
        assert "…" not in footer
        assert "SOURCE mock fixture" in line_with(s, "TABS 12 tabs")

        s.resize(rows=24, cols=80)
        s.wait_for("LINK connected")
        assert "Search tabs" not in s.text()
        footer = footer_line(s)
        assert "j/k move" in footer and "/ search" in footer and "? help" in footer
        assert "Space mark" in footer and "n sort" in footer and "w wake" not in footer
        assert "…" not in footer
        assert "…" not in line_with(s, "TABS 12 tabs")

        s.resize(rows=20, cols=60)
        s.wait_for("LINK connected")
        assert "Search tabs" not in s.text()
        footer = footer_line(s)
        assert "j/k move" in footer and "/ search" in footer and "? help" in footer
        assert "Space mark" in footer and "…" not in footer
        summary = line_with(s, "LINK connected")
        assert "TABS 12 tabs" in summary and "SORT manual" in summary

        s.resize(rows=12, cols=44)
        s.wait_for("LINK online")
        s.wait_for("SORT manual")
        footer = footer_line(s)
        assert "j/k move" in footer and "/ search" in footer
        assert "Enter open" in footer and "? help" in footer
        assert "q quit" not in footer and "…" not in footer
        summary = line_with(s, "LINK online")
        assert "12 tabs" in summary and "…" not in summary

        s.resize(rows=24, cols=20)
        s.wait_for("LINK on")
        s.wait_for("j/k move")
        assert "Idx" not in s.text()
        assert "Status" not in s.text()
        assert "Title" in s.text()
        assert "…" not in footer_line(s)
        assert "12 tabs" in line_with(s, "12 tabs")

        s.resize(rows=5, cols=20)
        s.wait_for("WINDOW 1")
        assert "LINK on" in s.text().splitlines()[0]
        assert "Title" in s.text()
        assert "j/k move" not in s.text()

        s.resize(rows=24, cols=100)
        s.wait_for("Idx")
        s.wait_for("LINK connected")
        s.finish()
    finally:
        s.cleanup()


def short_height_status_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"b")
        s.wait_for("Browser filter: Mock Chromium")

        # Status stays visible and header carries connection state at short
        # heights where summary/footer are intentionally compressed.
        s.resize(rows=7, cols=80)
        s.wait_for("Browser filter: Mock Chromium")
        s.wait_for("LINK connected")
        s.wait_for("j/k move")
        assert "…" not in line_with(s, "Browser filter")

        s.resize(rows=5, cols=80)
        s.wait_for("Browser filter: Mock Chromium")
        s.wait_for("LINK connected")
        assert "j/k move" not in s.text()
        assert "…" not in line_with(s, "Browser filter")

        s.resize(rows=3, cols=80)
        s.wait_for("Browser filter: Mock Chromium")
        s.wait_for("LINK connected")
        assert "j/k move" not in s.text()
        assert "…" not in line_with(s, "Browser filter")

        # Error feedback remains visible at very short heights too.
        s.resize(rows=24, cols=100)
        s.wait_for("12 tabs")
        s.send(b"s")
        s.wait_for("Cannot discard")
        s.wait_for("active tab")
        s.resize(rows=4, cols=80)
        s.wait_for("Cannot discard")
        s.wait_for("LINK connected")
        assert "…" not in line_with(s, "Cannot discard")
        s.resize(rows=24, cols=100)
        s.wait_for("Idx")
        s.finish()
    finally:
        s.cleanup()


def mode_footer_scenario():
    s = Session(rows=30, cols=150)
    try:
        s.wait_for("12 tabs")
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.send(b"L")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l fold" in footer
        assert "Esc/t tabs" in footer and "T groups" in footer
        assert "? help" in footer and "…" not in footer

        s.send(b" ")
        s.wait_for("Selected 1 tab in blood-lang.org")
        s.send(b"h")
        s.wait_absent("Blood Language Guide")
        s.wait_for("SEL 1")
        s.wait_for("●")
        assert "…" not in footer_line(s)

        s.resize(rows=24, cols=80)
        s.wait_for("DOMAIN TREE")
        s.wait_for("T groups")
        footer = footer_line(s)
        assert "Esc/t tabs" in footer and "? help" in footer and "…" not in footer
        assert "●" in s.text()

        s.resize(rows=12, cols=44)
        s.wait_for("LINK online")
        s.wait_for("SEL 1")
        s.wait_for("●")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l fold" in footer
        assert "Enter open" in footer and "Esc/t tabs" in footer
        assert "…" not in footer

        s.send(b"t")
        s.wait_for("Idx")
        s.send(b"\x1b")
        s.wait_for("Selection cleared")
        s.resize(rows=24, cols=100)
        s.wait_for("LINK connected")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.send(b"L")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l fold" in footer
        assert "Esc/T tabs" in footer and "Space mark" in footer
        assert "v visual" in footer and "x p s m w act" in footer
        assert "n/b sort/filter" in footer and "…" not in footer

        # Mark and visual selections are both visible in Native Groups.
        s.send(b"j")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("SEL 1")
        s.wait_for("●")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 2 selected")
        s.wait_for("SEL 2")
        s.wait_for("●")
        s.send(b"\x1b")
        s.wait_for("Visual selection cancelled")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode cleared in Native Groups")
        s.wait_for("SEL 1")

        s.resize(rows=12, cols=44)
        s.wait_for("NATIVE GROUPS")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l fold" in footer
        assert "Esc/T tabs" in footer and "? help" in footer
        assert "…" not in footer

        s.send(b"T")
        s.wait_for("Idx")
        s.resize(rows=24, cols=100)
        s.wait_for("LINK connected")
        s.send(b"r")
        s.wait_for("RESOURCE MONITOR")
        footer = footer_line(s)
        assert "r/Esc tabs" in footer and "j/k select" in footer
        assert "b filter" in footer and "m memory" in footer
        assert "? help" in footer and "…" not in footer

        s.resize(rows=12, cols=44)
        s.wait_for("RESOURCE")
        s.wait_for("CPU")
        s.wait_for("MEM")
        footer = footer_line(s)
        assert "r/Esc tabs" in footer and "j/k select" in footer
        assert "b filter" in footer and "? help" in footer
        assert "Enter open" not in footer and "…" not in footer

        s.send(b"r")
        s.wait_for("12 tabs")
        s.resize(rows=24, cols=100)
        s.wait_for("LINK connected")
        s.finish()
    finally:
        s.cleanup()


def search_visual_selection_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b" ")
        s.wait_for("SEL 1")

        # Filtering out a marked tab surfaces the hidden selection count.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.wait_for("SEL 1 (1 hidden)")
        footer = footer_line(s)
        assert "SEARCH" in footer and "Esc clear" in footer
        assert "j/k move" not in footer and "…" not in footer
        # Esc clears active marks first, keeping search/filter active.
        s.send(b"\x1b")
        s.wait_for("Selection cleared")
        s.wait_until(lambda t: "SEL 1" not in t and "SEARCH" in footer_line(s) and "1 of 12 tabs" in t, "mark cleared before query")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Empty filtered state explains retained hidden selections.
        s.send(b" ")
        s.wait_for("SEL 1")
        s.send(b"/")
        type_text(s, "zzzz")
        s.wait_for("No tabs match")
        s.wait_for("SEL 1 (1 hidden) kept")
        # First Esc clears the mark while keeping the empty search/filter; next
        # Esc clears query and restores the full list.
        s.send(b"\x1b")
        s.wait_for("Selection cleared")
        s.wait_until(lambda t: "SEL 1" not in t and "No tabs match" in t, "mark cleared before empty query")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.send(b"\x1b[H")
        s.wait_for("Blood Language Guide")
        s.send(b" ")
        s.wait_for("SEL 1")

        # Visual range stays distinct from the independent mark.
        s.send(b"j")
        s.send(b"v")
        s.wait_for("VISUAL")
        footer = footer_line(s)
        assert "VISUAL" in footer and "j/k ↑↓ extend" in footer
        assert "Esc cancel" in footer and "v keep" in footer
        assert "…" not in footer
        s.send(b"j")
        s.wait_for("VISUAL · 3 selected")
        s.wait_for("SEL 3")
        s.send(b"v")
        s.wait_for("Visual selection kept")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode ended")
        s.wait_for("SEL 3")
        s.send(b"\x1b")
        s.wait_for("Selection cleared")
        s.wait_until(lambda t: "SEL " not in t, "marks cleared")

        # Narrow search state keeps compact syntax readable without old idle row/footer.
        s.resize(rows=20, cols=60)
        assert "Search tabs" not in s.text()
        s.send(b"/")
        s.wait_for("Filter · is:domain:window:group:")
        footer = footer_line(s)
        assert "SEARCH" in footer and "…" not in footer
        assert "j/k move" not in footer
        type_text(s, "is:zzz")
        s.wait_for("Invalid filter")
        s.wait_for("Syntax: is: domain: window: group:")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Narrow visual state keeps visual legend visible without ellipsis.
        s.resize(rows=12, cols=44)
        s.wait_for("LINK online")
        s.send(b"v")
        s.wait_for("VISUAL")
        footer = footer_line(s)
        assert "VISUAL" in footer and "j/k ↑↓ extend" in footer
        assert "Esc cancel" in footer and "v keep" in footer
        assert "…" not in footer
        s.send(b"\x1b")
        s.wait_for("Visual selection cancelled")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode cleared at 44 cols")
        footer = footer_line(s)
        assert "j/k move" in footer and "? help" in footer and "…" not in footer

        s.resize(rows=24, cols=100)
        s.wait_for("LINK connected")
        s.finish()
    finally:
        s.cleanup()


def resize_selection_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        for _ in range(4):
            s.send(b"j")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "tab 5 selected")
        s.send(b" ")
        s.wait_for("SEL 1")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 100x24")

        s.resize(rows=20, cols=60)
        s.wait_for("SEL 1")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 60x20")
        assert "…" not in footer_line(s)

        s.resize(rows=12, cols=44)
        s.wait_for("SEL 1")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 44x12")
        assert "…" not in footer_line(s)
        summary = line_with(s, "LINK online")
        assert "SEL 1" in summary and "…" not in summary

        s.resize(rows=30, cols=150)
        s.wait_for("SEL 1")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 150x30")
        footer = footer_line(s)
        assert "j/k move" in footer and "w wake" in footer and "…" not in footer
        s.finish()
    finally:
        s.cleanup()


def main():
    if not os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bloodytabs")):
        print("error: missing executable: bloodytabs", file=sys.stderr)
        return 2
    footer_and_layout_scenario()
    short_height_status_scenario()
    mode_footer_scenario()
    search_visual_selection_scenario()
    resize_selection_scenario()
    print("TUI responsive layout/selection PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
