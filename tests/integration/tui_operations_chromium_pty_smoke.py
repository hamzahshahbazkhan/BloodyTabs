#!/usr/bin/env python3
"""PTY + real Chromium operations smoke test for Milestone 4.

Drives the real BloodyTabs TUI over a pseudo-terminal with the unpacked
Chromium extension and Blood native host. Verifies keyboard-driven activation,
pin/unpin, discard (including Chromium's tab-id replacement on discard), wake,
single close, bulk close with confirmation, and terminal restoration.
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
    url = "data:text/html,<title>%s</title>" % urllib.parse.quote(title)
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?" + urllib.parse.quote(url, safe=""),
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def list_targets(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
        return json.loads(response.read())


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-ops-chromium-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs TUI operations smoke test host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }, f)

    sock_path = os.path.join(root, "bridge.sock")
    port = random.randrange(9200, 9900)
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

        def wait_for(needle, seconds=10.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.15)

        def search_select(text):
            send(b"/")
            send(text.encode("utf-8"))
            # Explicit navigation commits the highlighted result before Esc
            # clears the filter (which otherwise restores the pre-filter tab).
            send(b"\x1b[A")
            wait_for(text)
            send(b"\x1b")

        for _ in range(100):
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
        wait_for("connected")
        wait_for("about:blank")
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        http_new_tab(port, "TUI Alpha")
        http_new_tab(port, "TUI Beta")
        http_new_tab(port, "TUI Gamma")
        wait_for("TUI Alpha")
        wait_for("TUI Beta")
        wait_for("TUI Gamma")

        # Focus TUI Alpha through search, then activate with Enter in the list.
        search_select("TUI Alpha")
        send(b"\r")
        wait_for("Activated TUI Alpha")
        wait_for("Active")

        # Pin then unpin the same tab.
        send(b"p")
        wait_for("Pinned TUI Alpha")
        send(b"p")
        wait_for("Unpinned TUI Alpha")

        # Select Gamma without activating it via filter, then discard + wake.
        search_select("TUI Gamma")
        send(b"s")
        wait_for("Discarded TUI Gamma")
        send(b"w")
        wait_for("Woke TUI Gamma")

        # Select Beta, close it, and confirm it is gone from Chromium.
        search_select("TUI Beta")
        send(b"x")
        wait_for("Closed TUI Beta")
        if any(t.get("title") == "TUI Beta" for t in list_targets(port)):
            raise AssertionError("TUI Beta still exists in Chromium after close")

        # Multi-select the two TUI tabs inside a filter and bulk close.
        send(b"/")
        send(b"TUI")
        send(b"\r")
        wait_for("FILTER")
        send(b"k")  # always move to the first filtered row
        send(b" ")
        send(b"j")
        send(b" ")
        wait_for("2 selected")
        send(b"x")
        wait_for("Close 2 selected tabs?")
        send(b"\r")
        wait_for("Closed 2 tabs")
        targets = list_targets(port)
        if any(t.get("title") in ("TUI Alpha", "TUI Gamma") for t in targets):
            raise AssertionError("bulk-closed tabs still exist in Chromium")
        wait_for("No tabs match")
        send(b"\x1b")
        wait_for("about:blank")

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
        print("TUI Chromium operations PTY smoke test: ok")
        return 0
    except Exception:
        try:
            if log is not None:
                log.flush()
                with open(os.path.join(root, "chromium.log"), "r", encoding="utf-8", errors="replace") as f:
                    tail = f.read()[-3000:]
                print("--- chromium log tail ---", file=sys.stderr)
                print(tail, file=sys.stderr)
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
