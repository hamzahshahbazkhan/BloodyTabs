#!/usr/bin/env python3
"""PTY + real Chromium smoke test for the Milestone 7 resource dashboard.

Starts the real BloodyTabs TUI in Chromium mode, opens the resource monitor,
waits for live native-host Linux metrics, exercises process sorting and terminal
resizing, returns to the tab table, and verifies terminal restoration.
"""

import fcntl
import json
import os
import pty
import random
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
EXTENSION_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")

sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    root = tempfile.mkdtemp(prefix="bt-tui-metrics-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs TUI metrics smoke host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }, f)
    sock_path = os.path.join(root, "bridge.sock")
    debug_port = random.randrange(8800, 9700)
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path

    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 140, 0, 0))
    output = b""
    screen = TerminalScreen(30, 140)
    proc = None
    log = None
    try:
        def drain(seconds=0.1):
            nonlocal output
            end = time.time() + seconds
            while time.time() < end:
                ready, _, _ = select.select([fd], [], [], 0.05)
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                output += chunk
                screen.feed(chunk)

        def wait_for(needle, seconds=12.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.16)

        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")

        cenv = os.environ.copy()
        cenv["BLOODYTABS_SOCKET"] = sock_path
        cenv["BLOODYTABS_METRICS_INTERVAL_MS"] = "500"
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
            f"--remote-debugging-port={debug_port}",
            "--remote-allow-origins=*",
            "about:blank",
        ]
        log = open(os.path.join(root, "chromium.log"), "w", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            env=cenv,
            stdout=log,
            stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        wait_for("connected")
        wait_for("about:blank")
        wait_for("LINK connected")

        send(b"r")
        wait_for("RESOURCE MONITOR")
        wait_for("BROWSER CPU")
        wait_for("BROWSER MEMORY")
        wait_for("PROCESSES")
        wait_for("LIVE", seconds=8.0)
        wait_for("renderer")
        wait_for("browser")
        wait_for("Per-tab CPU/memory: N/A")
        assert "~" in screen.text()
        print("chromium tui metrics: live dashboard verified")

        send(b"m")
        wait_for("SORT memory")
        send(b"c")
        wait_for("SORT cpu")
        send(b"t")
        wait_for("SORT pid")

        # Resize while the dashboard is open; layout remains valid and responsive.
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 70, 0, 0))
        screen.rows, screen.cols = 18, 70
        screen.grid = [[" "] * 70 for _ in range(18)]
        screen.row = screen.col = 0
        drain(0.5)
        send(b"m")
        wait_for("SORT memory")
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 140, 0, 0))
        screen.rows, screen.cols = 30, 140
        screen.grid = [[" "] * 140 for _ in range(30)]
        screen.row = screen.col = 0
        drain(0.5)
        send(b"c")
        wait_for("SORT cpu")

        send(b"r")
        wait_for("Idx")
        wait_for("about:blank")
        wait_for("LINK connected")
        assert "RESOURCE MONITOR" not in screen.text()
        print("chromium tui metrics: sorting, resize and return to tabs verified")

        send(b"q")
        drain(0.5)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(pid, os.WNOHANG)
        if waited != pid:
            raise AssertionError("TUI did not exit after q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"TUI exited with {code}")
        if b"\x1b[?1049l" not in output or b"\x1b[?25h" not in output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        print("TUI Chromium metrics PTY smoke test: ok")
        return 0
    except Exception:
        try:
            if log is not None:
                log.flush()
                with open(os.path.join(root, "chromium.log"), "r", encoding="utf-8", errors="replace") as f:
                    print("--- chromium log tail ---", file=sys.stderr)
                    print(f.read()[-3000:], file=sys.stderr)
        except OSError:
            pass
        raise
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except OSError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except OSError:
                    pass
        if log is not None:
            log.close()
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
        try:
            os.unlink(sock_path)
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
