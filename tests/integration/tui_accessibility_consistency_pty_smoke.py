#!/usr/bin/env python3
"""PTY regression test for M19 Phase 7 accessibility/terminal consistency.

Verifies the real TUI binary:
- keeps terminal mouse tracking off (keyboard-first, native text selection),
- uses one marked/unmarked dot (●) for Space marks and visual ranges without color,
- exposes mark/visual and G/U/? membership legends in Help/Native header,
- honors NO_COLOR (no color SGR) while retaining readable shape distinctions,
- renders real CJK/emoji/combining browser titles/domains across widths.
"""

import fcntl
import os
import pty
import re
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
from tui_multi_browser_identity_pty_smoke import Bridge, caps_full  # noqa: E402


def has_color_sgr(data):
    for raw in re.findall(rb"\x1b\[([0-9;]*)m", data):
        parts = [p for p in raw.split(b";") if p != b""]
        values = [int(p) for p in parts] if parts else [0]
        for value in values:
            if (
                30 <= value <= 37
                or 40 <= value <= 47
                or 90 <= value <= 97
                or 100 <= value <= 107
                or value in (38, 48, 58)
            ):
                return True
    return False


class Session:
    def __init__(self, rows, cols, env_extra=None, args=None):
        self.rows = rows
        self.cols = cols
        self.output = b""
        self.screen = TerminalScreen(rows, cols)
        env = os.environ.copy()
        env.pop("NO_COLOR", None)
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        if env_extra:
            for key, value in env_extra.items():
                if value is None:
                    env.pop(key, None)
                else:
                    env[key] = value
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(TUI_BIN, ["bloodytabs"] + (args or ["--mock"]), env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.drain(0.12)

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

    def resize(self, rows, cols):
        self.rows, self.cols = rows, cols
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.screen.rows = rows
        self.screen.cols = cols
        self.screen.grid = [[" "] * cols for _ in range(rows)]
        self.screen.row = 0
        self.screen.col = 0
        self.drain(0.12)

    def text(self):
        return self.screen.text()

    def row_containing(self, needle):
        for line in self.text().splitlines():
            if needle in line:
                return line
        return ""

    def wait_for(self, needle, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.text():
                return
            self.drain(0.08)
        raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{self.text()}")

    def wait_absent(self, needle, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle not in self.text():
                return
            self.drain(0.08)
        raise AssertionError(f"{needle!r} stayed on screen; screen:\n{self.text()}")

    def wait_until(self, predicate, label, seconds=6.0):
        end = time.time() + seconds
        while time.time() < end:
            if predicate(self.text()):
                return
            self.drain(0.08)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def send(self, keys, pause=0.12):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(pause)

    def finish(self):
        self.send(b"q")
        end = time.time() + 5.0
        status = None
        while time.time() < end:
            self.drain(0.05)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
            if waited == self.pid:
                break
        if status is None:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        self.cleanup()

    def cleanup(self):
        try:
            os.close(self.fd)
        except OSError:
            pass
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        except OSError:
            pass


def assert_no_mouse_capture(output):
    for seq in (b"\x1b[?1000h", b"\x1b[?1002h", b"\x1b[?1003h", b"\x1b[?1006h"):
        if seq in output:
            raise AssertionError(f"unexpected terminal mouse capture sequence {seq!r}")


def normal_accessibility_scenario():
    s = Session(rows=30, cols=150)
    try:
        s.wait_for("12 tabs")
        assert_no_mouse_capture(s.output)

        # One marked/unmarked dot (●) represents Space marks and visual ranges.
        s.send(b" ")
        s.wait_until(lambda t: "●" in s.row_containing("Blood Language Guide"), "Space mark glyph")
        s.send(b"j")
        s.send(b"v")
        s.wait_for("VISUAL")
        s.send(b"j")
        s.wait_for("VISUAL · 3 marked")
        assert "SEL 3" not in s.text()
        tab1 = s.row_containing("Blood Language Guide")
        tab2 = s.row_containing("GitHub")
        tab3 = s.row_containing("Hacker News")
        assert "●" in tab1, tab1
        assert "●" in tab2, tab2
        assert "●" in tab3, tab3

        # Exiting visual mode keeps the same marked state (unmarked range marks).
        s.send(b"v")
        s.wait_until(lambda t: "VISUAL" not in t and "3 marked" in t, "visual kept as marks")
        assert "●" in s.row_containing("GitHub")
        assert "●" in s.row_containing("Hacker News")
        s.send(b"\x1b")
        s.wait_until(lambda t: " marked" not in t, "marks cleared")

        # One visual pass over already-marked tabs unmarks them.
        s.send(b"\x1b[H")
        s.send(b" ")
        s.wait_until(lambda t: "●" in s.row_containing("Blood Language Guide"), "marked tab before unmark pass")
        s.send(b"v")
        s.send(b"v")
        s.wait_until(lambda t: "●" not in s.row_containing("Blood Language Guide"), "visual unmarked")
        assert "●" not in s.row_containing("Blood Language Guide")

        # Flat Help documents the single mark language, cursor, and pin symbols.
        s.send(b"?")
        s.wait_for("Keyboard shortcuts")
        s.send(b"\x1b[6~")
        s.send(b"\x1b[6~")
        s.wait_for("Marks and legend")
        s.wait_for("Marked tab/group/window")
        s.wait_for("▸ / ★")
        s.send(b"?")

        # The header stays uncluttered; Help exposes membership and mark legends.
        s.send(b"T")
        s.wait_for("Native groups")
        assert "G grouped · U ungrouped · ? unknown" not in s.screen.text()
        s.send(b"?")
        s.wait_for("Native Groups shortcuts")
        s.send(b"\x1b[6~")
        s.send(b"\x1b[6~")
        s.wait_for("Marks and legend")
        s.wait_for("G / U / ?")
        s.wait_for("Grouped / ungrouped / membership unknown")
        s.send(b"?")
        s.send(b"T")
        s.wait_for("Idx")
        assert_no_mouse_capture(s.output)
        s.finish()
    finally:
        s.cleanup()


def no_color_scenario():
    s = Session(rows=24, cols=100, env_extra={"NO_COLOR": "1"})
    try:
        s.wait_for("12 tabs")
        assert_no_mouse_capture(s.output)
        if has_color_sgr(s.output):
            raise AssertionError("NO_COLOR=1 emitted color SGR sequences")
        s.send(b" ")
        s.wait_until(lambda t: "●" in s.row_containing("Blood Language Guide"), "mono mark glyph")
        s.send(b"j")
        s.send(b"v")
        s.send(b"j")
        s.wait_for("VISUAL · 3 marked")
        assert "SEL 3" not in s.text()
        assert "●" in s.row_containing("Blood Language Guide")
        assert "●" in s.row_containing("GitHub")
        assert "●" in s.row_containing("Hacker News")
        if has_color_sgr(s.output):
            raise AssertionError("NO_COLOR=1 emitted color SGR after selection")
        s.finish()
    finally:
        s.cleanup()


def connected_payload(browser_id, name, family):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": family,
            "adapter_name": "bloodytabs-a11y-pty/0.1.0",
            "capabilities": caps_full(),
        },
    }


def tab_payload(browser_id, raw_id, window_id, index, title, domain, url):
    return {
        "id": raw_id,
        "browser_id": browser_id,
        "window_id": window_id,
        "index": index,
        "title": title,
        "url": url,
        "domain": domain,
        "active": index == 0,
        "pinned": False,
        "discarded": False,
        "audible": False,
        "loading": False,
        "last_accessed_ms": 1_700_000_000_000 + index,
    }


def unicode_width_scenario():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-a11y-pty-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.pop("NO_COLOR", None)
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

        def wait_for(needle, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return
                drain(0.1)
            raise AssertionError(f"waiting for {needle!r}; screen:\n{screen.text()}")

        def send(keys, pause=0.12):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def resize(new_rows, new_cols):
            nonlocal rows, cols
            rows, cols = new_rows, new_cols
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            screen.rows = rows
            screen.cols = cols
            screen.grid = [[" "] * cols for _ in range(rows)]
            screen.row = 0
            screen.col = 0
            drain(0.14)

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")

        a = Bridge(sock_path)
        b = Bridge(sock_path)
        clients = [a, b]
        a.send(connected_payload("chr-a", "Chromium 日本語 \U0001F600 e\u0301", "chromium"))
        b.send(connected_payload("ffx-b", "Firefox テスト", "firefox"))
        a.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab_payload(
                    "chr-a", "u1", "window-1", 0,
                    "日本語のタブ Café e\u0301 \U0001F600",
                    "例え.test", "https://xn--r8jz45g.test/u1",
                ),
                tab_payload(
                    "chr-a", "u2", "window-1", 1,
                    "Combining e\u0301 and 日本語",
                    "unicode.example", "https://unicode.example/u2",
                ),
            ],
        }})
        b.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab_payload(
                    "ffx-b", "f1", "window-1", 0,
                    "Firefox テスト \U0001F600",
                    "テスト.example", "https://xn--zckzah.test/f1",
                ),
            ],
        }})
        wait_for("2/2 connected")
        assert_no_mouse_capture(raw_output)
        wait_for("日本語のタブ")
        wait_for("Combining")
        wait_for("Chromium 日本語")
        wait_for("例え.test")

        # Active filter label containing wide/combining browser text fits via
        # cell-width budgeting; sweep responsive sizes without crashes.
        send(b"b")
        wait_for("BROWSER Chromium 日本語")
        for new_rows, new_cols in [
            (24, 100), (24, 80), (20, 60), (12, 44), (24, 20), (5, 20), (30, 150),
        ]:
            resize(new_rows, new_cols)
            if new_cols >= 32:
                assert "BloodyTabs" in screen.text(), screen.text()
            assert screen.text().strip(), "empty screen after resize"
        wait_for("日本語のタブ")
        send(b"q")
        end = time.time() + 5.0
        status = None
        while time.time() < end:
            drain(0.05)
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                break
        if status is None:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        assert code == 0, f"TUI exit code {code}"
        assert b"\x1b[?1049l" in raw_output and b"\x1b[?25h" in raw_output, "terminal not restored"
        print("TUI accessibility Unicode width PTY smoke: ok")
        return 0
    finally:
        for client in clients:
            client.close()
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    normal_accessibility_scenario()
    print("TUI accessibility marks/legends/mouse PTY smoke: ok")
    no_color_scenario()
    print("TUI accessibility NO_COLOR PTY smoke: ok")
    return unicode_width_scenario()


if __name__ == "__main__":
    sys.exit(main())
