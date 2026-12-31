#!/usr/bin/env python3
"""Real Firefox/Zen (Gecko) adapter smoke test using Marionette and the native host.

Launches a real headless Gecko browser with a temporary profile/HOME, installs
the unpacked adapters/firefox extension temporarily through Marionette (no
geckodriver/web-ext dependency), registers com.bloodytabs.host in the temporary
HOME's ~/.mozilla/native-messaging-hosts directory, and attaches the real Blood
native host to a fake TUI Unix socket. Verifies browser_connected with the
expected browser_family, snapshot delivery, request_snapshot, pin command and
event flow, and clean shutdown.
"""

import json
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "firefox")
EXTENSION_ID = "bloodytabs@bloodytabs.dev"


def frame(obj):
    raw = json.dumps(obj).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def recv_exact(conn, n):
    data = b""
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            raise EOFError("socket closed")
        data += chunk
    return data


def recv_frame(conn):
    length = struct.unpack("<I", recv_exact(conn, 4))[0]
    return json.loads(recv_exact(conn, length).decode("utf-8"))


class FakeTui:
    def __init__(self, path):
        self.path = path
        self.messages = []
        self.lock = threading.Lock()
        self.stop = False
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(2)
        self.server.settimeout(0.2)
        self.conn = None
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
                self.conn = conn
            try:
                # The real worker sends client_hello on accepting a bridge.
                conn.sendall(frame({
                    "version": 1,
                    "payload": {
                        "type": "client_hello",
                        "client_name": "BloodyTabs-SmokeTest",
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

    def send(self, obj):
        with self.lock:
            conn = self.conn
        if conn is None:
            raise AssertionError("native host did not connect to TUI socket")
        conn.sendall(frame(obj))

    def wait_for(self, predicate, timeout=15.0, label="condition"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                result = predicate(self.messages)
            if result:
                return result
            time.sleep(0.05)
        with self.lock:
            seen = [m.get("payload", {}).get("type") for m in self.messages]
        raise AssertionError(f"timed out waiting for {label}; saw {seen}")

    def close(self):
        self.stop = True
        with self.lock:
            conn = self.conn
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass
        self.server.close()


class Marionette:
    def __init__(self, sock):
        self.sock = sock
        self.next_id = 0
        self.buffer = b""

    def recv_packet(self):
        while b":" not in self.buffer:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("marionette closed")
            self.buffer += chunk
        length_raw, rest = self.buffer.split(b":", 1)
        length = int(length_raw)
        while len(rest) < length:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("marionette closed")
            rest += chunk
        self.buffer = rest[length:]
        return json.loads(rest[:length])

    def command(self, name, params=None):
        self.next_id += 1
        request_id = self.next_id
        data = json.dumps([0, request_id, name, params or {}]).encode("utf-8")
        self.sock.sendall(str(len(data)).encode("ascii") + b":" + data)
        while True:
            packet = self.recv_packet()
            if isinstance(packet, list) and len(packet) >= 3 and packet[0] == 1 and packet[1] == request_id:
                if packet[2]:
                    raise RuntimeError(f"{name}: {packet[2]}")
                return packet[3]


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def connect_marionette(port, proc, timeout=30.0):
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            raise AssertionError(f"browser exited early with {proc.returncode}")
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
            sock.settimeout(30.0)
            return sock
        except OSError:
            time.sleep(0.2)
    raise AssertionError("timed out waiting for Marionette port")


def run_smoke(browser_bin, expected_family):
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        raise AssertionError(f"missing executable host binary: {HOST_BIN}")
    if not os.path.isfile(browser_bin):
        raise AssertionError(f"missing browser binary: {browser_bin}")
    root = tempfile.mkdtemp(prefix=f"bt-{expected_family}-smoke-")
    home = os.path.join(root, "home")
    profile = os.path.join(root, "profile")
    os.makedirs(home)
    os.makedirs(profile)
    manifest_dir = os.path.join(home, ".mozilla", "native-messaging-hosts")
    os.makedirs(manifest_dir)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs Gecko smoke test host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_extensions": [EXTENSION_ID],
        }, f)
    sock_path = os.path.join(root, "bridge.sock")
    marionette_port = free_port()
    with open(os.path.join(profile, "user.js"), "w", encoding="utf-8") as f:
        f.write(
            f'user_pref("marionette.port", {marionette_port});\n'
            'user_pref("browser.startup.page", 0);\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
            'user_pref("toolkit.telemetry.enabled", false);\n'
            'user_pref("extensions.autoDisableScopes", 0);\n'
            'user_pref("xpinstall.signatures.required", false);\n'
        )
        if expected_family == "zen":
            # Default Zen enables window sync, which is explicitly experimental
            # and documented; leave its real defaults enabled for this check.
            pass
    env = os.environ.copy()
    env.update({
        "HOME": home,
        "XDG_CONFIG_HOME": os.path.join(home, ".config"),
        "XDG_CACHE_HOME": os.path.join(home, ".cache"),
        "MOZ_HEADLESS": "1",
        "MOZ_CRASHREPORTER_DISABLE": "1",
        "MOZ_DISABLE_AUTO_SAFE_MODE": "1",
        "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
        "BLOODYTABS_SOCKET": sock_path,
    })
    tui = FakeTui(sock_path)
    log = open(os.path.join(root, "browser.log"), "wb")
    proc = subprocess.Popen(
        [browser_bin, "--headless", "--no-remote", "--profile", profile, "--marionette"],
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        sock = connect_marionette(marionette_port, proc)
        mn = Marionette(sock)
        greeting = mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        mn.command("WebDriver:NewSession", {"capabilities": {}})
        mn.command("Marionette:SetContext", {"value": "chrome"})
        mn.command("Addon:Install", {"path": EXTENSION_DIR, "temporary": True})

        connected = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"),
                None,
            ),
            label="browser_connected",
        )
        payload = connected["payload"]
        assert payload.get("browser_family") == expected_family, payload
        assert payload.get("browser_id", "").startswith(expected_family + "-"), payload
        assert "firefox-adapter" in payload.get("adapter_name", ""), payload
        caps = payload.get("capabilities", {})
        assert caps.get("tab_events") and caps.get("tab_snapshot"), caps
        assert caps.get("pin_tab") and caps.get("discard_tab"), caps
        # Zen single-window restore remains available; multi-window default
        # workspace/window sync is guarded in the restore handler.
        assert caps.get("restore_closed") is True, caps
        assert caps.get("resource_metrics") is False, caps
        for flag in (
            "tab_group_membership", "tab_group_metadata", "tab_group_create",
            "tab_group_remove", "tab_group_add_tabs", "tab_group_remove_tabs",
            "tab_group_update_title", "tab_group_update_color", "tab_group_collapse",
            "tab_group_expand",
        ):
            assert caps.get(flag) is True, (flag, caps)

        snapshot = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"),
                None,
            ),
            label="initial tab_snapshot",
        )
        assert snapshot["payload"].get("groups") == [], snapshot
        initial_tabs = snapshot["payload"].get("tabs", [])
        for tab in initial_tabs:
            assert tab["id"].startswith(payload["browser_id"] + ":tab:"), tab
            assert tab["browser_id"] == payload["browser_id"], tab

        # Create a real tab in the browser chrome using Marionette.
        mn.command("WebDriver:ExecuteScript", {
            "script": (
                "const tab = gBrowser.addTab('data:text/html,<title>Gecko Smoke Tab</title>', "
                "{ triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }); "
                "gBrowser.selectedTab = tab; return true;"
            ),
            "args": [],
        })
        initial_ids = {t["id"] for t in initial_tabs}
        created = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "tab_created"
                 and m["payload"].get("tab", {}).get("id") not in initial_ids),
                None,
            ),
            label="tab_created for new Gecko tab",
        )
        tab = created["payload"]["tab"]
        tab_id = tab["id"]

        # Also verify request_snapshot correlation and a command/event round trip.
        tui.send({"version": 1, "request_id": 42, "payload": {"type": "request_snapshot"}})
        snap2 = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("request_id") == 42 and m.get("payload", {}).get("type") == "tab_snapshot"),
                None,
            ),
            label="correlated request_snapshot",
        )
        assert any(t["id"] == tab_id for t in snap2["payload"].get("tabs", [])), snap2

        tui.send({"version": 1, "request_id": 43, "payload": {"type": "set_pinned", "tab_id": tab_id, "pinned": True}})
        pinned_resp = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("request_id") == 43 and m.get("payload", {}).get("type") == "command_response"),
                None,
            ),
            label="set_pinned command_response",
        )
        assert pinned_resp["payload"].get("ok") is True, pinned_resp
        tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "tab_pinned"
                 and m["payload"].get("tab_id") == tab_id and m["payload"].get("pinned") is True),
                None,
            ),
            label="tab_pinned event",
        )

        # Background wake via set_discarded false preserves the active tab/window
        # and does not emit tab_activated for the woken tab.
        snap_seq = 100
        def wake_snapshot(predicate, label):
            nonlocal snap_seq
            end = time.time() + 12.0
            last = []
            while time.time() < end:
                snap_seq += 1
                rid = snap_seq
                tui.send({"version": 1, "request_id": rid, "payload": {"type": "request_snapshot"}})
                snap = tui.wait_for(
                    lambda msgs: next(
                        (m for m in msgs if m.get("request_id") == rid
                         and m.get("payload", {}).get("type") == "tab_snapshot"),
                        None,
                    ),
                    label=f"snapshot {rid}",
                )
                last = snap["payload"].get("tabs", [])
                if predicate(last):
                    return last
                time.sleep(0.08)
            raise AssertionError(f"timed out waiting for {label}; tabs={last}")
        before_tabs = wake_snapshot(lambda _tabs: True, "snapshot before Gecko Wake Tab")
        before_ids = {t["id"] for t in before_tabs}
        mn.command("WebDriver:ExecuteScript", {
            "script": (
                "const tab = gBrowser.addTab('data:text/html,<title>Gecko Wake Tab</title>', "
                "{ triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal(), "
                "inBackground: true }); return true;"
            ),
            "args": [],
        })
        wake_created = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "tab_created"
                 and m["payload"].get("tab", {}).get("id") not in before_ids),
                None,
            ),
            label="tab_created Gecko Wake Tab",
        )
        wake_id = wake_created["payload"]["tab"]["id"]
        wake_snapshot(
            lambda tabs: any(
                t.get("id") == wake_id and t.get("title") == "Gecko Wake Tab"
                and t.get("active") is False and t.get("loading") is False
                for t in tabs
            ),
            "inactive Gecko Wake Tab loaded",
        )
        active_before = wake_snapshot(
            lambda tabs: any(t.get("active") is True for t in tabs),
            "active tab before background wake",
        )
        active_before_id = next(t["id"] for t in active_before if t.get("active") is True)
        snap_seq += 1
        discard_rid = snap_seq
        tui.send({"version": 1, "request_id": discard_rid, "payload": {
            "type": "set_discarded", "tab_id": wake_id, "discarded": True,
        }})
        discard_resp = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("request_id") == discard_rid
                 and m.get("payload", {}).get("type") in ("command_response", "error")),
                None,
            ),
            label="set_discarded true response",
        )
        assert discard_resp["payload"].get("type") == "command_response" and discard_resp["payload"].get("ok") is True, discard_resp
        wake_snapshot(
            lambda tabs: any(t.get("id") == wake_id and t.get("discarded") is True for t in tabs),
            "Gecko Wake Tab discarded",
        )
        with tui.lock:
            wake_start = len(tui.messages)
        snap_seq += 1
        wake_rid = snap_seq
        tui.send({"version": 1, "request_id": wake_rid, "payload": {
            "type": "set_discarded", "tab_id": wake_id, "discarded": False,
        }})
        wake_resp = tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("request_id") == wake_rid
                 and m.get("payload", {}).get("type") in ("command_response", "error")),
                None,
            ),
            label="set_discarded false response",
        )
        assert wake_resp["payload"].get("type") == "command_response" and wake_resp["payload"].get("ok") is True, wake_resp
        woke = wake_snapshot(
            lambda tabs: any(
                t.get("id") == wake_id and t.get("discarded") is False and t.get("loading") is False
                for t in tabs
            ),
            "Gecko Wake Tab woke in background",
        )
        wake_tab = next(t for t in woke if t.get("id") == wake_id)
        assert wake_tab.get("active") is False, wake_tab
        active_after = next(t for t in woke if t.get("active") is True)
        assert active_after.get("id") == active_before_id, active_after
        with tui.lock:
            wake_messages = list(tui.messages[wake_start:])
        assert not any(
            m.get("payload", {}).get("type") == "tab_activated"
            and m.get("payload", {}).get("tab_id") == wake_id
            for m in wake_messages
        ), "background wake must not emit tab_activated"
        print(f"{expected_family} adapter smoke: background set_discarded false wake preserved active tab")

        if expected_family == "firefox" or expected_family == "zen":
            # Close the inactive woken tab and restore it through the adapter:
            # restored content stays in the background, previous active tab and
            # focused window are preserved, and metadata identifies the new ID.
            tui.send({"version": 1, "request_id": 50, "payload": {"type": "close_tab", "tab_id": wake_id}})
            close_resp = tui.wait_for(
                lambda msgs: next(
                    (m for m in msgs if m.get("request_id") == 50
                     and m.get("payload", {}).get("type") in ("command_response", "error")),
                    None,
                ),
                label="close wake tab response",
            )
            assert close_resp["payload"].get("ok") is True, close_resp
            tui.wait_for(
                lambda msgs: next(
                    (m for m in msgs if m.get("payload", {}).get("type") == "tab_closed"
                     and m["payload"].get("tab_id") == wake_id),
                    None,
                ),
                label="wake tab closed event",
            )
            before_restore = wake_snapshot(
                lambda tabs: tabs if all(t.get("id") != wake_id for t in tabs) else None,
                "tab closed in snapshot",
            )
            active_ids_before = sorted(t["id"] for t in before_restore if t.get("active") is True)
            tui.send({"version": 1, "request_id": 51, "payload": {"type": "restore_closed_tab"}})
            restore_resp = tui.wait_for(
                lambda msgs: next(
                    (m for m in msgs if m.get("request_id") == 51
                     and m.get("payload", {}).get("type") in ("command_response", "error")),
                    None,
                ),
                label="restore_closed_tab response",
            )
            assert restore_resp["payload"].get("ok") is True, restore_resp
            meta = restore_resp["payload"].get("restored")
            assert meta and meta.get("kind") == "tab" and len(meta.get("tab_ids", [])) == 1, restore_resp
            restored_id = meta["tab_ids"][0]
            restored_tabs = wake_snapshot(
                lambda tabs: tabs if any(
                    t.get("id") == restored_id and t.get("active") is False and t.get("loading") is False
                    for t in tabs
                ) else None,
                "restored Firefox tab inactive in snapshot",
            )
            restored_tab = next(t for t in restored_tabs if t.get("id") == restored_id)
            assert restored_tab.get("title") == "Gecko Wake Tab", restored_tab
            active_ids_after = sorted(t["id"] for t in restored_tabs if t.get("active") is True)
            assert active_ids_after == active_ids_before, (active_ids_before, active_ids_after)
            print(f"Gecko adapter smoke ({expected_family}): background restore preserved active tab/focus")
            if expected_family == "zen":
                # Create a second normal window through the adapter, then verify
                # multi-window Zen restore refuses before calling sessions.restore.
                original_window = restored_tab["window_id"]
                tui.send({"version": 1, "request_id": 52, "payload": {
                    "type": "move_tab_to_new_window", "tab_id": restored_id,
                }})
                moved_resp = tui.wait_for(
                    lambda msgs: next(
                        (m for m in msgs if m.get("request_id") == 52
                         and m.get("payload", {}).get("type") in ("command_response", "error")),
                        None,
                    ),
                    label="Zen move to second window",
                )
                assert moved_resp["payload"].get("ok") is True, moved_resp
                tui.wait_for(
                    lambda msgs: next(
                        (m for m in msgs if m.get("payload", {}).get("type") == "tab_updated"
                         and m["payload"].get("tab", {}).get("id") == restored_id
                         and m["payload"]["tab"].get("window_id") != original_window),
                        None,
                    ),
                    label="Zen restored tab moved to second window",
                )
                tui.send({"version": 1, "request_id": 53, "payload": {"type": "restore_closed_tab"}})
                refusal = tui.wait_for(
                    lambda msgs: next(
                        (m for m in msgs if m.get("request_id") == 53
                         and m.get("payload", {}).get("type") in ("command_response", "error")),
                        None,
                    ),
                    label="Zen multi-window restore refusal",
                )
                assert refusal["payload"].get("ok") is False, refusal
                assert refusal["error"]["code"] == "unsupported_capability", refusal
                assert "single window" in refusal["error"]["message"].lower(), refusal
                assert "workspace" in refusal["error"]["message"].lower(), refusal
                print("Gecko adapter smoke (zen): multi-window restore refused honestly")
        try:
            mn.command("Marionette:Quit", {"flags": []})
        except Exception:
            pass
        try:
            sock.close()
        except OSError:
            pass
        print(f"Gecko adapter smoke ({expected_family}): ok")
    finally:
        try:
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                proc.wait(timeout=8)
        except Exception:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass
        tui.close()
        log.close()
        shutil.rmtree(root, ignore_errors=True)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    if which == "firefox":
        browser = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
        run_smoke(browser, "firefox")
    elif which == "zen":
        browser = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"
        run_smoke(browser, "zen")
    else:
        print("usage: gecko_adapter_smoke.py [firefox|zen]", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
