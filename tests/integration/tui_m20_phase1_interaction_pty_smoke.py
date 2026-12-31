#!/usr/bin/env python3
"""PTY regression test for M20 Phase 1 interaction and selection fixes.

Deterministic mock scenario: Backspace editing/exit, modal isolation, search
result action mode (ACTIONS label/footer, non-activating discard, Enter
focus then explicit second-Enter activation), Escape visual->marks->filter priority and short-terminal Escape.

Bridge scenario: persistent browser filter survives search Backspace/Esc;
Domain Tree visual range cancels without losing independent marks; mixed
cross-browser duplicate-ID marks dispatch scoped pin commands without any
activation command and consume selection only after authoritative completion.
"""

import fcntl
import os
import pty
import select
import shutil
import signal
import socket
import struct
import sys
import tempfile
import termios
import threading
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
from tui_multi_browser_identity_pty_smoke import Bridge, connected, tab  # noqa: E402
from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


class M20Bridge(Bridge):
    def wait_for(self, predicate, timeout=8.0, label="message"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                found = next((m for m in self.messages if predicate(m)), None)
            if found is not None:
                return found
            time.sleep(0.05)
        with self.lock:
            seen = [m.get("payload", {}).get("type") for m in self.messages]
        raise AssertionError(f"timed out waiting for {label}; saw {seen}")

    def count_payload(self, payload_type):
        with self.lock:
            return sum(1 for m in self.messages if m.get("payload", {}).get("type") == payload_type)


def line_with(s, needle):
    for line in s.text().splitlines():
        if needle in line:
            return line
    return ""


def footer_line(s):
    lines = s.text().splitlines()
    return lines[-1] if lines else ""


def mock_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        # Backspace removes query chars; empty Backspace exits search only.
        s.send(b"/")
        s.wait_for("SEARCH")
        type_text(s, "githubx")
        s.wait_for("No tabs match")
        s.send(b"\x7f")
        s.wait_for("1 of 12 tabs")
        s.wait_for("GitHub")
        assert "githubx" not in s.text()
        for _ in range(6):
            s.send(b"\x7f")
        s.wait_for("Type to filter")
        assert "SEARCH" in s.text() and "12 tabs" in s.text()
        s.send(b"\x7f")
        s.wait_absent("SEARCH")
        s.wait_for("12 tabs")

        # Backspace inside a modal never closes it.
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.send(b"\x7f")
        assert "Keyboard shortcuts" in s.text()
        s.send(b"?")
        s.wait_absent("Keyboard shortcuts")

        # Enter search action mode: distinct label/footer, query unchanged by
        # operation keys, discard without activation, search/action state kept.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\t")
        s.wait_for("ACTIONS")
        s.wait_for("Tab edit")
        assert "github" in line_with(s, "ACTIONS")
        s.send(b" ")
        s.wait_for("1 marked")
        s.send(b"s")
        s.wait_for("Discarded GitHub")
        # Successful action clears completed selection/marks and returns to
        # base mode with the persistent filter still applied.
        s.wait_until(lambda t: "ACTIONS" not in t and "FILTER github" in t, "action returns base mode")
        assert "1 marked" not in s.text()
        assert "1 of 12 tabs" in s.text()
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        assert "Active" in line_with(s, "Blood Language Guide")
        assert "Sleeping" in line_with(s, "GitHub")

        # First Enter in search focuses without activation; second Enter in
        # the normal list explicitly activates the selected result.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_for("FILTER github")
        s.wait_for("Search result focused")
        assert "Activated GitHub" not in s.text()
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()

    # Escape priority: visual cancel preserves independent marks; marks clear
    # before persistent filter; short-terminal search Esc stays usable.
    s2 = Session(rows=24, cols=100)
    try:
        s2.wait_for("12 tabs")
        s2.send(b" ")
        s2.wait_for("1 marked")
        s2.send(b"j")
        s2.send(b"v")
        s2.wait_for("VISUAL")
        s2.send(b"j")
        s2.wait_for("VISUAL · 3 selected")
        s2.send(b"\x1b")
        s2.wait_for("Visual selection cancelled")
        s2.wait_until(lambda t: "1 marked" in t and "VISUAL" not in t, "visual cancel keeps mark")
        s2.send(b"/")
        type_text(s2, "github")
        s2.wait_for("1 of 12 tabs")
        s2.send(b"\r")
        s2.wait_for("FILTER github")
        s2.wait_for("1 marked")
        # First Esc clears marks, filter remains; second clears query.
        s2.send(b"\x1b")
        s2.wait_for("Selection cleared")
        s2.wait_until(lambda t: "1 marked" not in t and "FILTER github" in t, "marks clear before filter")
        s2.send(b"\x1b")
        s2.wait_for("12 tabs")
        s2.wait_absent("FILTER github")
        # Short height still dismisses active search with Esc.
        s2.resize(rows=5, cols=80)
        s2.wait_for("Mock Chromium")
        s2.send(b"/")
        s2.wait_for("SEARCH")
        s2.send(b"\x1b")
        s2.wait_absent("SEARCH")
        s2.resize(rows=24, cols=100)
        s2.wait_for("12 tabs")
        s2.finish()
    finally:
        s2.cleanup()


def bridge_scenario():
    root = tempfile.mkdtemp(prefix="bt-m20-pty-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.update({
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "BLOODYTABS_SOCKET": sock_path,
        "BLOODYTABS_DISCONNECT_GRACE_MS": "700",
    })
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    rows, cols = 30, 140
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    screen = TerminalScreen(rows, cols)
    clients = []
    try:
        def drain(seconds=0.1):
            end = time.time() + seconds
            while time.time() < end:
                ready, _, _ = select.select([fd], [], [], 0.04)
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                screen.feed(chunk)

        def wait_for(needle, seconds=8.0, present=True):
            end = time.time() + seconds
            while time.time() < end:
                if (needle in screen.text()) == present:
                    return True
                drain(0.1)
            raise AssertionError(f"waiting for {needle!r} present={present}; screen:\n{screen.text()}")

        def wait_until(predicate, label, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys, pause=0.12):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def footer_text():
            lines = screen.text().splitlines()
            return lines[-1] if lines else ""

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")
        a = M20Bridge(sock_path)
        b = M20Bridge(sock_path)
        clients = [a, b]
        a.send(connected("chr-a", "Chromium Alpha", "chromium"))
        b.send(connected("ffx-b", "Firefox Bravo", "firefox"))
        a.send({"version": 1, "payload": {"type": "tab_snapshot", "tabs": [
            tab("chr-a", "dup", "window-10", 0, "Alpha Shared One"),
            tab("chr-a", "a2", "window-10", 1, "Alpha Second"),
            tab("chr-a", "a3", "window-10", 2, "Alpha Third"),
        ]}})
        b.send({"version": 1, "payload": {"type": "tab_snapshot", "tabs": [
            tab("ffx-b", "dup", "window-10", 0, "Bravo Shared One"),
            tab("ffx-b", "b2", "window-10", 1, "Bravo Second"),
        ]}})
        wait_for("2/2 connected")
        wait_for("5 tabs")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One")

        # Persistent browser filter survives search Backspace exit and Esc clear.
        send(b"b")
        wait_for("Browser filter: Chromium Alpha")
        wait_for("BROWSER Chromium Alpha (on) · 2 hidden")
        send(b"/")
        bridge_type(send, "Second")
        wait_for("Alpha Second")
        wait_for("Bravo Shared One", present=False)
        for _ in range(6):
            send(b"\x7f")
        wait_for("SEARCH")
        wait_for("Alpha Shared One")
        send(b"\x7f")
        wait_for("SEARCH", present=False)
        wait_for("Browser filter: Chromium Alpha")
        wait_for("BROWSER Chromium Alpha (on) · 2 hidden")
        send(b"/")
        bridge_type(send, "Third")
        wait_for("Alpha Third")
        send(b"\x1b")
        wait_for("SEARCH", present=False)
        wait_for("Browser filter: Chromium Alpha")
        # Return to all browsers for cross-browser Domain Tree marks.
        send(b"b")
        wait_for("Browser filter: Firefox Bravo")
        send(b"b")
        wait_for("BROWSER all")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One")

        # Domain Tree: visual range over visible tab leaves, cancel preserves
        # independent Space mark.
        send(b"t")
        wait_for("DOMAIN TREE")
        send(b"L")
        wait_for("[chr1] shared.test")
        wait_for("[ffx2] shared.test")
        wait_until(lambda t: "▸" in screen.text() and "[chr1] shared.test" in selected_line_helper(screen), "chr1 group selected")
        send(b"l")  # first child leaf
        wait_until(lambda t: "Alpha Shared One" in selected_line_helper(screen), "first chr1 leaf selected")
        send(b" ")
        wait_for("1 marked")
        send(b"j")
        send(b"v")
        wait_for("VISUAL")
        send(b"j")
        wait_for("VISUAL · 3 selected")
        wait_until(lambda _t: "●" in selected_line_helper(screen), "marked visual leaf row")
        send(b"\x1b")
        wait_for("Visual selection cancelled")
        wait_until(lambda t: "1 marked" in t and "VISUAL" not in t and "DOMAIN TREE" in t, "visual cancel preserves mark in tree")

        # Move to Firefox leaf, mark duplicate raw tab id, then pin both marks.
        send(b"j")  # Firefox group row
        send(b"l")  # first Firefox leaf
        wait_until(lambda t: "Bravo Shared One" in selected_line_helper(screen), "Firefox leaf selected")
        send(b" ")
        wait_until(lambda t: "2 marked" in t, "cross-browser marks selected")
        assert a.count_payload("activate_tab") == 0
        assert b.count_payload("activate_tab") == 0
        send(b"p")
        cmd_a = a.wait_for(lambda m: m.get("payload", {}).get("type") == "set_pinned", label="set_pinned A")
        cmd_b = b.wait_for(lambda m: m.get("payload", {}).get("type") == "set_pinned", label="set_pinned B")
        assert cmd_a["payload"]["tab_id"] == "dup" and cmd_a["payload"]["pinned"] is True, cmd_a
        assert cmd_b["payload"]["tab_id"] == "dup" and cmd_b["payload"]["pinned"] is True, cmd_b
        assert a.count_payload("activate_tab") == 0 and b.count_payload("activate_tab") == 0
        # Marks remain while pending; completion consumes both and updates state.
        assert "2 marked" in screen.text()
        a.send({"version": 1, "payload": {"type": "tab_pinned", "tab_id": "dup", "pinned": True}})
        a.send({"version": 1, "request_id": cmd_a["request_id"], "payload": {"type": "command_response", "ok": True}})
        b.send({"version": 1, "payload": {"type": "tab_pinned", "tab_id": "dup", "pinned": True}})
        b.send({"version": 1, "request_id": cmd_b["request_id"], "payload": {"type": "command_response", "ok": True}})
        wait_for("Pinned 2 tabs")
        wait_until(lambda t: " marked" not in t, "selection consumed after pin completion")
        assert "DOMAIN TREE" in screen.text()
        # Esc clears/keeps view predictably: no marks/query -> Flat.
        send(b"\x1b")
        wait_for("Idx")

        send(b"q")
        end = time.time() + 5.0
        status = None
        while time.time() < end:
            drain(0.05)
            waited, st = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                status = st
                break
        if status is None:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            raise AssertionError("TUI did not exit after q")
        if os.waitstatus_to_exitcode(status) != 0:
            raise AssertionError(f"TUI exited with {os.waitstatus_to_exitcode(status)}")
    finally:
        for client in clients:
            try:
                client.close()
            except Exception:
                pass
        try:
            os.close(fd)
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


def bridge_type(send, text):
    for ch in text:
        send(ch)


def selected_line_helper(screen):
    for line in screen.text().splitlines():
        if "▸" in line:
            return line
    return ""


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    mock_scenario()
    bridge_scenario()
    print("TUI M20 Phase 1 interaction PTY smoke test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
