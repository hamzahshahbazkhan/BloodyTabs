#!/usr/bin/env python3
"""Deterministic multi-browser bridge PTY regression test for M19 Phase 5.

Uses the built --multi TUI and two fake native-host Unix socket clients with
colliding raw tab/window IDs. Verifies persistent browser-filter indicators
and hidden counts across 150/110/100/80/60/44/20 columns and short heights,
non-clipping browser rosters, browser-qualified window headers and move-picker
context, marks/selection restoration, Domain Tree/Native Groups/Resource views,
footer b hints, disconnect/offline indicator, retirement and reconnect.
"""

import fcntl
import json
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


def frame(obj):
    raw = json.dumps(obj).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(conn, n):
    data = b""
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            raise EOFError("socket closed")
        data += chunk
    return data


def recv_frame(conn):
    length = struct.unpack("<I", recv_exact(conn, 4))[0]
    return json.loads(recv_exact(conn, length).decode("utf-8"))


class Bridge:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        deadline = time.time() + 8.0
        while True:
            try:
                self.sock.connect(path)
                break
            except OSError:
                if time.time() >= deadline:
                    raise
                time.sleep(0.05)
        self.sock.settimeout(3.0)
        self.messages = []
        self.lock = threading.Lock()
        self.hello = recv_frame(self.sock)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        self.sock.settimeout(0.25)
        while True:
            try:
                msg = recv_frame(self.sock)
            except socket.timeout:
                continue
            except (OSError, EOFError, ValueError):
                return
            with self.lock:
                self.messages.append(msg)

    def send(self, obj):
        self.sock.sendall(frame(obj))

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def caps_full():
    return {
        "tab_events": True,
        "tab_snapshot": True,
        "activate_tab": True,
        "close_tab": True,
        "move_tab": True,
        "move_tab_to_new_window": True,
        "pin_tab": True,
        "discard_tab": True,
        "focus_window": True,
        "restore_closed": True,
        "resource_metrics": False,
        "host_metrics": False,
        "favicon_metadata": True,
        "last_accessed": True,
        "tab_group_membership": True,
        "tab_group_metadata": True,
        "tab_group_create": True,
        "tab_group_remove": True,
        "tab_group_add_tabs": True,
        "tab_group_remove_tabs": True,
        "tab_group_update_title": True,
        "tab_group_update_color": True,
        "tab_group_collapse": True,
        "tab_group_expand": True,
    }


def connected(browser_id, name, family):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": family,
            "adapter_name": "bloodytabs-mbi-pty/0.1.0",
            "capabilities": caps_full(),
        },
    }


def tab(browser_id, raw_id, window_id, index, title, group_id=None):
    data = {
        "id": raw_id,
        "browser_id": browser_id,
        "window_id": window_id,
        "index": index,
        "title": title,
        "url": f"https://shared.test/{raw_id}",
        "domain": "shared.test",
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


def group(browser_id, window_id, title="Work"):
    return {
        "id": "g1",
        "browser_id": browser_id,
        "window_id": window_id,
        "title": title,
        "color": "blue",
        "collapsed": False,
    }


def a_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("chr-a", "shared-1", "window-10", 0, "Alpha Shared One", "g1"),
            tab("chr-a", "a-2", "window-10", 1, "Alpha Window Ten"),
            tab("chr-a", "a-3", "window-20", 0, "Alpha Window Twenty"),
        ],
        "groups": [group("chr-a", "window-10")],
    }}


def b_snapshot():
    return {"version": 1, "payload": {
        "type": "tab_snapshot",
        "tabs": [
            tab("ffx-b", "shared-1", "window-10", 0, "Bravo Shared One", "g1"),
            tab("ffx-b", "b-2", "window-20", 0, "Bravo Window Twenty"),
        ],
        "groups": [group("ffx-b", "window-10")],
    }}


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-mbi-pty-")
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

        def send(keys, pause=0.12):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def resize(new_rows, new_cols):
            nonlocal rows, cols
            rows, cols = new_rows, new_cols
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            screen.rows, screen.cols = rows, cols
            screen.grid = [[" "] * cols for _ in range(rows)]
            screen.row = 0
            screen.col = 0
            drain(0.12)

        def footer_line():
            lines = screen.text().splitlines()
            return lines[-1] if lines else ""

        def line_with(needle):
            for line in screen.text().splitlines():
                if needle in line:
                    return line
            return ""

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")

        a = Bridge(sock_path)
        b = Bridge(sock_path)
        clients = [a, b]
        assert a.hello["payload"]["type"] == "client_hello"
        assert b.hello["payload"]["type"] == "client_hello"
        # Register A and its snapshot before B so browser/window order and the
        # "last visible tab is in B" mark scenario are deterministic.
        a.send(connected("chr-a", "Chromium Alpha Profile", "chromium"))
        a.send(a_snapshot())
        wait_for("Alpha Shared One")
        b.send(connected("ffx-b", "Firefox Bravo Profile", "firefox"))
        b.send(b_snapshot())
        wait_for("2/2 connected")
        wait_for("5 tabs")
        wait_for("Alpha Shared One")
        wait_for("Bravo Shared One")
        wait_for("[chr1]")
        wait_for("[ffx2]")

        # 150x30: persistent all/browser identity, non-clipping roster, b hint,
        # and browser-qualified window headers for colliding raw windows.
        wait_for("BROWSER all")
        wait_for("2/2 BROWSERS")
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ●")
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● · Firefox Bravo Profile [ffx2] ●")
        assert "b filter" in footer_line(), footer_line()
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW chr1:20")
        wait_for("WINDOW ffx2:10")
        wait_for("WINDOW ffx2:20")
        assert "WINDOW 10" not in screen.text(), screen.text()
        assert "WINDOW 20" not in screen.text(), screen.text()

        # Mark a tab in B, filter to A: hidden-selection and hidden-other-tab
        # counts surface together and the roster marks the active filter. Then
        # filter to B restores the marked selection and original cursor.
        send(b"G")
        send(b" ")
        wait_for("SEL 1")
        send(b"b")
        wait_for("Browser filter: Chromium Alpha Profile")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        wait_for("SEL 1 (1 hidden)")
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● (filter)")
        wait_for("Bravo Shared One", present=False)
        send(b"b")
        wait_for("Browser filter: Firefox Bravo Profile")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        wait_for("SEL 1")
        wait_for("Bravo Window Twenty")
        wait_for("Alpha Shared One", present=False)
        send(b"b")
        wait_for("BROWSER all")
        wait_for("SEL 1")
        send(b"\x1b")
        wait_for("Selection cleared")
        wait_for("SEL 1", present=False)
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● · Firefox Bravo Profile [ffx2] ●")

        # Active filter rendering across widths/heights, including compact/tiny
        # fallbacks, roster clipping avoidance and short-height link retention.
        send(b"b")
        wait_for("Browser filter: Chromium Alpha Profile")
        full_filter = "BROWSER Chromium Alpha Profile (on) · 2 hidden"
        compact_filter = "B:chr1 2 hidden"
        tiny_filter = "B:chr1+2"
        compact_roster = "BROWSERS [chr1]● (filter) · [ffx2]●"
        badges_roster = "▸chr1● ffx2●"

        resize(24, 110)
        wait_for(full_filter)
        wait_for("Bravo Shared One", present=False)

        resize(24, 100)
        wait_for(full_filter)
        assert full_filter in line_with("TABS") or full_filter in line_with("RESOURCES") or full_filter in line_with("LINK"), screen.text()
        assert "b filter" in footer_line(), footer_line()

        resize(24, 80)
        wait_for(full_filter)
        wait_for(badges_roster)
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● (filter)", present=False)
        assert "b filter" in footer_line(), footer_line()
        assert "…" not in footer_line(), footer_line()
        assert "…" not in line_with(full_filter), screen.text()

        resize(20, 60)
        wait_for(compact_filter)
        wait_for(badges_roster)
        assert "j/k move" in footer_line(), footer_line()
        assert "…" not in footer_line(), footer_line()

        resize(12, 44)
        wait_for(compact_filter)
        wait_for(badges_roster)
        assert "j/k move" in footer_line() and "/ search" in footer_line(), footer_line()
        assert "…" not in footer_line(), footer_line()
        assert "…" not in line_with(compact_filter), screen.text()
        assert "…" not in line_with(badges_roster), screen.text()

        resize(5, 20)
        wait_for(tiny_filter)
        assert tiny_filter in screen.text().splitlines()[0], screen.text()
        assert "…" not in screen.text().splitlines()[0], screen.text()
        assert "Search tabs" not in screen.text(), screen.text()

        resize(7, 80)
        wait_for(compact_filter)
        wait_for("LINK 2/2 connected")
        wait_for(badges_roster)
        wait_for("Browser filter: Chromium Alpha Profile")
        assert "b filter" in footer_line(), footer_line()
        assert "…" not in footer_line(), footer_line()

        resize(30, 150)
        wait_for(full_filter)
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW chr1:20")

        # Move picker source/destination browser qualification and isolation.
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        wait_for("FROM WINDOW chr1:10")
        wait_for("WINDOW chr1:20")
        wait_for("+ New Window")
        wait_for("WINDOW ffx2", present=False)
        send(b"\x1b")
        wait_for("FROM WINDOW", present=False)
        wait_for("Move cancelled")

        send(b"b")
        wait_for("Browser filter: Firefox Bravo Profile")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        send(b"\x1b[H")
        send(b"m")
        wait_for("FROM WINDOW ffx2:10")
        wait_for("WINDOW ffx2:20")
        wait_for("WINDOW chr1", present=False)
        send(b"\x1b")
        wait_for("FROM WINDOW", present=False)
        send(b"b")
        wait_for("BROWSER all")

        # Domain Tree: cached [badge] group/leaf labels, b hint, filter state.
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("[chr1] shared.test")
        wait_for("[ffx2] shared.test")
        assert "b filter" in footer_line(), footer_line()
        send(b"b")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        wait_for("[ffx2] shared.test", present=False)
        wait_for("Bravo Shared One", present=False)
        assert "b filter" in footer_line(), footer_line()
        send(b"b")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        wait_for("[ffx2] shared.test")
        wait_for("[chr1] shared.test", present=False)
        send(b"b")
        wait_for("BROWSER all")
        wait_for("[chr1] shared.test")
        wait_for("[ffx2] shared.test")
        send(b"t")
        wait_for("Idx")

        # Native Groups hierarchy: browser boundary identity, indentation and footer.
        send(b"T")
        wait_for("NATIVE GROUPS")
        send(b"L")
        wait_for("[chr1] Chromium Alpha Profile")
        wait_for("[ffx2] Firefox Bravo Profile")
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW ffx2:10")
        wait_for("Work")
        wait_for("Alpha Shared One")
        assert "[chr1] Work" not in screen.text(), screen.text()
        assert "[ffx2] Work" not in screen.text(), screen.text()
        assert "[chr1] Alpha Shared One" not in screen.text(), screen.text()
        assert "├" not in screen.text() and "│" not in screen.text(), screen.text()
        assert "j/k move" in footer_line(), footer_line()
        send(b"b")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        wait_for("WINDOW ffx2:10", present=False)
        wait_for("Bravo Shared One", present=False)
        send(b"b")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        wait_for("WINDOW ffx2:10")
        wait_for("WINDOW chr1:10", present=False)
        send(b"b")
        wait_for("BROWSER all")
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW ffx2:10")
        send(b"T")
        wait_for("Idx")

        # Resource view: persistent filter indicator and b footer.
        send(b"b")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        send(b"r")
        wait_for("RESOURCE MONITOR")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        wait_for("Chromium Alpha Profile")
        assert "b filter" in footer_line(), footer_line()
        send(b"r")
        wait_for("Idx")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        send(b"b")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        send(b"b")
        wait_for("BROWSER all")

        # Disconnect B while B is filtered: offline marker/count stays clear,
        # then reconnect restores online status and last-known view.
        send(b"b")
        wait_for("BROWSER Chromium Alpha Profile (on) · 2 hidden")
        send(b"b")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        b.close()
        wait_for("1/2 connected")
        wait_for("BROWSER Firefox Bravo Profile (off) · 3 hidden")
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● · Firefox Bravo Profile [ffx2] ○ (filter)")
        wait_for("Bravo Shared One")
        b2 = Bridge(sock_path)
        clients.append(b2)
        b2.send(connected("ffx-b", "Firefox Bravo Profile", "firefox"))
        b2.send(b_snapshot())
        wait_for("2/2 connected")
        wait_for("BROWSER Firefox Bravo Profile (on) · 3 hidden")
        wait_for("BROWSERS Chromium Alpha Profile [chr1] ● · Firefox Bravo Profile [ffx2] ● (filter)")

        # Retirement after grace removes B's tabs and window qualification;
        # reconnect returns multi-browser identity and qualified windows.
        send(b"b")
        wait_for("BROWSER all")
        b2.close()
        wait_for("1/2 connected")
        wait_for("LINK connected")
        wait_for("2/2 connected", present=False)
        wait_for("WINDOW 10")
        wait_for("WINDOW chr", present=False)
        wait_for("Bravo Shared One", present=False)
        wait_for("BROWSERS", present=False)
        wait_for("BROWSER all", present=False)
        b3 = Bridge(sock_path)
        clients.append(b3)
        b3.send(connected("ffx-b", "Firefox Bravo Profile", "firefox"))
        b3.send(b_snapshot())
        wait_for("2/2 connected")
        wait_for("BROWSER all")
        wait_for("WINDOW chr1:10")
        wait_for("WINDOW ffx2:10")
        wait_for("Bravo Shared One")
        assert "b filter" in footer_line(), footer_line()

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
        print("TUI multi-browser identity PTY smoke: ok")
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
