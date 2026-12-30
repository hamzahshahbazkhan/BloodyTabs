#!/usr/bin/env python3
"""Controlled-socket tests for bridge worker connection/resource bounds.

Runs the built --multi TUI with a low connection cap and exercises excess
connection rejection, slot release, rapid connect/disconnect, oversized frame
rejection before payload allocation, truncated frame cleanup, and healthy-peer
isolation against controlled local Unix socket peers.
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

NATIVE_INCOMING_LIMIT = 16 * 1024 * 1024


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
    if length > NATIVE_INCOMING_LIMIT:
        raise AssertionError(f"unexpected huge frame length {length}")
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
        self.sock.settimeout(0.2)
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


def caps():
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
    }


def connected(browser_id, name):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": "chromium",
            "adapter_name": "limits-smoke/0.1.0",
            "capabilities": caps(),
        },
    }


def tab(browser_id, raw_id, title):
    return {
        "id": f"{browser_id}:tab:{raw_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:1",
        "index": 0,
        "title": title,
        "url": f"https://limits.test/{raw_id}",
        "domain": "limits.test",
        "active": True,
        "pinned": False,
        "discarded": False,
        "audible": False,
        "loading": False,
    }


def snapshot(browser_id, title):
    return {
        "version": 1,
        "payload": {
            "type": "tab_snapshot",
            "tabs": [tab(browser_id, "1", title)],
        },
    }


def update_title(browser_id, title):
    return {
        "version": 1,
        "payload": {
            "type": "tab_updated",
            "tab": tab(browser_id, "1", title),
        },
    }


def raw_connect(path):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    deadline = time.time() + 5.0
    while True:
        try:
            sock.connect(path)
            return sock
        except OSError:
            if time.time() >= deadline:
                raise
            time.sleep(0.03)


def expect_closed(sock, timeout=2.0):
    sock.setblocking(False)
    end = time.time() + timeout
    while time.time() < end:
        ready, _, _ = select.select([sock], [], [], 0.05)
        if not ready:
            continue
        try:
            data = sock.recv(4096)
        except BlockingIOError:
            continue
        except ConnectionResetError:
            return True
        if data == b"":
            return True
        raise AssertionError(f"unexpected data on rejected/malformed connection: {data!r}")
    raise AssertionError("connection was not closed by worker")


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-bridge-limits-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.update({
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "BLOODYTABS_SOCKET": sock_path,
        "BLOODYTABS_MAX_BRIDGE_CONNECTIONS": "2",
        "BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES": "4096",
        "BLOODYTABS_DISCONNECT_GRACE_MS": "100",
    })
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    screen = TerminalScreen(34, 150)
    clients = []
    raw_socks = []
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

        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")

        a = Bridge(sock_path)
        b = Bridge(sock_path)
        clients = [a, b]
        assert a.hello["payload"]["type"] == "client_hello"
        assert b.hello["payload"]["type"] == "client_hello"
        a.send(connected("chr-a", "Chromium A"))
        b.send(connected("chr-b", "Chromium B"))
        a.send(snapshot("chr-a", "Alpha Limit Tab"))
        b.send(snapshot("chr-b", "Bravo Limit Tab"))
        wait_for("2/2 connected")
        wait_for("Alpha Limit Tab")
        wait_for("Bravo Limit Tab")

        # Connection limit reached: excess peer is closed without evicting or
        # disrupting healthy existing peers.
        reject_start = time.perf_counter()
        excess = raw_connect(sock_path)
        raw_socks.append(excess)
        expect_closed(excess)
        reject_ms = (time.perf_counter() - reject_start) * 1000.0
        excess.close()
        raw_socks.remove(excess)
        b.send(update_title("chr-b", "Bravo After Excess"))
        wait_for("Bravo After Excess")
        assert "2/2 connected" in screen.text(), screen.text()

        # Rapid connect/disconnect churn must not leak counters or disturb b.
        churn_start = time.perf_counter()
        for _ in range(64):
            churn = raw_connect(sock_path)
            churn.close()
            drain(0.01)
        churn_ms = (time.perf_counter() - churn_start) * 1000.0
        b.send(update_title("chr-b", "Bravo After Churn"))
        wait_for("Bravo After Churn")
        print(
            f"BRIDGE_LIMITS max_connections=2 excess_reject_ms={reject_ms:.2f} "
            f"churn_64_ms={churn_ms:.2f}"
        )
        assert "2/2 connected" in screen.text(), screen.text()

        # Closing one peer releases its slot for a new connection.
        a.close()
        clients = [b]
        wait_for("Alpha Limit Tab", seconds=5.0, present=False)
        d = Bridge(sock_path)
        clients.append(d)
        assert d.hello["payload"]["type"] == "client_hello"
        d.send(connected("chr-d", "Chromium D"))
        d.send(snapshot("chr-d", "Delta Limit Tab"))
        wait_for("Delta Limit Tab")

        # A malformed declared frame length is rejected before payload
        # allocation and closes only that peer.
        d.close()
        clients = [b]
        wait_for("Delta Limit Tab", seconds=5.0, present=False)
        malformed = raw_connect(sock_path)
        raw_socks.append(malformed)
        assert recv_frame(malformed)["payload"]["type"] == "client_hello"
        malformed.sendall(struct.pack("<I", NATIVE_INCOMING_LIMIT + 1))
        expect_closed(malformed)
        malformed.close()
        raw_socks.remove(malformed)
        b.send(update_title("chr-b", "Bravo After Oversized"))
        wait_for("Bravo After Oversized")

        # Truncated frame cleanup plus a slow peer that never reads its socket
        # must not block updates from the healthy peer.
        truncated = raw_connect(sock_path)
        raw_socks.append(truncated)
        assert recv_frame(truncated)["payload"]["type"] == "client_hello"
        truncated.sendall(struct.pack("<I", 100) + b"abc")
        truncated.close()
        raw_socks.remove(truncated)

        slow = raw_connect(sock_path)
        raw_socks.append(slow)
        assert recv_frame(slow)["payload"]["type"] == "client_hello"
        slow.sendall(frame(connected("chr-slow", "Slow Chromium")))
        time.sleep(0.15)
        b.send(update_title("chr-b", "Bravo With Slow Peer"))
        wait_for("Bravo With Slow Peer")
        slow.close()
        raw_socks.remove(slow)
        time.sleep(0.15)

        # After the slow peer closes, a fresh peer can still connect normally.
        final = Bridge(sock_path)
        clients.append(final)
        final.send(connected("chr-f", "Chromium F"))
        final.send(snapshot("chr-f", "Foxtrot Limit Tab"))
        wait_for("Foxtrot Limit Tab")
        assert "Bravo With Slow Peer" in screen.text(), screen.text()

        os.write(fd, b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                assert os.waitstatus_to_exitcode(status) == 0
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("bridge limits smoke: ok")
        return 0
    finally:
        for sock in raw_socks:
            try:
                sock.close()
            except OSError:
                pass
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
