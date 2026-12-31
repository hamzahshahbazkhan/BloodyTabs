#!/usr/bin/env python3
"""Real Chromium PTY smoke tests for Native Groups Mode.

Covers:
- full `tabGroups` permission: hierarchy view, create/rename/color/native
  collapse/expand, add/remove member tab, remove group keeping tabs open, and
  TUI reconnect against the same running browser/native host;
- no `tabGroups` permission: membership-only create/add/remove-tabs and
  explicit metadata/update/remove-group rejection;
- two real Chromium profiles connected to one TUI: browser-scoped duplicate
  group titles, targeted group operations and remove-group isolation.

Temporary profiles/HOME/sockets only; personal browser profiles are untouched.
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
from chromium_adapter_smoke import CDPClient  # noqa: E402


def http_json(port, path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def wait_debug_port(port, timeout=12.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            http_json(port, "/json/version")
            return
        except Exception:
            time.sleep(0.1)
    raise AssertionError(f"Chromium debugging port {port} did not become ready")


def new_tab(port, title):
    url = "data:text/html,<title>" + urllib.parse.quote(title) + "</title>" + title
    http_json(port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")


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
    return sw_eval(
        port,
        "chrome.tabs.query({}).then(ts => ts.map(t => ({"
        "id:t.id,title:t.title,groupId:t.groupId,windowId:t.windowId,index:t.index})))",
    )


def browser_groups(port):
    return sw_eval(
        port,
        "chrome.tabGroups.query({}).then(gs => gs.map(g => ({"
        "id:g.id,title:g.title,color:g.color,collapsed:g.collapsed,windowId:g.windowId})))",
    )


def make_without_permission_extension(root):
    target = os.path.join(root, "ext-without-tabgroups")
    shutil.copytree(EXTENSION_DIR, target)
    manifest_path = os.path.join(target, "manifest.json")
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["permissions"] = [p for p in manifest.get("permissions", []) if p != "tabGroups"]
    assert "tabGroups" not in manifest["permissions"]
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    return target


class PtyTui:
    def __init__(self, env, args=("bloodytabs", "--chromium"), rows=34, cols=150):
        self.rows = rows
        self.cols = cols
        self.output = b""
        self.screen = TerminalScreen(rows, cols)
        self.closed = False
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(TUI_BIN, list(args), env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def drain(self, seconds=0.1):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([self.fd], [], [], 0.03)
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.output += chunk
            self.screen.feed(chunk)

    def wait_for(self, needle, seconds=12.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.screen.text():
                return
            self.drain(0.08)
        raise AssertionError(f"timed out waiting for {needle!r}; screen:\n{self.screen.text()}")

    def wait_absent(self, needle, seconds=10.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle not in self.screen.text():
                return
            self.drain(0.08)
        raise AssertionError(f"{needle!r} stayed on screen; screen:\n{self.screen.text()}")

    def wait_until(self, predicate, label, seconds=10.0):
        end = time.time() + seconds
        while time.time() < end:
            if predicate(self.screen.text()):
                return
            self.drain(0.08)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.screen.text()}")

    def send(self, keys, pause=0.14):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(pause)

    def type_text(self, text):
        for ch in text:
            self.send(ch.encode("utf-8"), 0.04)
        self.drain(0.08)

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            os.write(self.fd, b"q")
        except OSError:
            pass
        self.drain(0.4)
        waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.3)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited != self.pid:
            raise AssertionError("TUI did not exit after q")
        if os.waitstatus_to_exitcode(status) != 0:
            raise AssertionError(f"TUI exited with {os.waitstatus_to_exitcode(status)}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError("terminal alternate screen/cursor not restored")
        try:
            os.close(self.fd)
        except OSError:
            pass

    def force_close(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        except OSError:
            pass
        try:
            os.close(self.fd)
        except OSError:
            pass
        self.closed = True


class ChromiumProfile:
    def __init__(self, root, name, socket_path, ext_dir=EXTENSION_DIR):
        self.root = root
        self.name = name
        self.socket_path = socket_path
        self.ext_dir = ext_dir
        self.profile = os.path.join(root, f"profile-{name}")
        self.port = random.randrange(9200, 9900)
        while os.path.exists(f"/tmp/chrome-port-{self.port}.lock"):
            self.port = random.randrange(9200, 9900)
        self.proc = None
        self.log = None

    def start(self):
        os.makedirs(os.path.join(self.profile, "NativeMessagingHosts"), exist_ok=True)
        with open(os.path.join(self.profile, "NativeMessagingHosts", "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs native groups TUI smoke host",
                "path": os.path.abspath(HOST_BIN),
                "type": "stdio",
                "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
            }, f)
        env = os.environ.copy()
        env["BLOODYTABS_SOCKET"] = self.socket_path
        self.log = open(os.path.join(self.root, f"chromium-{self.name}.log"), "w", encoding="utf-8")
        cmd = [
            CHROMIUM_BIN,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={self.profile}",
            f"--disable-extensions-except={self.ext_dir}",
            f"--load-extension={self.ext_dir}",
            f"--remote-debugging-port={self.port}",
            "--remote-allow-origins=*",
            "about:blank",
        ]
        self.proc = subprocess.Popen(
            cmd, env=env, stdout=self.log, stderr=subprocess.STDOUT, preexec_fn=os.setsid
        )
        wait_debug_port(self.port)

    def new_tab(self, title):
        new_tab(self.port, title)

    def tabs(self):
        return browser_tabs(self.port)

    def groups(self):
        return browser_groups(self.port)

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=4)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self.log is not None:
            self.log.close()


def enter_native_groups(s, tabs_count_hint):
    s.wait_for("Chromium")
    s.wait_for("tabs")
    s.send(b"T")
    s.wait_for("NATIVE GROUPS")
    s.wait_for(f"{tabs_count_hint} tabs")
    s.drain(0.25)
    s.send(b"L")


def wait_query_idle(s):
    s.wait_absent("Search  ", 6.0)
    assert "Search tabs" not in s.screen.text(), s.screen.text()


def exit_search_preserving_marks(s, query):
    # Documented path to leave search without clearing existing marks: delete
    # the query with Backspace and send one final Backspace on the empty editor
    # (Esc clears active marks before query under the Escape priority contract).
    for _ in range(len(query) + 1):
        s.send(b"\x7f")
    wait_query_idle(s)


def search_select_tab(s, query, title):
    s.send(b"L")
    s.send(b"/")
    s.type_text(query)
    s.wait_for("Search  " + query)
    s.wait_for(title)
    # Move to the matching visible node so clearing the query keeps it selected.
    s.send(b"\x1b[H")
    s.send(b"\x1b[F")
    exit_search_preserving_marks(s, query)
    s.wait_for("NATIVE GROUPS")


def select_group(s, title):
    query = "group:" + title.lower()
    s.send(b"L")
    s.send(b"/")
    s.type_text(query)
    s.wait_for("Search  " + query)
    s.wait_for(title)
    s.send(b"\x1b[H")
    s.send(b"\x1b[B")
    s.send(b"\x1b[B")
    s.send(b"\x1b")
    wait_query_idle(s)
    s.wait_for("NATIVE GROUPS")


def mark_tab(s, query, title):
    search_select_tab(s, query, title)
    before = s.screen.text().count("●")
    s.send(b" ")
    s.wait_until(lambda t: t.count("●") > before, f"mark applied to {title}")


def assert_group_absent_by_title(port, title):
    assert not any(g.get("title") == title for g in browser_groups(port)), browser_groups(port)


def run_full_permission(root):
    sock_path = os.path.join(root, "bridge-full.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
    tui = PtyTui(env)
    browser = ChromiumProfile(root, "full", sock_path)
    try:
        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")
        browser.start()
        browser.new_tab("Chrome Alpha")
        browser.new_tab("Chrome Beta")
        browser.new_tab("Chrome Gamma")
        enter_native_groups(tui, 4)
        tui.wait_for("Chrome Alpha")
        tui.wait_for("Chrome Beta")
        tui.wait_for("Chrome Gamma")

        # Create a titled/colored group from two marked tabs.
        mark_tab(tui, "Chrome Alpha", "Chrome Alpha")
        mark_tab(tui, "Chrome Beta", "Chrome Beta")
        tui.send(b"c")
        tui.wait_for("NEW NATIVE GROUP")
        tui.type_text("Work")
        tui.send(b"\t")
        tui.send(b"\t")
        tui.wait_for("blue")
        tui.send(b"\r")
        tui.wait_for("Created group Work")
        tui.wait_for("Work")
        tui.wait_for("2 tabs")
        groups = browser.groups()
        assert len(groups) == 1, groups
        assert groups[0]["title"] == "Work" and groups[0]["color"] == "blue", groups
        assert groups[0]["collapsed"] is False, groups

        # Rename through the modal overlay.
        select_group(tui, "Work")
        tui.send(b"R")
        tui.wait_for("RENAME GROUP")
        tui.send(b"\x7f" * 8, 0.04)
        tui.type_text("Projects")
        tui.send(b"\r")
        tui.wait_for("Updated group Work")
        tui.wait_for("Projects")
        assert browser.groups()[0]["title"] == "Projects", browser.groups()

        # Color picker cycles from blue to red and applies.
        select_group(tui, "Projects")
        tui.send(b"C")
        tui.wait_for("CHANGE GROUP COLOR")
        tui.send(b"l")
        tui.send(b"\r")
        tui.wait_for("Updated group Projects")
        tui.wait_for("color red")
        assert browser.groups()[0]["color"] == "red", browser.groups()

        # TUI h/l folds never change browser native collapsed state; z does.
        select_group(tui, "Projects")
        tui.send(b"h")
        tui.wait_absent("Chrome Alpha")
        assert browser.groups()[0]["collapsed"] is False, browser.groups()
        tui.send(b"l")
        tui.wait_for("Chrome Alpha")
        assert browser.groups()[0]["collapsed"] is False, browser.groups()
        tui.send(b"z")
        tui.wait_for("browser collapsed")
        assert browser.groups()[0]["collapsed"] is True, browser.groups()
        tui.send(b"z")
        tui.wait_for("browser expanded")
        assert browser.groups()[0]["collapsed"] is False, browser.groups()

        # Reconnect a fresh TUI process to the same running browser/native host.
        tui.close()
        tui = PtyTui(env)
        enter_native_groups(tui, 4)
        tui.wait_for("Projects")
        tui.wait_for("Chrome Alpha")
        tui.wait_for("color red")

        # Add an ungrouped tab via the join picker.
        search_select_tab(tui, "Chrome Gamma", "Chrome Gamma")
        tui.send(b"a")
        tui.wait_for("ADD 1 TAB TO GROUP")
        tui.send(b"\r")
        tui.wait_for("Added tabs to group Projects")
        tui.wait_for("3 tabs")
        tabs_now = browser.tabs()
        gamma = next(t for t in tabs_now if t["title"] == "Chrome Gamma")
        assert gamma["groupId"] != -1, tabs_now

        # Remove the member tab from its group; Chromium keeps the tab open.
        search_select_tab(tui, "Chrome Gamma", "Chrome Gamma")
        tui.send(b"d")
        tui.wait_for("Removed tabs from group (1 tab)")
        tui.wait_for("2 tabs")
        gamma = next(t for t in browser.tabs() if t["title"] == "Chrome Gamma")
        assert gamma["groupId"] == -1, browser.tabs()

        # Remove group with explicit confirmation; all member tabs stay open.
        before_titles = {t["title"] for t in browser.tabs()}
        select_group(tui, "Projects")
        tui.send(b"X")
        tui.wait_for("Remove group / ungroup all tabs?")
        tui.wait_for("This ungroups 2 member tabs and keeps them open.")
        tui.wait_for("No tabs will be closed.")
        tui.send(b"\r")
        tui.wait_for("Removed group (2 tabs)")
        tui.wait_for("No native groups")
        assert browser.groups() == [], browser.groups()
        after_titles = {t["title"] for t in browser.tabs()}
        assert {"Chrome Alpha", "Chrome Beta", "Chrome Gamma"} <= after_titles, after_titles
        assert before_titles <= after_titles, (before_titles, after_titles)
        # Gamma remains visible in Native Groups after group removal.
        tui.wait_for("Chrome Gamma")
        tui.close()
        print("TUI native groups Chromium full-permission PTY smoke: ok")
    finally:
        if not tui.closed:
            tui.force_close()
        browser.stop()


def run_without_permission(root):
    ext_dir = make_without_permission_extension(root)
    sock_path = os.path.join(root, "bridge-noperm.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
    tui = PtyTui(env)
    browser = ChromiumProfile(root, "noperm", sock_path, ext_dir)
    try:
        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        browser.start()
        browser.new_tab("NoPerm Alpha")
        browser.new_tab("NoPerm Beta")
        browser.new_tab("NoPerm Gamma")
        enter_native_groups(tui, 4)
        tui.wait_for("NoPerm Alpha")
        tui.wait_for("membership only")

        mark_tab(tui, "NoPerm Alpha", "NoPerm Alpha")
        mark_tab(tui, "NoPerm Beta", "NoPerm Beta")
        tui.send(b"c")
        tui.wait_for("NEW NATIVE GROUP")
        tui.wait_for("metadata unavailable (membership-only create)")
        tui.send(b"\r")
        tui.wait_for("Created group")
        tui.wait_for("Unknown group")
        tui.wait_for("1 group")
        grouped = [t for t in browser.tabs() if t["title"] in ("NoPerm Alpha", "NoPerm Beta")]
        assert len(grouped) == 2 and all(t["groupId"] != -1 for t in grouped), grouped
        gid = grouped[0]["groupId"]
        assert grouped[1]["groupId"] == gid, grouped

        # Add Gamma via membership-only join picker.
        search_select_tab(tui, "NoPerm Gamma", "NoPerm Gamma")
        tui.send(b"a")
        tui.wait_for("ADD 1 TAB TO GROUP")
        tui.send(b"\r")
        tui.wait_for("Added tabs to group")
        tui.wait_for("3 tabs")
        gamma = next(t for t in browser.tabs() if t["title"] == "NoPerm Gamma")
        assert gamma["groupId"] == gid, browser.tabs()

        # Remove Gamma from group; tab stays open.
        search_select_tab(tui, "NoPerm Gamma", "NoPerm Gamma")
        tui.send(b"d")
        tui.wait_for("Removed tabs from group (1 tab)")
        tui.wait_for("2 tabs")
        gamma = next(t for t in browser.tabs() if t["title"] == "NoPerm Gamma")
        assert gamma["groupId"] == -1, browser.tabs()

        # Metadata/update/remove-group actions are rejected locally with
        # explicit metadata unavailability, never opening overlays or removing.
        # Metadata-unavailable groups intentionally do not match group: search.
        tui.send(b"\x1b[H")
        tui.send(b"\x1b[B")
        tui.send(b"\x1b[B")
        tui.wait_for("Unknown group")
        tui.send(b"R")
        tui.wait_for("Cannot rename group: group metadata unavailable")
        tui.send(b"C")
        tui.wait_for("Cannot change group color: group metadata unavailable")
        tui.send(b"z")
        tui.wait_for("Cannot update group: group metadata unavailable")
        tui.send(b"X")
        tui.wait_for("Cannot remove group: group metadata unavailable")
        assert "RENAME GROUP" not in tui.screen.text()
        assert "NEW NATIVE GROUP" not in tui.screen.text()
        assert "CHANGE GROUP COLOR" not in tui.screen.text()
        assert "Remove group / ungroup all tabs?" not in tui.screen.text()
        still = [t for t in browser.tabs() if t["title"] in ("NoPerm Alpha", "NoPerm Beta")]
        assert len(still) == 2 and all(t["groupId"] == gid for t in still), still
        tui.send(b"T")
        tui.wait_for("Idx")
        tui.close()
        print("TUI native groups Chromium permission-less PTY smoke: ok")
    finally:
        if not tui.closed:
            tui.force_close()
        browser.stop()


def run_multi_profile(root):
    sock_path = os.path.join(root, "bridge-multi.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
    tui = PtyTui(env, args=("bloodytabs", "--multi"))
    a = ChromiumProfile(root, "mp-a", sock_path)
    b = ChromiumProfile(root, "mp-b", sock_path)
    browsers = [a, b]
    try:
        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        a.start()
        b.start()
        a.new_tab("Profile A One")
        a.new_tab("Profile A Two")
        b.new_tab("Profile B One")
        b.new_tab("Profile B Two")
        tui.wait_for("2/2 connected")
        tui.wait_for("Profile A One")
        tui.wait_for("Profile B One")
        tui.send(b"T")
        tui.wait_for("NATIVE GROUPS")
        tui.wait_for("Chromium")

        # Filter to first profile, mark its two tabs and create shared title.
        tui.send(b"b")
        first_is_a = "Profile A One" in tui.screen.text()
        first = a if first_is_a else b
        second = b if first_is_a else a
        first_name = "A" if first_is_a else "B"
        second_name = "B" if first_is_a else "A"
        tui.wait_for(f"Profile {first_name} One")
        tui.wait_absent(f"Profile {second_name} One")
        mark_tab(tui, f"Profile {first_name} One", f"Profile {first_name} One")
        mark_tab(tui, f"Profile {first_name} Two", f"Profile {first_name} Two")
        tui.send(b"c")
        tui.wait_for("NEW NATIVE GROUP")
        tui.type_text("Shared")
        tui.send(b"\r")
        tui.wait_for("Created group Shared")
        tui.wait_for("Shared")
        assert len(first.groups()) == 1 and not second.groups(), (first.groups(), second.groups())
        assert first.groups()[0]["title"] == "Shared"

        # Cycle to the second profile and create same-title group there.
        tui.send(b"b")
        tui.wait_for(f"Profile {second_name} One")
        tui.wait_absent(f"Profile {first_name} One")
        mark_tab(tui, f"Profile {second_name} One", f"Profile {second_name} One")
        mark_tab(tui, f"Profile {second_name} Two", f"Profile {second_name} Two")
        tui.send(b"c")
        tui.wait_for("NEW NATIVE GROUP")
        tui.type_text("Shared")
        tui.send(b"\r")
        tui.wait_for("Created group Shared")
        assert len(second.groups()) == 1 and second.groups()[0]["title"] == "Shared", second.groups()
        assert len(first.groups()) == 1, first.groups()

        # Return to all: both same-title groups remain distinct rows.
        tui.send(b"b")
        tui.wait_for("2 groups")
        tui.send(b"L")
        tui.wait_for("Profile A One")
        tui.wait_for("Profile B One")

        # Filter to first profile and remove its Shared group; second stays.
        tui.send(b"b")
        tui.wait_for(f"Profile {first_name} One")
        tui.wait_absent(f"Profile {second_name} One")
        select_group(tui, "Shared")
        tui.send(b"X")
        tui.wait_for("This ungroups 2 member tabs and keeps them open.")
        tui.send(b"\r")
        tui.wait_for("Removed group (2 tabs)")
        tui.wait_for("0 of 1 group")
        assert first.groups() == [], first.groups()
        assert len(second.groups()) == 1 and second.groups()[0]["title"] == "Shared", second.groups()
        second_tabs = [t for t in second.tabs() if t["title"].startswith("Profile")]
        assert all(t["groupId"] != -1 for t in second_tabs), second_tabs
        tui.send(b"T")
        tui.wait_for("Idx")
        tui.close()
        print("TUI native groups multi-Chromium-profile isolation PTY smoke: ok")
    finally:
        if not tui.closed:
            tui.force_close()
        for profile in browsers:
            profile.stop()


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    root = tempfile.mkdtemp(prefix="bt-tui-ng-chromium-")
    try:
        run_full_permission(root)
        run_without_permission(root)
        run_multi_profile(root)
        print("TUI native groups Chromium PTY smoke: ok")
        return 0
    except Exception:
        for name in os.listdir(root):
            if name.endswith(".log"):
                path = os.path.join(root, name)
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        print(f"--- {name} tail ---", file=sys.stderr)
                        print(f.read()[-1600:], file=sys.stderr)
                except OSError:
                    pass
        raise
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
