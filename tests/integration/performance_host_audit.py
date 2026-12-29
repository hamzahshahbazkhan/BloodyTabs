#!/usr/bin/env python3
"""Measurement-only native-host forwarding audit.

Spawns the real `bloodytabs-host` binary connected to a fake TUI Unix socket,
feeds framed protocol messages through stdin or the socket, and times
end-to-end validation + framing + forwarding for snapshot-sized payloads.
"""

import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")


def make_tabs(count):
    tabs = []
    for i in range(count):
        tabs.append({
            "id": f"host-tab-{i}",
            "browser_id": "host-browser",
            "window_id": f"window-{(i % 20) + 1}",
            "index": i // 20,
            "title": f"Host Forwarding Tab {i}",
            "url": f"https://host.example/{i}",
            "domain": "host.example",
            "favicon": {"url": f"https://host.example/icon-{i}.png", "mime_type": "image/png", "width": 16, "height": 16},
            "active": i == 0,
            "pinned": i % 11 == 0,
            "discarded": i % 13 == 0,
            "audible": False,
            "loading": False,
            "last_accessed_ms": 1_700_000_000_000 + i * 1000,
            "metrics": None,
        })
    return tabs


def frame_bytes(obj):
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(fd, length):
    chunks = []
    remaining = length
    while remaining > 0:
        chunk = os.read(fd, remaining)
        if not chunk:
            raise EOFError("unexpected EOF")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def recv_frame(fd):
    header = recv_exact(fd, 4)
    length = struct.unpack("<I", header)[0]
    body = recv_exact(fd, length)
    return body, length


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: missing executable: {HOST_BIN}", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="bt-host-perf-") as root:
        sock_path = os.path.join(root, "bridge.sock")
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(sock_path)
        listener.listen(1)
        env = os.environ.copy()
        env["BLOODYTABS_SOCKET"] = sock_path
        proc = subprocess.Popen(
            [HOST_BIN],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        conn, _ = listener.accept()
        try:
            for n in (100, 1000, 5000, 10000):
                snapshot = {
                    "version": 1,
                    "sequence": 7,
                    "payload": {"type": "tab_snapshot", "tabs": make_tabs(n)},
                }
                raw = frame_bytes(snapshot)
                # Browser -> host stdin -> TUI socket. Send and receive
                # concurrently so large frames cannot deadlock on pipe/socket
                # buffers.
                errors = []

                def send_stdin():
                    try:
                        proc.stdin.write(raw)
                        proc.stdin.flush()
                    except Exception as exc:  # noqa: BLE001
                        errors.append(exc)

                start = time.perf_counter()
                sender = threading.Thread(target=send_stdin)
                sender.start()
                body, body_len = recv_frame(conn.fileno())
                sender.join()
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                assert not errors, errors
                decoded = json.loads(body.decode("utf-8"))
                assert decoded["payload"]["tabs"][0]["id"] == "host-tab-0"
                assert len(decoded["payload"]["tabs"]) == n
                assert body == raw[4:], "generic browser frame should forward byte-for-byte"
                print(
                    f"AUDIT host tabs={n} direction=browser_to_tui bytes={len(raw)} "
                    f"forward_ms={elapsed_ms:.2f}"
                )

                # TUI socket -> host stdout. Native messaging caps outgoing
                # browser frames at 1 MiB and derived decoding re-encodes all
                # optional tab fields, so exercise reverse traffic with full
                # snapshots only through 1000 tabs.
                if n <= 1000:
                    def send_socket():
                        try:
                            conn.sendall(raw)
                        except Exception as exc:  # noqa: BLE001
                            errors.append(exc)

                    start = time.perf_counter()
                    sender = threading.Thread(target=send_socket)
                    sender.start()
                    out_body, out_len = recv_frame(proc.stdout.fileno())
                    sender.join()
                    out_ms = (time.perf_counter() - start) * 1000.0
                    assert not errors, errors
                    out_decoded = json.loads(out_body.decode("utf-8"))
                    assert len(out_decoded["payload"]["tabs"]) == n
                    assert out_body == raw[4:], "generic TUI command should forward byte-for-byte"
                    print(
                        f"AUDIT host tabs={n} direction=tui_to_browser bytes={out_len + 4} "
                        f"forward_ms={out_ms:.2f}"
                    )
            shutdown_start = time.perf_counter()
            proc.stdin.close()
            proc.wait(timeout=5)
            shutdown_ms = (time.perf_counter() - shutdown_start) * 1000.0
            print(f"AUDIT host shutdown_ms={shutdown_ms:.2f}")
        finally:
            try:
                conn.close()
            except OSError:
                pass
            try:
                listener.close()
            except OSError:
                pass
            try:
                proc.stdin.close()
            except OSError:
                pass
            if proc.poll() is None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    print("performance host audit: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
