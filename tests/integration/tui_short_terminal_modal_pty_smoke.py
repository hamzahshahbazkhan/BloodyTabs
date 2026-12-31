#!/usr/bin/env python3
"""PTY regression test for BUG-082 short-terminal modal safety.

Runs the real BloodyTabs binary in --mock mode at very short terminal heights
and verifies that MovePicker/AddPicker never confirm invisible targets, Help
stays visibly recoverable while consuming input, and live resize keeps modal
selection/visibility synchronized.
"""

import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")

sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402


class Session:
    def __init__(self, rows, cols):
        self.rows = rows
        self.cols = cols
        self.output = b""
        self.screen = TerminalScreen(rows, cols)
        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(TUI_BIN, ["bloodytabs", "--mock"], env)
        self._set_size(rows, cols)
        self.drain(0.1)

    def _set_size(self, rows, cols):
        fcntl.ioctl(
            self.fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", rows, cols, 0, 0),
        )

    def drain(self, seconds=0.1):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([self.fd], [], [], 0.03)
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.output += chunk
            self.screen.feed(chunk)

    def resize(self, rows, cols):
        self._set_size(rows, cols)
        self.rows, self.cols = rows, cols
        self.screen.rows, self.screen.cols = rows, cols
        self.screen.grid = [[" "] * cols for _ in range(rows)]
        self.screen.row = 0
        self.screen.col = 0
        self.drain(0.05)

    def text(self):
        return self.screen.text()

    def send(self, keys):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(0.1)

    def wait_for(self, needle, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.text():
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{self.text()}")

    def wait_absent(self, needle, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle not in self.text():
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {needle!r} to disappear; screen:\n{self.text()}")

    def wait_until(self, predicate, label, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if predicate(self.text()):
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def selected_line(self, keywords):
        for line in self.text().splitlines():
            if "▸" in line and any(keyword in line for keyword in keywords):
                return line
        return ""

    def header_line(self, window_label):
        for line in self.text().splitlines():
            if window_label in line and "▌" in line:
                return line
        return ""

    def finish(self):
        self.send(b"q")
        end = time.time() + 5.0
        status = None
        while time.time() < end:
            self.drain(0.05)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
            if waited == self.pid:
                break
        if status is None:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        self.cleanup()

    def cleanup(self):
        try:
            os.close(self.fd)
        except OSError:
            pass
        try:
            waited, _ = os.waitpid(self.pid, os.WNOHANG)
            if waited == 0:
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
        except OSError:
            pass


def type_text(s, text):
    for ch in text:
        s.send(ch.encode("utf-8"))


def search_select_tab(s, needle):
    s.send(b"L")
    s.send(b"/")
    type_text(s, needle)
    s.wait_for(needle)
    s.send(b"\x1b[H")
    s.send(b"\x1b[F")
    s.send(b"\x1b")
    s.wait_for("Native groups")


def select_group_named(s, name):
    s.send(b"L")
    s.send(b"/")
    type_text(s, "group:" + name.lower())
    s.wait_for(name)
    s.send(b"\x1b[H")
    s.send(b"\x1b[B")
    s.send(b"\x1b[B")
    s.send(b"\x1b")
    s.wait_for("Native groups")


def move_short_resize_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.wait_for("Window 1")
        s.send(b"m")
        s.wait_for("Move 1 tab")
        s.wait_for("FROM WINDOW 1")
        s.wait_until(
            lambda _t: "WINDOW 2" in s.selected_line(["WINDOW 2"]),
            "default WINDOW 2 target visible",
        )
        s.send(b"j")
        s.send(b"j")
        s.wait_until(
            lambda _t: "New Window" in s.selected_line(["New Window"]),
            "New Window selected at normal height",
        )

        # Resize normal -> very short while open; target stays selected/visible.
        s.resize(rows=5, cols=80)
        s.wait_for("Move 1 tab")
        s.wait_until(
            lambda _t: "New Window" in s.selected_line(["New Window"]),
            "New Window selected/visible at 80x5",
        )
        s.wait_for("Enter move · Esc cancel")
        assert "▸ WINDOW 2" not in s.text()

        # Navigation in the short viewport scrolls the selected target into view.
        s.send(b"k")
        s.wait_until(
            lambda _t: "New Group" in s.selected_line(["New Group"]),
            "New Group selected/visible at 80x5",
        )
        assert "▸ New Window" not in s.text()
        s.send(b"k")
        s.wait_until(
            lambda _t: "WINDOW 2" in s.selected_line(["WINDOW 2"]),
            "WINDOW 2 selected/visible at 80x5",
        )
        assert "▸ New Window" not in s.text()
        s.send(b"j")
        s.wait_until(
            lambda _t: "New Group" in s.selected_line(["New Group"]),
            "New Group selected again at 80x5",
        )
        s.send(b"j")
        s.wait_until(
            lambda _t: "New Window" in s.selected_line(["New Window"]),
            "New Window selected again at 80x5",
        )
        # Boundary navigation does not move beyond the last target.
        s.send(b"j")
        s.send(b"G")
        s.wait_until(
            lambda _t: "New Window" in s.selected_line(["New Window"]),
            "boundary keeps New Window selected",
        )

        # Resize short -> normal while open; full picker view returns and the
        # same selected target is still visible and confirms.
        s.resize(rows=24, cols=100)
        s.wait_for("Move 1 tab")
        s.wait_for("FROM WINDOW 1")
        s.wait_until(
            lambda _t: "New Window" in s.selected_line(["New Window"]),
            "New Window still selected after restoring height",
        )
        s.wait_until(lambda _t: "WINDOW 2" in s.text(), "full picker target list restored")
        s.send(b"\r")
        s.wait_absent("Move 1 tab")
        s.wait_for("Moved to new window")
        s.wait_for("Window 3")
        s.wait_until(lambda _t: "7 tabs" in s.header_line("Window 1"), "source window count updated")
        s.wait_until(lambda _t: "1 tab" in s.header_line("Window 3"), "new window contains moved tab")
        s.finish()
    finally:
        s.cleanup()


def move_invisible_scenario():
    s = Session(rows=2, cols=80)
    try:
        s.wait_for("Window 1")
        s.send(b"m")
        s.wait_until(lambda t: "╭" in t and "╰" in t, "modal border visible at 80x2")
        assert "WINDOW 2" not in s.text()
        # Navigation/confirmation at 2 rows cannot act on an invisible target.
        s.send(b"j")
        s.send(b"k")
        s.send(b"\r")
        s.resize(rows=24, cols=100)
        s.wait_for("Destination is not visible")
        s.wait_for("Move 1 tab")
        s.wait_for("WINDOW 2")
        s.wait_until(lambda _t: "8 tabs" in s.header_line("Window 1"), "tab was not moved")
        # Shrink again and prove Esc still dismisses the modal.
        s.resize(rows=2, cols=80)
        s.send(b"\x1b")
        s.resize(rows=24, cols=100)
        s.wait_for("Move cancelled")
        s.wait_absent("Move 1 tab")
        s.wait_until(lambda _t: "8 tabs" in s.header_line("Window 1"), "source window intact after cancel")
        s.wait_until(lambda _t: "4 tabs" in s.header_line("Window 2"), "destination window intact after cancel")
        s.finish()
    finally:
        s.cleanup()


def help_short_scenario():
    s = Session(rows=4, cols=80)
    try:
        s.wait_for("Blood Language")
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.wait_for("Esc / ? close")
        s.wait_for("Shortcuts clipped")
        # Background shortcuts are consumed while Help owns input; slash edits Help search.
        s.send(b"j")
        s.send(b"2")
        s.send(b"x")
        s.send(b"/")
        assert "Keyboard shortcuts" in s.text()
        assert "Domain tree" not in s.text()
        # Esc exits Help search, then closes Help even though shortcuts are clipped.
        s.send(b"\x1b")
        s.wait_for("Shortcuts clipped")
        s.send(b"\x1b")
        s.wait_absent("Keyboard shortcuts")
        s.wait_until(
            lambda _t: "Blood Language" in s.selected_line(["Blood Language"]),
            "background selection unchanged after help dismissal",
        )
        s.finish()
    finally:
        s.cleanup()


def help_resize_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.wait_for("Move selection down")
        s.resize(rows=4, cols=80)
        s.wait_for("Keyboard shortcuts")
        s.wait_for("Shortcuts clipped")
        # ? closes at short height as documented.
        s.send(b"?")
        s.wait_absent("Shortcuts clipped")
        s.wait_absent("Keyboard shortcuts")
        # Reopen, resize back to normal, and close with Esc.
        s.send(b"?")
        s.wait_for("Shortcuts clipped")
        s.resize(rows=24, cols=100)
        s.wait_for("Move selection down")
        s.send(b"\x1b")
        s.wait_absent("Move selection down")
        s.finish()
    finally:
        s.cleanup()


def add_picker_short_scenario():
    s = Session(rows=24, cols=90)
    try:
        s.wait_for("12 tabs")
        s.send(b"3")
        s.wait_for("Native groups")
        s.wait_for("No native groups")
        search_select_tab(s, "github")
        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"c")
        s.wait_for("NEW NATIVE GROUP")
        type_text(s, "Work")
        s.send(b"\r")
        s.wait_for("Created group Work")
        s.wait_for("Work")

        search_select_tab(s, "hacker")
        s.send(b"a")
        s.wait_for("ADD 1 TAB TO GROUP")
        s.wait_for("Work")

        # Resize normal -> short -> normal while AddPicker is open.
        s.resize(rows=6, cols=80)
        s.wait_for("ADD 1 TAB TO GROUP")
        s.wait_for("Work")
        s.wait_for("Enter add · Esc cancel")
        s.resize(rows=24, cols=90)
        s.wait_for("Same browser and window")
        s.wait_for("Work")
        s.resize(rows=6, cols=80)
        s.wait_for("Enter add · Esc cancel")

        # Confirm at short height acts on the visibly selected target group.
        s.send(b"\r")
        s.wait_absent("ADD 1 TAB TO GROUP")
        s.resize(rows=24, cols=90)
        s.wait_for("Added tabs to group")
        s.wait_until(
            lambda t: any("Work" in line and "2 tabs" in line for line in t.splitlines()),
            "Hacker News added to visible selected Work group",
        )

        # Clipped form overlay consumes input and rejects Enter; Esc recovers.
        select_group_named(s, "work")
        s.send(b"R")
        s.wait_for("RENAME GROUP")
        s.resize(rows=5, cols=80)
        s.wait_for("Terminal too short")
        s.wait_for("RENAME GROUP")
        s.send(b"X")
        s.send(b"\r")
        assert "RENAME GROUP" in s.text()
        s.send(b"\x1b")
        s.wait_absent("RENAME GROUP")
        s.resize(rows=24, cols=90)
        s.wait_for("Work")
        s.finish()
    finally:
        s.cleanup()


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    move_short_resize_scenario()
    move_invisible_scenario()
    help_short_scenario()
    help_resize_scenario()
    add_picker_short_scenario()
    print("TUI short-terminal modal PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
