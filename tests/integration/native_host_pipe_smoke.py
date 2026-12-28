#!/usr/bin/env python3
"""Pipe-based integration smoke test for the Blood native messaging host.

This is a test harness only; the native host itself is implemented in Blood.
It exercises partial reads, multiple frames, both bridge directions, malformed
JSON handling, invalid frame lengths, and clean EOF shutdown.
"""

import json
import os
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


def spawn_host(path, server):
    proc = subprocess.Popen(
        [HOST_BIN, "--socket", path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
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

    # Invalid TUI-side frame length must also terminate with an error.
    root, path, server = make_socket_dir()
    proc = None
    conn = None
    try:
        proc, conn = spawn_host(path, server)
        conn.sendall(struct.pack("<I", 0))
        rc = proc.wait(timeout=5)
        assert rc != 0, "host accepted zero TUI frame length"
        print("native host invalid TUI frame length test: ok")
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if conn:
            conn.close()
        server.close()
        shutil.rmtree(root, ignore_errors=True)

def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {HOST_BIN}", file=sys.stderr)
        return 2
    test_bridge()
    test_invalid_frame_length()
    print("all native host integration tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
