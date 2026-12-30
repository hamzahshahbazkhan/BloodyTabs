#!/usr/bin/env python3
"""PTY + real Chromium stabilization/visual-selection smoke test.

Drives the real TUI through Vim-style visual selection, pinned discard and
pin-after-discard-id-replacement, physical J/K reordering, move-to-new-window,
and undo close against live Chromium tabs.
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
from chromium_adapter_smoke import CDPClient, http_json  # noqa: E402


def http_new_tab(port, title):
    url = "data:text/html,<title>%s</title>" % urllib.parse.quote(title)
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?" + urllib.parse.quote(url, safe=""),
        method="PUT",
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def sw_eval(port, expression):
    targets = json.loads(http_json(port, "/json/list"))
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


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2

    root = tempfile.mkdtemp(prefix="bt-tui-stabilization-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs TUI stabilization smoke host",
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

        def wait_for(needle, seconds=10.0):
            end = time.time() + seconds
            while time.time() < end:
                if needle in screen.text():
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{screen.text()}")

        def wait_until(predicate, label, seconds=10.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(0.14)

        def search_select(text):
            send(b"/")
            wait_for("SEARCH")
            send(text.encode("utf-8"))
            # Fuzzy URL matching may keep several rows visible; navigate to the
            # top-ranked result with Up arrows, then clear the query.
            send(b"\x1b[A" * 12)
            wait_until(lambda _t: text in selected_line(), f"top result selected for {text}")
            send(b"\x1b")
            wait_until(lambda t: "SEARCH" not in t and "FILTER" not in t, "search cleared")
            wait_until(lambda _t: text in selected_line(), f"selection retained for {text}")

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

        def dot_lines():
            return [
                line for line in screen.text().splitlines()
                if "✓" in line or "»" in line
            ]

        def title_order(titles):
            text = screen.text()
            return sorted(titles, key=lambda title: text.find(title))

        def row_has_title(title):
            for line in screen.text().splitlines():
                if title in line and any(status in line for status in ("Active", "Idle", "Sleeping", "Audible", "Loading")):
                    return True
            return False

        def row_index(title):
            pattern = re.compile(r"(?:^|\s)(\d{2})\s+" + re.escape(title) + r"(?:\s|$)")
            for line in screen.text().splitlines():
                match = pattern.search(line)
                if match and any(status in line for status in ("Active", "Idle", "Sleeping", "Audible", "Loading")):
                    return int(match.group(1))
            return None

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

        titles = ["TUI Alpha", "TUI Beta", "TUI Gamma", "TUI Delta"]
        for title in titles:
            http_new_tab(debug_port, title)
        for title in titles:
            wait_for(title)
        wait_for("5 tabs")

        # --- Visual selection mode -------------------------------------------------
        search_select("TUI Alpha")
        wait_until(lambda _t: "TUI Alpha" in selected_line(), "TUI Alpha selected")
        send(b"v")
        wait_for("VISUAL")
        wait_until(lambda _t: len(dot_lines()) == 1 and "TUI Alpha" in dot_lines()[0], "single red dot")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 2, "two red dots")
        wait_for("VISUAL · 2 selected")
        send(b"j")
        wait_until(lambda _t: len(dot_lines()) == 3, "three red dots")
        send(b"k")
        wait_until(lambda _t: len(dot_lines()) == 2, "range shrinks upward")
        # Opening and cancelling bulk-close confirmation must not clear or
        # leak keys into the visual selection.
        send(b"x")
        wait_for("Close 2 selected tabs?")
        wait_until(lambda _t: len(dot_lines()) == 2 and "VISUAL" in _t, "visual selection kept under confirmation")
        send(b"\x1b")
        wait_until(
            lambda t: "Close 2 selected tabs?" not in t and "VISUAL" in t and len(dot_lines()) == 2,
            "visual selection preserved after confirmation cancel",
        )
        # v again exits visual mode and retains selected tabs.
        send(b"v")
        wait_until(lambda _t: "VISUAL" not in _t and len(dot_lines()) == 2, "visual retained as marks")
        send(b"\x1b")
        wait_until(lambda _t: len(dot_lines()) == 0, "marks cleared")
        wait_for("Selection cleared")
        print("chromium tui stabilization: visual selection verified")

        # --- Discard, tab replacement, and pin/unpin replaced id -------------------
        search_select("TUI Beta")
        assert "TUI Beta" in selected_line()
        send(b"p")
        wait_for("Pinned TUI Beta")
        wait_until(lambda _t: "TUI Beta" in selected_line(), "pinned tab still selected")
        send(b"s")
        wait_for("Discarded TUI Beta")
        # Pin/unpin after Chromium replaced the discarded tab id.
        send(b"p")
        wait_for("Unpinned TUI Beta")
        send(b"p")
        wait_for("Pinned TUI Beta")
        send(b"w")
        wait_for("Woke TUI Beta")
        send(b"p")
        wait_for("Unpinned TUI Beta")
        print("chromium tui stabilization: pinned discard + id replacement pin verified")

        # --- Externally/browser-discarded active tab wake ----------------------------
        # Background wake above deliberately preserves the previous active tab;
        # explicitly activate Beta to exercise the active/focused discard edge.
        search_select("TUI Beta")
        assert "TUI Beta" in selected_line()
        send(b"\r")
        wait_for("Activated TUI Beta")
        wait_until(lambda _t: "TUI Beta" in selected_line() and "Active" in selected_line(), "TUI Beta active before external discard")
        discard = sw_eval(
            debug_port,
            "(async()=>{const ts=await chrome.tabs.query({active:true,lastFocusedWindow:true});"
            "const target=ts.find(t=>t.title==='TUI Beta');"
            "if(!target)return {error:'TUI Beta not active'};"
            "const r=await chrome.tabs.discard(target.id);"
            "const t=await chrome.tabs.get(r.id);"
            "return {id:r.id,discarded:t.discarded,active:t.active};})()",
        )
        assert discard.get("discarded") is True and discard.get("active") is True, discard
        wait_until(
            lambda _t: "TUI Beta" in selected_line() and "Sleeping" in selected_line(),
            "externally discarded active TUI Beta row selected",
        )
        send(b"w")
        wait_for("Woke TUI Beta", seconds=12)
        wait_until(
            lambda _t: "TUI Beta" in selected_line() and "Sleeping" not in selected_line() and "Active" in selected_line(),
            "externally discarded active TUI Beta woke",
        )
        print("chromium tui stabilization: external active discard/wake verified")

        # --- Physical same-window reorder with J/K ---------------------------------
        search_select("TUI Gamma")
        assert "TUI Gamma" in selected_line()
        before = title_order(titles)
        gamma_pos = before.index("TUI Gamma")
        assert gamma_pos + 1 < len(before)
        neighbor = before[gamma_pos + 1]
        send(b"J")
        wait_for("Moved TUI Gamma")
        wait_until(lambda _t: title_order(titles).index(neighbor) < title_order(titles).index("TUI Gamma"), "J swapped rows")
        assert "TUI Gamma" in selected_line()
        send(b"K")
        wait_for("Moved TUI Gamma")
        wait_until(lambda _t: title_order(titles).index("TUI Gamma") < title_order(titles).index(neighbor), "K restored rows")
        assert "TUI Gamma" in selected_line()
        print("chromium tui stabilization: J/K physical reorder verified")

        # --- Peer index reconciliation after middle insert/close --------------------
        wait_until(lambda _t: all(row_index(title) is not None for title in titles), "baseline row indices")
        baseline_indices = {title: row_index(title) for title in titles}
        targets = json.loads(http_json(debug_port, "/json/list"))
        worker = next(
            t for t in targets
            if t.get("type") == "service_worker" and EXTENSION_ID in t.get("url", "")
        )
        cdp = CDPClient(worker["webSocketDebuggerUrl"])
        try:
            result = cdp.call(
                "Runtime.evaluate",
                {
                    "expression": (
                        "(async()=>{const t=await chrome.tabs.create({"
                        "url:'data:text/html,<title>TUI Inserted</title>',"
                        "index:1,active:false});return t.id;})()"
                    ),
                    "awaitPromise": True,
                    "returnByValue": True,
                },
            )
            assert result.get("result", {}).get("value") is not None, result
        finally:
            cdp.close()
        wait_for("TUI Inserted")
        wait_for("6 tabs")
        expected_after_insert = {
            title: (index + 1 if index >= 2 else index)
            for title, index in baseline_indices.items()
        }
        wait_until(
            lambda _t: row_index("TUI Inserted") == 2
            and all(row_index(title) == index for title, index in expected_after_insert.items()),
            "peer indices shifted after Chromium inserted a middle tab",
        )
        search_select("TUI Inserted")
        wait_until(lambda _t: "TUI Inserted" in selected_line(), "inserted tab selected")
        send(b"x")
        wait_for("Closed TUI Inserted")
        wait_until(lambda _t: not row_has_title("TUI Inserted"), "inserted tab removed")
        wait_for("5 tabs")
        wait_until(
            lambda _t: all(row_index(title) == index for title, index in baseline_indices.items()),
            "peer indices contracted after Chromium closed a tab",
        )
        # Reorder immediately after close must not depend on a stale index gap.
        search_select("TUI Alpha")
        wait_until(lambda _t: "TUI Alpha" in selected_line(), "TUI Alpha selected after close")
        alpha_before = row_index("TUI Alpha")
        send(b"K")
        wait_for("Moved TUI Alpha")
        wait_until(lambda _t: row_index("TUI Alpha") == alpha_before - 1, "K reordered after close")
        send(b"J")
        wait_for("Moved TUI Alpha")
        wait_until(lambda _t: row_index("TUI Alpha") == alpha_before, "J restored after close")
        print("chromium tui stabilization: create/close peer index reconciliation verified")

        # --- Move into a newly created window --------------------------------------
        search_select("TUI Delta")
        wait_until(lambda _t: "TUI Delta" in selected_line(), "TUI Delta selected")
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        wait_for("New Window")
        send(b"\r")
        wait_for("Moved to new window TUI Delta")
        wait_for("2 windows")
        assert "TUI Delta" in selected_line()
        print("chromium tui stabilization: move to new window verified")

        # --- Undo close -------------------------------------------------------------
        search_select("TUI Alpha")
        wait_until(lambda _t: "TUI Alpha" in selected_line(), "TUI Alpha selected")
        send(b"x")
        wait_for("Closed TUI Alpha")
        wait_until(lambda _t: not row_has_title("TUI Alpha"), "Alpha removed after close")
        send(b"u")
        wait_for("Restored closed tab")
        wait_until(lambda _t: row_has_title("TUI Alpha"), "Alpha restored by undo")
        print("chromium tui stabilization: undo close verified")

        # --- External closure prunes visual range without leaving visual mode ---
        http_new_tab(debug_port, "TUI Temp")
        wait_for("TUI Temp")
        search_select("TUI Temp")
        wait_until(lambda _t: "TUI Temp" in selected_line(), "TUI Temp selected")
        send(b"v")
        wait_until(lambda _t: "VISUAL" in _t and len(dot_lines()) == 1, "visual on TUI Temp")
        # The newly created tab is the last physical row, so extend upward.
        send(b"k")
        wait_until(lambda _t: len(dot_lines()) == 2, "visual range includes neighbor")
        closed = sw_eval(
            debug_port,
            "(async()=>{const ts=await chrome.tabs.query({});"
            "const t=ts.find(x=>x.title==='TUI Temp');"
            "if(!t)return false;"
            "await chrome.tabs.remove(t.id);return true;})()",
        )
        assert closed is True, closed
        wait_until(lambda _t: not row_has_title("TUI Temp"), "TUI Temp externally closed")
        wait_until(
            lambda _t: "VISUAL" in _t and len(dot_lines()) == 1,
            "visual mode retained with surviving selected tab",
        )
        send(b"\x1b")
        wait_until(lambda _t: "VISUAL" not in _t and len(dot_lines()) == 0, "visual cancelled after external close")
        print("chromium tui stabilization: external closure prunes visual selection verified")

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
        print("TUI Chromium stabilization PTY smoke test: ok")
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
