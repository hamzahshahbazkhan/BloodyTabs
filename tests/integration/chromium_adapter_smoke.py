#!/usr/bin/env python3
"""Real-Chromium integration smoke test for the MV3 adapter and Blood host.

Launch Chromium headless with the unpacked extension and a temporary profile,
register the Blood native host manifest in that profile, and attach it to a
simulated TUI Unix socket. This verifies real tabs, lifecycle events, command
responses, stale IDs, and reconnection. It is a test harness only; the adapter
and native host are the committed JavaScript/Blood implementations.
"""

import json
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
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
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_snapshot" for m in msgs),
            label="initial tab_snapshot",
        )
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
