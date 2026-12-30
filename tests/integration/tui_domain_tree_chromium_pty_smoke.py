#!/usr/bin/env python3
"""PTY + real Chromium smoke test for Domain Tree Mode.

Starts the real TUI and native host, opens real HTTP tabs spread across two
local origins (same IP, different ports) plus about:blank, then verifies
registrable/IP grouping, counts, collapse/expand, filtering, group pin/unpin
and group close against authoritative browser state.
"""

import fcntl
import http.server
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
import threading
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
from chromium_adapter_smoke import CDPClient  # noqa: E402

PAGES = {
    "/one": "Domain Page One",
    "/two": "Domain Page Two",
    "/three": "Domain Page Three",
    "/four": "Domain Page Four",
}


class PageHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        title = PAGES.get(self.path, "Domain Unknown")
        body = f"<!doctype html><html><head><title>{title}</title></head><body>{title}</body></html>"
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        return


def start_server():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PageHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def http_new_tab(port, url):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?" + urllib.parse.quote(url, safe=""),
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def list_targets(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=5) as response:
        return json.loads(response.read())


def sw_eval(port, expression):
    targets = list_targets(port)
    worker = next(
        t for t in targets
        if t.get("type") == "service_worker" and EXTENSION_ID in t.get("url", "")
    )
    cdp = CDPClient(worker["webSocketDebuggerUrl"])
    try:
        result = cdp.call("Runtime.evaluate", {
            "expression": expression,
            "awaitPromise": True,
            "returnByValue": True,
        })
        if "exceptionDetails" in result:
            raise AssertionError(f"service worker eval failed: {result}")
        return result.get("result", {}).get("value")
    finally:
        cdp.close()


def browser_tabs(port):
    expression = (
        "chrome.tabs.query({}).then(ts => ts.map(t => ({"
        "id:t.id,title:t.title,url:t.url,windowId:t.windowId,index:t.index,"
        "pinned:t.pinned,discarded:t.discarded,active:t.active,status:t.status"
        "})))"
    )
    return sw_eval(port, expression)


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-tree-chromium-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs domain tree smoke host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }, f)

    server_a, port_a = start_server()
    server_b, port_b = start_server()
    if port_b < port_a:
        server_a, server_b = server_b, server_a
        port_a, port_b = port_b, port_a

    sock_path = os.path.join(root, "bridge.sock")
    debug_port = random.randrange(9000, 9900)
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path

    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 150, 0, 0))
    output = b""
    screen = TerminalScreen(34, 150)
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

        def wait_absent(needle, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle not in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"{needle!r} stayed on screen; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.14)

        def wait_browser(predicate, label, seconds=12.0):
            end = time.time() + seconds
            while time.time() < end:
                tabs = browser_tabs(debug_port)
                value = predicate(tabs)
                if value:
                    return value
                time.sleep(0.15)
            raise AssertionError(f"timed out waiting for browser state {label}: {browser_tabs(debug_port)}")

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
            f"--remote-debugging-port={debug_port}",
            "--remote-allow-origins=*",
            "about:blank",
        ]
        log = open(os.path.join(root, "chromium.log"), "w", encoding="utf-8")
        proc = subprocess.Popen(cmd, env=cenv, stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
        wait_for("connected")
        wait_for("about:blank")
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/version", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        http_new_tab(debug_port, f"http://127.0.0.1:{port_a}/one")
        http_new_tab(debug_port, f"http://127.0.0.1:{port_a}/two")
        http_new_tab(debug_port, f"http://127.0.0.1:{port_b}/three")
        http_new_tab(debug_port, f"http://127.0.0.1:{port_b}/four")
        for title in ("Domain Page One", "Domain Page Two", "Domain Page Three", "Domain Page Four"):
            wait_for(title)
        wait_for("5 tabs")
        wait_browser(
            lambda tabs: all(
                next((t for t in tabs if t.get("title") == title), None) for title in PAGES.values()
            ) and all(
                next(t for t in tabs if t.get("title") == title)["status"] == "complete"
                for title in PAGES.values()
            ),
            "domain pages loaded",
        )

        # Enter Domain Tree: 127.0.0.1 groups all four ports; about: is explicit scheme bucket.
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("2 domains")
        wait_for("127.0.0.1")
        wait_for("4 tabs")
        wait_for("about:")
        # Phase 2 Tree starts collapsed; expand the selected 127.0.0.1 group.
        send(b"l")
        wait_for("Domain Page One")
        assert "injected" not in screen.text().lower()

        # Selected first group is 127.0.0.1; collapse hides leaves, expand restores them.
        send(b"h")
        wait_absent("Domain Page One")
        send(b"l")
        wait_for("Domain Page One")

        # Group pin/unpin applies to all four 127.0.0.1 tabs across both ports.
        send(b"p")
        wait_for("Pinned 4 tabs")
        wait_browser(
            lambda tabs: [t for t in tabs if t.get("url", "").startswith(f"http://127.0.0.1:{port_a}/") or t.get("url", "").startswith(f"http://127.0.0.1:{port_b}/")] and all(
                t.get("pinned") for t in tabs if t.get("url", "").startswith(f"http://127.0.0.1:{port_a}/") or t.get("url", "").startswith(f"http://127.0.0.1:{port_b}/")
            ),
            "all 127 tabs pinned",
        )
        send(b"p")
        wait_for("Unpinned 4 tabs")
        wait_browser(
            lambda tabs: all(
                not t.get("pinned") for t in tabs if t.get("url", "").startswith(f"http://127.0.0.1:{port_a}/") or t.get("url", "").startswith(f"http://127.0.0.1:{port_b}/")
            ),
            "all 127 tabs unpinned",
        )

        # Search filters the tree and preserves visible/total counts; Esc restores selection.
        send(b"/")
        send(b"127.0.0.1")
        wait_for("1 of 2 domains")
        wait_for("4 tabs")
        send(b"\x1b")
        wait_for("2 domains")
        wait_for("Domain Page One")

        # Group close confirms all four tabs and removes them from real Chromium.
        send(b"x")
        wait_for("Close 4 tabs in domain 127.0.0.1?")
        send(b"\r")
        wait_for("Closed 4 tabs")
        wait_for("1 domain")
        wait_for("about:")
        wait_browser(
            lambda tabs: len([t for t in tabs if t.get("url", "").startswith("http://127.0.0.1:")]) == 0
            and any(t.get("url") == "about:blank" for t in tabs),
            "group tabs closed leaving about:blank",
        )
        # Return to flat view and exit cleanly with terminal restoration.
        send(b"t")
        wait_for("1 tab")
        wait_for("Idx")
        wait_absent("DOMAIN TREE")
        send(b"q")
        drain(0.5)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(pid, os.WNOHANG)
        if waited != pid:
            raise AssertionError("TUI did not exit after q")
        if os.waitstatus_to_exitcode(status) != 0:
            raise AssertionError(f"TUI exited with {os.waitstatus_to_exitcode(status)}")
        if b"\x1b[?1049l" not in output or b"\x1b[?25h" not in output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        print("TUI domain tree Chromium PTY smoke test: ok")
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
        server_a.shutdown()
        server_b.shutdown()
        server_a.server_close()
        server_b.server_close()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
