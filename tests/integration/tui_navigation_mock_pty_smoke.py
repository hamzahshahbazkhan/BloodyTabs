#!/usr/bin/env python3
"""PTY smoke test for Milestone 8.4 navigation keys against mock data.

Exercises real key sequences: G/gg, Home/End, PageUp/PageDown, visual-mode
page/range navigation, and cursor restoration after clearing a search filter.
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
    rows, cols = 14, 100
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
            expected = needle if isinstance(needle, str) else needle.decode("utf-8")
            end = time.time() + seconds
            while time.time() < end:
                if expected in screen.text():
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

        def selected_has(title):
            return title in selected_line()

        wait_for("12 tabs")
        wait_for("LINK connected")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "initial cursor")

        # G / gg first and last navigation.
        send(b"G")
        wait_until(lambda _t: selected_has("Rust std::collections"), "G selects last")
        send(b"gg")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "gg selects first")

        # Home / End real terminal key sequences.
        send(b"\x1b[F")
        wait_until(lambda _t: selected_has("Rust std::collections"), "End selects last")
        send(b"\x1b[H")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "Home selects first")

        # 14 rows, no status line => body 10, page step 9 display lines.
        send(b"\x1b[6~")
        wait_until(lambda _t: selected_has("Proton Mail"), "PageDown moves one page")
        send(b"\x1b[6~")
        wait_until(lambda _t: selected_has("Rust std::collections"), "PageDown clamps to last")
        send(b"\x1b[5~")
        wait_until(lambda _t: selected_has("Terminal Graphics Protocols"), "PageUp moves one page")
        send(b"\x1b[5~")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "PageUp clamps to first")

        # Visual mode: status line reduces body to 9, page step 8 display lines.
        send(b"v")
        wait_for("VISUAL")
        send(b"\x1b[6~")
        wait_for("VISUAL · 9 selected")
        send(b"G")
        wait_for("VISUAL · 12 selected")
        send(b"\x1b[5~")
        wait_for("VISUAL · 5 selected")
        send(b"\x1b")
        wait_until(lambda t: "VISUAL" not in t, "visual cancelled")
        send(b"gg")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "back to first")

        # Clearing a filter restores the pre-filter cursor target.
        send(b"/")
        wait_for("SEARCH")
        send(b"github")
        wait_for("1 of 12 tabs")
        wait_until(lambda _t: selected_has("GitHub"), "filtered result selected")
        send(b"\x1b")
        wait_for("12 tabs")
        wait_until(lambda _t: selected_has("Blood Language Guide"), "pre-filter cursor restored")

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
        print("TUI navigation mock PTY smoke test: ok")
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
