#!/usr/bin/env python3
"""Deterministic PTY regression test for M20 Phase 2 calm layout/hierarchy.

Mock scenario: no idle search row; active Search/filter occupies the bottom
slot at wide/compact/tiny sizes; hidden empty Memory/CPU columns; ASCII
`+ New Window` alignment; indentation-only Tree/Native hierarchy; default
collapse, manual expansion, filter auto-reveal/restore and Actions isolation.

Bridge scenario: multi-browser boundary identity and footer roster, raw tab
titles without repeated `[chrN]`, real per-tab metrics showing/hiding columns,
browser-scoped window labels, default-collapsed Native/Tree branches, filter
auto-reveal without overwriting manual expansion preferences.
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
import termios
import tempfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
from tui_multi_browser_identity_pty_smoke import Bridge, connected, tab  # noqa: E402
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


def mock_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        # No permanent idle search row; normal footer has the first hints.
        assert "Search tabs" not in s.text(), s.text()
        assert "Search  ▌" not in s.text() and "Filter  " not in s.text(), s.text()
        s.wait_for("/ Search")

        # Active search docks in the bottom slot and replaces footer hints.
        s.send(b"/")
        s.wait_for("Search  ▌")
        s.wait_for("Type to filter")
        assert "Search  ▌" in footer_line(s), footer_line(s)
        assert "/ Search" not in footer_line(s), footer_line(s)
        assert "Search tabs" not in s.text(), s.text()
        s.resize(rows=12, cols=44)
        s.wait_for("Search  ▌")
        assert "…" not in footer_line(s), footer_line(s)
        s.resize(rows=5, cols=20)
        s.wait_for("/ ▌")
        assert "…" not in footer_line(s), footer_line(s)
        s.send(b"\x1b")
        s.wait_absent("/ ▌")
        s.resize(rows=24, cols=100)
        s.wait_for("12 tabs")

        # Persistent FILTER also uses the bottom slot; clearing restores footer.
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 tabs")
        s.send(b"\r")
        s.wait_for("Filter  github")
        assert "Search result focused" not in s.text()
        assert "Activated GitHub" not in s.text()
        assert "Filter  github" in footer_line(s), footer_line(s)
        assert "/ Search" not in footer_line(s), footer_line(s)
        s.send(b"\r")
        s.wait_for("Activated GitHub")
        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.wait_absent("Filter  github")

        # Mock tabs have no real per-tab metrics: hide placeholder columns.
        assert "Memory" not in s.text(), s.text()
        assert "CPU" not in s.text(), s.text()

        # New Window picker uses one-cell ASCII '+' and keeps cursor alignment.
        s.send(b"m")
        s.wait_for("MOVE 1 TAB TO")
        s.wait_for("+ New Window")
        assert "＋" not in s.text(), s.text()
        s.send(b"G")
        s.wait_until(
            lambda t: any("▸" in line and "+ New Window" in line for line in t.splitlines()),
            "ASCII New Window selected",
        )
        assert "＋" not in s.text(), s.text()
        s.send(b"\x1b")
        s.wait_for("Move cancelled")

        # Domain Tree: default groups collapsed, indentation-only, filter reveal
        # and Actions key isolation, H/L all controls.
        s.send(b"t")
        s.wait_for("DOMAIN TREE")
        s.wait_for("12 domains")
        s.wait_for("blood-lang.org")
        assert "Blood Language Guide" not in s.text(), s.text()
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"l")
        s.wait_for("Blood Language Guide")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("1 of 12 domains")
        s.wait_for("GitHub")
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"\t")
        s.wait_for("Actions  ")
        assert "github" in line_with(s, "Actions  "), line_with(s, "Actions  ")
        s.send(b"H")
        s.wait_for("Actions  ")
        assert "github" in line_with(s, "Actions  "), line_with(s, "Actions  ")
        s.send(b"L")
        s.wait_for("Actions  ")
        assert "github" in line_with(s, "Actions  "), line_with(s, "Actions  ")
        s.send(b"\x1b")
        s.wait_for("Search  github")
        s.wait_for("1 of 12 domains")
        s.send(b"\x1b")
        s.wait_for("DOMAIN TREE")
        s.wait_for("12 domains")
        s.wait_for("Blood Language Guide")
        # Actions L expanded all branches without touching the isolated query.
        s.wait_for("GitHub")
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"H")
        s.wait_absent("Blood Language Guide")
        s.wait_absent("GitHub")
        s.send(b"L")
        s.wait_for("Blood Language Guide")
        s.wait_for("GitHub")
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"t")
        s.wait_for("Window 1")

        # Native Groups: default browser-only collapsed rows, H/L all branches,
        # filter auto-reveal and restoration; no connector lines.
        s.send(b"T")
        s.wait_for("NATIVE GROUPS")
        s.wait_for("Mock Chromium")
        s.wait_absent("WINDOW 1")
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"L")
        s.wait_for("WINDOW 1")
        s.wait_for("Blood Language Guide")
        s.send(b"H")
        s.wait_absent("WINDOW 1")
        s.send(b"/")
        type_text(s, "github")
        s.wait_for("GitHub")
        s.wait_for("WINDOW 1")
        assert "Blood Language Guide" not in s.text(), s.text()
        s.send(b"\x1b")
        s.wait_for("NATIVE GROUPS")
        s.wait_absent("WINDOW 1")
        s.send(b"L")
        s.wait_for("Blood Language Guide")
        for glyph in ("├", "└", "│"):
            assert glyph not in s.text(), s.text()
        s.send(b"T")
        s.wait_for("Window 1")
        s.finish()
    finally:
        s.cleanup()


class Phase2Bridge(Bridge):
    def count_payload(self, payload_type):
        with self.lock:
            return sum(1 for m in self.messages if m.get("payload", {}).get("type") == payload_type)


def a_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("chr-a", "shared-1", "window-10", 0, "Alpha Shared One", "g1"),
            tab("chr-a", "a-2", "window-10", 1, "Alpha Window Ten"),
            tab("chr-a", "a-3", "window-20", 0, "Alpha Window Twenty"),
        ],
        "groups": [{
            "id": "g1", "browser_id": "chr-a", "window_id": "window-10",
            "title": "Work", "color": "blue", "collapsed": False,
        }],
    }}


def b_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("ffx-b", "shared-1", "window-10", 0, "Bravo Shared One", "g1"),
            tab("ffx-b", "b-2", "window-20", 0, "Bravo Window Twenty"),
        ],
        "groups": [{
            "id": "g1", "browser_id": "ffx-b", "window_id": "window-10",
            "title": "Work", "color": "blue", "collapsed": False,
        }],
    }}


def bridge_scenario():
    root = tempfile.mkdtemp(prefix="bt-m20p2-pty-")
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
    rows, cols = 30, 150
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
            detail = "present" if present else "absent"
            raise AssertionError(f"waiting for {needle!r} {detail}; screen:\n{screen.text()}")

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

        def type_text(text):
            for ch in text:
                send(ch.encode("utf-8"), 0.04)
            drain(0.08)

        def footer_line():
            lines = screen.text().splitlines()
            return lines[-1] if lines else ""

        def picker_selected(needle):
            for line in screen.text().splitlines():
                if "▸" in line and needle in line:
                    return line
            return ""

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")
        a = Phase2Bridge(sock_path)
        b = Phase2Bridge(sock_path)
        clients = [a, b]
        a.send(connected("chr-a", "Chromium Alpha Profile", "chromium"))
        b.send(connected("ffx-b", "Firefox Bravo Profile", "firefox"))
        a.send(a_snapshot())
        b.send(b_snapshot())
        wait_for("2/2 connected")
        wait_for("5 tabs")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One")

        # Calm idle layout + footer roster; boundary identity, no per-tab prefix.
        assert "Search tabs" not in screen.text(), screen.text()
        assert "Search  ▌" not in screen.text() and not screen.text().splitlines()[-1].lstrip().startswith("Filter"), screen.text()
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● · Firefox Bravo Profile [ffx2] ●")
        wait_for("Window chr1:10")
        wait_for("Window chr1:20")
        wait_for("Window ffx2:10")
        wait_for("Window ffx2:20")
        wait_for("[chr1] Alpha Shared One", present=False)
        wait_for("[ffx2] Bravo Shared One", present=False)
        assert "Window 10" not in screen.text(), screen.text()
        assert "Memory" not in screen.text() and "CPU" not in screen.text(), screen.text()

        # Real per-tab metrics show columns only when visible rows have them.
        updated = tab("chr-a", "a-2", "window-10", 1, "Alpha Window Ten")
        updated["metrics"] = {
            "memory": {
                "value": 10 * 1048576, "unit": "bytes", "scope": "tab",
                "timestamp_ms": 1000, "estimated": False, "shared": False,
            },
            "cpu": {
                "value": 120, "unit": "permille", "scope": "tab",
                "timestamp_ms": 1000, "estimated": False, "shared": False,
            },
        }
        a.send({"version": 1, "payload": {"type": "tab_updated", "tab": updated}})
        wait_for("Memory")
        wait_for("CPU")
        wait_for("10 MB")
        wait_for("12.0%")
        # Filter to B (no metrics) hides columns; back to all restores them.
        send(b"b")
        wait_for("Browser filter: Chromium Alpha Profile")
        wait_for("10 MB")
        send(b"b")
        wait_for("Browser filter: Firefox Bravo Profile")
        wait_for("Bravo Shared One")
        wait_until(
            lambda t: "Memory" not in t and "CPU" not in t and "10 MB" not in t,
            "metric columns hidden for metric-less visible browser",
        )
        send(b"b")
        wait_for("BROWSER all")
        wait_for("10 MB")
        wait_for("Memory")

        # Deterministically filter to chr-a so the selected source is its
        # browser-scoped window, then open the ASCII New Window picker.
        send(b"b")
        wait_for("Browser filter: Chromium Alpha Profile")
        wait_for("Alpha Shared One")
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        wait_for("FROM WINDOW chr1:10")
        wait_for("+ New Window")
        assert "＋" not in screen.text(), screen.text()
        send(b"G")
        wait_until(lambda _t: picker_selected("+ New Window") != "", "ASCII New Window selected")
        send(b"\x1b")
        wait_for("Move cancelled")
        send(b"b")
        wait_for("Browser filter: Firefox Bravo Profile")
        send(b"b")
        wait_for("BROWSER all")

        # Domain Tree default collapsed + manual expansion restored after filter.
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("[chr1] shared.test")
        wait_for("[ffx2] shared.test")
        wait_for("Alpha Shared One", present=False)
        wait_for("Bravo Shared One", present=False)
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        send(b"l")  # expand first (chr-a) shared.test group only
        wait_for("Alpha Shared One")
        send(b"/")
        type_text("Bravo")
        wait_for("Bravo Shared One")
        wait_for("Alpha Shared One", present=False)
        send(b"\x1b")
        wait_for("DOMAIN TREE")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One", present=False)
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        send(b"t")
        wait_for("Idx")

        # Native Groups default collapsed, boundary labels, filter reveal/restore,
        # H/L all controls and no repeated browser prefix on groups/tabs.
        send(b"T")
        wait_for("NATIVE GROUPS")
        wait_for("[chr1] Chromium Alpha Profile")
        wait_for("[ffx2] Firefox Bravo Profile")
        wait_for("WINDOW chr1:10", present=False)
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        send(b"/")
        type_text("Bravo")
        wait_for("Bravo Shared One")
        wait_for("Alpha Shared One", present=False)
        assert "[ffx2] Work" not in screen.text(), screen.text()
        send(b"\x1b")
        wait_for("NATIVE GROUPS")
        wait_for("Bravo Shared One", present=False)
        wait_for("WINDOW chr1:10", present=False)
        send(b"L")
        wait_for("WINDOW chr1:10")
        wait_for("Work")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One")
        assert "[chr1] Work" not in screen.text(), screen.text()
        assert "[ffx2] Work" not in screen.text(), screen.text()
        assert "[chr1] Alpha Shared One" not in screen.text(), screen.text()
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        send(b"H")
        wait_for("WINDOW chr1:10", present=False)

        # Expansion/filter toggles dispatch no browser commands.
        for ptype in ("activate_tab", "close_tab", "set_pinned", "activate_tab", "update_tab_group", "remove_tab_group"):
            assert a.count_payload(ptype) == 0, ptype
            assert b.count_payload(ptype) == 0, ptype

        send(b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                code = os.waitstatus_to_exitcode(status)
                assert code == 0, f"TUI exit code {code}"
                break
            drain(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("TUI M20 Phase 2 layout/hierarchy bridge PTY smoke: ok")
        return 0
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
        try:
            waited, _ = os.waitpid(pid, os.WNOHANG)
            if waited == 0:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    mock_scenario()
    print("TUI M20 Phase 2 layout/hierarchy mock PTY smoke: ok")
    bridge_scenario()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
