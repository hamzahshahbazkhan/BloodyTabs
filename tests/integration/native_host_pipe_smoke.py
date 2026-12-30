#!/usr/bin/env python3
"""Pipe-based integration smoke test for the Blood native messaging host.

This is a test harness only; the native host itself is implemented in Blood.
It exercises partial reads, multiple frames, both bridge directions, malformed
JSON handling, invalid frame lengths, and clean EOF shutdown.
"""

import json
import os
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")


def frame(obj):
    raw = json.dumps(obj).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(stream, n):
    data = b""
    while len(data) < n:
        chunk = stream.recv(n - len(data))
        if not chunk:
            raise EOFError("unexpected end of stream")
        data += chunk
    return data


def recv_frame(sock):
    length = struct.unpack("<I", recv_exact(sock, 4))[0]
    return json.loads(recv_exact(sock, length).decode("utf-8"))


def recv_stdout_frame(pipe):
    header = pipe.read(4)
    if len(header) != 4:
        raise EOFError("missing stdout frame header")
    length = struct.unpack("<I", header)[0]
    body = pipe.read(length)
    if len(body) != length:
        raise EOFError("short stdout frame")
    return json.loads(body.decode("utf-8"))


def make_socket_dir():
    root = tempfile.mkdtemp(prefix="bt-host-pipe-")
    path = os.path.join(root, "bridge.sock")
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(path)
    server.listen(1)
    server.settimeout(5)
    return root, path, server


def spawn_host(path, server, extra_env=None):
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen(
        [HOST_BIN, "--socket", path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    conn, _ = server.accept()
    conn.settimeout(5)
    return proc, conn


def test_bridge():
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server)

        hello = {"version": 1, "payload": {"type": "client_hello", "client_name": "test", "client_version": "1"}}
        raw = frame(hello)
        proc.stdin.write(raw[:2])
        proc.stdin.flush()
        time.sleep(0.05)
        proc.stdin.write(raw[2:])
        proc.stdin.flush()
        got = recv_frame(conn)
        assert got["payload"]["type"] == "client_hello", got

        req1 = {"version": 1, "request_id": 1, "payload": {"type": "request_capabilities"}}
        req2 = {"version": 1, "request_id": 2, "payload": {"type": "request_snapshot"}}
        proc.stdin.write(frame(req1) + frame(req2))
        proc.stdin.flush()
        assert recv_frame(conn)["request_id"] == 1
        assert recv_frame(conn)["request_id"] == 2

        back = {"version": 1, "request_id": 7, "payload": {"type": "request_snapshot"}}
        conn.sendall(frame(back))
        assert recv_stdout_frame(proc.stdout) == back

        bad = b"{not json"
        proc.stdin.write(struct.pack("<I", len(bad)) + bad)
        proc.stdin.flush()
        error = recv_stdout_frame(proc.stdout)
        assert error["payload"]["type"] == "error", error
        assert error["payload"]["error"]["code"] == "invalid_json", error
        # A rejected browser frame is also surfaced to the TUI instead of
        # silently dropping the update.
        tui_error = recv_frame(conn)
        assert tui_error["payload"]["type"] == "error", tui_error
        assert tui_error["payload"]["error"]["code"] == "invalid_json", tui_error

        mystery = {"version": 1, "payload": {"type": "mystery_browser_event"}}
        proc.stdin.write(frame(mystery))
        proc.stdin.flush()
        error = recv_stdout_frame(proc.stdout)
        assert error["payload"]["type"] == "error", error
        assert error["payload"]["error"]["code"] == "unknown_message_type", error
        assert "mystery_browser_event" in error["payload"]["error"]["message"], error
        tui_error = recv_frame(conn)
        assert tui_error["payload"]["type"] == "error", tui_error
        assert tui_error["payload"]["error"]["code"] == "unknown_message_type", tui_error
        assert "mystery_browser_event" in tui_error["payload"]["error"]["message"], tui_error

        # Protocol errors must not disconnect or poison the bridge for later
        # valid messages.
        after_error = {"version": 1, "request_id": 8, "payload": {"type": "request_capabilities"}}
        proc.stdin.write(frame(after_error))
        proc.stdin.flush()
        assert recv_frame(conn) == after_error

        proc.stdin.close()
        rc = proc.wait(timeout=5)
        assert rc == 0, f"host exited {rc}: {proc.stderr.read().decode()}"
        conn.settimeout(1)
        assert conn.recv(1) == b""
        print("native host bridge pipe test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)


def test_host_metrics_interception():
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server, {"BLOODYTABS_METRICS_INTERVAL_MS": "500"})
        enable = {
            "version": 1,
            "request_id": 90,
            "payload": {"type": "set_metrics_sampling", "enabled": True},
        }
        conn.sendall(frame(enable))
        ack = recv_frame(conn)
        assert ack.get("request_id") == 90, ack
        assert ack["payload"]["type"] == "command_response", ack
        assert ack["payload"]["ok"] is True, ack
        # The host intercepts metrics control: it is not forwarded to Chromium.
        ready, _, _ = select.select([proc.stdout], [], [], 0.15)
        assert not ready, "set_metrics_sampling leaked to browser stdout"

        first = recv_frame(conn)
        assert first["payload"]["type"] == "metrics_snapshot", first
        metrics = first["payload"]["metrics"]
        assert metrics["process_count"] >= 1, metrics
        assert len(metrics["processes"]) == metrics["process_count"], metrics
        assert metrics["browser_memory"]["unit"] == "bytes", metrics
        assert metrics["browser_memory"]["scope"] == "browser", metrics
        assert metrics["browser_memory"]["value"] > 0, metrics
        assert metrics["browser_memory"]["shared"] is True, metrics
        assert metrics["browser_cpu"] is None, metrics

        # A later sample calculates CPU from the delta instead of cumulative ticks.
        second = None
        deadline = time.time() + 3.0
        while time.time() < deadline:
            message = recv_frame(conn)
            if message.get("payload", {}).get("type") == "metrics_snapshot":
                second = message
                break
            assert message.get("payload", {}).get("type") != "disconnected", message
        assert second is not None
        second_metrics = second["payload"]["metrics"]
        assert second_metrics["browser_cpu"] is not None, second_metrics
        assert second_metrics["browser_cpu"]["unit"] == "permille", second_metrics
        assert second_metrics["browser_cpu"]["scope"] == "browser", second_metrics
        assert second_metrics["browser_cpu"]["shared"] is True, second_metrics
        assert second_metrics["timestamp_ms"] > metrics["timestamp_ms"], second_metrics
        for process in second_metrics["processes"]:
            if process.get("memory") is not None:
                assert process["memory"]["scope"] == "process", process
                assert process["memory"]["unit"] == "bytes", process
                assert process["memory"]["shared"] is True, process

        disable = {
            "version": 1,
            "request_id": 91,
            "payload": {"type": "set_metrics_sampling", "enabled": False},
        }
        conn.sendall(frame(disable))
        ack2 = None
        deadline = time.time() + 2.0
        while time.time() < deadline:
            message = recv_frame(conn)
            if message.get("request_id") == 91:
                ack2 = message
                break
        assert ack2 is not None and ack2["payload"]["ok"] is True, ack2
        ready, _, _ = select.select([conn], [], [], 0.8)
        assert not ready, "host continued emitting metrics after disable"

        proc.stdin.close()
        rc = proc.wait(timeout=5)
        assert rc == 0, f"host exited {rc}: {proc.stderr.read().decode()}"
        print("native host metrics interception test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)


def test_invalid_frame_length():
    # Invalid browser-side frame length must terminate with an error.
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server)
        proc.stdin.write(struct.pack("<I", 0))
        proc.stdin.flush()
        rc = proc.wait(timeout=5)
        assert rc != 0, "host accepted zero browser frame length"
        print("native host invalid browser frame length test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)

    # Invalid TUI-side frame length must close only the TUI bridge; the host
    # stays attached to the browser and accepts a replacement TUI connection.
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server)
        conn.sendall(struct.pack("<I", 0))
        time.sleep(0.15)
        assert proc.poll() is None, "host exited after invalid TUI frame length"
        conn.close()
        conn = None
        server.settimeout(3)
        conn, _ = server.accept()
        conn.settimeout(2)
        hello = {"version": 1, "payload": {"type": "client_hello", "client_name": "test", "client_version": "1"}}
        conn.sendall(frame(hello))
        assert recv_stdout_frame(proc.stdout) == hello
        proc.stdin.close()
        rc = proc.wait(timeout=5)
        assert rc == 0, f"host exited {rc}: {proc.stderr.read().decode()}"
        print("native host invalid TUI frame length test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)


def test_tui_write_failure_reconnects():
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server)
        for attempt in range(3):
            enable = {
                "version": 1,
                "request_id": 100 + attempt,
                "payload": {"type": "set_metrics_sampling", "enabled": True},
            }
            # Send a request whose acknowledgement must be written back, then
            # close the TUI socket immediately so the write cannot be delivered.
            try:
                conn.sendall(frame(enable))
            except OSError:
                pass
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass
            conn = None
            time.sleep(0.12)
            assert proc.poll() is None, "host exited on TUI write failure"
            server.settimeout(3)
            conn, _ = server.accept()
            conn.settimeout(2)
            hello = {"version": 1, "payload": {"type": "client_hello", "client_name": "test", "client_version": "1"}}
            conn.sendall(frame(hello))
            assert recv_stdout_frame(proc.stdout) == hello
        proc.stdin.close()
        rc = proc.wait(timeout=5)
        assert rc == 0, f"host exited {rc}: {proc.stderr.read().decode()}"
        print("native host TUI write failure reconnect test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)

def spawn_host_without_server(path, extra_env=None):
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.Popen(
        [HOST_BIN, "--socket", path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    return proc


def test_host_waits_for_tui_and_reconnects():
    root = tempfile.mkdtemp(prefix="bt-host-persist-")
    path = os.path.join(root, "nested", "bridge.sock")
    proc = None
    server = None
    conn = None
    try:
        # Socket parent does not exist yet: host must stay attached to the
        # browser and wait event-driven rather than exiting/relying on the
        # extension's reconnect timer.
        proc = spawn_host_without_server(path)
        connected_payload = {
            "version": 1,
            "payload": {
                "type": "browser_connected",
                "browser_id": "wait-test",
                "browser_name": "Chromium",
                "adapter_name": "test-adapter",
                "capabilities": {
                    "tab_events": True,
                    "tab_snapshot": True,
                    "activate_tab": True,
                    "close_tab": True,
                    "move_tab": True,
                    "pin_tab": True,
                    "discard_tab": True,
                    "focus_window": True,
                    "restore_closed": False,
                    "resource_metrics": False,
                    "host_metrics": False,
                    "favicon_metadata": True,
                    "last_accessed": True,
                },
            },
        }
        proc.stdin.write(frame(connected_payload))
        proc.stdin.flush()
        time.sleep(0.15)
        assert proc.poll() is None, "host exited while TUI socket was absent"

        os.makedirs(os.path.dirname(path))
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(path)
        server.listen(2)
        server.settimeout(1.5)
        started = time.monotonic()
        conn, _ = server.accept()
        connect_ms = (time.monotonic() - started) * 1000.0
        assert connect_ms < 700.0, f"host took too long to connect after socket appeared: {connect_ms:.1f} ms"
        conn.settimeout(2)
        replayed = recv_frame(conn)
        assert replayed["payload"]["type"] == "browser_connected", replayed
        assert replayed["payload"]["browser_id"] == "wait-test", replayed

        # TUI greeting still reaches the browser and browser frames flow back.
        hello = {"version": 1, "payload": {"type": "client_hello", "client_name": "test", "client_version": "1"}}
        conn.sendall(frame(hello))
        assert recv_stdout_frame(proc.stdout) == hello

        # TUI disappears: host stays alive waiting for a replacement TUI.
        conn.close()
        conn = None
        server.close()
        server = None
        os.unlink(path)
        time.sleep(0.15)
        assert proc.poll() is None, "host exited instead of waiting for TUI reconnect"

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(path)
        server.listen(2)
        server.settimeout(1.5)
        started = time.monotonic()
        conn, _ = server.accept()
        reconnect_ms = (time.monotonic() - started) * 1000.0
        assert reconnect_ms < 700.0, f"host took too long to reconnect: {reconnect_ms:.1f} ms"
        conn.settimeout(2)
        replayed2 = recv_frame(conn)
        assert replayed2["payload"]["type"] == "browser_connected", replayed2
        assert replayed2["payload"]["browser_id"] == "wait-test", replayed2

        proc.stdin.close()
        rc = proc.wait(timeout=5)
        assert rc == 0, f"host exited {rc}: {proc.stderr.read().decode()}"
        print(f"native host wait/reconnect test: ok (connect {connect_ms:.1f} ms, reconnect {reconnect_ms:.1f} ms)")
    finally:
        if conn:
            try:
                conn.close()
            except OSError:
                pass
        if server:
            try:
                server.close()
            except OSError:
                pass
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        shutil.rmtree(root, ignore_errors=True)


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {HOST_BIN}", file=sys.stderr)
        return 2
    test_bridge()
    test_host_metrics_interception()
    test_invalid_frame_length()
    test_tui_write_failure_reconnects()
    test_host_waits_for_tui_and_reconnects()
    print("all native host integration tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
