#!/usr/bin/env python3
"""Deterministic PTY coverage for Phase 3 selection, command bars, feedback
and recent-tab cursor synchronization.

Exercises the real --mock TUI:
- contextual command bars for normal, marked, visual, filtered and filtered+marked;
- stable 80x24 body and single effective selection count;
- persistent filter with hidden marks and correct Escape hint;
- operation success/failure feedback persistence and selection/error priority;
- recent-tab cursor following with visible and filter-hidden targets.
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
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


def selected_line(s):
    for line in s.text().splitlines():
        if "▸" in line:
            return line
    return ""


def command_bar_and_selection_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        footer = footer_line(s)
        for label in ("/ Search", "Space Mark", "Enter Open", "m Move", "n Sort", "? Help", "q Quit"):
            assert label in footer, footer
        assert "w Wake" not in footer

        # Three marks keep the 20-row body, single count and marked command bar.
        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"j")
        s.send(b" ")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("3 marked")
        footer = footer_line(s)
        for label in ("x Close", "s Sleep", "p Pin", "m Move", "w Wake", "Esc Clear", "? Help"):
            assert label in footer, footer
        assert "3 marked" not in footer, footer
        assert "●" in line_with(s, "Blood Language Guide")
        assert "Window 2" in s.text()
        assert "▸" in selected_line(s)

        # Visual mode takes precedence and shows VISUAL in the summary only.
        s.send(b"v")
        s.wait_for("VISUAL · 3 marked")
        footer = footer_line(s)
        for label in ("j/k Extend", "v Finish", "Esc Cancel", "? Help"):
            assert label in footer, footer
        assert "VISUAL" not in footer, footer
        s.send(b"\x1b")
        s.wait_until(lambda t: "VISUAL" not in t and "3 marked" in t, "visual cancelled keeps marks")
        s.send(b"\x1b")
        s.wait_until(lambda t: " marked" not in t, "marks cleared")

        # Persistent filter with a hidden mark advertises the actual next Escape.
        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_until(lambda t: "FILTER github" in t and "SEARCH" not in t, "persistent filter")
        s.wait_for("1 marked · 1 hidden")
        filter_row = line_with(s, "FILTER github")
        for label in ("x Close", "s Sleep", "p Pin", "m Move", "w Wake", "Esc Clear marks", "? Help"):
            assert label in filter_row, filter_row
        assert "Esc Clear filter" not in filter_row, filter_row
        s.send(b"\x1b")
        s.wait_until(lambda t: "1 marked" not in t and "FILTER github" in t, "mark cleared before filter")
        filter_row = line_with(s, "FILTER github")
        for label in ("/ Edit filter", "Space Mark", "Enter Open", "Esc Clear filter", "? Help"):
            assert label in filter_row, filter_row
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def feedback_priority_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        # Discard guard produces a persistent failure message.
        s.send(b"s")
        s.wait_for("Cannot sleep")
        s.wait_for("active tab")
        assert "×" not in line_with(s, "Cannot sleep")  # blocking guard is a warning
        # Routine selection changes neither replace nor shrink for the error.
        s.send(b"j")
        s.send(b" ")
        s.wait_for("1 marked")
        s.wait_for("Cannot sleep")
        # A successful batch replaces the failure and shows Undo only when valid.
        s.send(b"j")
        s.send(b" ")
        s.wait_for("2 marked")
        s.send(b"x")
        s.wait_for("Close 2 selected tabs?")
        s.send(b"\r")
        s.wait_for("Closed 2 tabs · u Undo")
        s.wait_for("10 tabs")
        # Undo works from the advertised hint and messages stay in the summary.
        s.send(b"u")
        s.wait_for("Restored 2 closed tabs")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()


def recent_visible_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        s.send(b"j")
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        s.send(b"j")
        s.send(b"\r")
        s.wait_for("Activated Hacker News")
        s.send(b"]")
        s.wait_until(lambda t: "GitHub" in selected_line(s), "recent forward follows GitHub")
        s.send(b"]")
        s.wait_until(lambda t: "Blood Language Guide" in selected_line(s), "second recent follows first tab")
        s.send(b"[")
        s.wait_until(lambda t: "GitHub" in selected_line(s), "recent reverse follows GitHub")
        s.finish()
    finally:
        s.cleanup()


def recent_hidden_target_scenario():
    s = Session(rows=24, cols=80)
    try:
        s.wait_for("12 tabs")
        # Recency: tab1 (active) -> GitHub (current active).
        s.send(b"j")
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_until(lambda t: "FILTER github" in t and "SEARCH" not in t, "persistent filter")
        s.wait_for("GitHub")
        s.send(b"]")
        s.wait_until(
            lambda t: "Activated tab hidden by current filter" in t and "FILTER github" in t,
            "hidden activated target explained",
        )
        assert "GitHub" in selected_line(s), selected_line(s)
        assert "Blood Language Guide" not in s.text(), s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.wait_until(lambda t: "Blood Language Guide" in line_with(s, "Blood Language Guide") and "Active" in line_with(s, "Blood Language Guide"), "activated hidden target now visible and active")
        assert "Activated tab hidden by current filter" not in s.text(), s.text()
        assert "GitHub" in selected_line(s), selected_line(s)
        s.finish()
    finally:
        s.cleanup()


def main():
    command_bar_and_selection_scenario()
    feedback_priority_scenario()
    recent_visible_scenario()
    recent_hidden_target_scenario()
    print("TUI M20 Phase 3 selection/feedback/navigation PTY smoke: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
