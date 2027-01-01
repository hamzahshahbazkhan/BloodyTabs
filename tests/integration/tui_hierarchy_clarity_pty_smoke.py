#!/usr/bin/env python3
"""Deterministic multi-browser hierarchy PTY regression test for M20 Phase 2.

Uses the built --multi TUI with fake bridge clients (two browsers, colliding
raw window/group IDs, long browser/window/group/domain labels) to verify:

- distinct cursor vs +/- fold markers (no double-arrow rows),
- indentation-only hierarchy at Browser > Window > Group > Tab and Tree levels,
- right-side descendant mark/visual counts and collapsed-parent preservation,
- empty groups, single-child groups, duplicate identities and selection return,
- responsive layouts at 150/100/80/60/44/20 columns and 30/24/20/12/7/5/4/3 rows,
- Domain Tree, Native Groups, Flat and Resource rendering without crashes.
"""

import fcntl
import os
import pty
import select
import shutil
import signal
import struct
import sys
import tempfile
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
sys.path.insert(0, SCRIPT_DIR)

from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
from tui_multi_browser_identity_pty_smoke import Bridge, connected  # noqa: E402


def tab(browser_id, raw_id, window_id, index, title, domain, group_id=None):
    data = {
        "id": raw_id,
        "browser_id": browser_id,
        "window_id": window_id,
        "index": index,
        "title": title,
        "url": f"https://{domain}/{raw_id}",
        "domain": domain,
        "active": index == 0,
        "pinned": False,
        "discarded": False,
        "audible": False,
        "loading": False,
        "last_accessed_ms": 1_700_000_000_000 + index,
    }
    if group_id is not None:
        data["group_id"] = group_id
    return data


def group(browser_id, group_id, window_id, title, color="blue"):
    return {
        "id": group_id,
        "browser_id": browser_id,
        "window_id": window_id,
        "title": title,
        "color": color,
        "collapsed": False,
    }


A_NAME = "Chromium Alpha With A Very Long Profile Name"
B_NAME = "Firefox Bravo With Another Long Profile Name"
LONG_DOMAIN = "verylongshareddomain.test"
LONG_WINDOW = "window-very-long-window-identifier-20"


def a_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("chr-a", "shared-1", "window-10", 0, "Alpha Shared Group Tab One", LONG_DOMAIN, "g1"),
            tab("chr-a", "shared-2", "window-10", 1, "Alpha Shared Group Tab Two", LONG_DOMAIN, "g1"),
            tab("chr-a", "a-3", "window-10", 2, "Alpha Loose Window Ten", "loose.test"),
            tab("chr-a", "a-4", LONG_WINDOW, 0, "Alpha Solo Group Member", "solo.test", "solo"),
            tab("chr-a", "a-5", LONG_WINDOW, 1, "Alpha Window Twenty Loose", "solo.test"),
        ],
        "groups": [
            group("chr-a", "g1", "window-10", "Long Work Group Name For Hierarchy", "blue"),
            group("chr-a", "empty", "window-10", "Empty Group", "red"),
            group("chr-a", "solo", LONG_WINDOW, "Solo", "green"),
        ],
    }}


def b_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("ffx-b", "shared-1", "window-10", 0, "Bravo Shared Group Tab", LONG_DOMAIN, "g1"),
            tab("ffx-b", "b-2", LONG_WINDOW, 0, "Bravo Window Twenty Loose", "bravo.test"),
        ],
        "groups": [
            group("ffx-b", "g1", "window-10", "Long Work Group Name For Hierarchy", "blue"),
        ],
    }}


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-hierarchy-pty-")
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
    raw_output = b""
    clients = []
    try:
        def drain(seconds=0.1):
            nonlocal raw_output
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
                raw_output += chunk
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
            raise AssertionError(f"waiting for {label}; screen:\n{screen.text()}")

        def send(keys, pause=0.12):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def type_text(text):
            for ch in text:
                send(ch.encode("utf-8"), 0.04)
            drain(0.08)

        def resize(new_rows, new_cols):
            nonlocal rows, cols
            rows, cols = new_rows, new_cols
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            screen.rows, screen.cols = rows, cols
            screen.grid = [[" "] * cols for _ in range(rows)]
            screen.row = 0
            screen.col = 0
            drain(0.14)

        def footer_line():
            lines = screen.text().splitlines()
            return lines[-1] if lines else ""

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

        def assert_no_double_arrows():
            assert "▸ ▾" not in screen.text(), screen.text()
            assert "▸ ▸" not in screen.text(), screen.text()

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")

        a = Bridge(sock_path)
        b = Bridge(sock_path)
        clients = [a, b]
        a.send(connected("chr-a", A_NAME, "chromium"))
        b.send(connected("ffx-b", B_NAME, "firefox"))
        a.send(a_snapshot())
        b.send(b_snapshot())
        wait_for("2/2 connected")
        wait_for("7 tabs")
        wait_for("Alpha Shared Group Tab One")
        wait_for("Bravo Shared Group Tab")

        # Native Groups at 150x30: indentation-only hierarchy, boundary browser
        # identity and metadata (legacy flow uses fully expanded baseline).
        send(b"3")
        wait_for("Native groups")
        send(b"L")
        wait_for("▸ - [chr1] Chromium Alpha With A Very Long Profile Name")
        wait_for("- [ffx2] Firefox Bravo With Another Long Profile Name")
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW chr1:very-long-window-identifier-20")
        wait_for("WINDOW ffx2:10")
        wait_for("WINDOW ffx2:very-long-window-identifier-20")
        wait_for("Long Work Group Name For Hierarchy")
        wait_for("Empty Group")
        wait_for("Solo")
        wait_for("Alpha Shared Group Tab One")
        wait_for("Bravo Shared Group Tab")
        wait_for("0 tabs")
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        assert "[chr1] Long Work Group Name" not in screen.text(), screen.text()
        assert "[ffx2] Long Work Group Name" not in screen.text(), screen.text()
        assert_no_double_arrows()
        assert "0 groups ·" not in screen.text(), screen.text()
        wait_for("n/N sort")
        wait_for("b browser")
        wait_for("h/l Fold/Expand")

        # Select a group with search, mark members, collapse/expand, enter and
        # return from a child, then exercise visual selection and restore group.
        send(b"/")
        type_text("group:work")
        wait_until(lambda _t: "Long Work Group Name" in screen.text(), "filtered group result")
        send(b"\x1b[H")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"\x1b")
        wait_for("Native groups")
        wait_until(
            lambda _t: "Long Work Group Name" in selected_line() and "[chr1]" not in selected_line(),
            "Chromium group selected",
        )
        assert_no_double_arrows()
        send(b" ")
        wait_for("2 marked")
        wait_for("●")
        wait_until(
            lambda _t: "▸      - Long Work Group Name" in selected_line() and "●" in selected_line(),
            "group row with descendant mark count",
        )
        send(b"h")
        wait_for("Alpha Shared Group Tab One", present=False)
        wait_for("2 marked")
        wait_until(
            lambda _t: "▸      + Long Work Group Name" in selected_line() and "●" in selected_line(),
            "collapsed group marker and count",
        )
        assert_no_double_arrows()
        send(b"l")
        wait_for("Alpha Shared Group Tab One")
        wait_until(lambda _t: "▸      - Long Work Group Name" in selected_line(), "expanded group selected")
        send(b"l")
        wait_until(
            lambda _t: "Alpha Shared Group Tab One" in selected_line(),
            "group child selected",
        )
        send(b"h")
        wait_until(lambda _t: "▸      - Long Work Group Name" in selected_line(), "parent returned")
        send(b"l")
        send(b"v")
        wait_for("VISUAL")
        send(b"j")
        wait_for("VISUAL · 2 marked")
        wait_for("●")
        send(b"\x1b")
        wait_until(lambda _t: "VISUAL" not in screen.text() and "2 marked" in screen.text(), "visual cancelled keeps marks")
        send(b"h")
        send(b" ")
        wait_until(lambda _t: "2 marked" not in screen.text() and "Native groups" in screen.text(), "group marks cleared")
        wait_until(lambda _t: "▸      - Long Work Group Name" in selected_line(), "group still selected")
        assert_no_double_arrows()

        # Domain Tree: indentation-only, marks, default-collapsed expand/collapse,
        # filter/restore, and responsive checks at every required size.
        send(b"2")
        wait_for("Domain tree")
        wait_for("[chr1] verylongshareddomain.test")
        wait_for("[ffx2] verylongshareddomain.test")
        wait_for("[chr1] loose.test")
        wait_for("[chr1] solo.test")
        for glyph in ("├", "└", "│"):
            assert glyph not in screen.text(), screen.text()
        assert_no_double_arrows()
        wait_for("b Browser filter")
        send(b" ")
        wait_for("1 marked")
        wait_for("●")
        wait_until(lambda _t: "▸ + [ffx2] bravo.test" in selected_line(), "first collapsed tree group selected")
        send(b"l")
        wait_for("Bravo Window Twenty Loose")
        wait_until(lambda _t: "▸ - [ffx2] bravo.test" in selected_line(), "first tree group expanded")
        send(b"h")
        wait_for("Bravo Window Twenty Loose", present=False)
        wait_until(lambda _t: "▸ + [ffx2] bravo.test" in selected_line() and "●" in selected_line(), "collapsed tree group")
        send(b"l")
        wait_for("Bravo Window Twenty Loose")
        wait_for("●")
        send(b"l")
        wait_until(lambda _t: "Bravo Window Twenty Loose" in selected_line(), "tree leaf selected")
        send(b"h")
        wait_until(lambda _t: "▸ - [ffx2] bravo.test" in selected_line(), "tree group selected")
        send(b" ")
        wait_until(lambda _t: "1 marked" not in screen.text(), "tree leaf mark cleared")
        send(b"/")
        type_text("shared")
        wait_for("2 of 5 domains")
        send(b"\x1b")
        wait_for("Domain tree")
        wait_for("5 domains")
        assert_no_double_arrows()

        tree_sizes = [
            (24, 100, "Domain tree", True),
            (24, 80, "Domain tree", None),
            (20, 60, "Domain tree", None),
            (12, 44, "Domain tree", None),
            (24, 20, "Tree", None),
            (5, 20, "Tree", None),
            (7, 80, "Domain tree", None),
            (5, 80, "Domain tree", None),
            (4, 80, None, None),
            (3, 80, None, None),
        ]
        for r, c, needle, _ in tree_sizes:
            resize(r, c)
            if needle:
                wait_for(needle)
            wait_for("▸ -")
            assert_no_double_arrows()
            assert "▸ ▾" not in screen.text() and "▸ ▸" not in screen.text(), screen.text()
        resize(24, 100)
        wait_for("Domain tree")
        wait_for("Groups")
        resize(24, 80)
        wait_for("Groups")
        assert "…" not in footer_line(), footer_line()
        resize(20, 60)
        wait_for("j/k move")
        wait_for("h/l Fold/Expand")
        resize(12, 44)
        footer = footer_line()
        assert "j/k move" in footer and "h/l Fold/Expand" in footer and "? help" not in footer, footer
        assert "…" not in footer, footer
        resize(24, 100)
        wait_for("Domain tree")

        # Native Groups responsive sweep back from a known top selection.
        resize(30, 150)
        send(b"3")
        wait_for("Native groups")
        send(b"\x1b[H")
        wait_until(lambda _t: "▸ - [chr1]" in selected_line(), "browser selected at top")
        native_sizes = [
            (24, 100, "Native groups"),
            (24, 80, "Native groups"),
            (20, 60, "Native groups"),
            (12, 44, "Native groups"),
            (24, 20, "Groups"),
            (5, 20, "Groups"),
            (7, 80, "Native groups"),
            (5, 80, "Native groups"),
            (4, 80, None),
            (3, 80, None),
        ]
        for r, c, needle in native_sizes:
            resize(r, c)
            if needle:
                wait_for(needle)
            wait_for("▸ - [chr1]")
            if r >= 10:
                wait_for("WINDOW")
            assert_no_double_arrows()
        resize(20, 60)
        wait_for("Native groups")
        wait_for("3 groups · 5 tabs")
        wait_for("2 tabs")
        wait_for("Alpha Shared Group Tab One")
        assert "├" not in screen.text() and "│" not in screen.text(), screen.text()
        resize(12, 44)
        wait_for("Native groups")
        assert_no_double_arrows()
        resize(24, 100)
        wait_for("Native groups")
        wait_for("j/k move")

        # Shared Flat/Resource presentation remains layout-safe after hierarchy.
        send(b"1")
        wait_for("Window chr1:10")
        send(b"4")
        wait_for("RESOURCE MONITOR")
        wait_for("b Browser")
        for r, c, needle in [(24, 80, "RESOURCE"), (12, 44, "RESOURCE"), (5, 20, "RES")]:
            resize(r, c)
            wait_for(needle)
        resize(24, 100)
        wait_for("RESOURCE")
        send(b"\x1b")
        wait_for("Window chr1:10")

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
        assert b"\x1b[?1049l" in raw_output and b"\x1b[?25h" in raw_output, "terminal not restored"
        print("TUI hierarchy clarity PTY smoke: ok")
        return 0
    finally:
        for client in clients:
            client.close()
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


if __name__ == "__main__":
    raise SystemExit(main())
