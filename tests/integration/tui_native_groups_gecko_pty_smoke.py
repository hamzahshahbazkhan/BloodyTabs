#!/usr/bin/env python3
"""Real Firefox/Zen PTY smoke tests for Native Groups Mode.

Covers full `tabGroups` permission flows (create/rename/color/native
collapse/expand, add/remove member tab, remove group keeping tabs open, TUI
reconnect) and permission-less membership-only flows (create/add/remove-tabs
with explicit metadata/update/remove-group rejection).
"""

import fcntl
import json
import os
import pty
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import time
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "firefox")
EXTENSION_ID = "bloodytabs@bloodytabs.dev"
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
import gecko_adapter_smoke as gecko  # noqa: E402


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
    def __init__(self, env, args=("bloodytabs", "--multi"), rows=34, cols=150):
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

    def wait_for(self, needle, seconds=15.0):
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


class GeckoBrowser:
    def __init__(self, root, name, browser_bin, ext_dir, socket_path):
        self.root = root
        self.name = name
        self.browser_bin = browser_bin
        self.ext_dir = ext_dir
        self.socket_path = socket_path
        self.profile = os.path.join(root, f"profile-{name}")
        self.home = os.path.join(root, f"home-{name}")
        self.proc = None
        self.log = None
        self.mn = None
        self.raw_sock = None

    def start(self):
        os.makedirs(self.profile, exist_ok=True)
        os.makedirs(self.home, exist_ok=True)
        manifest_dir = os.path.join(self.home, ".mozilla", "native-messaging-hosts")
        os.makedirs(manifest_dir, exist_ok=True)
        with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs native groups PTY smoke host",
                "path": os.path.abspath(HOST_BIN),
                "type": "stdio",
                "allowed_extensions": [EXTENSION_ID],
            }, f)
        port = gecko.free_port()
        with open(os.path.join(self.profile, "user.js"), "w", encoding="utf-8") as f:
            f.write(
                f'user_pref("marionette.port", {port});\n'
                'user_pref("browser.startup.page", 0);\n'
                'user_pref("browser.shell.checkDefaultBrowser", false);\n'
                'user_pref("browser.aboutwelcome.enabled", false);\n'
                'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
                'user_pref("toolkit.telemetry.enabled", false);\n'
                'user_pref("extensions.autoDisableScopes", 0);\n'
                'user_pref("xpinstall.signatures.required", false);\n'
            )
        env = os.environ.copy()
        env.update({
            "HOME": self.home,
            "XDG_CONFIG_HOME": os.path.join(self.home, ".config"),
            "XDG_CACHE_HOME": os.path.join(self.home, ".cache"),
            "MOZ_HEADLESS": "1",
            "MOZ_CRASHREPORTER_DISABLE": "1",
            "MOZ_DISABLE_AUTO_SAFE_MODE": "1",
            "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
            "BLOODYTABS_SOCKET": self.socket_path,
        })
        self.log = open(os.path.join(self.root, f"browser-{self.name}.log"), "wb")
        self.proc = subprocess.Popen(
            [self.browser_bin, "--headless", "--no-remote", "--profile", self.profile, "--marionette"],
            env=env, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        raw = gecko.connect_marionette(port, self.proc)
        self.raw_sock = raw
        self.mn = gecko.Marionette(raw)
        greeting = self.mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        self.mn.command("WebDriver:NewSession", {"capabilities": {}})
        self.mn.command("Marionette:SetContext", {"value": "chrome"})
        self.mn.command("Addon:Install", {"path": self.ext_dir, "temporary": True})

    def add_tab(self, title):
        url = "data:text/html,%3Ctitle%3E" + title.replace(" ", "%20") + "%3C/title%3E" + title.replace(" ", "%20")
        script = (
            "const tab = gBrowser.addTab(" + json.dumps(url) + ", "
            "{ triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }); "
            "return tab.linkedBrowser ? true : true;"
        )
        self.mn.command("WebDriver:ExecuteScript", {"script": script, "args": []})

    def quit(self):
        if self.mn is not None:
            try:
                self.mn.command("Marionette:Quit", {"flags": []})
            except Exception:
                pass
        if self.raw_sock is not None:
            try:
                self.raw_sock.close()
            except OSError:
                pass
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self.log is not None:
            self.log.close()


def wait_query_idle(s):
    s.wait_absent("SEARCH ", 6.0)
    assert "Search tabs" not in s.screen.text(), s.screen.text()


def exit_search_preserving_marks(s, query):
    for _ in range(len(query) + 1):
        s.send(b"\x7f")
    wait_query_idle(s)


def search_select_tab(s, query, title):
    s.send(b"L")
    s.send(b"/")
    s.type_text(query)
    s.wait_for("SEARCH " + query)
    s.wait_for(title)
    s.send(b"\x1b[H")
    s.send(b"\x1b[F")
    exit_search_preserving_marks(s, query)
    s.wait_for("NATIVE GROUPS")


def select_group(s, title):
    query = "group:" + title.lower()
    s.send(b"L")
    s.send(b"/")
    s.type_text(query)
    s.wait_for("SEARCH " + query)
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


def enter_native_groups(s, reconnect=False):
    s.wait_for("BloodyTabs", seconds=25.0 if reconnect else 15.0)
    s.wait_for("tabs")
    s.send(b"T")
    s.wait_for("NATIVE GROUPS")
    s.drain(0.25)
    s.send(b"L")


def create_group(s, title, color_tabs=0):
    s.send(b"c")
    s.wait_for("NEW NATIVE GROUP")
    s.type_text(title)
    for _ in range(color_tabs):
        s.send(b"\t")
    s.send(b"\r")
    s.wait_for(f"Created group {title}")


def run_full_permission(root, browser_bin, family):
    sock_path = os.path.join(root, f"bridge-{family}-full.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
    tui = PtyTui(env)
    browser = GeckoBrowser(root, f"{family}-full", browser_bin, EXTENSION_DIR, sock_path)
    try:
        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI socket did not appear")
        browser.start()
        browser.add_tab(f"{family} Alpha")
        browser.add_tab(f"{family} Beta")
        browser.add_tab(f"{family} Gamma")
        enter_native_groups(tui)
        tui.wait_for(f"{family} Alpha", seconds=20.0)
        tui.wait_for(f"{family} Beta")
        tui.wait_for(f"{family} Gamma")

        mark_tab(tui, f"{family} Alpha", f"{family} Alpha")
        mark_tab(tui, f"{family} Beta", f"{family} Beta")
        create_group(tui, "Work", color_tabs=2)
        tui.wait_for("Work")
        tui.wait_for("2 tabs")
        tui.wait_for("color blue")

        # Rename preserves color/collapsed.
        select_group(tui, "Work")
        tui.send(b"R")
        tui.wait_for("RENAME GROUP")
        tui.send(b"\x7f" * 8, 0.04)
        tui.type_text("Projects")
        tui.send(b"\r")
        tui.wait_for("Updated group Work")
        tui.wait_for("Projects")
        tui.wait_for("color blue")

        # Color picker applies red while preserving title.
        select_group(tui, "Projects")
        tui.send(b"C")
        tui.wait_for("CHANGE GROUP COLOR")
        tui.send(b"l")
        tui.send(b"\r")
        tui.wait_for("Updated group Projects")
        tui.wait_for("color red")

        # TUI fold vs native collapse state.
        select_group(tui, "Projects")
        tui.send(b"h")
        tui.wait_absent(f"{family} Alpha")
        tui.wait_for("browser expanded")
        tui.send(b"l")
        tui.wait_for(f"{family} Alpha")
        tui.send(b"z")
        tui.wait_for("browser collapsed", seconds=20.0)
        tui.send(b"z")
        tui.wait_for("browser expanded", seconds=20.0)

        # Reconnect a fresh TUI to the same real browser/native host.
        tui.close()
        tui = PtyTui(env)
        enter_native_groups(tui, reconnect=True)
        tui.wait_for("Projects")
        tui.wait_for("color red")
        tui.wait_for(f"{family} Alpha")

        # Add Gamma and remove it from group; tab remains open/ungrouped.
        search_select_tab(tui, f"{family} Gamma", f"{family} Gamma")
        tui.send(b"a")
        tui.wait_for("ADD 1 TAB TO GROUP")
        tui.send(b"\r")
        tui.wait_for("Added tabs to group Projects")
        tui.wait_for("3 tabs")
        search_select_tab(tui, f"{family} Gamma", f"{family} Gamma")
        tui.send(b"d")
        tui.wait_for("Removed tabs from group (1 tab)")
        tui.wait_for("2 tabs")
        tui.wait_for(f"{family} Gamma")

        # Remove group with confirmation; all tabs stay open and become ungrouped.
        select_group(tui, "Projects")
        tui.send(b"X")
        tui.wait_for("Remove group / ungroup all tabs?")
        tui.wait_for("This ungroups 2 member tabs and keeps them open.")
        tui.wait_for("No tabs will be closed.")
        tui.send(b"\r")
        tui.wait_for("Removed group (2 tabs)", seconds=20.0)
        tui.wait_for("No native groups", seconds=20.0)
        tui.wait_for(f"{family} Alpha")
        tui.wait_for(f"{family} Beta")
        tui.wait_for(f"{family} Gamma")
        # Authoritative membership is ungrouped: is:grouped has no matches.
        tui.send(b"/")
        tui.type_text("is:grouped")
        tui.wait_for("No native groups or tabs match the current search")
        tui.send(b"\x1b")
        wait_query_idle(tui)
        tui.send(b"T")
        tui.wait_for("Idx")
        tui.close()
        print(f"TUI native groups {family} full-permission PTY smoke: ok")
    finally:
        if not tui.closed:
            tui.force_close()
        browser.quit()


def run_without_permission(root, browser_bin, family):
    ext_dir = make_without_permission_extension(root)
    sock_path = os.path.join(root, f"bridge-{family}-noperm.sock")
    env = os.environ.copy()
    env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "BLOODYTABS_SOCKET": sock_path})
    tui = PtyTui(env)
    browser = GeckoBrowser(root, f"{family}-noperm", browser_bin, ext_dir, sock_path)
    try:
        for _ in range(100):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        browser.start()
        browser.add_tab("NoPerm Alpha")
        browser.add_tab("NoPerm Beta")
        browser.add_tab("NoPerm Gamma")
        enter_native_groups(tui)
        tui.wait_for("NoPerm Alpha", seconds=20.0)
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
        tui.wait_for("2 tabs")

        search_select_tab(tui, "NoPerm Gamma", "NoPerm Gamma")
        tui.send(b"a")
        tui.wait_for("ADD 1 TAB TO GROUP")
        tui.send(b"\r")
        tui.wait_for("Added tabs to group")
        tui.wait_for("3 tabs")

        search_select_tab(tui, "NoPerm Gamma", "NoPerm Gamma")
        tui.send(b"d")
        tui.wait_for("Removed tabs from group (1 tab)")
        tui.wait_for("2 tabs")
        tui.wait_for("NoPerm Gamma")

        # Unknown-metadata groups are intentionally not matched by group: search;
        # select first group via hierarchy navigation (browser/window/group).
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
        tui.wait_for("2 tabs")
        tui.send(b"T")
        tui.wait_for("Idx")
        tui.send(b"/")
        tui.type_text("is:grouped")
        tui.wait_for("SEARCH is:grouped")
        tui.wait_for("NoPerm Alpha")
        tui.wait_for("NoPerm Beta")
        tui.wait_absent("NoPerm Gamma")
        tui.send(b"\x1b")
        tui.wait_for("NoPerm Gamma")
        tui.close()
        print(f"TUI native groups {family} permission-less PTY smoke: ok")
    finally:
        if not tui.closed:
            tui.force_close()
        browser.quit()


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    if which == "firefox":
        browser = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
    elif which == "zen":
        browser = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"
    else:
        print("usage: tui_native_groups_gecko_pty_smoke.py [firefox|zen]", file=sys.stderr)
        return 2
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    if not os.path.isfile(browser):
        print(f"error: browser binary not found: {browser}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix=f"bt-tui-ng-{which}-")
    try:
        run_full_permission(root, browser, which)
        run_without_permission(root, browser, which)
        print(f"TUI native groups {which} PTY smoke: ok")
        return 0
    except Exception:
        for name in os.listdir(root):
            if name.endswith(".log"):
                path = os.path.join(root, name)
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        print(f"--- {name} tail ---", file=sys.stderr)
                        print(f.read()[-2000:], file=sys.stderr)
                except OSError:
                    pass
        raise
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
