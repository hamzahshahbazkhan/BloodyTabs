#!/usr/bin/env python3
"""PTY smoke test for Milestone 4 operations through the mock adapter.

Runs the real BloodyTabs binary in --mock mode inside a pseudo-terminal and
exercises activation, pin/unpin, discard, wake, move overlay, multi-selection,
bulk close confirmation, and terminal restoration through actual key presses.
"""

import codecs
import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time
import unicodedata

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TUI_BIN = os.path.join(REPO, "bloodytabs")


class TerminalScreen:
    """Small VT screen model for checking incremental retained-frame updates."""

    def __init__(self, rows, cols):
        self.rows = rows
        self.cols = cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.row = 0
        self.col = 0
        self.state = "normal"
        self.csi = ""
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.saved = (0, 0)
        self.scroll_top = 0
        self.scroll_bottom = rows - 1

    def _put(self, ch):
        width = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if width == 1 and unicodedata.combining(ch):
            return
        if 0 <= self.row < self.rows and 0 <= self.col < self.cols:
            self.grid[self.row][self.col] = ch
            if width == 2 and self.col + 1 < self.cols:
                self.grid[self.row][self.col + 1] = ""
        self.col = min(self.cols, self.col + width)

    def _params(self, raw):
        cleaned = raw.lstrip("?")
        if cleaned == "":
            return []
        return [int(part) if part.isdigit() else 0 for part in cleaned.split(";")]

    def _apply_csi(self, raw, final):
        params = self._params(raw)
        def p(i, default=1):
            return params[i] if len(params) > i and params[i] != 0 else default
        if final in ("H", "f"):
            self.row = max(0, min(self.rows - 1, p(0) - 1))
            self.col = max(0, min(self.cols - 1, p(1) - 1))
        elif final == "A":
            self.row = max(0, self.row - p(0))
        elif final == "B":
            self.row = min(self.rows - 1, self.row + p(0))
        elif final == "C":
            self.col = min(self.cols - 1, self.col + p(0))
        elif final == "D":
            self.col = max(0, self.col - p(0))
        elif final == "G":
            self.col = max(0, min(self.cols - 1, p(0) - 1))
        elif final == "d":
            self.row = max(0, min(self.rows - 1, p(0) - 1))
        elif final == "J":
            mode = params[0] if params else 0
            if mode in (2, 3):
                self.grid = [[" "] * self.cols for _ in range(self.rows)]
            elif mode == 0:
                for c in range(self.col, self.cols):
                    self.grid[self.row][c] = " "
                for r in range(self.row + 1, self.rows):
                    self.grid[r] = [" "] * self.cols
            elif mode == 1:
                for r in range(0, self.row):
                    self.grid[r] = [" "] * self.cols
                for c in range(0, self.col + 1):
                    self.grid[self.row][c] = " "
        elif final == "K":
            mode = params[0] if params else 0
            if mode == 0:
                for c in range(self.col, self.cols):
                    self.grid[self.row][c] = " "
            elif mode == 1:
                for c in range(0, self.col + 1):
                    self.grid[self.row][c] = " "
            elif mode == 2:
                self.grid[self.row] = [" "] * self.cols
        elif final == "X":
            n = p(0)
            for c in range(self.col, min(self.cols, self.col + n)):
                self.grid[self.row][c] = " "
        elif final == "s":
            self.saved = (self.row, self.col)
        elif final == "u":
            self.row, self.col = self.saved
        elif final == "r":
            if params and len(params) >= 2:
                self.scroll_top = max(0, min(self.rows - 1, p(0) - 1))
                self.scroll_bottom = max(self.scroll_top, min(self.rows - 1, p(1) - 1))
            else:
                self.scroll_top = 0
                self.scroll_bottom = self.rows - 1
            self.row = 0
            self.col = 0
        elif final in ("S", "T"):
            count = p(0)
            top = self.scroll_top
            bottom = self.scroll_bottom
            if top <= bottom:
                for _ in range(count):
                    if final == "S":
                        for r in range(top, bottom):
                            self.grid[r] = self.grid[r + 1]
                        self.grid[bottom] = [" "] * self.cols
                    else:
                        for r in range(bottom, top, -1):
                            self.grid[r] = self.grid[r - 1]
                        self.grid[top] = [" "] * self.cols
        elif final == "L":
            count = p(0)
            top = self.scroll_top
            bottom = self.scroll_bottom
            cou = max(top, min(bottom, self.row))
            for _ in range(count):
                for r in range(bottom, cou, -1):
                    self.grid[r] = self.grid[r - 1]
                self.grid[cou] = [" "] * self.cols
        elif final == "M":
            count = p(0)
            top = self.scroll_top
            bottom = self.scroll_bottom
            cou = max(top, min(bottom, self.row))
            for _ in range(count):
                for r in range(cou, bottom):
                    self.grid[r] = self.grid[r + 1]
                self.grid[bottom] = [" "] * self.cols

    def feed(self, data):
        for ch in self.decoder.decode(data):
            if self.state == "normal":
                if ch == "\x1b":
                    self.state = "esc"
                elif ch == "\r":
                    self.col = 0
                elif ch == "\n":
                    self.row = min(self.rows - 1, self.row + 1)
                elif ch == "\b":
                    self.col = max(0, self.col - 1)
                elif ord(ch) >= 32:
                    self._put(ch)
            elif self.state == "esc":
                if ch == "[":
                    self.state = "csi"
                    self.csi = ""
                elif ch == "]":
                    self.state = "osc"
                elif ch in ("(", ")"):
                    self.state = "charset"
                elif ch == "7":
                    self.saved = (self.row, self.col)
                    self.state = "normal"
                elif ch == "8":
                    self.row, self.col = self.saved
                    self.state = "normal"
                else:
                    self.state = "normal"
            elif self.state == "charset":
                self.state = "normal"
            elif self.state == "osc":
                if ch == "\x07":
                    self.state = "normal"
                elif ch == "\x1b":
                    self.state = "osc_esc"
            elif self.state == "osc_esc":
                self.state = "normal" if ch == "\\" else "osc"
            elif self.state == "csi":
                if "@" <= ch <= "~":
                    self._apply_csi(self.csi, ch)
                    self.state = "normal"
                else:
                    self.csi += ch

    def text(self):
        return "\n".join("".join(row).rstrip() for row in self.grid)


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2

    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--mock"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 140, 0, 0))
    output = b""
    screen = TerminalScreen(30, 140)
    try:
        def drain(seconds=0.1):
            nonlocal output
            end = time.time() + seconds
            while time.time() < end:
                ready, _, _ = select.select([fd], [], [], 0.05)
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                output += chunk
                screen.feed(chunk)

        def wait_for(needle, seconds=5.0):
            expected = needle if isinstance(needle, str) else needle.decode("utf-8")
            end = time.time() + seconds
            while time.time() < end:
                if expected in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def wait_absent(needle, seconds=5.0):
            expected = needle if isinstance(needle, str) else needle.decode("utf-8")
            end = time.time() + seconds
            while time.time() < end:
                if expected not in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r} to disappear; screen:\n{screen.text()}")

        def wait_until(predicate, label, seconds=5.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.15)

        wait_for(b"12 tabs")
        wait_for(b"Mock Chromium")
        wait_for(b"/ Search")
        wait_for(b"Space Mark")
        wait_for(b"Idle")

        # Cursor is on tab-1. Move to tab-2 and toggle selection twice.
        send(b"j")
        send(b" ")
        wait_for(b"1 marked")
        send(b" ")
        wait_absent(b"1 marked")

        # Activate tab-2; then toggle its pinned state.
        send(b"\r")
        wait_for(b"Activated GitHub")
        send(b"p")
        wait_for(b"Unpinned GitHub")

        # Active tab cannot be discarded.
        send(b"s")
        wait_for(b"Cannot sleep")
        wait_for(b"active tab")

        # Move to tab-3, discard and wake it.
        send(b"j")
        send(b"s")
        wait_for(b"Slept Hacker News")
        send(b"s")
        wait_for(b"Woke Hacker News")

        # Move tab-3 to window-2 through the overlay.
        send(b"m")
        wait_for(b"Move 1 tab")
        wait_for(b"WINDOW 2")
        send(b"\r")
        wait_for(b"Moved Hacker News")

        # Hacker News is now last in physical window order; mark it and its upper neighbor.
        send(b" ")
        send(b"k")
        send(b" ")
        wait_for(b"2 marked")
        send(b"x")
        wait_for(b"Close 2 selected tabs?")
        send(b"\r")
        wait_for(b"Closed 2 tabs")
        wait_for(b"10 tabs")

        # Search filter and sort mode indicators in mock mode.
        send(b"/")
        send(b"domain:github.com")
        wait_for(b"1 of 10 tabs")
        wait_for(b"GitHub")
        send(b"\x1b")
        wait_for(b"10 tabs")
        send(b"n")
        wait_for(b"Name A-Z")
        send(b"n")
        wait_for(b"Name Z-A")
        send(b"n")
        wait_for("Domain ↑")
        send(b"n")
        wait_for("Recently used ↓")
        send(b"n")
        wait_for("Oldest first ↑")
        send(b"n")
        wait_for(b"Pinned first")
        send(b"n")
        wait_for(b"Active first")
        send(b"n")
        wait_for(b"Manual order")

        # A second visual pass previews removal, Escape restores the original
        # mark, and finishing the pass commits removal.
        send(b" ")
        wait_for(b"1 marked")
        marked_dots = screen.text().count("●")
        assert marked_dots > 0, screen.text()
        send(b"v")
        wait_for(b"VISUAL")
        wait_until(lambda t: t.count("●") < marked_dots, "subtractive visual preview hides marked dots")
        send(b"\x1b")
        wait_until(lambda t: t.count("●") == marked_dots, "Escape restores original marks")
        send(b"v")
        wait_for(b"VISUAL")
        send(b"v")
        wait_until(lambda t: "VISUAL" not in t, "visual finished")
        wait_absent(b"1 marked")

        # Resource-monitoring dashboard with deterministic synthetic mock metrics.
        send(b"4")
        wait_for(b"RESOURCE MONITOR")
        wait_for(b"LIVE")
        wait_for(b"CPU")
        wait_for(b"MEMORY")
        wait_for(b"PROCESS")
        wait_for(b"renderer")
        wait_for(b"160.0 MB")
        wait_for(b"13.5%")
        wait_for(b"Shared browser process metrics")
        send(b"m")
        wait_for("SORT memory ↓")
        send(b"c")
        wait_for("SORT cpu ↓")
        send(b"t")
        wait_for("SORT pid ↑")
        send(b"2")
        wait_for("Domain tree")
        send(b"3")
        wait_for("Native groups")
        send(b"1")
        wait_for(b"10 tabs")
        send(b"4")
        wait_for("RESOURCE MONITOR")
        send(b"2")
        wait_for("Domain tree")
        send(b"4")
        wait_for("RESOURCE MONITOR")
        send(b"3")
        wait_for("Native groups")
        send(b"4")
        wait_for("RESOURCE MONITOR")
        send(b"1")
        wait_for(b"10 tabs")
        send(b"4")
        wait_for("RESOURCE MONITOR")
        send(b"t")
        wait_for("SORT pid ↑")
        send(b"j")
        send(b"k")
        send(b"\x1b")
        wait_for(b"10 tabs")
        wait_for(b"Idx")

        # q exits cleanly.
        send(b"q")
        drain(0.5)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(pid, os.WNOHANG)
        if waited != pid:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in output or b"\x1b[?25h" not in output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        print("TUI mock PTY operations smoke test: ok")
        return 0
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            waited, _ = os.waitpid(pid, os.WNOHANG)
            if waited == 0:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
