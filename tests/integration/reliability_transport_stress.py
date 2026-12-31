#!/usr/bin/env python3
"""CI-safe transport/resource stress for the multi-browser bridge worker.

Runs the built TUI under a PTY with controlled local Unix-socket peers and
exercises connect/disconnect churn plus malformed/truncated/invalid-UTF-8/
zero-length/oversized/bad-JSON frames from unrelated peers while a healthy
browser peer remains serviceable. Measures /proc fd, thread and RSS counts
before and after the stress and asserts that descriptors/threads do not grow
unboundedly.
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
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
NATIVE_INCOMING_LIMIT = 16 * 1024 * 1024
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
from multi_browser_worker_smoke import BridgeClient, connected, frame, tab  # noqa: E402


def proc_fd_count(pid):
    try:
        return len(os.listdir(f"/proc/{pid}/fd"))
    except OSError:
        return 0


def proc_thread_count(pid):
    try:
        return len(os.listdir(f"/proc/{pid}/task"))
    except OSError:
        return 0


def proc_rss_kb(pid):
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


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
            time.sleep(0.02)


def read_hello(sock):
    sock.settimeout(2.0)
    header = b""
    while len(header) < 4:
        chunk = sock.recv(4 - len(header))
        if not chunk:
            raise EOFError("closed before hello")
        header += chunk
    length = struct.unpack("<I", header)[0]
    body = b""
    while len(body) < length:
        chunk = sock.recv(length - len(body))
        if not chunk:
            raise EOFError("closed before hello body")
        body += chunk
    msg = json.loads(body.decode("utf-8"))
    assert msg["payload"]["type"] == "client_hello", msg


def malformed_peer(path, payload):
    sock = raw_connect(path)
    try:
        read_hello(sock)
        sock.sendall(payload)
        time.sleep(0.01)
    finally:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-reliability-transport-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.update({
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "BLOODYTABS_SOCKET": sock_path,
        "BLOODYTABS_MAX_BRIDGE_CONNECTIONS": "16",
        "BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES": "4096",
        "BLOODYTABS_DISCONNECT_GRACE_MS": "1000",
    })
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    screen = TerminalScreen(34, 150)
    healthy = None
    try:
        def drain(seconds=0.1):
            end = time.time() + seconds
            while time.time() < end:
                ready, _, _ = select.select([fd], [], [], 0.02)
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
                    return
                drain(0.1)
            raise AssertionError(f"waiting for {needle!r} present={present}; screen:\n{screen.text()}")

        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")
        drain(0.2)
        fds_start = proc_fd_count(pid)
        threads_start = proc_thread_count(pid)
        rss_start = proc_rss_kb(pid)

        healthy = BridgeClient(sock_path)
        healthy.send(connected("chr-healthy", "Healthy Chromium", "chromium"))
        healthy.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [tab("chr-healthy", "1", "10", 0, "Healthy Initial", "healthy.test", True)],
        }})
        wait_for("Healthy Initial")
        wait_for("Healthy Chromium")
        fds_steady = proc_fd_count(pid)
        threads_steady = proc_thread_count(pid)
        rss_steady = proc_rss_kb(pid)

        # 200 rapid unnamed connect/close churn cycles must not leak fds/threads.
        churn_start = time.perf_counter()
        for _ in range(200):
            s = raw_connect(sock_path)
            s.close()
        churn_ms = (time.perf_counter() - churn_start) * 1000.0
        time.sleep(0.3)
        drain(0.1)
        fds_after_churn = proc_fd_count(pid)
        threads_after_churn = proc_thread_count(pid)
        rss_after_churn = proc_rss_kb(pid)
        # Re-check healthy peer still works after churn.
        healthy.send({"version": 1, "payload": {
            "type": "tab_updated",
            "tab": tab("chr-healthy", "1", "10", 0, "Healthy After Churn", "healthy.test", True),
        }})
        wait_for("Healthy After Churn")

        malformed_cases = {
            "zero_length": struct.pack("<I", 0),
            "invalid_utf8": struct.pack("<I", 1) + b"\xff",
            "oversized_length": struct.pack("<I", NATIVE_INCOMING_LIMIT + 1),
            "truncated_frame": struct.pack("<I", 100) + b"abc",
            "malformed_json": struct.pack("<I", 1) + b"{",
            "valid_frame_bad_envelope": frame({"version": 1, "payload": {"type": "tab_updated", "tab": {"id": ""}}}),
        }
        malformed_start = time.perf_counter()
        for round_index in range(3):
            for name, payload in malformed_cases.items():
                malformed_peer(sock_path, payload)
                title = f"Healthy After Malformed {round_index} {name}"
                healthy.send({"version": 1, "payload": {
                    "type": "tab_updated",
                    "tab": tab("chr-healthy", "1", "10", 0, title, "healthy.test", True),
                }})
                wait_for(title)
                assert "Healthy Chromium" in screen.text(), screen.text()
        malformed_ms = (time.perf_counter() - malformed_start) * 1000.0
        drain(0.3)
        fds_final = proc_fd_count(pid)
        threads_final = proc_thread_count(pid)
        rss_final = proc_rss_kb(pid)

        assert fds_after_churn <= fds_steady + 2, (fds_steady, fds_after_churn, fds_final)
        assert fds_final <= fds_steady + 2, (fds_steady, fds_final)
        assert threads_after_churn <= threads_steady + 2, (threads_steady, threads_after_churn, threads_final)
        assert threads_final <= threads_steady + 2, (threads_steady, threads_final)

        print(
            "TRANSPORT_STRESS "
            f"churn_200_ms={churn_ms:.2f} malformed_18_ms={malformed_ms:.2f} "
            f"fds_start={fds_start} fds_steady={fds_steady} fds_churn={fds_after_churn} fds_final={fds_final} "
            f"threads_start={threads_start} threads_steady={threads_steady} "
            f"threads_churn={threads_after_churn} threads_final={threads_final} "
            f"rss_kb_start={rss_start} rss_kb_steady={rss_steady} "
            f"rss_kb_churn={rss_after_churn} rss_kb_final={rss_final}"
        )

        if healthy is not None:
            healthy.close()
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
        print("reliability transport stress: ok")
        return 0
    finally:
        if healthy is not None:
            healthy.close()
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
