#!/usr/bin/env python3
"""PTY + real Chromium smoke test for BloodyTabs milestone 3.

Starts the BloodyTabs TUI in Chromium mode inside a pseudo-terminal, launches
headless Chromium with the unpacked extension and a temporary profile, verifies
that a real tab appears, a newly created tab appears, disconnection is shown,
and that the terminal is restored on exit.
"""

import fcntl
import json
import os
import pty
import random
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TUI_BIN = os.path.join(REPO, "bloodytabs")
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
EXTENSION_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-chromium-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs PTY smoke test host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }, f)

    sock_path = os.path.join(root, "bridge.sock")
    port = random.randrange(9500, 9900)
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path

    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
    output = b""
    proc = None
    log = None
    try:
        def drain(seconds=0.2):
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

        def wait_for(needle, seconds=10.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in output:
                    return True
                drain(0.1)
            return False

        for _ in range(80):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")

        cenv = os.environ.copy()
        cenv["BLOODYTABS_SOCKET"] = sock_path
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
        log = open(os.path.join(root, "chromium.log"), "w", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            env=cenv,
            stdout=log,
            stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        if not wait_for(b"connected"):
            raise AssertionError("TUI did not show connected status")
        if not wait_for(b"about:blank"):
            raise AssertionError("initial Chromium tab did not appear in TUI")

        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/json/new?data:text/html,<title>PTY%20Created%20Tab</title>",
            method="PUT",
        )
        urllib.request.urlopen(req, timeout=5).read()
        if not wait_for(b"PTY Created Tab"):
            raise AssertionError("created Chromium tab did not appear in TUI")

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
        if not wait_for(b"disconnected"):
            raise AssertionError("TUI did not show disconnected status")

        os.write(fd, b"q")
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
        plain = re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b" ", output)
        assert b"connected" in plain
        print("TUI Chromium PTY smoke test: ok")
        return 0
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
