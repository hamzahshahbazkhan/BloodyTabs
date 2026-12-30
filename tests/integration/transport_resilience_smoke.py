#!/usr/bin/env python3
"""Regression checks for local bridge listener and worker resilience.

Verifies that a non-socket --socket path is never unlinked, that an owned stale
socket path is replaced, and that an invalid bridge frame disconnects only the
current host connection while the Chromium worker keeps accepting reconnects.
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
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TUI_BIN = os.path.join(REPO, "bloodytabs")


def recv_exact(conn, n):
    data = b""
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            raise EOFError("bridge connection closed")
        data += chunk
    return data


def recv_frame(conn):
    length = struct.unpack("<I", recv_exact(conn, 4))[0]
    return json.loads(recv_exact(conn, length).decode("utf-8"))


def test_non_socket_path_preserved():
    root = tempfile.mkdtemp(prefix="bt-transport-safe-")
    path = os.path.join(root, "important.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("keep")
    try:
        result = subprocess.run(
            [TUI_BIN, "--chromium", "--socket", path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5,
        )
        assert result.returncode != 0, "TUI unexpectedly accepted a regular-file socket path"
        assert open(path, encoding="utf-8").read() == "keep", "TUI unlinked a non-socket path"
        print("transport resilience: non-socket --socket path preserved")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_worker_survives_invalid_frame_and_reaccepts():
    root = tempfile.mkdtemp(prefix="bt-transport-reconnect-")
    sock_path = os.path.join(root, "bridge.sock")
    # Leave an owned stale socket behind to verify startup replacement.
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(sock_path)
    stale.close()

    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path

    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
    first = None
    second = None
    third = None
    try:
        deadline = time.time() + 8.0
        while True:
            if time.time() >= deadline:
                raise AssertionError("TUI did not accept bridge connection")
            try:
                first = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                first.settimeout(2.0)
                first.connect(sock_path)
                break
            except OSError:
                if first is not None:
                    first.close()
                first = None
                time.sleep(0.05)
        hello = recv_frame(first)
        assert hello["payload"]["type"] == "client_hello", hello

        first.sendall(struct.pack("<I", 0))
        first.close()
        first = None

        deadline = time.time() + 4.0
        second = None
        while True:
            if time.time() >= deadline:
                raise AssertionError("worker did not accept a reconnect after invalid frame")
            try:
                candidate = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                candidate.settimeout(1.0)
                candidate.connect(sock_path)
                hello2 = recv_frame(candidate)
                if hello2["payload"]["type"] == "client_hello":
                    second = candidate
                    break
                candidate.close()
            except (OSError, EOFError):
                try:
                    candidate.close()
                except Exception:
                    pass
                time.sleep(0.05)
        # Invalid UTF-8 frame must close only that connection (not spin or kill worker).
        second.sendall(struct.pack("<I", 1) + b"\xff")
        second.settimeout(2.0)
        closed = False
        deadline = time.time() + 2.0
        while time.time() < deadline:
            try:
                chunk = second.recv(1)
                if chunk == b"":
                    closed = True
                    break
            except (ConnectionResetError, BrokenPipeError):
                closed = True
                break
            except socket.timeout:
                break
        if not closed:
            raise AssertionError("worker did not close invalid UTF-8 connection")
        second.close()
        second = None

        third = None
        deadline = time.time() + 4.0
        while True:
            if time.time() >= deadline:
                raise AssertionError("worker did not accept a reconnect after invalid UTF-8 frame")
            try:
                candidate = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                candidate.settimeout(1.0)
                candidate.connect(sock_path)
                hello3 = recv_frame(candidate)
                if hello3["payload"]["type"] == "client_hello":
                    third = candidate
                    break
                candidate.close()
            except (OSError, EOFError):
                try:
                    candidate.close()
                except Exception:
                    pass
                time.sleep(0.05)
        third.close()

        os.write(fd, b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                assert os.waitstatus_to_exitcode(status) == 0, "TUI did not exit cleanly"
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit after q")
        print("transport resilience: invalid frame kept worker alive for reconnect")
    finally:
        if first is not None:
            first.close()
        if second is not None:
            second.close()
        if third is not None:
            third.close()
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


def test_tui_shutdown_preserves_replaced_socket_path():
    root = tempfile.mkdtemp(prefix="bt-transport-unlink-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
    replacement = None
    try:
        deadline = time.time() + 8.0
        while time.time() < deadline and not os.path.exists(sock_path):
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")
        os.unlink(sock_path)
        replacement = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        replacement.bind(sock_path)
        replacement.listen(1)
        replacement.settimeout(2.0)
        os.write(fd, b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                assert os.waitstatus_to_exitcode(status) == 0, "TUI did not exit cleanly"
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit after q")
        assert os.path.exists(sock_path), "TUI unlinked a replacement socket path"
        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        probe.settimeout(2.0)
        probe.connect(sock_path)
        accepted, _ = replacement.accept()
        accepted.close()
        probe.close()
        print("transport resilience: TUI shutdown preserved replaced socket path")
    finally:
        if replacement is not None:
            replacement.close()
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


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    test_non_socket_path_preserved()
    test_worker_survives_invalid_frame_and_reaccepts()
    test_tui_shutdown_preserves_replaced_socket_path()
    print("all transport resilience integration tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
