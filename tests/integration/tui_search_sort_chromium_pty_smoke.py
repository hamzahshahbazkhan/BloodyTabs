#!/usr/bin/env python3
"""PTY + real Chromium fuzzy search, filter and sorting smoke test.

Runs the real BloodyTabs TUI with the unpacked Chromium extension and native
host, creates real HTTP tabs across two local origins (different ports), and
verifies fuzzy search, filter operators, focus-then-activate Enter, live Backspace
editing, sorting modes, selection preservation, and terminal restoration.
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

PAGES = {
    "/github-pr": "GitHub Pull Requests",
    "/github-issues": "GitHub Issues",
    "/youtube": "YouTube Music",
    "/stackoverflow": "Stack Overflow Questions",
}


class PageHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        title = PAGES.get(self.path, "Unknown Page")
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


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-search-chromium-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs search/sort smoke test host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }, f)

    server_a, port_a = start_server()
    server_b, port_b = start_server()
    if port_b < port_a:
        server_a, server_b = server_b, server_a
        port_a, port_b = port_b, port_a
    domain_a = f"127.0.0.1:{port_a}"
    domain_b = f"127.0.0.1:{port_b}"

    sock_path = os.path.join(root, "bridge.sock")
    debug_port = random.randrange(9000, 9900)
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["BLOODYTABS_SOCKET"] = sock_path

    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--chromium"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 150, 0, 0))
    output = b""
    screen = TerminalScreen(32, 150)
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
            drain(0.12)

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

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
                urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/version", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        http_new_tab(debug_port, f"http://{domain_a}/github-pr")
        http_new_tab(debug_port, f"http://{domain_b}/github-issues")
        http_new_tab(debug_port, f"http://{domain_b}/youtube")
        http_new_tab(debug_port, f"http://{domain_a}/stackoverflow")
        for title in ("GitHub Pull Requests", "GitHub Issues", "YouTube Music", "Stack Overflow Questions"):
            wait_for(title)
        wait_for("5 tabs")

        # Fuzzy search across words/subsequence: ghpr -> GitHub Pull Requests.
        send(b"/")
        send(b"ghpr")
        wait_for("1 of 5 tabs")
        wait_for("GitHub Pull Requests")
        assert "YouTube Music" not in screen.text()

        # Backspace edits the query live while searching.
        send(b"\x7f")
        wait_for("ghp")
        assert "ghpr" not in screen.text()
        send(b"r")
        wait_for("ghpr")

        # First Enter focuses the highlighted search result without activation
        # and keeps the filter; second Enter explicitly activates it.
        send(b"\r")
        wait_for("Search result focused")
        assert "FILTER" in screen.text()
        assert "Activated GitHub Pull Requests" not in screen.text()
        assert selected_line().find("GitHub Pull Requests") >= 0
        send(b"\r")
        wait_for("Activated GitHub Pull Requests")
        assert "FILTER" in screen.text()
        send(b"\x1b")  # clear filter, keep selected tab
        wait_for("5 tabs")

        # Pin the selected GitHub Pull Requests tab, verify is:pinned filter.
        send(b"p")
        wait_for("Pinned GitHub Pull Requests")
        send(b"/")
        send(b"is:pinned")
        wait_for("1 of 5 tabs")
        wait_for("GitHub Pull Requests")
        send(b"\x1b")
        wait_for("5 tabs")
        send(b"p")
        wait_for("Unpinned GitHub Pull Requests")

        # Domain operator over a real Chromium domain (host:port).
        send(b"/")
        send(("domain:" + domain_a).encode("utf-8"))
        wait_for("2 of 5 tabs")
        wait_for("GitHub Pull Requests")
        wait_for("Stack Overflow Questions")
        send(b"\x1b")
        wait_for("5 tabs")

        # Select YouTube Music through search without activating it, then pin it.
        send(b"/")
        send(b"youtube music")
        wait_for("1 of 5 tabs")
        wait_for("YouTube Music")
        # Explicit navigation commits the filtered result before clearing.
        send(b"\x1b[A")
        send(b"\x1b")
        wait_for("5 tabs")
        assert "YouTube Music" in selected_line()
        send(b"p")
        wait_for("Pinned YouTube Music")

        # Sorting modes: summary label and actual row order.
        expected_name_asc = [
            "about:blank",
            "GitHub Issues",
            "GitHub Pull Requests",
            "Stack Overflow Questions",
            "YouTube Music",
        ]
        send(b"n")
        wait_for("Name A-Z")
        text = "\n".join(screen.text().splitlines()[3:])
        positions = [text.find(t) for t in expected_name_asc]
        assert all(p >= 0 for p in positions), positions
        assert positions == sorted(positions), positions
        assert "YouTube Music" in selected_line()

        send(b"n")
        wait_for("Name Z-A")
        text = "\n".join(screen.text().splitlines()[3:])
        positions = [text.find(t) for t in reversed(expected_name_asc)]
        assert all(p >= 0 for p in positions), positions
        assert positions == sorted(positions), positions

        send(b"n")
        wait_for("Domain ↑")
        text = "\n".join(screen.text().splitlines()[3:])
        # Domain asc: lower port origin tabs first (sorted by title), higher port
        # origin next, missing domain (about:blank) last.
        expected_domain = [
            "GitHub Pull Requests",
            "Stack Overflow Questions",
            "GitHub Issues",
            "YouTube Music",
            "about:blank",
        ]
        positions_a = [text.find(t) for t in expected_domain[:2]]
        positions_b = [text.find(t) for t in expected_domain[2:4]]
        positions_none = [text.find("about:blank")]
        assert all(p >= 0 for p in positions_a + positions_b + positions_none)
        assert positions_a[0] < positions_a[1]
        assert positions_b[0] < positions_b[1]
        assert max(positions_a) < min(positions_b) < positions_none[0]

        send(b"n")
        wait_for("Recently used ↓")
        assert "YouTube Music" in selected_line()

        send(b"n")
        wait_for("Oldest first ↑")
        assert "YouTube Music" in selected_line()

        send(b"n")
        wait_for("Pinned first")
        wait_for("★")
        text = "\n".join(screen.text().splitlines()[3:])
        pinned_pos = text.find("YouTube Music")
        # Only YouTube Music is pinned; it must be the first data row.
        first_row_positions = [text.find(t) for t in expected_name_asc if t != "YouTube Music"]
        assert pinned_pos >= 0 and all(p < 0 or pinned_pos < p for p in first_row_positions)
        assert "YouTube Music" in selected_line()

        send(b"n")
        wait_for("Active first")
        text = "\n".join(screen.text().splitlines()[3:])
        # GitHub Pull Requests was activated through search focus + second Enter above.
        active_pos = text.find("GitHub Pull Requests")
        assert selected_line().find("YouTube Music") >= 0
        # Pinned YouTube Music is still selected even after sort change.
        send(b"n")
        wait_for("Manual order")
        assert "YouTube Music" in selected_line()

        # Switching views normalizes unsupported sort modes immediately and
        # never mutates physical browser order (Manual order stays identical).
        manual_before = sorted(expected_name_asc, key=lambda title: screen.text().find(title))
        send(b"t")
        wait_for("DOMAIN TREE")
        send(b"n")
        wait_for("Tab count ↓")
        send(b"t")
        wait_for("5 tabs")
        wait_for("Manual order")
        assert "Tab count" not in screen.text()
        manual_after = sorted(expected_name_asc, key=lambda title: screen.text().find(title))
        assert manual_after == manual_before, (manual_before, manual_after)

        # Flat-only Domain sort normalizes when entering Domain Tree.
        send(b"n")
        wait_for("Name A-Z")
        send(b"n")
        wait_for("Name Z-A")
        send(b"n")
        wait_for("Domain ↑")
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("Manual order")
        assert "Domain ↑" not in screen.text()

        # Domain Tree Count normalizes when switching to Native Groups, whose
        # sort cycle contains only shared supported modes.
        send(b"n")
        wait_for("Tab count ↓")
        send(b"T")
        wait_for("NATIVE GROUPS")
        wait_for("Manual order")
        assert "Tab count" not in screen.text()
        for label in ("Name A-Z", "Name Z-A", "Recently used ↓", "Oldest first ↑", "Pinned first", "Active first", "Manual order"):
            send(b"n")
            wait_for(label)
            assert "Tab count" not in screen.text() and "Domain ↑" not in screen.text()
        send(b"T")
        wait_for("5 tabs")
        wait_for("Manual order")
        send(b"t")
        wait_for("DOMAIN TREE")
        wait_for("Manual order")

        # Return to Flat and make GitHub Issues the previously selected/active
        # tab. A new query ("git") still matches it, but GitHub Pull Requests
        # ranks ahead by deterministic manual tie order. First Enter must focus
        # that top-ranked result without activating it; second Enter activates it.
        send(b"t")
        wait_for("5 tabs")
        send(b"/")
        send(b"issues")
        wait_for("1 of 5 tabs")
        wait_for("GitHub Issues")
        send(b"\r")
        wait_for("Search result focused")
        send(b"\r")
        wait_for("Activated GitHub Issues")
        send(b"\x1b")
        wait_for("5 tabs")
        assert "GitHub Issues" in selected_line(), selected_line()
        send(b"/")
        send(b"git")
        wait_for("2 of 5 tabs")
        wait_for("GitHub Pull Requests")
        wait_for("GitHub Issues")
        send(b"\r")
        wait_for("Search result focused")
        assert "Activated GitHub Pull Requests" not in screen.text()
        assert "GitHub Pull Requests" in selected_line(), selected_line()
        send(b"\r")
        wait_for("Activated GitHub Pull Requests")
        send(b"\x1b")
        wait_for("5 tabs")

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
        print("TUI Chromium search/sort PTY smoke test: ok")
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
        server_a.shutdown()
        server_b.shutdown()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
