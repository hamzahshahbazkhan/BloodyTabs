#!/usr/bin/env python3
"""PTY + real Chromium smoke test for Milestone 7 multi-tab workflows.

Verifies visual-mode pin/discard/close, bulk move to an existing window, bulk
move to a new window, and bulk reorder against Chromium 159. Browser state is
checked through the extension service worker's chrome.tabs API and /json/list.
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
        "id:t.id,title:t.title,windowId:t.windowId,index:t.index,"
        "pinned:t.pinned,discarded:t.discarded,active:t.active,status:t.status"
        "})))"
    )
    return sw_eval(port, expression)


def tab_by_title(tabs, title):
    return next((t for t in tabs if t.get("title") == title), None)


def create_tab_in_window(port, window_id, title):
    url = "data:text/html,<title>%s</title>" % title
    expression = (
        "(async()=>{const t=await chrome.tabs.create({windowId:%d,url:%s,"
        "active:false});return t.id;})()"
    ) % (window_id, json.dumps(url))
    return sw_eval(port, expression)


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-multitab-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs TUI multitab smoke host",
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
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 34, 160, 0, 0))
    output = b""
    screen = TerminalScreen(34, 160)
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

        def wait_until(predicate, label, seconds=12.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.14)

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

        def dot_lines():
            return [
                line for line in screen.text().splitlines()
                if "●" in line and "BloodyTabs" not in line
            ]

        def search_select(text):
            send(b"/")
            wait_for("Search  ▌")
            send(text.encode("utf-8"))
            send(b"\x1b[A" * 16)
            wait_until(lambda _t: text in selected_line(), f"top result selected for {text}")
            send(b"\x1b")
            wait_until(lambda t: "Search  ▌" not in t and not t.splitlines()[-1].lstrip().startswith("Filter"), "search cleared")
            wait_until(lambda _t: text in selected_line(), f"selection retained for {text}")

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
        proc = subprocess.Popen(
            cmd,
            env=cenv,
            stdout=log,
            stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        wait_for("Chromium")
        wait_for("about:blank")
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/version", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        original_window = wait_browser(
            lambda tabs: tab_by_title(tabs, "about:blank")["windowId"],
            "original window id",
        )
        for title in ("Multi Alpha", "Multi Beta"):
            create_tab_in_window(debug_port, original_window, title)
        for title in ("Multi Alpha", "Multi Beta"):
            wait_for(title)
        wait_browser(
            lambda tabs: all(
                tab_by_title(tabs, title) and tab_by_title(tabs, title)["status"] == "complete"
                for title in ("Multi Alpha", "Multi Beta")
            ),
            "initial tabs loaded",
        )
        wait_for("3 tabs")

        # --- Visual mode pin/unpin on an adjacent range -----------------------------
        search_select("Multi Alpha")
        send(b"v")
        wait_for("VISUAL")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two visual dots for pin")
        send(b"p")
        wait_for("Pinned 2 tabs")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after pin")
        wait_browser(
            lambda tabs: tab_by_title(tabs, "Multi Alpha")["pinned"]
            and tab_by_title(tabs, "Multi Beta")["pinned"],
            "Alpha and Beta pinned",
        )
        search_select("Multi Alpha")
        send(b"v")
        send(b"j")
        send(b"p")
        wait_for("Unpinned 2 tabs")
        wait_until(lambda t: "VISUAL" not in t, "visual mode cleared after unpin")
        wait_browser(
            lambda tabs: not tab_by_title(tabs, "Multi Alpha")["pinned"]
            and not tab_by_title(tabs, "Multi Beta")["pinned"],
            "Alpha and Beta unpinned",
        )
        print("chromium multitab: visual pin/unpin verified")

        # --- Visual mode discard range ---------------------------------------------
        for title in ("Multi Discard A", "Multi Discard B"):
            create_tab_in_window(debug_port, original_window, title)
        wait_for("Multi Discard B")
        wait_for("5 tabs")
        wait_browser(
            lambda tabs: all(
                tab_by_title(tabs, title)
                and tab_by_title(tabs, title)["status"] == "complete"
                and not tab_by_title(tabs, title)["active"]
                for title in ("Multi Discard A", "Multi Discard B")
            ),
            "discard candidates loaded and inactive",
        )
        search_select("Multi Discard A")
        send(b"v")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two visual dots for discard")
        send(b"s")
        wait_for("Slept 2 tabs")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after discard")
        wait_browser(
            lambda tabs: tab_by_title(tabs, "Multi Discard A")["discarded"]
            and tab_by_title(tabs, "Multi Discard B")["discarded"],
            "discard range actually discarded",
        )
        print("chromium multitab: visual discard verified")

        # --- Bulk move to an existing window ---------------------------------------
        for title in ("Multi Move A", "Multi Move B"):
            create_tab_in_window(debug_port, original_window, title)
        for title in ("Multi Move A", "Multi Move B"):
            wait_for(title)
        wait_for("7 tabs")
        dest_window = sw_eval(
            debug_port,
            "(async()=>{const w=await chrome.windows.create({"
            "url:'data:text/html,<title>Dest Anchor</title>'});return w.id;})()",
        )
        wait_for("Dest Anchor")
        wait_browser(
            lambda tabs: tab_by_title(tabs, "Dest Anchor")["status"] == "complete",
            "destination anchor loaded",
        )
        wait_for("2 windows")
        search_select("Multi Move A")
        send(b"v")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two visual dots for move")
        send(b"m")
        wait_for("MOVE 2 TABS TO")
        wait_for("FROM WINDOW")
        wait_for("Dest Anchor")
        send(b"\r")
        wait_for("Moved 2 tabs")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after move")
        def moved_existing(tabs):
            a = tab_by_title(tabs, "Multi Move A")
            b = tab_by_title(tabs, "Multi Move B")
            anchor = tab_by_title(tabs, "Dest Anchor")
            if not a or not b or not anchor:
                return None
            if a["windowId"] != dest_window or b["windowId"] != dest_window:
                return None
            if a["index"] != anchor["index"] + 1 or b["index"] != anchor["index"] + 2:
                return None
            return True
        wait_browser(moved_existing, "both moved tabs appended to destination window in order")
        print("chromium multitab: bulk move to existing window verified")

        # --- Bulk move to a new window ---------------------------------------------
        for title in ("Multi New A", "Multi New B"):
            create_tab_in_window(debug_port, original_window, title)
        for title in ("Multi New A", "Multi New B"):
            wait_for(title)
        wait_for("10 tabs")
        search_select("Multi New A")
        send(b"v")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two visual dots for new window")
        send(b"m")
        wait_for("MOVE 2 TABS TO")
        wait_for("New Window")
        # Destination windows are listed first; navigate to New Window.
        for _ in range(8):
            line = next((l for l in screen.text().splitlines() if "▸" in l and "New Window" in l), "")
            if line:
                break
            send(b"j")
        else:
            raise AssertionError("could not select New Window target")
        send(b"\r")
        wait_for("Moved 2 tabs to new window")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after new window")
        previous_windows = {original_window, dest_window}
        def moved_new_window(tabs):
            a = tab_by_title(tabs, "Multi New A")
            b = tab_by_title(tabs, "Multi New B")
            if not a or not b:
                return None
            wid = a["windowId"]
            if wid in previous_windows or b["windowId"] != wid:
                return None
            if a["index"] != 0 or b["index"] != 1:
                return None
            return wid
        new_window = wait_browser(moved_new_window, "both tabs in a single new window in order")
        assert new_window not in previous_windows
        wait_for("3 windows")
        print("chromium multitab: bulk move to new window verified")

        # --- Visual mode close with confirmation -----------------------------------
        for title in ("Multi Close A", "Multi Close B"):
            create_tab_in_window(debug_port, original_window, title)
        for title in ("Multi Close A", "Multi Close B"):
            wait_for(title)
        wait_for("12 tabs")
        search_select("Multi Close A")
        send(b"v")
        send(b"j")
        send(b"x")
        wait_for("Close 2 selected tabs?")
        send(b"\r")
        wait_for("Closed 2 tabs")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after close")
        wait_browser(
            lambda tabs: tab_by_title(tabs, "Multi Close A") is None
            and tab_by_title(tabs, "Multi Close B") is None,
            "close range removed from Chromium",
        )
        titles = {t.get("title") for t in list_targets(debug_port)}
        assert "Multi Close A" not in titles and "Multi Close B" not in titles
        print("chromium multitab: visual close confirmation verified")

        # --- Bulk reorder contiguous unpinned tabs ---------------------------------
        for title in ("Multi Reorder A", "Multi Reorder B", "Multi Reorder C"):
            create_tab_in_window(debug_port, original_window, title)
        for title in ("Multi Reorder A", "Multi Reorder B", "Multi Reorder C"):
            wait_for(title)
        wait_for("13 tabs")
        wait_browser(
            lambda tabs: all(
                tab_by_title(tabs, title)
                and tab_by_title(tabs, title)["status"] == "complete"
                for title in ("Multi Reorder A", "Multi Reorder B", "Multi Reorder C")
            ),
            "reorder tabs loaded",
        )
        before_reorder = browser_tabs(debug_port)
        index_a = tab_by_title(before_reorder, "Multi Reorder A")["index"]
        index_b = tab_by_title(before_reorder, "Multi Reorder B")["index"]
        index_c = tab_by_title(before_reorder, "Multi Reorder C")["index"]
        assert index_b == index_a + 1 and index_c == index_b + 1
        search_select("Multi Reorder A")
        send(b"v")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two visual dots for reorder")
        send(b"J")
        wait_for("Moved 2 tabs down")
        wait_until(lambda t: "VISUAL" not in t and len(dot_lines()) == 0, "visual mode cleared after reorder")
        def reordered(tabs):
            a = tab_by_title(tabs, "Multi Reorder A")
            b = tab_by_title(tabs, "Multi Reorder B")
            c = tab_by_title(tabs, "Multi Reorder C")
            if not a or not b or not c:
                return None
            if not (c["index"] < a["index"] < b["index"]):
                return None
            if b["index"] != a["index"] + 1:
                return None
            return True
        wait_browser(reordered, "Reorder C,A,B physical order after bulk J")
        print("chromium multitab: bulk reorder verified")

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
        print("TUI Chromium multitab PTY smoke test: ok")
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
