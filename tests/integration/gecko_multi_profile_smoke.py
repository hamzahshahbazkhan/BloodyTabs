#!/usr/bin/env python3
"""Real multi-profile Firefox/Zen concurrency smoke test.

Launches two real headless Firefox profiles with separate temporary HOME and
profile directories but the same native-host bridge socket, installs the
shared unpacked adapter temporarily through Marionette in each profile, and
verifies that both native hosts connect concurrently with independent
browser-session identities, live tab events, and reconnect after the TUI
socket drops. Uses only temporary profiles/HOME and the real bloodytabs-host.
"""

import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import gecko_adapter_smoke as base  # noqa: E402


def frame(obj):
    return base.frame(obj)


def recv_frame(conn):
    return base.recv_frame(conn)


class SharedBridgeTui:
    def __init__(self, path):
        self.path = path
        self.messages = []
        self.connections = []
        self.connection_count = 0
        self.lock = threading.Lock()
        self.stop = False
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(8)
        self.server.settimeout(0.2)
        self.thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.thread.start()

    def _accept_loop(self):
        while not self.stop:
            try:
                conn, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with self.lock:
                self.connection_count += 1
                self.connections.append(conn)
            try:
                conn.sendall(frame({
                    "version": 1,
                    "payload": {
                        "type": "client_hello",
                        "client_name": "BloodyTabs-MultiProfileSmoke",
                        "client_version": "0.1.0",
                    },
                }))
            except OSError:
                continue
            threading.Thread(target=self._read_loop, args=(conn,), daemon=True).start()

    def _read_loop(self, conn):
        conn.settimeout(0.25)
        while not self.stop:
            try:
                msg = recv_frame(conn)
            except socket.timeout:
                continue
            except (OSError, EOFError, ValueError):
                return
            with self.lock:
                self.messages.append(msg)

    def drop_connections(self):
        with self.lock:
            conns = list(self.connections)
            self.connections.clear()
        for conn in conns:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass

    def wait_for(self, predicate, timeout=20.0, label="condition"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                result = predicate(list(self.messages), self.connection_count)
            if result:
                return result
            time.sleep(0.05)
        with self.lock:
            seen = [m.get("payload", {}).get("type") for m in self.messages]
        raise AssertionError(f"timed out waiting for {label}; saw {seen}")

    def close(self):
        self.stop = True
        self.drop_connections()
        self.server.close()


class RealProfile:
    def __init__(self, root, browser_bin, label, sock_path, shared_tui):
        self.root = root
        self.browser_bin = browser_bin
        self.label = label
        self.sock_path = sock_path
        self.shared_tui = shared_tui
        self.profile = os.path.join(root, f"profile-{label}")
        self.home = os.path.join(root, f"home-{label}")
        self.proc = None
        self.log = None
        self.mn = None
        self.raw_sock = None
        self.port = base.free_port()
        self.log_path = os.path.join(root, f"browser-{label}.log")

    def start(self):
        os.makedirs(self.profile, exist_ok=True)
        os.makedirs(self.home, exist_ok=True)
        manifest_dir = os.path.join(self.home, ".mozilla", "native-messaging-hosts")
        os.makedirs(manifest_dir, exist_ok=True)
        with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs Gecko multi-profile smoke host",
                "path": os.path.abspath(base.HOST_BIN),
                "type": "stdio",
                "allowed_extensions": [base.EXTENSION_ID],
            }, f)
        with open(os.path.join(self.profile, "user.js"), "w", encoding="utf-8") as f:
            f.write(
                f'user_pref("marionette.port", {self.port});\n'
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
            "BLOODYTABS_SOCKET": self.sock_path,
        })
        self.log = open(self.log_path, "wb")
        self.proc = subprocess.Popen(
            [self.browser_bin, "--headless", "--no-remote", "--profile", self.profile, "--marionette"],
            env=env, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        raw = base.connect_marionette(self.port, self.proc)
        self.raw_sock = raw
        self.mn = base.Marionette(raw)
        greeting = self.mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        self.mn.command("WebDriver:NewSession", {"capabilities": {}})
        self.mn.command("Marionette:SetContext", {"value": "chrome"})
        self.mn.command("Addon:Install", {"path": base.EXTENSION_DIR, "temporary": True})

    def add_tab(self, title):
        url = "data:text/html,%3Ctitle%3E" + title.replace(" ", "%20") + "%3C/title%3E" + title.replace(" ", "%20")
        script = (
            f"const tab = gBrowser.addTab('{url}', "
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


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    if which == "firefox":
        browser = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
    elif which == "zen":
        browser = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"
    else:
        print("usage: gecko_multi_profile_smoke.py [firefox|zen]", file=sys.stderr)
        return 2
    if not os.path.isfile(browser):
        print(f"error: missing browser binary: {browser}", file=sys.stderr)
        return 2
    if not os.path.isfile(base.HOST_BIN) or not os.access(base.HOST_BIN, os.X_OK):
        print(f"error: missing executable host binary: {base.HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix=f"bt-{which}-multiprofile-")
    sock_path = os.path.join(root, "bridge.sock")
    tui = SharedBridgeTui(sock_path)
    profiles = [
        RealProfile(root, browser, "a", sock_path, tui),
        RealProfile(root, browser, "b", sock_path, tui),
    ]
    try:
        for profile in profiles:
            profile.start()
        connected = tui.wait_for(
            lambda msgs, _: [m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"],
            timeout=25.0,
            label="two browser_connected",
        )
        # Wait until two distinct browser_connected frames exist.
        two = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) >= 2 and arr[0]["payload"]["browser_id"] != arr[1]["payload"]["browser_id"] else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"]),
            timeout=25.0,
            label="distinct browser_connected ids",
        )
        ids = {m["payload"]["browser_id"] for m in two}
        assert len(ids) == 2, two
        for browser_id in ids:
            assert browser_id.startswith(f"{which}-"), browser_id
            assert two[[m["payload"]["browser_id"] for m in two].index(browser_id)]["payload"]["capabilities"]["tab_events"] is True
        snapshots = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) >= 2 else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"]),
            timeout=25.0,
            label="two snapshots",
        )
        assert len(snapshots) >= 2

        # Live tab creation in each profile while both are connected.
        profiles[0].add_tab("Multi Profile A")
        profiles[1].add_tab("Multi Profile B")
        created = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len({m["payload"]["tab"]["browser_id"] for m in arr}) >= 2 else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "tab_created"
               and m.get("payload", {}).get("tab", {}).get("browser_id") in ids]),
            timeout=20.0,
            label="created tabs in both profiles",
        )
        assert len(created) >= 2
        owner_ids = {m["payload"]["tab"]["browser_id"] for m in created}
        assert owner_ids == ids, (owner_ids, ids)
        titled = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if {m["payload"]["tab"]["title"] for m in arr} >= {"Multi Profile A", "Multi Profile B"} else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "tab_updated"
               and m.get("payload", {}).get("tab", {}).get("title") in ("Multi Profile A", "Multi Profile B")]),
            timeout=20.0,
            label="updated titles for both profiles",
        )
        assert titled

        # Drop all bridge sockets: both native hosts must reconnect with their
        # browser-session identities and fresh snapshots.
        before_connections = tui.connection_count
        tui.drop_connections()
        reconnect = tui.wait_for(
            lambda msgs, count: (
                lambda arr: count >= before_connections + 2 and len(arr) >= 2
            )([m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"]),
            timeout=25.0,
            label="both profiles reconnect",
        )
        assert reconnect
        with tui.lock:
            connected_after = [m for m in tui.messages if m.get("payload", {}).get("type") == "browser_connected"]
            snapshots_after = [m for m in tui.messages if m.get("payload", {}).get("type") == "tab_snapshot"]
        assert {m["payload"]["browser_id"] for m in connected_after[-2:]} == ids
        assert len(snapshots_after) >= 2
        print(f"{which} multi-profile: two profiles connected with distinct session ids and reconnected")
        print(f"gecko multi-profile smoke ({which}): ok")
        return 0
    finally:
        for profile in profiles:
            profile.quit()
        tui.close()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
