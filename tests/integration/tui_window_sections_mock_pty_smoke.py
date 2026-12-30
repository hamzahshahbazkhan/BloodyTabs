#!/usr/bin/env python3
"""PTY smoke test for window section headers against deterministic mock tabs."""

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
    rows, cols = 30, 140
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    output = b""
    screen = TerminalScreen(rows, cols)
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
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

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

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

        def header_line(window_label):
            for line in screen.text().splitlines():
                if window_label in line and "▌" in line:
                    return line
            return ""

        wait_for("12 tabs")
        wait_for("WINDOW 1")
        wait_for("WINDOW 2")
        wait_for("ACTIVE")
        wait_until(lambda _t: "8 tabs" in header_line("WINDOW 1"), "window 1 tab count")
        wait_until(lambda _t: "4 tabs" in header_line("WINDOW 2"), "window 2 tab count")
        assert "WINDOW" not in selected_line()
        assert "Blood Language Guide" in selected_line()

        # Navigation skips decorative headers and stays tab-based.
        send(b"G")
        wait_until(lambda _t: "Rust std::collections" in selected_line(), "last tab selected")
        assert "WINDOW" not in selected_line()
        send(b"gg")
        wait_until(lambda _t: "Blood Language Guide" in selected_line(), "first tab selected")

        # Move tab-3 from window 1 to window 2: section counts update.
        send(b"j")
        send(b"j")
        wait_until(lambda _t: "Hacker News" in selected_line(), "tab-3 selected")
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        send(b"\r")
        wait_for("Moved Hacker News")
        wait_until(lambda _t: "7 tabs" in header_line("WINDOW 1"), "window 1 count after move")
        wait_until(lambda _t: "5 tabs" in header_line("WINDOW 2"), "window 2 count after move")

        # Global Name sort omits repeated window header/separator rows and
        # exposes ownership through the cached Win column instead.
        send(b"n")
        wait_for("SORT name A-Z")
        wait_for("Win")
        wait_until(lambda _t: "WINDOW 1" not in screen.text() and "WINDOW 2" not in screen.text(), "global sort hides window headers")
        assert "continued" not in screen.text()
        # Return to Manual sort so window headers/filter boundaries are testable.
        for _ in range(8):
            if "SORT manual" in screen.text():
                break
            send(b"n")
        wait_for("SORT manual")
        wait_for("WINDOW 1")
        wait_for("WINDOW 2")

        # Filtering removes an entire window header without fabricating extras.
        send(b"/")
        send(b"window:1")
        wait_for("7 of 12 tabs")
        wait_until(lambda _t: "WINDOW 2" not in screen.text(), "window 2 header filtered out")
        assert "WINDOW 1" in screen.text()
        assert selected_line() != ""
        send(b"\x1b")
        wait_for("12 tabs")
        wait_for("WINDOW 2")

        # Activating a window-2 tab updates the ACTIVE marker text.
        send(b"/")
        send(b"Proton Mail")
        wait_for("1 of 12 tabs")
        wait_for("Proton Mail")
        # First Enter focuses the search result without activation; second
        # Enter in the normal list explicitly activates it.
        send(b"\r")
        wait_for("Search result focused")
        assert "Activated Proton Mail" not in screen.text()
        assert "ACTIVE" not in header_line("WINDOW 2")
        send(b"\r")
        wait_for("Activated Proton Mail")
        send(b"\x1b")
        wait_for("12 tabs")
        wait_until(lambda _t: "ACTIVE" in header_line("WINDOW 2"), "window 2 marked active")
        assert "ACTIVE" not in header_line("WINDOW 1")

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
        print("TUI window sections mock PTY smoke test: ok")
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
