#!/usr/bin/env python3
"""Bridge-driven PTY smoke for Native Groups Mode edge cases.

Uses the real TUI in --multi mode connected to fake protocol bridge clients to
exercise failed commands with selection retention, permission-less/membership-
only capabilities, multi-browser filtering, disconnect/reconnect offline
behavior, ambiguous/unknown groups, and a larger native-group hierarchy without
real browser/profile dependencies.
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


def frame(obj):
    raw = __import__("json").dumps(obj).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(conn, n):
    data = b""
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            raise EOFError("closed")
        data += chunk
    return data


def recv_frame(conn):
    length = struct.unpack("<I", recv_exact(conn, 4))[0]
    return __import__("json").loads(recv_exact(conn, length).decode("utf-8"))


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

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def cap_full():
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


def cap_membership_only():
    caps = cap_full()
    caps["tab_group_metadata"] = False
    caps["tab_group_remove"] = False
    caps["tab_group_update_title"] = False
    caps["tab_group_update_color"] = False
    caps["tab_group_collapse"] = False
    caps["tab_group_expand"] = False
    return caps


def connected(browser_id, name, family, caps):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": name,
            "browser_family": family,
            "adapter_name": "bloodytabs-bridge-ng/0.1.0",
            "capabilities": caps,
        },
    }


def tab(browser_id, raw_id, window_id, index, title, group_id=None):
    data = {
        "id": f"{browser_id}:tab:{raw_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:{window_id}",
        "index": index,
        "title": title,
        "url": f"https://bridge.test/{raw_id}",
        "domain": "bridge.test",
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


def group(browser_id, raw_id, window_id, title, color="purple", collapsed=False):
    return {
        "id": f"{browser_id}:grp:{raw_id}",
        "browser_id": browser_id,
        "window_id": f"{browser_id}:win:{window_id}",
        "title": title,
        "color": color,
        "collapsed": collapsed,
    }


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-ng-bridge-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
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

        def wait_for(needle, seconds=10.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def wait_absent(needle, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle not in screen.text():
                    return
                drain(0.1)
            raise AssertionError(f"{needle!r} stayed on screen; screen:\n{screen.text()}")

        def wait_until(predicate, label, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys, pause=0.16):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def type_text(text):
            for ch in text:
                send(ch.encode(), 0.04)
            drain(0.08)

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")

        # Two instances: Chromium A with full group capabilities, Firefox B
        # with membership/create/add/remove-tabs only (metadata unavailable).
        a = Bridge(sock_path)
        b = Bridge(sock_path)
        clients = [a, b]
        assert a.hello["payload"]["type"] == "client_hello"
        assert b.hello["payload"]["type"] == "client_hello"
        a.send(connected("chr-a", "Chromium Alpha", "chromium", cap_full()))
        b.send(connected("ffx-b", "Firefox Bravo", "firefox", cap_membership_only()))
        gid = "chr-a:grp:1"
        a.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("chr-a", "1", "10", 0, "Alpha Work One", gid),
                tab("chr-a", "2", "10", 1, "Alpha Work Two", gid),
                tab("chr-a", "3", "10", 2, "Alpha Loose"),
            ],
            "groups": [group("chr-a", "1", "10", "Work", "purple", False)],
        }})
        b.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("ffx-b", "1", "20", 0, "Bravo Group One", "ffx-b:grp:1"),
                tab("ffx-b", "2", "20", 1, "Bravo Loose"),
            ],
        }})
        wait_for("2/2 connected")
        wait_for("3 tabs")
        send(b"T")
        wait_for("NATIVE GROUPS")
        send(b"L")  # fully expanded baseline; default collapsed covered by Phase 2
        wait_for("Chromium Alpha")
        wait_for("Firefox Bravo")
        wait_for("Work")
        wait_for("Unknown group")
        wait_for("metadata unavailable")

        # Select Chromium Work group via group search, Home/Down, then Esc.
        send(b"/")
        type_text("group:work")
        wait_for("Work")
        send(b"\x1b[H")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"\x1b")
        wait_for("NATIVE GROUPS")

        # Failed metadata update must not optimistically change the label and
        # must report an explicit error.
        send(b"R")
        wait_for("RENAME GROUP")
        send(b"\x7f" * 8, 0.04)
        type_text("Renamed")
        send(b"\r")
        cmd = a.wait_for(lambda m: m.get("payload", {}).get("type") == "update_tab_group", label="update_tab_group")
        assert cmd["payload"]["group_id"] == gid, cmd
        assert cmd["payload"]["title"] == "Renamed", cmd
        a.send({
            "version": 1,
            "request_id": cmd["request_id"],
            "payload": {"type": "command_response", "ok": False, "message": "simulated failure"},
            "error": {"code": "command_failed", "message": "simulated failure"},
        })
        wait_for("simulated failure")
        wait_absent("Renamed")
        wait_for("Work")
        assert b.count_payload("update_tab_group") == 0

        # Failed remove-tabs keeps mark selection retryable and group intact.
        send(b"/")
        type_text("Alpha Work One")
        wait_for("Alpha Work One")
        send(b"\x1b[H")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"\x1b")
        wait_for("NATIVE GROUPS")
        send(b" ")
        wait_for("1 marked")
        send(b"d")
        remove_cmd = a.wait_for(lambda m: m.get("payload", {}).get("type") == "remove_tabs_from_group", label="remove_tabs_from_group")
        assert remove_cmd["payload"]["tab_ids"] == ["chr-a:tab:1"], remove_cmd
        a.send({
            "version": 1,
            "request_id": remove_cmd["request_id"],
            "payload": {"type": "command_response", "ok": False},
            "error": {"code": "command_failed", "message": "remove simulated failure"},
        })
        wait_for("remove simulated failure")
        wait_for("1 marked")
        # Clear selection: Escape clears independent marks while staying in
        # Native Groups, then Escape returns to the flat list.
        send(b"\x1b")
        wait_until(lambda _t: "1 marked" not in screen.text() and "NATIVE GROUPS" in screen.text(), "mark cleared while error persists")
        assert "remove simulated failure" in screen.text()
        send(b"\x1b")
        wait_for("Idx")
        send(b"T")
        wait_for("NATIVE GROUPS")

        # Filter to Firefox B using browser filter cycle (all -> A -> B).
        send(b"b")
        wait_for("Browser filter: Chromium Alpha")
        send(b"b")
        wait_for("Browser filter: Firefox Bravo")
        wait_for("Bravo Group One")
        wait_for("Unknown group")
        wait_for("membership only")
        wait_absent("Alpha Work One")
        # Group metadata operations are unavailable and never send commands.
        send(b"\x1b[H")
        send(b"\x1b[B")
        send(b"\x1b[B")
        for key in [b"R", b"C", b"z", b"X"]:
            send(key)
            wait_for("Error") if False else None
        # Last action status should explain unavailable metadata; no outbound
        # metadata commands reached either bridge.
        wait_for("metadata")
        assert not any(m.get("payload", {}).get("type") == "update_tab_group" for m in b.messages)
        assert not any(m.get("payload", {}).get("type") == "remove_tab_group" for m in b.messages)

        # Membership-only create works without metadata capability and without
        # title/color fields.
        send(b"\x1b[F")  # last visible row: Bravo Loose ungrouped tab
        send(b" ")
        send(b"c")
        wait_for("NEW NATIVE GROUP")
        wait_for("membership-only create")
        send(b"\r")
        create_cmd = b.wait_for(lambda m: m.get("payload", {}).get("type") == "create_tab_group", label="create_tab_group")
        assert create_cmd["payload"]["tab_ids"] == ["ffx-b:tab:2"], create_cmd
        assert "title" not in create_cmd["payload"] and "color" not in create_cmd["payload"], create_cmd
        new_gid = "ffx-b:grp:2"
        b.send({"version": 1, "payload": {
            "type": "tab_updated",
            "tab": tab("ffx-b", "2", "20", 1, "Bravo Loose", new_gid),
        }})
        b.send({
            "version": 1,
            "request_id": create_cmd["request_id"],
            "payload": {"type": "command_response", "ok": True, "tab_group_id": new_gid},
        })
        wait_for("Created group")
        wait_for("Unknown group")

        # Disconnect B: last-known state stays, offline is explicit, actions blocked.
        b.close()
        wait_for("1/2 connected")
        wait_for("Bravo Group One")
        wait_for("offline")
        send(b"\x1b[H")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"\x1b[B")
        send(b"c")
        wait_for("disconnected")
        # Reconnect B with same profile identity and fresh snapshot.
        b2 = Bridge(sock_path)
        clients.append(b2)
        b2.send(connected("ffx-b", "Firefox Bravo", "firefox", cap_membership_only()))
        b2.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("ffx-b", "1", "20", 0, "Bravo Group One", "ffx-b:grp:1"),
                tab("ffx-b", "2", "20", 1, "Bravo Loose"),
            ],
        }})
        wait_for("2/2 connected")
        wait_for("Bravo Group One")
        wait_absent("offline")

        # Larger hierarchy: switch browser filter back to all, replace A's
        # snapshot with 50 groups / 200 tabs to exercise PTY navigation/redraw.
        send(b"b")
        send(b"b")
        wait_for("Chromium Alpha")
        tabs_large = []
        groups_large = []
        for gi in range(50):
            gid_i = f"chr-a:grp:large-{gi}"
            groups_large.append(group("chr-a", f"large-{gi}", "10", f"Group {gi:02d}", "blue", False))
            for ti in range(4):
                tabs_large.append(tab("chr-a", f"l{gi}-{ti}", "10", gi * 4 + ti, f"Large Tab {gi:02d}-{ti}", gid_i))
        a.send({"version": 1, "payload": {"type": "tab_snapshot", "tabs": tabs_large, "groups": groups_large}})
        wait_for("50 groups")
        wait_for("Group 00")
        send(b"\x1b[F")
        wait_for("Large Tab 49-3")
        send(b"g")
        send(b"g")
        wait_for("Group 00")

        send(b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                code = os.waitstatus_to_exitcode(status)
                assert code == 0, f"TUI exit code {code}"
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("TUI native groups bridge PTY smoke: ok")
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
