#!/usr/bin/env python3
"""Real TUI worker smoke test with two concurrent browser bridge connections.

Uses the built bloodytabs binary in --multi mode behind a PTY and two fake
native-host Unix socket clients. Verifies concurrent connections/snapshots,
browser-instance filtering in the UI, targeted outbound command routing, and
independent disconnect status.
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
import subprocess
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


class BridgeClient:
    def __init__(self, sock_path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        deadline = time.time() + 8.0
        while True:
            try:
                self.sock.connect(sock_path)
                break
            except OSError:
                if time.time() >= deadline:
                    raise
                time.sleep(0.05)
        self.sock.settimeout(3.0)
        self.messages = []
        self.lock = threading.Lock()
        self.hello = recv_frame(self.sock)
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def _read_loop(self):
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

    def wait_for(self, predicate, timeout=6.0, label="message"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                match = next((m for m in self.messages if predicate(m)), None)
            if match is not None:
                return match
            time.sleep(0.05)
        with self.lock:
            seen = [m.get("payload", {}).get("type") for m in self.messages]
        raise AssertionError(f"timed out waiting for {label} on bridge; saw {seen}")

    def count_payload(self, kind):
        with self.lock:
            return sum(1 for m in self.messages if m.get("payload", {}).get("type") == kind)

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def connected(browser_id, name, family):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": family,
            "adapter_name": "bloodytabs-smoke-adapter/0.1.0",
            "capabilities": {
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
            },
        },
    }


def tab(browser_id, tab_id, window_id, index, title, domain, active):
    return {
        "id": f"{browser_id}:tab:{tab_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:{window_id}",
        "index": index,
        "title": title,
        "url": f"https://{domain}/",
        "domain": domain,
        "active": active,
        "pinned": False,
        "discarded": False,
        "audible": False,
        "loading": False,
    }


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-multi-worker-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    screen = TerminalScreen(34, 150)
    clients = []
    try:
        def drain(seconds=0.1):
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
                screen.feed(chunk)

        def wait_for(needle, seconds=8.0, present=True):
            end = time.time() + seconds
            while time.time() < end:
                if (needle in screen.text()) == present:
                    return True
                drain(0.1)
            detail = "present" if present else "absent"
            raise AssertionError(f"waiting for {needle!r} {detail}; screen:\n{screen.text()}")

        def send_key(key):
            os.write(fd, key if isinstance(key, bytes) else key.encode("utf-8"))
            drain(0.2)

        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")

        a = BridgeClient(sock_path)
        b = BridgeClient(sock_path)
        clients = [a, b]
        assert a.hello["payload"]["type"] == "client_hello", a.hello
        assert b.hello["payload"]["type"] == "client_hello", b.hello
        a.send(connected("chr-a", "Chromium Profile A", "chromium"))
        b.send(connected("ffx-b", "Firefox Default", "firefox"))
        a.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("chr-a", "1", "10", 0, "Alpha Simultaneous Tab", "shared.test", True),
                tab("chr-a", "2", "10", 1, "Alpha Second Tab", "alpha.test", False),
            ],
        }})
        b.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("ffx-b", "7", "20", 0, "Bravo Simultaneous Tab", "shared.test", True),
            ],
        }})
        wait_for("2/2 connected")
        wait_for("Alpha Simultaneous Tab")
        wait_for("Bravo Simultaneous Tab")
        wait_for("3 tabs")
        assert "[chr1]" in screen.text() and "[ffx2]" in screen.text(), screen.text()

        # An unnamed local probe connection closing must not disconnect a live browser.
        probe = BridgeClient(sock_path)
        assert probe.hello["payload"]["type"] == "client_hello"
        probe.close()
        drain(0.3)
        assert "2/2 connected" in screen.text(), screen.text()
        assert "LINK disconnected" not in screen.text(), screen.text()

        # Browser cycle: all -> A -> B -> all.
        send_key(b"b")
        wait_for("Alpha Simultaneous Tab")
        wait_for("Bravo Simultaneous Tab", present=False)
        wait_for("Browser filter: Chromium Profile A")
        send_key(b"b")
        wait_for("Bravo Simultaneous Tab")
        wait_for("Alpha Simultaneous Tab", present=False)
        send_key(b"b")
        wait_for("Alpha Simultaneous Tab")
        wait_for("Bravo Simultaneous Tab")

        # Filter to A explicitly so the selected row is deterministic, then pin
        # and verify the command routes only to A's bridge connection.
        send_key(b"b")
        wait_for("Bravo Simultaneous Tab", present=False)
        send_key(b"g")
        send_key(b"g")
        send_key(b"p")
        routed = a.wait_for(
            lambda m: m.get("payload", {}).get("type") == "set_pinned",
            label="set_pinned routed to A",
        )
        payload = routed["payload"]
        assert payload["tab_id"] == "chr-a:tab:1", payload
        assert payload["pinned"] is True, payload
        # Give B's reader a chance to catch mistakes; it must not receive A's command.
        time.sleep(0.3)
        assert b.count_payload("set_pinned") == 0, "command leaked to browser B"
        request_id = routed["request_id"]
        a.send({"version": 1, "payload": {"type": "tab_pinned", "tab_id": "chr-a:tab:1", "pinned": True}})
        a.send({"version": 1, "request_id": request_id, "payload": {
            "type": "command_response", "ok": True,
        }})
        wait_for("Pinned Alpha Simultaneous Tab")

        # Return to all instances before testing B's independent disconnect.
        send_key(b"b")
        send_key(b"b")
        wait_for("Bravo Simultaneous Tab")
        b.close()
        wait_for("1/2 connected")
        wait_for("Alpha Simultaneous Tab")
        wait_for("Bravo Simultaneous Tab")  # last-known snapshot remains visible

        # A newer connection for the same browser instance supersedes the old
        # connection; closing the stale socket must not disconnect the live one.
        a2 = BridgeClient(sock_path)
        clients.append(a2)
        a2.send(connected("chr-a", "Chromium Profile A", "chromium"))
        a2.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("chr-a", "1", "10", 0, "Alpha Duplicate Connection Tab", "shared.test", True),
            ],
        }})
        wait_for("Alpha Duplicate Connection Tab")
        a.close()
        drain(0.4)
        assert "1/2 connected" in screen.text(), screen.text()
        assert "LINK disconnected" not in screen.text(), screen.text()
        a2.close()
        wait_for("disconnected")

        send_key(b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                assert os.waitstatus_to_exitcode(status) == 0
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("multi-browser worker smoke: ok")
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
