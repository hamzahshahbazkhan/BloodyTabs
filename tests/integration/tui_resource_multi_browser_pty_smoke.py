#!/usr/bin/env python3
"""Mixed-profile Resources PTY smoke test with optional plain text capture."""

import argparse
import fcntl
import json
import os
import pty
import select
import signal
import shutil
import socket
import struct
import sys
import tempfile
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402


CAPS = {
    "tab_events": True, "tab_snapshot": True, "activate_tab": True,
    "close_tab": True, "move_tab": True, "move_tab_to_new_window": True,
    "pin_tab": True, "discard_tab": True, "focus_window": True,
    "restore_closed": True, "resource_metrics": True, "host_metrics": True,
    "favicon_metadata": True, "last_accessed": True,
    "tab_group_membership": True, "tab_group_metadata": True,
    "tab_group_create": True, "tab_group_remove": True,
    "tab_group_add_tabs": True, "tab_group_remove_tabs": True,
    "tab_group_update_title": True, "tab_group_update_color": True,
    "tab_group_collapse": True, "tab_group_expand": True,
}


def frame(obj):
    raw = json.dumps(obj, separators=(",", ":")).encode()
    return struct.pack("<I", len(raw)) + raw


def sample(value, unit, scope, timestamp, estimated=False):
    return {"value": value, "unit": unit, "scope": scope,
            "timestamp_ms": timestamp, "estimated": estimated, "shared": True}


class Client:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        deadline = time.monotonic() + 5
        while True:
            try:
                self.sock.connect(path)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.02)
        self.sock.settimeout(2)
        header = self._read_exact(4)
        length = struct.unpack("<I", header)[0]
        body = self._read_exact(length)
        assert json.loads(body)["payload"]["type"] == "client_hello"

    def _read_exact(self, length):
        data = b""
        while len(data) < length:
            data += self.sock.recv(length - len(data))
        return data

    def send(self, obj):
        self.sock.sendall(frame(obj))

    def close(self):
        self.sock.close()


def metrics(timestamp, base_pid, ram_mb, cpu):
    processes = []
    for offset, kind, mem, permille in (
        (0, "browser", ram_mb * 1048576 // 3, cpu),
        (1, "renderer", ram_mb * 1048576 // 2, cpu // 2),
        (2, "gpu", ram_mb * 1048576 // 6, cpu // 4),
    ):
        processes.append({
            "pid": base_pid + offset, "process_type": kind,
            "memory": sample(mem, "bytes", "process", timestamp),
            "cpu": sample(permille, "permille", "process", timestamp),
        })
    return {
        "timestamp_ms": timestamp,
        "browser_memory": sample(ram_mb * 1048576, "bytes", "browser", timestamp, True),
        "browser_cpu": sample(cpu, "permille", "browser", timestamp),
        "process_count": len(processes), "processes": processes,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", default="", help="write final plain text screen to this path")
    parser.add_argument("--capture-only", action="store_true", help="skip redesign-specific assertions")
    parser.add_argument("--many", action="store_true", help="add a fourth profile beyond the visible roster")
    args = parser.parse_args()
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        raise SystemExit(f"missing executable: {TUI_BIN}")

    root = tempfile.mkdtemp(prefix="bt-resource-multi-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, [TUI_BIN, "--multi", "--socket", sock_path], env)
    rows, cols = 40, 140
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    screen = TerminalScreen(rows, cols)
    output = bytearray()
    clients = []

    def drain(seconds=0.1):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            ready, _, _ = select.select([fd], [], [], 0.03)
            if not ready:
                continue
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            output.extend(chunk)
            screen.feed(chunk)

    def wait_for(needle, timeout=6):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if needle in screen.text():
                return
            drain(0.05)
        raise AssertionError(f"timed out waiting for {needle!r}:\n{screen.text()}")

    def send(keys):
        os.write(fd, keys if isinstance(keys, bytes) else keys.encode())
        drain(0.12)

    try:
        deadline = time.monotonic() + 5
        while not os.path.exists(sock_path) and time.monotonic() < deadline:
            drain(0.05)
        assert os.path.exists(sock_path), "TUI bridge socket did not appear"
        profiles = [
            ("chr-work", "Chromium Work", "chromium", 4100, 400, 123),
            ("chr-home", "Chromium Personal", "chromium", 8100, 520, 73),
            ("ffx-personal", "Firefox Personal", "firefox", 5200, 720, 88),
            ("zen-lab", "Zen Lab", "zen", 6300, 560, 61),
        ]
        if args.many:
            profiles.append(("opera-dev", "Opera Dev", "opera", 7400, 480, 47))
        for browser_id, name, family, base_pid, ram, cpu in profiles:
            client = Client(sock_path)
            clients.append(client)
            client.send({"version": 1, "payload": {
                "type": "browser_connected", "browser_id": browser_id,
                "browser_name": name, "browser_family": family,
                "adapter_name": "resource-pty-fixture", "capabilities": CAPS,
            }})
            timestamp = int(time.monotonic() * 1000)
            client.send({"version": 1, "payload": {
                "type": "metrics_snapshot",
                "metrics": metrics(timestamp, base_pid, ram, cpu),
            }})
        drain(0.3)
        send(b"4")
        wait_for("RESOURCE MONITOR Chromium Work")
        wait_for("Firefox Personal")
        wait_for("LIVE")
        wait_for("renderer")
        if not args.capture_only:
            text = screen.text()
            assert "Chromium Work" in text and "Firefox Personal" in text, text
            assert "RSS" in text and "PROC" in text and "STATE" in text, text
            assert "←/→ Browser" in text and "b Browser" in text, text
            assert "720.0 MB" in text, text
            if args.many:
                assert "Opera Dev" not in text, text
        if args.capture:
            with open(args.capture, "w", encoding="utf-8") as f:
                f.write(screen.text() + "\n")

        # Arrows select adjacent profiles directly and return to the same
        # browser instance; j/k remains process navigation, while b keeps its
        # existing tab browser-filter cycle.
        send(b"\x1b[C")
        wait_for("RESOURCE MONITOR Chromium Personal")
        send(b"\x1b[D")
        wait_for("RESOURCE MONITOR Chromium Work")
        send(b"\x1b[C")
        wait_for("RESOURCE MONITOR Chromium Personal")
        send(b"\x1b[C")
        wait_for("RESOURCE MONITOR Firefox Personal")
        send(b"\x1b[C")
        wait_for("RESOURCE MONITOR Zen Lab")
        assert "Zen Lab" in screen.text(), "selected fourth profile scrolled into roster"
        send(b"\x1b[D")
        wait_for("RESOURCE MONITOR Firefox Personal")
        send(b"\x1b[D")
        wait_for("RESOURCE MONITOR Chromium Personal")
        send(b"\x1b[D")
        wait_for("RESOURCE MONITOR Chromium Work")

        send(b"b")
        wait_for("RESOURCE MONITOR Chromium Work")
        send(b"j")
        send(b"b")
        wait_for("RESOURCE MONITOR Chromium Personal")
        send(b"j")
        send(b"b")
        wait_for("RESOURCE MONITOR Firefox Personal")
        send(b"j")
        send(b"b")
        wait_for("RESOURCE MONITOR Zen Lab")
        if args.many:
            send(b"b")
            wait_for("Opera Dev")
            assert "Opera Dev" in screen.text()
        assert "renderer" in screen.text()

        for new_rows, new_cols in ((4, 20), (24, 80), (40, 140)):
            rows, cols = new_rows, new_cols
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            screen.rows, screen.cols = rows, cols
            screen.grid = [[" "] * cols for _ in range(rows)]
            screen.row = screen.col = 0
            drain(0.2)
            send(b"c")
        send(b"q")
        drain(0.3)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited != pid:
            raise AssertionError("TUI did not exit after q")
        assert os.waitstatus_to_exitcode(status) == 0
        assert b"\x1b[?1049l" in output and b"\x1b[?25h" in output
        print("mixed-profile Resources PTY smoke: ok")
        return 0
    finally:
        for client in clients:
            try:
                client.close()
            except OSError:
                pass
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            waited, _ = os.waitpid(pid, os.WNOHANG)
            if waited == 0:
                os.kill(pid, signal.SIGTERM)
                os.waitpid(pid, 0)
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
