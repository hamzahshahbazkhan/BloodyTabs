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
        s.wait_for("Mock Chromium")
        s.wait_for("2.Domains")
        s.wait_for("3.Groups")
        s.wait_for("4.Resources")
        footer = footer_line(s)
        assert "/ Search" in footer and "Space Mark" in footer and "q Quit" in footer
        assert "w Wake" not in footer and "…" not in footer
        assert "12 tabs" in line_with(s, "12 tabs") and "Mock data" in s.text()

        s.resize(rows=24, cols=100)
        s.wait_for("Manual order")
        s.wait_for("Enter Activate")
        footer = footer_line(s)
        assert "/ Search" in footer and "? Help" in footer and "q Quit" in footer
        assert "Space Mark" in footer and "n/N Sort" in footer and "? Help" in footer
        assert "i Details" in footer
        assert "j/k Rows" not in footer and "…" not in footer
        assert "Mock data" in s.text()

        s.resize(rows=24, cols=80)
        s.wait_for("Mock Chromium")
        assert "Search tabs" not in s.text()
        footer = footer_line(s)
        assert "/ Search" in footer and "? Help" in footer and "Space Mark" in footer
        assert "n/N Sort" in footer and "w Wake" not in footer
        assert "m Move" in footer and "s Sleep" in footer
        assert "…" not in footer
        assert "…" not in line_with(s, "12 tabs")

        s.resize(rows=20, cols=60)
        s.wait_for("Mock Chromium")
        assert "Search tabs" not in s.text()
        footer = footer_line(s)
        assert "/ Search" in footer and "Space Mark" in footer and "n/N Sort" in footer
        assert "? Help" in footer and "m Move" not in footer and "s Sleep" not in footer and "…" not in footer
        summary = line_with(s, "12 tabs")
        assert "12 tabs · 2 windows" in summary and "Manual order" in summary

        s.resize(rows=12, cols=44)
        s.wait_for("Mock Chromium")
        s.wait_for("Manual")
        footer = footer_line(s)
        assert "/ Search" in footer and "Space Mark" in footer
        assert "Enter Activate" in footer and "? Help" in footer
        assert "m Move" not in footer and "s Sleep" not in footer and "n/N Sort" not in footer and "q Quit" not in footer and "…" not in footer
        summary = line_with(s, "12 tabs")
        assert "12 tabs · 2 windows" in summary and "Manual" in summary and "…" not in summary

        s.resize(rows=24, cols=20)
        s.wait_for("● on")
        s.wait_for("/ Search")
        assert "Idx" not in s.text()
        assert "State" not in s.text()
        assert "Title" in s.text()
        assert "…" not in footer_line(s)
        assert "12 tabs" in line_with(s, "12 tabs")

        s.resize(rows=5, cols=20)
        s.wait_for("Window 1")
        assert "● on" in s.text().splitlines()[0]
        assert "Title" in s.text()
        assert "/ Search" not in s.text()

        s.resize(rows=24, cols=100)
        s.wait_for("Window 1")
        s.wait_for("Mock Chromium")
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
        s.wait_for("Mock Chromium")
        s.wait_for("/ Search")
        assert "…" not in line_with(s, "Browser filter")

        s.resize(rows=5, cols=80)
        s.wait_for("Browser filter: Mock Chromium")
        s.wait_for("Mock Chromium")
        assert "/ Search" not in s.text()
        assert "…" not in line_with(s, "Browser filter")

        s.resize(rows=3, cols=80)
        s.wait_for("Browser filter: Mock Chromium")
        s.wait_for("Mock Chromium")
        assert "/ Search" not in s.text()
        assert "…" not in line_with(s, "Browser filter")

        # Error feedback remains visible at very short heights too.
        s.resize(rows=24, cols=100)
        s.wait_for("12 tabs")
        s.send(b"s")
        s.wait_for("Cannot sleep")
        s.wait_for("active tab")
        s.resize(rows=4, cols=80)
        s.wait_for("Cannot sleep")
        s.wait_for("Mock Chromium")
        assert "…" not in line_with(s, "Cannot sleep")
        s.resize(rows=24, cols=100)
        s.wait_for("Window 1")
        s.finish()
    finally:
        s.cleanup()


def mode_footer_scenario():
    s = Session(rows=30, cols=150)
    try:
        s.wait_for("12 tabs")
        s.send(b"2")
        s.wait_for("Domain tree")
        s.send(b"L")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l Fold/Expand" in footer
        assert "Esc tabs" in footer and "1–4 views" in footer
        assert "? help" in footer and "…" not in footer

        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"h")
        s.wait_absent("Blood Language Guide")
        s.wait_for("1 marked")
        s.wait_for("●")
        assert "…" not in footer_line(s)

        s.resize(rows=24, cols=80)
        s.wait_for("Domain tree")
        s.wait_for("●")
        footer = footer_line(s)
        assert "x Close" in footer and "Esc Clear" in footer and "…" not in footer
        assert "●" in s.text()

        s.resize(rows=12, cols=44)
        s.wait_for("Mock Chromium")
        s.wait_for("1 marked")
        s.wait_for("●")
        footer = footer_line(s)
        assert "x Close" in footer and "s Sleep" in footer
        assert "? Help" in footer and "…" not in footer

        s.send(b"1")
        s.wait_for("Window 1")
        s.send(b"\x1b")
        s.wait_until(lambda t: "1 marked" not in t, "marks cleared")
        s.resize(rows=24, cols=100)
        s.wait_for("Mock Chromium")
        s.send(b"3")
        s.wait_for("Native groups")
        s.send(b"L")
        footer = footer_line(s)
        assert "j/k move" in footer and "h/l Fold/Expand" in footer
        assert "Esc/1–4 tabs/views" in footer and "Space mark" in footer
        assert "v visual" in footer and "x p s m" not in footer, footer
        if "s Sleep" in footer:
            assert "m move" in footer, footer
        assert "…" not in footer

        # Mark and visual selections are both visible in Native Groups.
        s.send(b"j")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("1 marked")
        s.wait_for("●")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 2 marked")
        assert "SEL 2" not in s.text()
        s.wait_for("●")
        s.send(b"\x1b")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode cleared in Native Groups")
        s.wait_for("1 marked")

        s.resize(rows=12, cols=44)
        s.wait_for("Native groups")
        footer = footer_line(s)
        assert "x Close" in footer and "? Help" in footer
        assert "…" not in footer

        s.send(b"1")
        s.wait_for("Window 1")
        s.resize(rows=24, cols=100)
        s.wait_for("Mock Chromium")
        s.send(b"4")
        s.wait_for("RESOURCE MONITOR")
        footer = footer_line(s)
        assert "Esc tabs" in footer and "←/→ Browser" in footer
        assert "b Browser" in footer and "j/k select" in footer and "m memory" in footer
        assert "? help" in footer and "…" not in footer

        s.resize(rows=12, cols=44)
        s.wait_for("RESOURCE")
        s.wait_for("CPU")
        s.wait_for("RSS")
        footer = footer_line(s)
        assert "Esc tabs" in footer and "←/→ Browser" in footer
        assert "b Browser" in footer and "? help" in footer
        assert "Enter open" not in footer and "…" not in footer

        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.resize(rows=24, cols=100)
        s.wait_for("Mock Chromium")
        s.finish()
    finally:
        s.cleanup()


def search_visual_selection_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b" ")
        s.wait_for("1 marked")

        # Filtering out a marked tab surfaces the hidden selection count.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.wait_for("1 marked · 1 hidden")
        footer = footer_line(s)
        assert "Search  github▌" in footer and "Esc Clear marks" in footer
        assert "/ Search" not in footer and "…" not in footer
        # Esc clears active marks first, keeping search/filter active.
        s.send(b"\x1b")
        s.wait_until(lambda t: "1 marked" not in t and "Search  github▌" in footer_line(s) and "1 of 12 tabs" in t, "mark cleared before query")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Empty filtered state explains retained hidden selections.
        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"/")
        type_text(s, "zzzz")
        s.wait_for("No tabs match")
        s.wait_for("1 marked · 1 hidden")
        # First Esc clears the mark while keeping the empty search/filter; next
        # Esc clears query and restores the full list.
        s.send(b"\x1b")
        s.wait_until(lambda t: "1 marked" not in t and "No tabs match" in t, "mark cleared before empty query")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.send(b"\x1b[H")
        s.wait_for("Blood Language Guide")
        s.send(b" ")
        s.wait_for("1 marked")

        # Visual range stays distinct from the independent mark.
        s.send(b"j")
        s.send(b"v")
        s.wait_for("VISUAL")
        footer = footer_line(s)
        assert "j/k Extend" in footer and "v Finish" in footer
        assert "Esc Cancel" in footer and "? Help" in footer
        assert "…" not in footer
        s.send(b"j")
        s.wait_for("VISUAL · 3 marked")
        assert "SEL" not in s.text()
        s.send(b"v")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode ended")
        s.wait_for("3 marked")
        s.send(b"\x1b")
        s.wait_until(lambda t: " marked" not in t, "marks cleared")

        # Narrow search state keeps compact syntax readable without old idle row/footer.
        s.resize(rows=20, cols=60)
        assert "Search tabs" not in s.text()
        s.send(b"/")
        s.wait_for("Search  ▌")
        s.wait_for("12 matches")
        footer = footer_line(s)
        assert "Search  ▌" in footer and "…" not in footer
        assert "/ Search" not in footer
        type_text(s, "is:zzz")
        s.wait_for("Invalid filter")
        s.wait_for("Syntax: is: domain: window: group:")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Narrow visual state keeps visual legend visible without ellipsis.
        s.resize(rows=12, cols=44)
        s.wait_for("Mock Chromium")
        s.send(b"v")
        s.wait_for("VISUAL")
        footer = footer_line(s)
        assert "VISUAL" in s.text() and "j/k Extend" in footer
        assert "Esc Cancel" in footer and "v Finish" in footer
        assert "…" not in footer
        s.send(b"\x1b")
        s.wait_until(lambda t: "VISUAL" not in t, "visual mode cleared at 44 cols")
        footer = footer_line(s)
        assert "/ Search" in footer and "…" not in footer

        s.resize(rows=24, cols=100)
        s.wait_for("Mock Chromium")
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
        s.wait_for("1 marked")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 100x24")

        s.resize(rows=20, cols=60)
        s.wait_for("1 marked")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 60x20")
        assert "…" not in footer_line(s)

        s.resize(rows=12, cols=44)
        s.wait_for("1 marked")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 44x12")
        assert "…" not in footer_line(s)
        summary = line_with(s, "1 marked")
        assert "12 tabs · 2 windows" in summary and "…" not in summary

        s.resize(rows=30, cols=150)
        s.wait_for("1 marked")
        s.wait_until(lambda _t: "Linear" in s.selected_line(["Linear"]), "selected row visible at 150x30")
        footer = footer_line(s)
        assert "x Close" in footer and "s Sleep" in footer and "…" not in footer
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
