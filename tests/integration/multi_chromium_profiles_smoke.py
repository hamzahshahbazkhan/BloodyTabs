#!/usr/bin/env python3
"""Real two-Chromium-profile smoke test through the shared multi-browser TUI.

Launches two independent headless Chromium profiles with the unpacked Chromium
extension and native host manifest, both connecting to one `bloodytabs --multi`
PTY session. Verifies simultaneous 2/2 connection, distinct browser-instance
snapshots, per-instance ownership badges, and browser filter cycling.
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
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
EXTENSION_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402


def http_new_tab(port, title):
    url = "data:text/html,<title>" + urllib.parse.quote(title) + "</title>" + title
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?" + urllib.parse.quote(url, safe=""),
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def wait_debug_port(port, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1).read()
            return
        except Exception:
            time.sleep(0.1)
    raise AssertionError(f"Chromium debugging port {port} did not become ready")


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    root = tempfile.mkdtemp(prefix="bt-multi-chromium-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    screen = TerminalScreen(34, 150)
    procs = []
    logs = []
    try:
        def drain(seconds=0.1):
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
                screen.feed(chunk)

        def wait_for(needle, seconds=12.0, present=True):
            end = time.time() + seconds
            while time.time() < end:
                if (needle in screen.text()) == present:
                    return True
                drain(0.1)
            detail = "present" if present else "absent"
            raise AssertionError(f"waiting for {needle!r} {detail}; screen:\n{screen.text()}")

        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")

        ports = []
        titles = ("Multi Profile Alpha", "Multi Profile Bravo")
        for idx, title in enumerate(titles):
            profile = os.path.join(root, f"profile-{idx}")
            manifest_dir = os.path.join(profile, "NativeMessagingHosts")
            os.makedirs(manifest_dir, exist_ok=True)
            with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
                json.dump({
                    "name": "com.bloodytabs.host",
                    "description": "BloodyTabs multi-profile smoke host",
                    "path": os.path.abspath(HOST_BIN),
                    "type": "stdio",
                    "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
                }, f)
            port = random.randrange(9000, 9900)
            while port in ports:
                port = random.randrange(9000, 9900)
            ports.append(port)
            log = open(os.path.join(root, f"chromium-{idx}.log"), "w", encoding="utf-8")
            logs.append(log)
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
            procs.append(subprocess.Popen(
                cmd, env=env, stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid
            ))

        wait_for("2/2 connected")
        for idx, (port, title) in enumerate(zip(ports, titles)):
            wait_debug_port(port)
            http_new_tab(port, title)
            wait_for(title, seconds=15.0)
        wait_for("4 tabs")
        assert "[chr1]" in screen.text() and "[chr2]" in screen.text(), screen.text()
        wait_for("BROWSERS Chromium")

        # Cycle all -> first instance -> second instance -> all. Connection order
        # between profiles is intentionally nondeterministic, so identify which
        # title is visible in each filtered view.
        send = lambda data: (os.write(fd, data), drain(0.2))
        send(b"b")
        alpha_visible = titles[0] in screen.text()
        bravo_visible = titles[1] in screen.text()
        assert alpha_visible != bravo_visible, screen.text()
        send(b"b")
        alpha_visible2 = titles[0] in screen.text()
        bravo_visible2 = titles[1] in screen.text()
        assert alpha_visible2 != bravo_visible2
        assert alpha_visible != alpha_visible2, "filter did not advance to the other instance"
        send(b"b")
        wait_for(titles[0])
        wait_for(titles[1])
        wait_for("4 tabs")

        send(b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                assert os.waitstatus_to_exitcode(status) == 0
                break
            time.sleep(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("multi-Chromium profiles smoke: ok")
        return 0
    finally:
        for proc in procs:
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except OSError:
                    pass
                try:
                    proc.wait(timeout=4)
                except Exception:
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    except OSError:
                        pass
        for log in logs:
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
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
