#!/usr/bin/env python3
"""Real-Chromium integration smoke test for the MV3 adapter and Blood host.

Launch Chromium headless with the unpacked extension and a temporary profile,
register the Blood native host manifest in that profile, and attach it to a
simulated TUI Unix socket. This verifies real tabs, lifecycle events, command
responses, stale IDs, and reconnection. It is a test harness only; the adapter
and native host are the committed JavaScript/Blood implementations.
"""

import base64
import json
import os
import random
import secrets
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
EXTENSION_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"


def frame(obj):
    raw = json.dumps(obj).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(conn, n):
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError("socket closed")
        buf += chunk
    return buf


def recv_frame(conn):
    length = struct.unpack("<I", recv_exact(conn, 4))[0]
    return json.loads(recv_exact(conn, length).decode("utf-8"))


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class FakeTui:
    def __init__(self, path):
        self.path = path
        self.messages = []
        self.connections = []
        self.connection_count = 0
        self.lock = threading.Lock()
        self.stop = False
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(4)
        self.server.settimeout(0.25)
        self.thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.thread.start()

    def _accept_loop(self):
        while not self.stop:
            try:
                conn, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with self.lock:
                self.connection_count += 1
                self.connections.append(conn)
            try:
                conn.sendall(frame({
                    "version": 1,
                    "payload": {
                        "type": "client_hello",
                        "client_name": "BloodyTabs-SmokeTest",
                        "client_version": "0.1.0",
                    },
                }))
            except OSError:
                continue
            threading.Thread(target=self._read_loop, args=(conn,), daemon=True).start()

    def _read_loop(self, conn):
        conn.settimeout(0.25)
        while not self.stop:
            try:
                msg = recv_frame(conn)
            except socket.timeout:
                continue
            except (OSError, EOFError, ValueError):
                return
            with self.lock:
                self.messages.append(msg)

    def wait_for(self, predicate, timeout=10.0, label="condition"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                result = predicate(self.messages, self.connection_count)
            if result:
                return result
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for {label}")

    def send(self, obj):
        with self.lock:
            conn = self.connections[-1]
        conn.sendall(frame(obj))

    def drop_connections(self):
        with self.lock:
            conns = list(self.connections)
            self.connections.clear()
        for conn in conns:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass

    def close(self):
        self.stop = True
        self.drop_connections()
        self.server.close()


def http_json(port, path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


class CDPClient:
    """Minimal RFC6455 CDP client using only the Python standard library."""

    def __init__(self, ws_url):
        parsed = urllib.parse.urlparse(ws_url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=8)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        path = parsed.path + (("?" + parsed.query) if parsed.query else "")
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {parsed.hostname}:{parsed.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(request.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise EOFError("CDP handshake closed")
            response += chunk
        head, self.buffer = response.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise AssertionError(f"CDP handshake failed: {head[:200]!r}")
        self.next_id = 0

    def _read_exact(self, n):
        out = b""
        while len(out) < n:
            if self.buffer:
                take = self.buffer[: n - len(out)]
                self.buffer = self.buffer[len(take):]
                out += take
            else:
                chunk = self.sock.recv(n - len(out))
                if not chunk:
                    raise EOFError("CDP socket closed")
                out += chunk
        return out

    def _send_frame(self, opcode, payload):
        mask = secrets.token_bytes(4)
        header = bytearray([0x80 | opcode])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self):
        first, second = self._read_exact(2)
        opcode = first & 0x0F
        masked = (second & 0x80) != 0
        n = second & 0x7F
        if n == 126:
            n = struct.unpack(">H", self._read_exact(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self._read_exact(8))[0]
        mask = self._read_exact(4) if masked else b""
        payload = self._read_exact(n)
        if mask:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        return opcode, payload

    def call(self, method, params=None):
        self.next_id += 1
        request_id = self.next_id
        self._send_frame(1, json.dumps({"id": request_id, "method": method, "params": params or {}}).encode())
        while True:
            opcode, payload = self._recv_frame()
            if opcode == 9:
                self._send_frame(10, payload)
                continue
            if opcode == 8:
                raise EOFError("CDP websocket closed")
            if opcode != 1:
                continue
            message = json.loads(payload.decode())
            if message.get("id") == request_id:
                if "error" in message:
                    raise AssertionError(f"CDP {method} failed: {message['error']}")
                return message.get("result", {})

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def request_snapshot(tui, request_id, timeout=10.0):
    tui.send({"version": 1, "request_id": request_id, "payload": {"type": "request_snapshot"}})
    message = tui.wait_for(
        lambda msgs, _: next(
            (
                m
                for m in msgs
                if m.get("request_id") == request_id
                and m.get("payload", {}).get("type") == "tab_snapshot"
            ),
            None,
        ),
        timeout=timeout,
        label=f"snapshot request {request_id}",
    )
    return message["payload"]["tabs"]


def wait_snapshot(tui, predicate, request_ids, label, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        request_ids[0] += 1
        tabs = request_snapshot(tui, request_ids[0])
        result = predicate(tabs)
        if result:
            return result
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for snapshot {label}")


def send_command(tui, request_id, payload):
    tui.send({"version": 1, "request_id": request_id, "payload": payload})
    return tui.wait_for(
        lambda msgs, _: next(
            (
                m
                for m in msgs
                if m.get("request_id") == request_id
                and m.get("payload", {}).get("type") == "command_response"
            ),
            None,
        ),
        label=f"command response {payload.get('type')}",
    )


def wait_event(tui, payload_type, predicate, label, timeout=10.0):
    return tui.wait_for(
        lambda msgs, _: next(
            (
                m
                for m in msgs
                if m.get("payload", {}).get("type") == payload_type and predicate(m.get("payload", {}))
            ),
            None,
        ),
        timeout=timeout,
        label=label,
    )


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {HOST_BIN}", file=sys.stderr)
        return 2
    if not os.path.isfile(os.path.join(EXTENSION_DIR, "manifest.json")):
        print(f"error: extension not found: {EXTENSION_DIR}", file=sys.stderr)
        return 2

    root = tempfile.mkdtemp(prefix="bt-chromium-smoke-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    manifest = {
        "name": "com.bloodytabs.host",
        "description": "BloodyTabs smoke test host",
        "path": os.path.abspath(HOST_BIN),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
    }
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f)

    sock_path = os.path.join(root, "bridge.sock")
    port = free_port()
    tui = FakeTui(sock_path)
    env = os.environ.copy()
    env["BLOODYTABS_SOCKET"] = sock_path
    log_path = os.path.join(root, "chromium.log")
    log = open(log_path, "w", encoding="utf-8")
    cmd = [
        CHROMIUM_BIN,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={profile}",
        f"--disable-extensions-except={EXTENSION_DIR}",
        f"--load-extension={EXTENSION_DIR}",
        f"--remote-debugging-port={port}",
        "--remote-allow-origins=*",
        "about:blank",
    ]
    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )
    try:
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "browser_connected" for m in msgs),
            label="browser_connected",
        )
        initial_snapshot_message = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"),
                None,
            ),
            label="initial tab_snapshot",
        )
        assert initial_snapshot_message["payload"].get("groups") == [], initial_snapshot_message
        print("chromium: browser_connected and initial snapshot received")

        for _ in range(80):
            try:
                http_json(port, "/json/version")
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        http_json(port, "/json/new?data:text/html,<title>Created%20Smoke%20Tab</title>", method="PUT")
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_created" for m in msgs),
            label="tab_created",
        )
        tui.wait_for(
            lambda msgs, _: any(
                m.get("payload", {}).get("type") == "tab_updated"
                and m.get("payload", {}).get("tab", {}).get("title") == "Created Smoke Tab"
                for m in msgs
            ),
            label="tab_updated title",
        )
        print("chromium: tab_created and tab_updated received")

        targets = json.loads(http_json(port, "/json/list"))
        created = next(t for t in targets if t.get("url", "").startswith("data:text/html"))
        initial = next(t for t in targets if t.get("url") == "about:blank")

        with tui.lock:
            before_activated = sum(1 for m in tui.messages if m.get("payload", {}).get("type") == "tab_activated")
        http_json(port, "/json/activate/" + initial["id"])
        tui.wait_for(
            lambda msgs, _: sum(1 for m in msgs if m.get("payload", {}).get("type") == "tab_activated") > before_activated,
            label="tab_activated",
        )
        print("chromium: tab_activated received")

        http_json(port, "/json/close/" + created["id"])
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_closed" for m in msgs),
            label="tab_closed",
        )
        print("chromium: tab_closed received")

        # Command response and stale-ID handling through the host bridge.
        tui.send({"version": 1, "request_id": 17, "payload": {"type": "request_capabilities"}})
        caps = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == 17 and m.get("payload", {}).get("type") == "capabilities_report"),
                None,
            ),
            label="capabilities_report",
        )
        assert caps["payload"]["capabilities"]["tab_events"] is True
        assert caps["payload"]["capabilities"]["resource_metrics"] is False
        assert caps["payload"]["capabilities"]["host_metrics"] is True
        for flag in (
            "tab_group_membership", "tab_group_metadata", "tab_group_create",
            "tab_group_remove", "tab_group_add_tabs", "tab_group_remove_tabs",
            "tab_group_update_title", "tab_group_update_color", "tab_group_collapse",
            "tab_group_expand",
        ):
            assert caps["payload"]["capabilities"].get(flag) is True, (flag, caps)

        tui.send({
            "version": 1,
            "request_id": 19,
            "payload": {"type": "close_tab", "tab_id": "stale-browser:tab:999"},
        })
        stale = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == 19 and m.get("payload", {}).get("type") == "command_response"),
                None,
            ),
            label="stale command response",
        )
        assert stale["payload"]["ok"] is False
        assert stale["error"]["code"] == "stale_tab_id"
        print("chromium: command response and stale id handling verified")

        # Request a fresh snapshot and pin the initial tab through the command path.
        tui.send({"version": 1, "request_id": 18, "payload": {"type": "request_snapshot"}})
        snap = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == 18 and m.get("payload", {}).get("type") == "tab_snapshot"),
                None,
            ),
            label="requested snapshot",
        )
        live_tab = snap["payload"]["tabs"][0]["id"]
        tui.send({"version": 1, "request_id": 20, "payload": {"type": "set_pinned", "tab_id": live_tab, "pinned": True}})
        pin_resp = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == 20 and m.get("payload", {}).get("type") == "command_response"),
                None,
            ),
            label="pin command response",
        )
        assert pin_resp["payload"]["ok"] is True
        tui.wait_for(
            lambda msgs, _: any(
                m.get("payload", {}).get("type") == "tab_pinned"
                and m.get("payload", {}).get("tab_id") == live_tab
                and m.get("payload", {}).get("pinned") is True
                for m in msgs
            ),
            label="tab_pinned event",
        )
        print("chromium: pin command and tab_pinned event verified")

        # Milestone 4 operations against real Chromium tabs/windows.
        request_ids = [50]

        def create_tab(title):
            url = "data:text/html,<title>%s</title>" % urllib.parse.quote(title)
            http_json(port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")

        create_tab("Ops Alpha")
        create_tab("Ops Beta")
        alpha = wait_snapshot(
            tui,
            lambda tabs: next((t for t in tabs if t.get("title") == "Ops Alpha" and t.get("loading") is False), None),
            request_ids,
            "Ops Alpha loaded",
        )
        beta = wait_snapshot(
            tui,
            lambda tabs: next((t for t in tabs if t.get("title") == "Ops Beta" and t.get("loading") is False), None),
            request_ids,
            "Ops Beta loaded",
        )
        print("chromium: created two operation tabs")

        # 1. Activate a tab and focus its window.
        request_ids[0] += 1
        activate_id = request_ids[0]
        resp = send_command(tui, activate_id, {"type": "activate_tab", "tab_id": beta["id"]})
        assert resp["payload"]["ok"] is True, resp
        wait_event(tui, "tab_activated", lambda p: p.get("tab_id") == beta["id"], "tab_activated for Beta")
        tabs = wait_snapshot(
            tui,
            lambda ts: next(
                (
                    t
                    for t in ts
                    if t.get("id") == beta["id"]
                    and t.get("active") is True
                    and any(a.get("id") == alpha["id"] and a.get("active") is False for a in ts)
                ),
                None,
            ),
            request_ids,
            "Beta active",
        )
        assert tabs is not None
        print("chromium: activate_tab verified against snapshot")

        # 2. Pin and unpin a tab.
        for pinned in (True, False):
            request_ids[0] += 1
            rid = request_ids[0]
            resp = send_command(tui, rid, {"type": "set_pinned", "tab_id": alpha["id"], "pinned": pinned})
            assert resp["payload"]["ok"] is True, resp
            wait_event(
                tui,
                "tab_pinned",
                lambda p, want=pinned: p.get("tab_id") == alpha["id"] and p.get("pinned") is want,
                f"tab_pinned {pinned}",
            )
            got = wait_snapshot(
                tui,
                lambda ts, want=pinned: next(
                    (t for t in ts if t.get("id") == alpha["id"] and t.get("pinned") is want), None
                ),
                request_ids,
                f"pinned {pinned}",
            )
            assert got is not None
        print("chromium: pin/unpin verified against snapshot")

        # 3. Discard an eligible inactive tab and wake it via activation.
        activate_new = send_command(tui, 180, {"type": "activate_tab", "tab_id": beta["id"]})
        assert activate_new["payload"]["ok"] is True, activate_new
        wait_snapshot(
            tui,
            lambda ts: next(
                (
                    t
                    for t in ts
                    if t.get("id") == alpha["id"]
                    and t.get("active") is False
                    and t.get("audible") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            request_ids,
            "Alpha eligible for discard",
        )
        old_alpha_id = alpha["id"]
        discard_resp = send_command(tui, 181, {"type": "set_discarded", "tab_id": old_alpha_id, "discarded": True})
        assert discard_resp["payload"]["ok"] is True, discard_resp
        replaced = wait_event(
            tui,
            "tab_replaced",
            lambda p: p.get("old_tab_id") == old_alpha_id,
            "tab_replaced after discard",
        )
        new_alpha_id = replaced["payload"]["new_tab_id"]
        assert new_alpha_id != old_alpha_id
        wait_event(
            tui,
            "tab_discarded",
            lambda p: p.get("tab_id") == new_alpha_id and p.get("discarded") is True,
            "tab_discarded true",
        )
        wait_snapshot(
            tui,
            lambda ts: next(
                (
                    t
                    for t in ts
                    if t.get("id") == new_alpha_id
                    and t.get("discarded") is True
                    and all(old.get("id") != old_alpha_id for old in ts)
                ),
                None,
            ),
            request_ids,
            "Alpha discarded under replaced id",
        )
        alpha["id"] = new_alpha_id
        print("chromium: discard + tab_replaced verified against snapshot")
        wake_resp = send_command(tui, 182, {"type": "activate_tab", "tab_id": alpha["id"]})
        assert wake_resp["payload"]["ok"] is True, wake_resp
        wait_event(tui, "tab_activated", lambda p: p.get("tab_id") == alpha["id"], "tab_activated wake")
        wait_event(
            tui,
            "tab_discarded",
            lambda p: p.get("tab_id") == alpha["id"] and p.get("discarded") is False,
            "tab_discarded false wake",
        )
        wait_snapshot(
            tui,
            lambda ts: next(
                (
                    t
                    for t in ts
                    if t.get("id") == alpha["id"]
                    and t.get("discarded") is False
                    and t.get("active") is True
                ),
                None,
            ),
            request_ids,
            "Alpha awake",
        )
        print("chromium: wake via activation verified against snapshot")

        # 4. Move a tab to another real Chromium window via CDP.
        version = json.loads(http_json(port, "/json/version"))
        cdp = CDPClient(version["webSocketDebuggerUrl"])
        try:
            created_window = cdp.call(
                "Target.createTarget",
                {"url": "data:text/html,<title>Second Window</title>", "newWindow": True},
            )
            assert created_window.get("targetId")
            second_tab = wait_snapshot(
                tui,
                lambda ts: next(
                    (t for t in ts if t.get("title") == "Second Window" and t.get("loading") is False),
                    None,
                ),
                request_ids,
                "second window tab",
            )
            assert second_tab["window_id"] != alpha["window_id"]
            dest_window = second_tab["window_id"]
            request_ids[0] += 1
            dest_snapshot_id = request_ids[0]
            dest_count = sum(
                1 for t in request_snapshot(tui, dest_snapshot_id) if t.get("window_id") == dest_window
            )
            request_ids[0] += 1
            move_resp = send_command(
                tui,
                request_ids[0],
                {
                    "type": "move_tab",
                    "tab_id": alpha["id"],
                    "window_id": dest_window,
                    "index": dest_count,
                },
            )
            assert move_resp["payload"]["ok"] is True, move_resp
            wait_event(
                tui,
                "tab_moved",
                lambda p: p.get("tab_id") == alpha["id"] and p.get("window_id") == dest_window,
                "tab_moved to second window",
            )
            moved = wait_snapshot(
                tui,
                lambda ts: next(
                    (
                        t
                        for t in ts
                        if t.get("id") == alpha["id"] and t.get("window_id") == dest_window
                    ),
                    None,
                ),
                request_ids,
                "Alpha moved to second window",
            )
            assert moved.get("index") == dest_count, moved
            # Actual browser target list still contains the moved page.
            targets = json.loads(http_json(port, "/json/list"))
            assert any("Ops%20Alpha" in t.get("url", "") or "Ops Alpha" in t.get("title", "") for t in targets)
            print("chromium: move_tab across real windows verified against snapshot")
        finally:
            cdp.close()

        # 5. Close a tab and verify it disappears from Chromium and the snapshot.
        request_ids[0] += 1
        close_id = request_ids[0]
        close_resp = send_command(tui, close_id, {"type": "close_tab", "tab_id": alpha["id"]})
        assert close_resp["payload"]["ok"] is True, close_resp
        wait_event(tui, "tab_closed", lambda p: p.get("tab_id") == alpha["id"], "tab_closed Alpha")
        wait_snapshot(
            tui,
            lambda ts: True if all(t.get("id") != alpha["id"] for t in ts) else None,
            request_ids,
            "Alpha absent from snapshot",
        )
        targets = json.loads(http_json(port, "/json/list"))
        assert not any(t.get("title") == "Ops Alpha" for t in targets)
        print("chromium: close_tab verified against Chromium and snapshot")

        # 6. Another stale-ID command path for a live tab with a stale window.
        stale_move = send_command(
            tui,
            192,
            {
                "type": "move_tab",
                "tab_id": beta["id"],
                "window_id": "stale-browser:win:999",
                "index": 0,
            },
        )
        assert stale_move["payload"]["ok"] is False
        assert stale_move["error"]["code"] == "stale_tab_id"
        print("chromium: stale window id error verified")

        # Force host disconnection; extension must reconnect and resync.
        with tui.lock:
            old_connections = tui.connection_count
            old_snapshots = sum(1 for m in tui.messages if m.get("payload", {}).get("type") == "tab_snapshot")
        tui.drop_connections()
        tui.wait_for(
            lambda _msgs, count: count > old_connections,
            timeout=10.0,
            label="reconnected host",
        )
        tui.wait_for(
            lambda msgs, _: sum(1 for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot") > old_snapshots,
            timeout=10.0,
            label="resync snapshot after reconnect",
        )
        print("chromium: reconnection and fresh snapshot verified")
        print("all Chromium adapter integration tests passed")
        return 0
    except Exception:
        try:
            log.flush()
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                tail = f.read()[-3000:]
            print("--- chromium log tail ---", file=sys.stderr)
            print(tail, file=sys.stderr)
        except OSError:
            pass
        raise
    finally:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except OSError:
            pass
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                pass
        log.close()
        tui.close()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
