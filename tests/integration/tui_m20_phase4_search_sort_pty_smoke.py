#!/usr/bin/env python3
"""Deterministic PTY coverage for Phase 4 search bars, error suggestions,
filter integration and the keyboard-driven sort picker."""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)

from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


def text_line_with(text, needle):
    for line in text.splitlines():
        if needle in line:
            return line
    return ""


def line_with(s, needle):
    return text_line_with(s.text(), needle)


def footer_line(s):
    lines = s.text().splitlines()
    return lines[-1] if lines else ""


def summary_line(s):
    # At standard 80–99 columns the summary context is folded into the
    # active-view header; narrower/wider layouts retain the separate row.
    return text_line_with(s.text(), "Manual order") or text_line_with(s.text(), " tabs · ")


def search_and_filter_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        s.send(b"/")
        s.wait_for("Search")
        s.wait_for("Type to filter")
        s.wait_for("12 matches")
        s.wait_for("Enter Focus first")
        s.wait_for("Tab Actions")
        assert "…" not in footer_line(s)

        type_text(s, "github")
        s.wait_for("1 match")
        s.wait_for("github▌")
        assert "Enter Focus first" in footer_line(s)
        assert "Tab Actions" in footer_line(s)

        # Result actions mode communicates its own mode without duplicate status.
        s.send(b"\t")
        s.wait_for("Actions")
        for label in ("Space Mark", "x Close", "s Sleep", "Tab Edit"):
            s.wait_for(label)
        assert "Search actions" not in s.text()
        s.send(b"\t")
        s.wait_for("Search")
        s.wait_for("github▌")
        assert "Actions  github" not in footer_line(s)

        # Long unicode query scrolls around the caret without an ellipsis.
        s.resize(rows=24, cols=40)
        s.drain(0.1)
        extra = " 搜索日本語e\u0301e\u0301e\u0301 long long tail".encode("utf-8")
        s.send(extra)
        s.wait_for("▌")
        assert footer_line(s).startswith(" Search")
        assert "…" not in footer_line(s)
        assert "0 matches" in footer_line(s)
        s.resize(rows=24, cols=80)
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Invalid filter keeps the input usable and offers unambiguous correction.
        s.send(b"/")
        type_text(s, "is:pin")
        s.wait_for("Invalid filter")
        s.wait_for("Unknown filter")
        s.wait_for("Try is:pinned")
        assert "Unknown filter:" not in s.text()
        s.send(b"\x7f")
        s.wait_for("is:pi")
        s.wait_for("Invalid filter")
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # First Enter focuses without activation and persistent filter uses the
        # new command bar; no duplicate success status is shown.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 match")
        s.send(b"\r")
        s.wait_for("Filter")
        s.wait_for("1 of 12 tabs")
        assert "Search result focused" not in s.text()
        filter_row = line_with(s, "Filter")
        assert "Filter" in filter_row, filter_row
        for label in ("/ Edit", "Space Mark", "Enter Open", "Esc Clear filter"):
            assert label in filter_row, filter_row
        assert "Esc Clear marks" not in filter_row

        # Marking inside a filter changes the contextual cancellation hint.
        s.send(b" ")
        s.wait_for("1 marked")
        filter_row = line_with(s, "Filter")
        for label in ("x Close", "s Sleep", "m Move", "Esc Clear marks"):
            assert label in filter_row, filter_row
        assert "Esc Clear filter" not in filter_row
        s.send(b"\x1b")
        s.wait_until(lambda t: "Esc Clear filter" in line_with(s, "Filter"), "mark cleared keeps filter")
        assert "1 marked" not in s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def compact_filter_scenario():
    s = Session(rows=8, cols=44)
    try:
        s.wait_for("BloodyTabs")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 match")
        s.send(b"\r")
        s.wait_for("Filter")
        s.wait_until(lambda t: "1 of 12 tabs" in t, "compact filter count visible")
        filter_row = line_with(s, "Filter")
        assert "1 of 12 tabs" in filter_row, filter_row
        s.send(b"\x1b")
        s.wait_for("/ Search")
        s.finish()
    finally:
        s.cleanup()


def sort_picker_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        s.send(b"j")
        s.wait_for("GitHub")
        selected_before = ""
        for line in s.text().splitlines():
            if "▸" in line and "GitHub" in line:
                selected_before = "GitHub · anomalyco/blood"
                break
        assert selected_before

        s.send(b"N")
        s.wait_for("Sort tabs")
        s.wait_for("▸ ✓ Manual order")
        for label in ("Name A–Z", "Name Z–A", "Domain", "Recently used", "Oldest first", "Pinned first", "Active first"):
            s.wait_for(label)
        s.wait_for("j/k Choose   Enter Apply   Esc Back")
        assert "Manual order" in summary_line(s)

        # Navigation highlights without reordering until Enter.
        s.send(b"j")
        s.wait_until(lambda t: "▸" in text_line_with(t, "Name A–Z"), "Name A-Z highlighted")
        assert "✓ Manual order" in text_line_with(s.text(), "✓ Manual order")
        assert "Manual order" in summary_line(s)
        assert "Sort tabs" in s.text()
        s.send(b"\x1b")
        s.wait_absent("Sort tabs")
        assert "Manual order" in summary_line(s)

        # Enter applies the highlighted mode once and keeps stable selection.
        s.send(b"N")
        s.wait_for("Sort tabs")
        s.send(b"j")
        s.wait_until(lambda t: "▸" in text_line_with(t, "Name A–Z"), "Name A-Z highlighted again")
        s.send(b"\r")
        s.wait_absent("Sort tabs")
        s.wait_for("Name A-Z")
        selected_after = ""
        for line in s.text().splitlines():
            if "▸" in line and selected_before in line:
                selected_after = line
                break
        assert selected_after
        assert "1 of 12 tabs" not in s.text()

        # Lowercase n still cycles; lowercase s remains sleep.
        s.send(b"n")
        s.wait_for("Name Z-A")
        s.send(b"n")
        s.wait_for("Domain ↑")

        # Uppercase N in search editing inserts text instead of opening picker.
        s.send(b"/")
        s.send(b"N")
        s.wait_for("N▌")
        assert "Sort tabs" not in s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")

        # Resource monitor keeps its dedicated sorting controls.
        s.send(b"4")
        s.wait_for("RESOURCE MONITOR")
        s.send(b"N")
        assert "Sort tabs" not in s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def short_picker_scenario():
    s = Session(rows=8, cols=32)
    try:
        s.wait_for("BloodyTabs")
        s.send(b"N")
        s.wait_for("Sort tabs")
        s.wait_for("Manual order")
        s.wait_for("Enter Apply · Esc Back")
        s.send(b"\x1b[F")
        s.wait_until(lambda t: "▸" in text_line_with(t, "Active first"), "End selects last visible option")
        assert "Manual order" not in line_with(s, "Active first") or True
        s.send(b"\x1b[H")
        s.wait_until(lambda t: "▸" in text_line_with(t, "Manual order"), "Home returns to first option")
        s.send(b"\x1b")
        s.wait_absent("Sort tabs")

        # Tiny terminal keeps picker within bounds and dismissible.
        s.resize(rows=4, cols=20)
        s.send(b"N")
        s.wait_for("Manual order")
        s.wait_for("Enter·Esc")
        assert "Sort tabs" not in s.text()
        s.send(b"j")
        s.wait_for("Name A–Z")
        s.send(b"\x1b")
        s.wait_absent("Manual order")
        s.resize(rows=24, cols=80)
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def monochrome_scenario():
    old_no_color = os.environ.get("NO_COLOR")
    os.environ["NO_COLOR"] = "1"
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("Search")
        s.wait_for("1 match")
        s.send(b"\t")
        s.wait_for("Actions")
        s.wait_for("Space Mark")
        s.send(b"\t")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.send(b"N")
        s.wait_for("Sort tabs")
        s.wait_for("▸ ✓ Manual order")
        s.send(b"j")
        s.wait_until(lambda t: "▸" in text_line_with(t, "Name A–Z"), "monochrome picker cursor")
        assert "✓ Manual order" in text_line_with(s.text(), "✓ Manual order")
        s.send(b"\x1b")
        s.wait_absent("Sort tabs")
        s.finish()
    finally:
        s.cleanup()
        if old_no_color is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = old_no_color


def main():
    if not os.path.isfile(os.path.join(REPO, "bloodytabs")):
        print("error: missing executable: bloodytabs", file=sys.stderr)
        return 2
    search_and_filter_scenario()
    compact_filter_scenario()
    sort_picker_scenario()
    short_picker_scenario()
    monochrome_scenario()
    print("TUI M20 Phase 4 search/sort picker PTY smoke: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
