#!/usr/bin/env python3
"""PTY smoke test for Native Groups Mode against the deterministic mock adapter.

Exercises uppercase-T view switching, hierarchy navigation, TUI expansion vs
native collapsed state, search, selection, create/add/remove/rename/color/
remove-group overlays, Escape handling, removal keeping tabs open, narrow
layout and terminal restoration through real key input.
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


class PtySession:
    def __init__(self, rows=34, cols=150):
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
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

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

    def wait_for(self, needle, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.screen.text():
                return
            self.drain(0.08)
        raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{self.screen.text()}")

    def wait_absent(self, needle, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle not in self.screen.text():
                return
            self.drain(0.08)
        raise AssertionError(f"{needle!r} stayed on screen; screen:\n{self.screen.text()}")

    def send(self, keys, pause=0.14):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(pause)

    def type_text(self, text):
        for ch in text:
            self.send(ch.encode("utf-8"), 0.04)
        self.drain(0.08)

    def close(self):
        try:
            os.write(self.fd, b"q")
        except OSError:
            pass
        self.drain(0.4)
        waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.3)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited != self.pid:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        try:
            os.close(self.fd)
        except OSError:
            pass

    def force_close(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        except OSError:
            pass
        try:
            os.close(self.fd)
        except OSError:
            pass


def select_group_named(s, name):
    s.send(b"L")
    s.send(b"/")
    s.type_text("group:" + name.lower())
    s.wait_for(name)
    s.send(b"\x1b[H")
    s.send(b"\x1b[B")
    s.send(b"\x1b[B")
    s.send(b"\x1b")
    s.wait_for("NATIVE GROUPS")


def select_single_tab(s, needle):
    s.send(b"L")
    s.send(b"/")
    s.type_text(needle)
    s.wait_for(needle)
    s.send(b"\x1b[H")
    s.send(b"\x1b[F")
    s.send(b"\x1b")
    s.wait_for("NATIVE GROUPS")


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    s = PtySession()
    try:
        s.wait_for("12 tabs")
        s.wait_for("LINK connected")

        # Mode switching: Flat -> Domain Tree (t) -> Native Groups (T) -> Flat (T)
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.wait_for("No native groups")
        # Existing regression flow uses the fully expanded baseline.
        s.send(b"L")
        s.wait_for("WINDOW 1")
        assert "GROUPS" in s.screen.text()
        s.send(b"T")
        s.wait_for("Idx")
        s.wait_absent("NATIVE GROUPS")
        # Back to Native Groups for real feature checks.
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")

        # TUI hierarchy navigation and expansion/collapse (Browser/Window/Group/Tab).
        s.send(b"j")  # Browser -> Window1
        s.send(b"j")  # Window1 -> first tab
        s.send(b"h")  # tab -> Window1
        s.send(b"h")  # collapse Window1 TUI branch
        s.wait_absent("Blood Language Guide")
        s.send(b"l")  # expand
        s.wait_for("Blood Language Guide")
        s.send(b"\x1b[H")
        s.send(b"h")  # collapse Browser TUI branch
        s.wait_absent("WINDOW 1")
        s.send(b"l")
        s.wait_for("WINDOW 1")

        # Search group filters with no groups yet -> honest empty state, then clear.
        s.send(b"/")
        s.type_text("group:work")
        s.wait_for("No native groups or tabs match the current search")
        s.send(b"\x1b")
        s.wait_for("No native groups")

        # Return to flat, mark two tabs, return to Native Groups preserving marks.
        s.send(b"T")
        s.wait_for("Idx")
        s.send(b" ")
        s.send(b"j")
        s.send(b" ")
        s.wait_for("2 selected")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.send(b"L")

        # Group creation dialog: title + color, then authoritative confirmation.
        s.send(b"c")
        s.wait_for("NEW NATIVE GROUP")
        s.type_text("Work")
        s.send(b"\t")
        s.send(b"\t")
        s.wait_for("blue")
        s.send(b"\r")
        s.wait_for("Created group Work")
        s.wait_for("Work")
        s.wait_for("2 tabs")

        # Select group via filtered search + Home/Down.
        select_group_named(s, "Work")

        # TUI collapse hides members without sending native collapse state.
        s.send(b"h")
        s.wait_absent("Blood Language Guide")
        s.wait_for("Work")
        s.send(b"l")
        s.wait_for("Blood Language Guide")
        # Native collapse z changes browser state but keeps TUI expanded members visible.
        s.send(b"z")
        s.wait_for("browser collapsed")
        s.wait_for("Blood Language Guide")
        s.send(b"z")
        s.wait_for("browser expanded")

        # Rename group.
        s.send(b"R")
        s.wait_for("RENAME GROUP")
        for _ in range(4):
            s.send(b"\x7f", 0.05)
        s.type_text("Projects")
        s.send(b"\r")
        s.wait_for("Projects")

        # Change color using color picker overlay.
        select_group_named(s, "Projects")
        s.send(b"C")
        s.wait_for("CHANGE GROUP COLOR")
        s.send(b"l")
        s.send(b"\r")
        s.wait_for("color red")

        # Add an ungrouped tab to the existing group through the join picker.
        select_single_tab(s, "Hacker News")
        s.send(b"a")
        s.wait_for("ADD 1 TAB TO GROUP")
        s.send(b"\r")
        s.wait_for("Added tabs to group")
        s.wait_for("3 tabs")
        select_group_named(s, "Projects")
        s.wait_for("Hacker News")

        # Remove a selected member tab from the group (tab stays open).
        select_single_tab(s, "Hacker News")
        s.send(b"d")
        s.wait_for("Removed tabs from group")
        s.wait_for("2 tabs")
        s.wait_for("Hacker News")
        s.send(b"T")
        s.wait_for("Idx")
        s.wait_for("Hacker News")
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")

        # Remove group confirmation: Escape cancels, Enter ungroups all and keeps tabs open.
        select_group_named(s, "Projects")
        s.send(b"X")
        s.wait_for("Remove group / ungroup all tabs?")
        s.wait_for("This ungroups 2 member tabs and keeps them open.")
        s.wait_for("No tabs will be closed.")
        s.send(b"\x1b")
        s.wait_absent("Remove group / ungroup all tabs?")
        s.wait_for("Projects")
        select_group_named(s, "Projects")
        s.send(b"X")
        s.wait_for("This ungroups 2 member tabs and keeps them open.")
        s.send(b"\r")
        s.wait_for("Removed group")
        s.wait_absent("Projects")
        s.wait_for("No native groups")
        # Tabs stay open after group removal.
        s.wait_for("Blood Language Guide")
        s.wait_for("GitHub")
        # Search group:work now finds nothing, Escape clears then returns flat.
        s.send(b"/")
        s.type_text("group:work")
        s.wait_for("No native groups or tabs match the current search")
        s.send(b"\x1b")
        s.wait_for("Blood Language Guide")
        s.send(b"\x1b")
        s.wait_for("Idx")
        s.close()
        print("TUI native groups mock PTY smoke test: ok")

        # Narrow terminal layout smoke (separate process).
        narrow = PtySession(rows=12, cols=44)
        try:
            narrow.wait_for("WINDOW 1")
            narrow.send(b"T")
            narrow.wait_for("NATIVE GROUPS")
            narrow.send(b"j")
            narrow.send(b"?")
            narrow.wait_for("Native Groups shortcuts")
            narrow.send(b"?")
            narrow.wait_for("NATIVE GROUPS")
            narrow.send(b"q")
            narrow.drain(0.4)
            narrow.close()
        except Exception:
            narrow.force_close()
            raise
        print("TUI native groups narrow terminal PTY smoke: ok")
        return 0
    except Exception:
        s.force_close()
        raise


if __name__ == "__main__":
    raise SystemExit(main())
