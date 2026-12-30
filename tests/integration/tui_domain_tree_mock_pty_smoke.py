#!/usr/bin/env python3
"""PTY smoke test for Domain Tree Mode against the deterministic mock adapter.

Exercises mode switching, grouping/counts, expand/collapse navigation, search
filtering, help, marks, group pin operations, return to flat list and clean
terminal restoration through real key input.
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

        def wait_for(needle, seconds=6.0):
            expected = needle if isinstance(needle, str) else needle.decode("utf-8")
            end = time.time() + seconds
            while time.time() < end:
                if expected in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def wait_absent(needle, seconds=6.0):
            expected = needle if isinstance(needle, str) else needle.decode("utf-8")
            end = time.time() + seconds
            while time.time() < end:
                if expected not in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"{needle!r} stayed on screen; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.15)

        wait_for("12 tabs")
        wait_for("LINK connected")
        # Enter Domain Tree Mode: separate view with registrable groups.
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("12 domains")
        wait_for("blood-lang.org")
        # Legacy interaction flow uses a fully expanded baseline; default
        # collapsed policy is covered by the M20 Phase 2 PTY fixture.
        send(b"L")
        wait_for("Blood Language Guide")
        # First group is selected; h collapses and l expands.
        send(b"h")
        wait_absent("Blood Language Guide")
        send(b"l")
        wait_for("Blood Language Guide")
        # l on expanded group moves to its first leaf; h moves back to parent.
        send(b"l")
        send(b"h")
        # Help overlay is tree-specific and closes with ?.
        send(b"?")
        wait_for("Domain Tree shortcuts")
        wait_for("Return to the flat tab list")
        send(b"?")
        wait_absent("Domain Tree shortcuts")
        # Search filters domains/tabs and updates visible/total domain count.
        send(b"/")
        send(b"github")
        wait_for("1 of 12 domains")
        wait_for("github.com")
        wait_for("GitHub")
        send(b"\x1b")
        wait_for("12 domains")
        # Navigate from the restored first group to github.com (4 visible nodes down).
        send(b"j")
        send(b"j")
        send(b"j")
        send(b"j")
        send(b"p")
        wait_for("Unpinned GitHub")
        send(b"p")
        wait_for("Pinned GitHub")
        send(b" ")
        wait_for("Selected 1 tab in github.com")
        send(b" ")
        wait_for("Deselected 1 tab in github.com")
        # Move picker opens for the group and Esc cancels without leaving Tree Mode.
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        send(b"\x1b")
        wait_for("DOMAIN TREE")
        # Esc in tree returns to flat list; existing flat view remains intact.
        send(b"\x1b")
        wait_for("12 tabs")
        wait_for("Idx")
        wait_absent("DOMAIN TREE")
        # t toggles back to tree, then t returns to flat.
        send(b"t")
        wait_for("DOMAIN TREE")
        send(b"t")
        wait_for("Idx")
        send(b"q")
        drain(0.5)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(pid, os.WNOHANG)
        if waited != pid:
            raise AssertionError("TUI did not exit after q")
        if os.waitstatus_to_exitcode(status) != 0:
            raise AssertionError(f"TUI exited with {os.waitstatus_to_exitcode(status)}")
        if b"\x1b[?1049l" not in output or b"\x1b[?25h" not in output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        print("TUI domain tree mock PTY smoke test: ok")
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
