#!/usr/bin/env python3
"""Real TUI bridge PTY smoke for browser disconnect grace/reconnect/retirement.

Uses fake native-host Unix socket clients against the built --multi TUI with a
short configured grace period so deterministic state transitions are observable
without real browsers.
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

    def wait_for(self, predicate, timeout=6.0, label="message"):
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


def connected(browser_id, name):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": "chromium",
            "adapter_name": "lifecycle-smoke/0.1.0",
            "capabilities": caps_full(),
        },
    }


def tab(browser_id, raw_id, window_id, index, title, group_id=None):
    data = {
        "id": f"{browser_id}:tab:{raw_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:{window_id}",
        "index": index,
        "title": title,
        "url": f"https://lifecycle.test/{raw_id}",
        "domain": "lifecycle.test",
        "active": index == 0,
        "pinned": False,
        "discarded": False,
        "audible": False,
        "loading": False,
    }
    if group_id:
        data["group_id"] = group_id
    return data


def group(browser_id, raw_id, window_id, title):
    return {
        "id": f"{browser_id}:grp:{raw_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:{window_id}",
        "title": title,
        "color": "blue",
        "collapsed": False,
    }


def snapshot(browser_id, tabs, groups=None):
    payload = {"type": "tab_snapshot", "tabs": tabs}
    if groups is not None:
        payload["groups"] = groups
    return {"version": 1, "payload": payload}


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-lifecycle-")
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
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    screen = TerminalScreen(34, 150)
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
        a.send(connected("chr-a", "Chromium Profile A"))
        b.send(connected("chr-b", "Chromium Profile B"))
        a.send(snapshot("chr-a", [
            tab("chr-a", "1", "10", 0, "Alpha Tab", "chr-a:grp:g1"),
            tab("chr-a", "2", "10", 1, "Alpha Second"),
        ], [group("chr-a", "g1", "10", "Alpha Group")]))
        b.send(snapshot("chr-b", [
            tab("chr-b", "7", "20", 0, "Bravo Tab", "chr-b:grp:g1"),
        ], [group("chr-b", "g1", "20", "Bravo Group")]))
        wait_for("2/2 connected")
        wait_for("Alpha Tab")
        wait_for("Bravo Tab")

        # Native Groups view shows both browser hierarchies during the grace window.
        os.write(fd, b"T")
        os.write(fd, b"L")  # branches start collapsed by default; expand all
        wait_for("Alpha Group")
        wait_for("Bravo Group")

        # A replacement connection for the same browser id supersedes the old
        # socket; closing the stale socket must not start disconnect/retirement.
        b_dup = Bridge(sock_path)
        clients.append(b_dup)
        b_dup.send(connected("chr-b", "Chromium Profile B"))
        b_dup.send(snapshot("chr-b", [
            tab("chr-b", "7", "20", 0, "Bravo Duplicate", "chr-b:grp:g1"),
        ], [group("chr-b", "g1", "20", "Bravo Group Updated")]))
        wait_for("Bravo Duplicate")
        b.close()
        drain(0.35)
        assert "2/2 connected" in screen.text(), screen.text()
        assert "Bravo Duplicate" in screen.text(), screen.text()

        # Actual disconnect keeps cached tabs/groups visible during grace.
        disconnect_start = time.perf_counter()
        b_dup.close()
        wait_for("1/2 connected")
        disconnect_ms = (time.perf_counter() - disconnect_start) * 1000.0
        wait_for("Bravo Duplicate")
        wait_for("Bravo Group Updated")

        # Reconnect before grace expiry cancels retirement and reconciles state.
        reconnect_start = time.perf_counter()
        b_re = Bridge(sock_path)
        clients.append(b_re)
        b_re.send(connected("chr-b", "Chromium Profile B"))
        b_re.send(snapshot("chr-b", [
            tab("chr-b", "7", "20", 0, "Bravo Reconnected", "chr-b:grp:g1"),
        ], [group("chr-b", "g1", "20", "Bravo Group Reconnected")]))
        wait_for("2/2 connected")
        wait_for("Bravo Reconnected")
        reconnect_ms = (time.perf_counter() - reconnect_start) * 1000.0
        wait_for("Bravo Group Reconnected")
        drain(1.1)  # longer than the 700 ms grace window
        assert "Bravo Reconnected" in screen.text(), screen.text()
        assert "Bravo Group Reconnected" in screen.text(), screen.text()

        # A later disconnect expires: retired browser/tabs/groups disappear.
        retire_start = time.perf_counter()
        b_re.close()
        wait_for("1/2 connected")
        wait_for("Bravo Reconnected", seconds=6.0, present=False)
        retire_ms = (time.perf_counter() - retire_start) * 1000.0
        wait_for("Bravo Group Reconnected", seconds=6.0, present=False)
        print(
            f"LIFECYCLE grace_ms=700 disconnect_visible_ms={disconnect_ms:.2f} "
            f"reconnect_recovered_ms={reconnect_ms:.2f} retire_after_close_ms={retire_ms:.2f}"
        )
        assert "Alpha Tab" in screen.text(), screen.text()
        assert "Alpha Group" in screen.text(), screen.text()

        # A new profile of the same browser family appears independently after
        # the old instance has been retired.
        c = Bridge(sock_path)
        clients.append(c)
        c.send(connected("chr-c", "Chromium Profile C"))
        c.send(snapshot("chr-c", [
            tab("chr-c", "9", "30", 0, "Charlie Tab"),
        ], []))
        wait_for("2/2 connected")
        os.write(fd, b"L")  # newly added browser branch starts collapsed
        wait_for("Charlie Tab")
        wait_for("Alpha Tab")
        assert "Bravo" not in screen.text(), screen.text()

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
        print("browser lifecycle bridge smoke: ok")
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
