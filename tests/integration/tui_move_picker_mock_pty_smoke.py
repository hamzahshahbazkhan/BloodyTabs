#!/usr/bin/env python3
"""PTY smoke test for the Milestone 8.7 move picker against mock tabs.

Exercises unified destination rows, navigation keys, Esc cancellation that
preserves selection, single existing-window move, visual bulk move to a new
window and narrow layout rendering.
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
        fcntl.ioctl(
            self.fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", rows, cols, 0, 0),
        )

    def drain(self, seconds=0.1):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([self.fd], [], [], 0.05)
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

    def text(self):
        return self.screen.text()

    def wait_for(self, needle, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.text():
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{self.text()}")

    def wait_gone(self, needle, label, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle not in self.text():
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def wait_until(self, predicate, label, seconds=5.0):
        end = time.time() + seconds
        while time.time() < end:
            if predicate(self.text()):
                return True
            self.drain(0.1)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def send(self, keys):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(0.15)

    def selected_line(self):
        for line in self.text().splitlines():
            if "▸" in line:
                return line
        return ""

    def picker_selected_line(self):
        for line in self.text().splitlines():
            if "▸" in line and ("WINDOW " in line or "New Window" in line or "New Group" in line):
                return line
        return ""

    def header_line(self, window_label):
        for line in self.text().splitlines():
            if window_label in line and "▌" in line:
                return line
        return ""

    def finish(self):
        self.send(b"q")
        self.drain(0.5)
        waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited != self.pid:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError("terminal alternate screen/cursor not restored")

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


def wide_scenario():
    s = Session(30, 140)
    try:
        s.wait_for("12 tabs")
        s.wait_for("Window 1")
        s.wait_for("Window 2")
        s.wait_until(lambda _t: "Blood Language Guide" in s.selected_line(), "initial cursor")

        # Unified destination presentation and full navigation key set.
        s.send(b"m")
        s.wait_for("MOVE 1 TAB TO")
        s.wait_for("FROM WINDOW 1")
        s.wait_until(
            lambda _t: "WINDOW 2" in s.picker_selected_line() and "4 tabs" in s.picker_selected_line(),
            "existing destination row",
        )
        s.wait_for("New Group")
        s.wait_for("New Window")
        s.send(b"j")
        s.wait_until(lambda _t: "New Group" in s.picker_selected_line(), "j selects New Group")
        s.send(b"j")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "j selects New Window")
        s.send(b"k")
        s.wait_until(lambda _t: "New Group" in s.picker_selected_line(), "k selects New Group")
        s.send(b"k")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "k selects existing window")
        s.send(b"G")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "G selects New Window")
        s.send(b"gg")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "gg selects first destination")
        s.send(b"\x1b[F")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "End selects last destination")
        s.send(b"\x1b[H")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "Home selects first destination")
        s.send(b"\x1b[6~")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "PageDown clamps to last")
        s.send(b"\x1b[5~")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "PageUp clamps to first")

        # Esc cancels without dispatching or losing cursor identity.
        s.send(b"\x1b")
        s.wait_for("Move cancelled")
        s.wait_gone("MOVE 1 TAB TO", "picker closed")
        s.wait_until(lambda _t: "Blood Language Guide" in s.selected_line(), "cursor preserved after cancel")
        s.wait_until(lambda _t: "8 tabs" in s.header_line("Window 1"), "window 1 unchanged")
        s.wait_until(lambda _t: "4 tabs" in s.header_line("Window 2"), "window 2 unchanged")

        # Single-tab move to an existing window; headers update.
        s.send(b"j")
        s.send(b"j")
        s.wait_until(lambda _t: "Hacker News" in s.selected_line(), "tab-3 selected")
        s.send(b"m")
        s.wait_for("MOVE 1 TAB TO")
        s.wait_for("FROM WINDOW 1")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "default destination")
        s.send(b"\r")
        s.wait_for("Moved Hacker News")
        s.wait_until(lambda _t: "7 tabs" in s.header_line("Window 1"), "window 1 count after move")
        s.wait_until(lambda _t: "5 tabs" in s.header_line("Window 2"), "window 2 count after move")
        s.wait_until(lambda _t: "Hacker News" in s.selected_line(), "moved tab cursor identity")

        # Cancel during a visual bulk move preserves visual selection.
        s.send(b"gg")
        s.wait_until(lambda _t: "Blood Language Guide" in s.selected_line(), "back to first tab")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 2 selected")
        s.send(b"m")
        s.wait_for("MOVE 2 TABS TO")
        s.wait_for("FROM WINDOW 1")
        s.wait_for("· 2 tabs")
        s.wait_for("New Window")
        s.send(b"\x1b")
        s.wait_for("Move cancelled")
        s.wait_until(
            lambda t: "VISUAL · 2 selected" in t and "SEL" not in t and sum("●" in line and "★" in line for line in t.splitlines()) == 2,
            "visual selection preserved after picker cancel",
        )

        # Reopen and move both selected tabs into one new window.
        s.send(b"m")
        s.wait_for("MOVE 2 TABS TO")
        s.wait_for("FROM WINDOW 1")
        s.send(b"G")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "bulk target New Window")
        s.send(b"\r")
        s.wait_for("Moved 2 tabs to new window")
        s.wait_gone("VISUAL", "visual mode cleared after move")
        s.wait_for("Window 3")
        s.wait_until(lambda _t: "5 tabs" in s.header_line("Window 1"), "window 1 after bulk move")
        s.wait_until(lambda _t: "5 tabs" in s.header_line("Window 2"), "window 2 after bulk move")
        s.wait_until(lambda _t: "2 tabs" in s.header_line("Window 3"), "new window count")
        s.finish()
    finally:
        s.cleanup()


def narrow_scenario():
    s = Session(20, 40)
    try:
        s.wait_for("Window 1")
        s.wait_for("Blood Language")
        s.send(b"m")
        s.wait_for("MOVE 1 TAB TO")
        s.wait_for("FROM WINDOW 1")
        s.wait_until(lambda _t: "WINDOW 2" in s.picker_selected_line(), "narrow existing row")
        s.wait_for("New Group")
        s.wait_for("New Window")
        s.send(b"j")
        s.wait_until(lambda _t: "New Group" in s.picker_selected_line(), "narrow navigation New Group")
        s.send(b"j")
        s.wait_until(lambda _t: "New Window" in s.picker_selected_line(), "narrow navigation New Window")
        s.send(b"\x1b")
        s.wait_for("Move cancelled")
        s.finish()
    finally:
        s.cleanup()


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    wide_scenario()
    narrow_scenario()
    print("TUI move picker mock PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
