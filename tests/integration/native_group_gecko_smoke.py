#!/usr/bin/env python3
"""Real Firefox/Zen native tab group integration smoke test.

Launches a real headless Gecko browser (Firefox or Zen) with the shared
Firefox/Zen adapter temporarily installed through Marionette and a real native
host attached to a fake TUI socket. Exercises native group capabilities,
snapshots, Firefox/Zen event ordering and intermediate metadata updates, all
five group commands, cross-window rejection, stale IDs, tab closure,
disconnect/reconnect, and the tabGroups-permission-less fallback.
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
sys.path.insert(0, SCRIPT_DIR)
import gecko_adapter_smoke as base  # noqa: E402


def frame(obj):
    return base.frame(obj)


def recv_frame(conn):
    return base.recv_frame(conn)


class BridgeTui:
    def __init__(self, path):
        self.path = path
        self.messages = []
        self.connections = []
        self.connection_count = 0
        self.lock = threading.Lock()
        self.stop = False
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(4)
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
                self.messages.append({
                    "version": 1,
                    "payload": {"type": "client_hello", "client_name": "BloodyTabs-GroupSmoke", "client_version": "0.1.0"},
                })
            try:
                conn.sendall(frame({
                    "version": 1,
                    "payload": {
                        "type": "client_hello",
                        "client_name": "BloodyTabs-GroupSmoke",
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
            conn = self.connections[-1]
        conn.sendall(frame(obj))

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

    def wait_for(self, predicate, timeout=15.0, label="condition"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                snapshot = list(self.messages)
            result = predicate(snapshot)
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


class GeckoSession:
    def __init__(self, root, browser_bin, expected_family, extension_dir, label):
        self.root = root
        self.browser_bin = browser_bin
        self.expected_family = expected_family
        self.extension_dir = extension_dir
        self.label = label
        self.profile = os.path.join(root, f"profile-{label}")
        self.home = os.path.join(root, f"home-{label}")
        self.sock_path = os.path.join(root, f"bridge-{label}.sock")
        self.tui = None
        self.proc = None
        self.log = None
        self.log_path = os.path.join(root, f"browser-{label}.log")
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
                "description": "BloodyTabs Gecko native group smoke host",
                "path": os.path.abspath(base.HOST_BIN),
                "type": "stdio",
                "allowed_extensions": [base.EXTENSION_ID],
            }, f)
        port = base.free_port()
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
            "BLOODYTABS_SOCKET": self.sock_path,
        })
        self.tui = BridgeTui(self.sock_path)
        self.log = open(self.log_path, "wb")
        self.proc = subprocess.Popen(
            [self.browser_bin, "--headless", "--no-remote", "--profile", self.profile, "--marionette"],
            env=env, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        raw = base.connect_marionette(port, self.proc)
        self.raw_sock = raw
        self.mn = base.Marionette(raw)
        greeting = self.mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        self.mn.command("WebDriver:NewSession", {"capabilities": {}})
        self.mn.command("Marionette:SetContext", {"value": "chrome"})
        self.mn.command("Addon:Install", {"path": self.extension_dir, "temporary": True})
        connected = self.tui.wait_for(
            lambda msgs: next((m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"), None),
            timeout=20.0,
            label=f"{self.label} browser_connected",
        )
        self.tui.wait_for(
            lambda msgs: next((m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"), None),
            timeout=20.0,
            label=f"{self.label} initial snapshot",
        )
        return connected["payload"]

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
        if self.tui is not None:
            self.tui.close()
        if self.log is not None:
            self.log.close()


def msg_index(tui):
    with tui.lock:
        return len(tui.messages)


def messages_since(tui, index):
    with tui.lock:
        return list(tui.messages[index:])


def wait_message_since(tui, index, predicate, label, timeout=12.0):
    end = time.time() + timeout
    while time.time() < end:
        with tui.lock:
            found = next((m for m in tui.messages[index:] if predicate(m)), None)
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {label}")


def send_command(tui, request_id, payload, timeout=12.0):
    tui.send({"version": 1, "request_id": request_id, "payload": payload})
    return tui.wait_for(
        lambda msgs: next(
            (m for m in msgs if m.get("request_id") == request_id and m.get("payload", {}).get("type") == "command_response"),
            None,
        ),
        timeout=timeout,
        label=f"command response {payload.get('type')}",
    )


def request_snapshot(tui, request_id, timeout=12.0):
    tui.send({"version": 1, "request_id": request_id, "payload": {"type": "request_snapshot"}})
    msg = tui.wait_for(
        lambda msgs: next(
            (m for m in msgs if m.get("request_id") == request_id and m.get("payload", {}).get("type") == "tab_snapshot"),
            None,
        ),
        timeout=timeout,
        label=f"snapshot {request_id}",
    )
    return msg["payload"]


class SnapshotPoller:
    def __init__(self, tui, start=1000):
        self.tui = tui
        self.request_id = start

    def wait(self, predicate, label, timeout=15.0):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            self.request_id += 1
            last = request_snapshot(self.tui, self.request_id)
            result = predicate(last)
            if result:
                return last if result is True else result
            time.sleep(0.08)
        raise AssertionError(f"timed out waiting for snapshot {label}; last={json.dumps(last)[:1200]}")


def group_by_id(snapshot, group_id):
    return next((g for g in snapshot.get("groups", []) if g.get("id") == group_id), None)


def tab_by_id(snapshot, tab_id):
    return next((t for t in snapshot.get("tabs", []) if t.get("id") == tab_id), None)


def make_without_permission_extension(root):
    target = os.path.join(root, "ext-without-tabgroups")
    shutil.copytree(base.EXTENSION_DIR, target)
    manifest_path = os.path.join(target, "manifest.json")
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["permissions"] = [p for p in manifest.get("permissions", []) if p != "tabGroups"]
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    return target


def wait_tab(poller, title, label):
    return poller.wait(
        lambda s: next((t for t in s.get("tabs", []) if t.get("title") == title and t.get("loading") is False), None),
        label,
    )


def run_without_permission(root, browser_bin, expected_family, label):
    ext_dir = make_without_permission_extension(root)
    session = GeckoSession(root, browser_bin, expected_family, ext_dir, label + "-noperm")
    try:
        connected = session.start()
        caps = connected.get("capabilities", {})
        assert caps.get("tab_group_membership") is True, caps
        assert caps.get("tab_group_create") is True, caps
        assert caps.get("tab_group_add_tabs") is True, caps
        assert caps.get("tab_group_remove_tabs") is True, caps
        assert caps.get("tab_group_create") is True, caps
        assert caps.get("tab_group_add_tabs") is True, caps
        assert caps.get("tab_group_metadata") is False, caps
        assert caps.get("tab_group_remove") is False, caps
        assert caps.get("tab_group_update_title") is False, caps
        assert caps.get("tab_group_update_color") is False, caps
        assert caps.get("tab_group_collapse") is False, caps
        assert caps.get("tab_group_expand") is False, caps
        tui = session.tui
        browser_id = connected["browser_id"]
        poller = SnapshotPoller(tui, start=400)
        initial = poller.wait(lambda s: True, "initial snapshot")
        assert "groups" not in initial, initial
        session.add_tab("NoPerm Alpha")
        session.add_tab("NoPerm Beta")
        alpha = wait_tab(poller, "NoPerm Alpha", "NoPerm Alpha")
        beta = wait_tab(poller, "NoPerm Beta", "NoPerm Beta")
        rid = 420
        rid += 1
        resp = send_command(tui, rid, {
            "type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]], "title": "Blocked",
        })
        assert resp["payload"]["ok"] is False and resp["error"]["code"] == "unsupported_capability", resp
        rid += 1
        resp = send_command(tui, rid, {"type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]]})
        assert resp["payload"]["ok"] is True and resp["payload"].get("tab_group_id"), resp
        gid = resp["payload"]["tab_group_id"]
        assert gid.startswith(browser_id + ":grp:")
        poller.wait(
            lambda s: tab_by_id(s, alpha["id"]).get("group_id") == gid
            and tab_by_id(s, beta["id"]).get("group_id") == gid and "groups" not in s,
            "membership without metadata",
        )
        session.add_tab("NoPerm Gamma")
        gamma = wait_tab(poller, "NoPerm Gamma", "NoPerm Gamma")
        rid += 1
        resp = send_command(tui, rid, {"type": "add_tabs_to_group", "group_id": gid, "tab_ids": [gamma["id"]]})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: tab_by_id(s, gamma["id"]).get("group_id") == gid, "Gamma grouped")
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tabs_from_group", "tab_ids": [beta["id"]]})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: tab_by_id(s, beta["id"]).get("group_id") is None, "Beta ungrouped")
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "title": "No"})
        assert resp["payload"]["ok"] is False and resp["error"]["code"] == "unsupported_capability", resp
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tab_group", "group_id": gid})
        assert resp["payload"]["ok"] is False and resp["error"]["code"] == "unsupported_capability", resp
        assert resp["error"].get("group_id") == gid, resp
        print(f"{expected_family} native groups without tabGroups permission: ok")
        session.quit()
        session = None
    finally:
        if session is not None:
            session.quit()


def run_with_permission(root, browser_bin, expected_family):
    session = GeckoSession(root, browser_bin, expected_family, base.EXTENSION_DIR, expected_family)
    try:
        connected = session.start()
        caps = connected.get("capabilities", {})
        for flag in (
            "tab_group_membership", "tab_group_metadata", "tab_group_create",
            "tab_group_remove", "tab_group_add_tabs", "tab_group_remove_tabs",
            "tab_group_update_title", "tab_group_update_color", "tab_group_collapse",
            "tab_group_expand",
        ):
            assert caps.get(flag) is True, (flag, caps)
        assert caps.get("tab_group_metadata") is True and caps.get("tab_group_remove") is True, caps
        tui = session.tui
        browser_id = connected["browser_id"]
        poller = SnapshotPoller(tui)
        initial = poller.wait(lambda s: True, "initial snapshot")
        assert initial.get("groups") == [], initial

        session.add_tab("Firefox Group Alpha")
        session.add_tab("Firefox Group Beta")
        session.add_tab("Firefox Group Gamma")
        alpha = wait_tab(poller, "Firefox Group Alpha", "Alpha")
        beta = wait_tab(poller, "Firefox Group Beta", "Beta")
        gamma = wait_tab(poller, "Firefox Group Gamma", "Gamma")
        window1 = alpha["window_id"]
        assert beta["window_id"] == window1 and gamma["window_id"] == window1

        rid = 500
        create_baseline = msg_index(tui)
        rid += 1
        create_resp = send_command(tui, rid, {
            "type": "create_tab_group",
            "tab_ids": [alpha["id"], beta["id"]],
            "title": "Work",
            "color": "purple",
            "collapsed": False,
        })
        assert create_resp["payload"]["ok"] is True, create_resp
        gid = create_resp["payload"].get("tab_group_id")
        assert gid and gid.startswith(browser_id + ":grp:"), create_resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid)
            and group_by_id(s, gid).get("title") == "Work"
            and group_by_id(s, gid).get("color") == "purple"
            and group_by_id(s, gid).get("collapsed") is False
            and tab_by_id(s, alpha["id"]).get("group_id") == gid
            and tab_by_id(s, beta["id"]).get("group_id") == gid,
            "created Gecko group",
        )
        group = group_by_id(snap, gid)
        assert group["browser_id"] == browser_id and group["window_id"] == window1
        assert set(group.keys()) == {"id", "browser_id", "window_id", "title", "color", "collapsed"}
        assert len([g for g in snap["groups"] if g.get("id") == gid]) == 1
        assert len([t for t in snap["tabs"] if t.get("group_id") == gid]) == 2

        wait_message_since(
            tui, create_baseline,
            lambda m: m["payload"].get("type") == "tab_group_created"
            and m["payload"].get("group", {}).get("id") == gid,
            "tab_group_created",
        )
        wait_message_since(
            tui, create_baseline,
            lambda m: m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
            and m["payload"].get("group", {}).get("title") == "Work"
            and m["payload"].get("group", {}).get("color") == "purple",
            "final create metadata update",
        )
        create_msgs = messages_since(tui, create_baseline)
        created_indices = [
            i for i, m in enumerate(create_msgs)
            if m["payload"].get("type") == "tab_group_created"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        membership_indices = [
            i for i, m in enumerate(create_msgs)
            if m["payload"].get("type") == "tab_updated"
            and m["payload"].get("tab", {}).get("group_id") == gid
        ]
        assert created_indices and membership_indices
        assert created_indices[0] < min(membership_indices), "expected Gecko group_created before membership updates"
        create_updates = [
            m for m in create_msgs
            if m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        assert len(create_updates) >= 2, "expected Gecko intermediate create metadata updates"
        print(f"{expected_family} native groups: create/event ordering/intermediate updates verified")

        # Add existing and new tabs.
        rid += 1
        add_resp = send_command(tui, rid, {"type": "add_tabs_to_group", "group_id": gid, "tab_ids": [gamma["id"]]})
        assert add_resp["payload"]["ok"] is True, add_resp
        poller.wait(lambda s: tab_by_id(s, gamma["id"]).get("group_id") == gid, "Gamma added")
        session.add_tab("Firefox Group Delta")
        delta = wait_tab(poller, "Firefox Group Delta", "Delta")
        rid += 1
        add_new_resp = send_command(tui, rid, {"type": "add_tabs_to_group", "group_id": gid, "tab_ids": [delta["id"]]})
        assert add_new_resp["payload"]["ok"] is True, add_new_resp
        poller.wait(lambda s: tab_by_id(s, delta["id"]).get("group_id") == gid, "Delta added")
        print(f"{expected_family} native groups: add existing and new tabs verified")

        # Independent metadata updates with preservation and Gecko intermediate states.
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "title": "Renamed"})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("title") == "Renamed",
            "title update",
        )
        group = group_by_id(snap, gid)
        assert group["color"] == "purple" and group["collapsed"] is False, group
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "color": "orange"})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("color") == "orange", "color update")
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "collapsed": True})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("collapsed") is True, "collapse")
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "collapsed": False})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("collapsed") is False, "expand")

        multi_baseline = msg_index(tui)
        rid += 1
        resp = send_command(tui, rid, {
            "type": "update_tab_group",
            "group_id": gid,
            "title": "Final Title",
            "color": "red",
            "collapsed": True,
        })
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid)
            and group_by_id(s, gid).get("title") == "Final Title"
            and group_by_id(s, gid).get("color") == "red"
            and group_by_id(s, gid).get("collapsed") is True,
            "multi-field Gecko update convergence",
        )
        wait_message_since(
            tui, multi_baseline,
            lambda m: m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
            and m["payload"].get("group", {}).get("title") == "Final Title"
            and m["payload"].get("group", {}).get("color") == "red"
            and m["payload"].get("group", {}).get("collapsed") is True,
            "final multi-field update event",
        )
        multi_updates = [
            m for m in messages_since(tui, multi_baseline)
            if m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        assert len(multi_updates) >= 2, multi_updates
        # Same-value update is deduplicated by the adapter.
        dup_baseline = msg_index(tui)
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "title": "Final Title"})
        assert resp["payload"]["ok"] is True, resp
        time.sleep(0.7)
        duplicate_updates = [
            m for m in messages_since(tui, dup_baseline)
            if m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        assert duplicate_updates == [], duplicate_updates
        print(f"{expected_family} native groups: metadata updates/intermediate convergence/duplicate suppression verified")

        # Remove selected tabs from group.
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tabs_from_group", "tab_ids": [delta["id"]]})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(lambda s: tab_by_id(s, delta["id"]).get("group_id") is None, "Delta ungrouped")
        assert group_by_id(snap, gid) is not None
        assert tab_by_id(snap, alpha["id"]).get("group_id") == gid
        assert tab_by_id(snap, beta["id"]).get("group_id") == gid
        assert tab_by_id(snap, gamma["id"]).get("group_id") == gid
        print(f"{expected_family} native groups: remove selected tabs verified")

        # Remove group; tabs stay open and ungrouped.
        member_ids = [alpha["id"], beta["id"], gamma["id"]]
        remove_baseline = msg_index(tui)
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tab_group", "group_id": gid})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid) is None
            and all(tab_by_id(s, tid) is not None and tab_by_id(s, tid).get("group_id") is None for tid in member_ids),
            "group removed keeping tabs open",
        )
        wait_message_since(
            tui, remove_baseline,
            lambda m: m["payload"].get("type") == "tab_group_removed"
            and m["payload"].get("group_id") == gid,
            "tab_group_removed",
        )
        print(f"{expected_family} native groups: remove group keeps tabs open verified")

        # Cross-window rejection: move one tab to a new window via the adapter.
        session.add_tab("Firefox Cross Window")
        cross_tab = wait_tab(poller, "Firefox Cross Window", "Cross Window tab")
        if expected_family == "zen":
            # Zen can mirror workspace tabs when windows change; wait for a new
            # window ID rather than assuming a single new tab appears.
            pass
        rid += 1
        resp = send_command(tui, rid, {"type": "move_tab_to_new_window", "tab_id": cross_tab["id"]})
        if resp["payload"]["ok"] is False:
            raise AssertionError(f"move_tab_to_new_window failed: {resp}")
        cross_tab = poller.wait(
            lambda s: next(
                (t for t in s["tabs"] if t.get("id") == cross_tab["id"] and t.get("window_id") != window1),
                None,
            ),
            "new window for cross-window tab",
        )
        window2 = cross_tab["window_id"]
        assert window2 != window1

        rid += 1
        resp = send_command(tui, rid, {
            "type": "create_tab_group", "tab_ids": [delta["id"], cross_tab["id"]],
        })
        assert resp["payload"]["ok"] is False, resp
        assert resp["error"]["code"] == "command_failed" and "cross-window" in resp["error"]["message"], resp
        snap = poller.wait(lambda s: True, "after rejected cross-window create")
        assert tab_by_id(snap, delta["id"]).get("window_id") == window1
        assert tab_by_id(snap, delta["id"]).get("group_id") is None
        assert tab_by_id(snap, cross_tab["id"]).get("window_id") == window2
        assert tab_by_id(snap, cross_tab["id"]).get("group_id") is None
        assert group_by_id(snap, gid) is None

        rid += 1
        resp = send_command(tui, rid, {"type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]]})
        assert resp["payload"]["ok"] is True, resp
        gid2 = resp["payload"]["tab_group_id"]
        poller.wait(
            lambda s: group_by_id(s, gid2)
            and group_by_id(s, gid2).get("window_id") == window1
            and tab_by_id(s, alpha["id"]).get("group_id") == gid2,
            "second group created in window1",
        )
        rid += 1
        resp = send_command(tui, rid, {
            "type": "add_tabs_to_group", "group_id": gid2, "tab_ids": [cross_tab["id"]],
        })
        assert resp["payload"]["ok"] is False, resp
        assert resp["error"]["code"] == "command_failed" and "cross-window" in resp["error"]["message"], resp
        assert resp["error"].get("group_id") == gid2, resp
        assert resp["error"].get("tab_id") == cross_tab["id"], resp
        snap = poller.wait(lambda s: True, "after rejected cross-window add")
        assert tab_by_id(snap, cross_tab["id"]).get("window_id") == window2
        assert tab_by_id(snap, cross_tab["id"]).get("group_id") is None
        assert tab_by_id(snap, alpha["id"]).get("group_id") == gid2
        print(f"{expected_family} native groups: cross-window create/add rejection verified")

        # Stale group/tab IDs.
        fake_group = f"{browser_id}:grp:999999999"
        fake_tab = f"{browser_id}:tab:999999999"
        for payload in (
            {"type": "update_tab_group", "group_id": fake_group, "title": "Nope"},
            {"type": "remove_tab_group", "group_id": fake_group},
            {"type": "add_tabs_to_group", "group_id": fake_group, "tab_ids": [gamma["id"]]},
        ):
            rid += 1
            resp = send_command(tui, rid, payload)
            assert resp["payload"]["ok"] is False, resp
            assert resp["error"]["code"] == "stale_group_id", resp
            assert resp["error"].get("group_id") == fake_group, resp
        for payload in (
            {"type": "create_tab_group", "tab_ids": [fake_tab]},
            {"type": "remove_tabs_from_group", "tab_ids": [fake_tab]},
            {"type": "add_tabs_to_group", "group_id": gid2, "tab_ids": [fake_tab]},
        ):
            rid += 1
            resp = send_command(tui, rid, payload)
            assert resp["payload"]["ok"] is False, resp
            assert resp["error"]["code"] == "stale_tab_id", resp
            assert resp["error"].get("tab_id") == fake_tab, resp
        print(f"{expected_family} native groups: stale group/tab errors verified")

        # Close a member then remove the group.
        rid += 1
        resp = send_command(tui, rid, {"type": "close_tab", "tab_id": beta["id"]})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(lambda s: tab_by_id(s, beta["id"]) is None, "Beta closed")
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tab_group", "group_id": gid2})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid2) is None and tab_by_id(s, alpha["id"]).get("group_id") is None,
            "group removed after member closure",
        )
        assert tab_by_id(snap, alpha["id"]) is not None
        print(f"{expected_family} native groups: member closure before remove verified")

        # Disconnect/reconnect with active group metadata.
        rid += 1
        resp = send_command(tui, rid, {"type": "create_tab_group", "tab_ids": [alpha["id"], gamma["id"]], "title": "Reconnect"})
        assert resp["payload"]["ok"] is True, resp
        gid3 = resp["payload"]["tab_group_id"]
        poller.wait(
            lambda s: group_by_id(s, gid3) and group_by_id(s, gid3).get("title") == "Reconnect",
            "reconnect group created",
        )
        with tui.lock:
            old_connections = tui.connection_count
            old_snapshots = sum(1 for m in tui.messages if m.get("payload", {}).get("type") == "tab_snapshot")
        tui.drop_connections()
        tui.wait_for(lambda _msgs: tui.connection_count > old_connections, timeout=15.0, label="reconnected connection")
        tui.wait_for(
            lambda msgs: sum(1 for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot") > old_snapshots,
            timeout=15.0,
            label="reconnect snapshot",
        )
        reconnect_snap = poller.wait(
            lambda s: group_by_id(s, gid3)
            and group_by_id(s, gid3).get("title") == "Reconnect"
            and tab_by_id(s, alpha["id"]).get("group_id") == gid3
            and tab_by_id(s, gamma["id"]).get("group_id") == gid3,
            "reconnect snapshot has group",
        )
        assert group_by_id(reconnect_snap, gid3)["browser_id"] == browser_id
        print(f"{expected_family} native groups: disconnect/reconnect verified")
        if expected_family == "zen":
            baseline = msg_index(tui)
            before = poller.wait(lambda s: True, "before zen workspace window")
            windows_before = {t.get("window_id") for t in before.get("tabs", [])}
            session.mn.command("WebDriver:ExecuteScript", {"script": "OpenBrowserWindow(); return true;", "args": []})
            mirrored = poller.wait(
                lambda s: (
                    len({t.get("window_id") for t in s.get("tabs", [])} - windows_before) > 0
                    and any(t.get("window_id") not in windows_before and t.get("group_id") == gid3 for t in s.get("tabs", []))
                ),
                "zen mirrored workspace tabs",
                timeout=20.0,
            )
            new_windows = {t.get("window_id") for t in mirrored.get("tabs", [])} - windows_before
            mirrored_tabs = [t for t in mirrored.get("tabs", []) if t.get("window_id") in new_windows and t.get("group_id") == gid3]
            assert mirrored_tabs, "expected Zen window sync to mirror grouped tabs into the new window"
            group_records = [g for g in mirrored.get("groups", []) if g.get("id") == gid3]
            assert any(g.get("window_id") in new_windows for g in group_records), "expected mirrored group metadata in new Zen window"
            assert any(g.get("window_id") not in new_windows for g in group_records), "expected original group metadata to remain"
            time.sleep(0.5)
            bad = [
                m for m in messages_since(tui, baseline)
                if m.get("payload", {}).get("type") == "tab_updated"
                and str(m.get("payload", {}).get("tab", {}).get("id", "")).endswith(":tab:-1")
            ]
            assert bad == [], bad[:3]
            print("zen native groups: workspace mirroring reproduced (same scoped group id appears in multiple windows under default window-sync; documented BUG-056 limitation; invalid tab:-1 updates suppressed)")
        session.quit()
        session = None
    except Exception:
        if session is not None:
            try:
                session.quit()
            except Exception:
                pass
            session = None
        raise
    finally:
        if session is not None:
            session.quit()


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    if which == "firefox":
        browser = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
    elif which == "zen":
        browser = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"
    else:
        print("usage: native_group_gecko_smoke.py [firefox|zen]", file=sys.stderr)
        return 2
    if not os.path.isfile(base.HOST_BIN) or not os.access(base.HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {base.HOST_BIN}", file=sys.stderr)
        return 2
    if not os.path.isfile(browser):
        print(f"error: browser binary not found: {browser}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix=f"bt-{which}-groups-")
    try:
        run_with_permission(root, browser, which)
        if os.environ.get("BLOODYTABS_SKIP_NOPERM_GROUP_SMOKE") != "1":
            run_without_permission(root, browser, which, which)
        print(f"{which} native group integration smoke: ok")
        return 0
    except Exception:
        for name in os.listdir(root):
            if name.endswith(".log"):
                path = os.path.join(root, name)
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        print(f"--- {name} tail ---", file=sys.stderr)
                        print(f.read()[-2500:], file=sys.stderr)
                except OSError:
                    pass
        raise
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
