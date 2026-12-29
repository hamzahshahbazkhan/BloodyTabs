#!/usr/bin/env python3
"""Real Chromium native tab group integration smoke test.

Exercises the Chromium MV3 adapter against a real headless Chromium instance:
capability detection (with and without the tabGroups permission), group
snapshots, Chromium event ordering, all five group commands, metadata updates,
cross-window rejection, stale IDs, tab closure, disconnect/reconnect, and
multiple-profile isolation.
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
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import chromium_adapter_smoke as base  # noqa: E402

EXTENSION_ID = base.EXTENSION_ID
CHROMIUM_BIN = base.CHROMIUM_BIN


def http_json(port, path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.read()


def wait_debug_port(port, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        try:
            http_json(port, "/json/version")
            return
        except Exception:
            time.sleep(0.1)
    raise AssertionError(f"Chromium debugging port {port} did not become ready")


class BrowserSession:
    def __init__(self, root, name, extension_dir, headless=True):
        self.root = root
        self.name = name
        self.extension_dir = extension_dir
        self.headless = headless
        self.profile = os.path.join(root, f"profile-{name}")
        self.port = None
        self.proc = None
        self.tui = None
        self.log = None
        self.log_path = os.path.join(root, f"chromium-{name}.log")

    def start(self):
        os.makedirs(os.path.join(self.profile, "NativeMessagingHosts"), exist_ok=True)
        manifest = {
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs native group smoke host",
            "path": os.path.abspath(base.HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
        }
        with open(os.path.join(self.profile, "NativeMessagingHosts", "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f)
        sock_path = os.path.join(self.root, f"bridge-{self.name}.sock")
        self.port = base.free_port()
        self.tui = base.FakeTui(sock_path)
        env = os.environ.copy()
        env["BLOODYTABS_SOCKET"] = sock_path
        self.log = open(self.log_path, "w", encoding="utf-8")
        cmd = [
            CHROMIUM_BIN,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={self.profile}",
            f"--disable-extensions-except={self.extension_dir}",
            f"--load-extension={self.extension_dir}",
            f"--remote-debugging-port={self.port}",
            "--remote-allow-origins=*",
            "about:blank",
        ]
        self.proc = subprocess.Popen(
            cmd, env=env, stdout=self.log, stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        connected = self.tui.wait_for(
            lambda msgs, _: next((m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"), None),
            timeout=15.0,
            label=f"{self.name} browser_connected",
        )
        self.tui.wait_for(
            lambda msgs, _: next((m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"), None),
            timeout=15.0,
            label=f"{self.name} initial tab_snapshot",
        )
        wait_debug_port(self.port)
        return connected["payload"]

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self.tui is not None:
            self.tui.close()
        if self.log is not None:
            self.log.close()

    def new_tab(self, title):
        url = "data:text/html,<title>" + urllib.parse.quote(title) + "</title>" + title
        http_json(self.port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")


def msg_index(tui):
    with tui.lock:
        return len(tui.messages)


def messages_since(tui, index):
    with tui.lock:
        return list(tui.messages[index:])


def wait_message_since(tui, index, predicate, label, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        with tui.lock:
            found = next((m for m in tui.messages[index:] if predicate(m)), None)
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {label}")


def send_command(tui, request_id, payload, timeout=10.0):
    tui.send({"version": 1, "request_id": request_id, "payload": payload})
    return tui.wait_for(
        lambda msgs, _: next(
            (m for m in msgs if m.get("request_id") == request_id and m.get("payload", {}).get("type") == "command_response"),
            None,
        ),
        timeout=timeout,
        label=f"command response {payload.get('type')}",
    )


def request_snapshot(tui, request_id, timeout=10.0):
    tui.send({"version": 1, "request_id": request_id, "payload": {"type": "request_snapshot"}})
    msg = tui.wait_for(
        lambda msgs, _: next(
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

    def wait(self, predicate, label, timeout=12.0):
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
    assert "tabGroups" not in manifest["permissions"]
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    return target


def run_without_permission(root):
    ext_dir = make_without_permission_extension(root)
    session = BrowserSession(root, "noperm", ext_dir)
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
        poller = SnapshotPoller(tui)
        initial = poller.wait(lambda s: True, "initial snapshot")
        assert "groups" not in initial, initial
        session.new_tab("NoPerm Alpha")
        session.new_tab("NoPerm Beta")
        alpha = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "NoPerm Alpha" and t.get("loading") is False), None),
            "NoPerm Alpha",
        )
        beta = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "NoPerm Beta" and t.get("loading") is False), None),
            "NoPerm Beta",
        )
        rid = 300
        # Metadata options are rejected explicitly without calling browser metadata APIs.
        rid += 1
        resp = send_command(tui, rid, {
            "type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]], "title": "Blocked",
        })
        assert resp["payload"]["ok"] is False and resp["error"]["code"] == "unsupported_capability", resp
        rid += 1
        resp = send_command(tui, rid, {
            "type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]],
        })
        assert resp["payload"]["ok"] is True and resp["payload"].get("tab_group_id"), resp
        gid = resp["payload"]["tab_group_id"]
        assert gid.startswith(browser_id + ":grp:"), gid
        snap = poller.wait(
            lambda s: tab_by_id(s, alpha["id"]) and tab_by_id(s, alpha["id"]).get("group_id") == gid
            and tab_by_id(s, beta["id"]) and tab_by_id(s, beta["id"]).get("group_id") == gid
            and "groups" not in s,
            "membership without metadata",
        )
        assert "groups" not in snap
        session.new_tab("NoPerm Gamma")
        gamma = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "NoPerm Gamma" and t.get("loading") is False), None),
            "NoPerm Gamma",
        )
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
        print("chromium native groups without tabGroups permission: ok")
    finally:
        session.stop()


def run_with_permission(root):
    session = BrowserSession(root, "main", base.EXTENSION_DIR)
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

        session.new_tab("Chrome Group Alpha")
        session.new_tab("Chrome Group Beta")
        session.new_tab("Chrome Group Gamma")
        alpha = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "Chrome Group Alpha" and t.get("loading") is False), None),
            "Alpha",
        )
        beta = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "Chrome Group Beta" and t.get("loading") is False), None),
            "Beta",
        )
        gamma = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "Chrome Group Gamma" and t.get("loading") is False), None),
            "Gamma",
        )
        window1 = alpha["window_id"]
        assert beta["window_id"] == window1 and gamma["window_id"] == window1

        rid = 400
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
            and tab_by_id(s, alpha["id"]).get("group_id") == gid
            and tab_by_id(s, beta["id"]).get("group_id") == gid,
            "created Chromium group",
        )
        group = group_by_id(snap, gid)
        assert group["browser_id"] == browser_id and group["window_id"] == window1
        assert group["collapsed"] is False
        assert set(group.keys()) == {"id", "browser_id", "window_id", "title", "color", "collapsed"}
        assert len([g for g in snap["groups"] if g.get("id") == gid]) == 1
        assert len([t for t in snap["tabs"] if t.get("group_id") == gid]) == 2

        # Chromium observed ordering: membership tab_updated events before the
        # tab_group_created metadata event, followed by a final group update.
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
            "final tab_group_updated",
        )
        create_msgs = messages_since(tui, create_baseline)
        membership_indices = [
            i for i, m in enumerate(create_msgs)
            if m["payload"].get("type") == "tab_updated"
            and m["payload"].get("tab", {}).get("group_id") == gid
        ]
        created_indices = [
            i for i, m in enumerate(create_msgs)
            if m["payload"].get("type") == "tab_group_created"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        assert membership_indices and created_indices
        assert min(membership_indices) < created_indices[0], "expected Chromium membership updates before group_created"
        print("chromium native groups: create/event ordering/snapshot verified")

        # Add an existing tab and then a newly created tab.
        rid += 1
        add_resp = send_command(tui, rid, {"type": "add_tabs_to_group", "group_id": gid, "tab_ids": [gamma["id"]]})
        assert add_resp["payload"]["ok"] is True, add_resp
        poller.wait(lambda s: tab_by_id(s, gamma["id"]).get("group_id") == gid, "Gamma added")
        wait_message_since(
            tui, create_baseline,
            lambda m: m["payload"].get("type") == "tab_updated"
            and m["payload"].get("tab", {}).get("id") == gamma["id"]
            and m["payload"].get("tab", {}).get("group_id") == gid,
            "Gamma membership event",
        )
        session.new_tab("Chrome Group Delta")
        delta = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "Chrome Group Delta" and t.get("loading") is False), None),
            "Delta",
        )
        rid += 1
        add_new_resp = send_command(tui, rid, {"type": "add_tabs_to_group", "group_id": gid, "tab_ids": [delta["id"]]})
        assert add_new_resp["payload"]["ok"] is True, add_new_resp
        poller.wait(lambda s: tab_by_id(s, delta["id"]).get("group_id") == gid, "Delta added")
        print("chromium native groups: add existing and new tabs verified")

        # Update title, color, collapse, expand independently; preserve unrelated fields.
        update_baseline = msg_index(tui)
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
        snap = poller.wait(
            lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("color") == "orange",
            "color update",
        )
        group = group_by_id(snap, gid)
        assert group["title"] == "Renamed" and group["collapsed"] is False, group
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "collapsed": True})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(
            lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("collapsed") is True,
            "collapse",
        )
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "collapsed": False})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(
            lambda s: group_by_id(s, gid) and group_by_id(s, gid).get("collapsed") is False,
            "expand",
        )
        # Same-value update should not produce a duplicate group event.
        wait_message_since(
            tui, update_baseline,
            lambda m: m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
            and m["payload"].get("group", {}).get("color") == "orange",
            "color update event",
        )
        dup_baseline = msg_index(tui)
        rid += 1
        resp = send_command(tui, rid, {"type": "update_tab_group", "group_id": gid, "title": "Renamed"})
        assert resp["payload"]["ok"] is True, resp
        time.sleep(0.6)
        duplicate_updates = [
            m for m in messages_since(tui, dup_baseline)
            if m["payload"].get("type") == "tab_group_updated"
            and m["payload"].get("group", {}).get("id") == gid
        ]
        assert duplicate_updates == [], duplicate_updates
        print("chromium native groups: title/color/collapse/expand metadata updates verified")

        # Remove selected tabs from the group; the group and other members remain.
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tabs_from_group", "tab_ids": [delta["id"]]})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(lambda s: tab_by_id(s, delta["id"]).get("group_id") is None, "Delta ungrouped")
        assert group_by_id(snap, gid) is not None
        assert tab_by_id(snap, alpha["id"]).get("group_id") == gid
        assert tab_by_id(snap, beta["id"]).get("group_id") == gid
        assert tab_by_id(snap, gamma["id"]).get("group_id") == gid
        print("chromium native groups: remove selected tabs verified")

        # Remove the group; all remaining member tabs stay open and ungrouped.
        member_ids = [alpha["id"], beta["id"], gamma["id"]]
        remove_baseline = msg_index(tui)
        rid += 1
        resp = send_command(tui, rid, {"type": "remove_tab_group", "group_id": gid})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: group_by_id(s, gid) is None
            and all(tab_by_id(s, tid) is not None and tab_by_id(s, tid).get("group_id") is None for tid in member_ids),
            "group removed with open tabs",
        )
        for tid in member_ids:
            assert tab_by_id(snap, tid) is not None
        wait_message_since(
            tui, remove_baseline,
            lambda m: m["payload"].get("type") == "tab_group_removed"
            and m["payload"].get("group_id") == gid,
            "tab_group_removed",
        )
        print("chromium native groups: remove group keeps tabs open verified")

        # Cross-window create rejection: create a second real window with a tab.
        version = json.loads(http_json(session.port, "/json/version"))
        cdp = base.CDPClient(version["webSocketDebuggerUrl"])
        created_window = cdp.call(
            "Target.createTarget",
            {"url": "data:text/html,<title>Chrome Group Window2</title>", "newWindow": True},
        )
        assert created_window.get("targetId")
        window2_tab = poller.wait(
            lambda s: next((t for t in s["tabs"] if t.get("title") == "Chrome Group Window2" and t.get("loading") is False), None),
            "second window tab",
        )
        window2 = window2_tab["window_id"]
        assert window2 != window1, (window1, window2)

        # Pick one ungrouped tab in window1 and the window2 tab for a cross-window create.
        rid += 1
        resp = send_command(tui, rid, {
            "type": "create_tab_group", "tab_ids": [delta["id"], window2_tab["id"]],
        })
        assert resp["payload"]["ok"] is False, resp
        assert resp["error"]["code"] == "command_failed" and "cross-window" in resp["error"]["message"], resp
        snap = poller.wait(lambda s: True, "after rejected cross-window create")
        assert group_by_id(snap, gid) is None
        assert tab_by_id(snap, delta["id"]).get("window_id") == window1
        assert tab_by_id(snap, delta["id"]).get("group_id") is None
        assert tab_by_id(snap, window2_tab["id"]).get("window_id") == window2
        assert tab_by_id(snap, window2_tab["id"]).get("group_id") is None

        # Create a same-window group, then reject cross-window add.
        rid += 1
        resp = send_command(tui, rid, {"type": "create_tab_group", "tab_ids": [alpha["id"], beta["id"]]})
        assert resp["payload"]["ok"] is True, resp
        gid2 = resp["payload"]["tab_group_id"]
        poller.wait(
            lambda s: group_by_id(s, gid2)
            and group_by_id(s, gid2).get("window_id") == window1
            and tab_by_id(s, alpha["id"]).get("group_id") == gid2,
            "second group created in original window",
        )
        rid += 1
        resp = send_command(tui, rid, {
            "type": "add_tabs_to_group", "group_id": gid2, "tab_ids": [window2_tab["id"]],
        })
        assert resp["payload"]["ok"] is False, resp
        assert resp["error"]["code"] == "command_failed" and "cross-window" in resp["error"]["message"], resp
        assert resp["error"].get("group_id") == gid2, resp
        snap = poller.wait(lambda s: True, "after rejected cross-window add")
        assert tab_by_id(snap, window2_tab["id"]).get("window_id") == window2
        assert tab_by_id(snap, window2_tab["id"]).get("group_id") is None
        assert tab_by_id(snap, alpha["id"]).get("group_id") == gid2
        cdp.close()
        print("chromium native groups: cross-window create/add rejection verified")

        # Stale group and tab IDs carry structured context.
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
        print("chromium native groups: stale group/tab errors verified")

        # Close one member, then remove the group; remaining members stay open.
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
        # Remaining member/other tabs still open; group gone.
        assert group_by_id(snap, gid2) is None
        print("chromium native groups: member closure before remove verified")

        # Disconnect/reconnect resyncs active group metadata and membership.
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
        tui.wait_for(lambda _msgs, count: count > old_connections, timeout=12.0, label="reconnected connection")
        tui.wait_for(
            lambda msgs, _: sum(1 for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot") > old_snapshots,
            timeout=12.0,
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
        print("chromium native groups: disconnect/reconnect verified")
    finally:
        session.stop()


def run_multi_profile(root):
    ext_a = BrowserSession(root, "profileA", base.EXTENSION_DIR)
    ext_b = BrowserSession(root, "profileB", base.EXTENSION_DIR)
    try:
        conn_a = ext_a.start()
        conn_b = ext_b.start()
        assert conn_a["browser_id"] != conn_b["browser_id"]
        assert conn_a["browser_id"].startswith("chromium-")
        assert conn_b["browser_id"].startswith("chromium-")
        poller_a = SnapshotPoller(ext_a.tui, start=2000)
        poller_b = SnapshotPoller(ext_b.tui, start=3000)
        ext_a.new_tab("Profile A One")
        ext_a.new_tab("Profile A Two")
        ext_b.new_tab("Profile B One")
        ext_b.new_tab("Profile B Two")
        a1 = poller_a.wait(lambda s: next((t for t in s["tabs"] if t.get("title") == "Profile A One" and t.get("loading") is False), None), "A1")
        a2 = poller_a.wait(lambda s: next((t for t in s["tabs"] if t.get("title") == "Profile A Two" and t.get("loading") is False), None), "A2")
        b1 = poller_b.wait(lambda s: next((t for t in s["tabs"] if t.get("title") == "Profile B One" and t.get("loading") is False), None), "B1")
        b2 = poller_b.wait(lambda s: next((t for t in s["tabs"] if t.get("title") == "Profile B Two" and t.get("loading") is False), None), "B2")
        rid_a = 2100
        rid_b = 3100
        rid_a += 1
        resp_a = send_command(ext_a.tui, rid_a, {"type": "create_tab_group", "tab_ids": [a1["id"], a2["id"]], "title": "Group A"})
        assert resp_a["payload"]["ok"] is True, resp_a
        rid_b += 1
        resp_b = send_command(ext_b.tui, rid_b, {"type": "create_tab_group", "tab_ids": [b1["id"], b2["id"]], "title": "Group B"})
        assert resp_b["payload"]["ok"] is True, resp_b
        gid_a = resp_a["payload"]["tab_group_id"]
        gid_b = resp_b["payload"]["tab_group_id"]
        assert gid_a.startswith(conn_a["browser_id"] + ":grp:")
        assert gid_b.startswith(conn_b["browser_id"] + ":grp:")
        assert gid_a != gid_b
        raw_a = gid_a.split(":grp:", 1)[1]
        raw_b = gid_b.split(":grp:", 1)[1]
        snap_a = poller_a.wait(lambda s: group_by_id(s, gid_a) and group_by_id(s, gid_a).get("title") == "Group A", "group A")
        snap_b = poller_b.wait(lambda s: group_by_id(s, gid_b) and group_by_id(s, gid_b).get("title") == "Group B", "group B")
        assert all(g["browser_id"] == conn_a["browser_id"] for g in snap_a.get("groups", []))
        assert all(g["browser_id"] == conn_b["browser_id"] for g in snap_b.get("groups", []))
        assert all(g["id"] != gid_b for g in snap_a.get("groups", []))
        assert all(g["id"] != gid_a for g in snap_b.get("groups", []))
        assert tab_by_id(snap_a, a1["id"]).get("group_id") == gid_a
        assert tab_by_id(snap_b, b1["id"]).get("group_id") == gid_b
        print(f"chromium native groups: multi-profile isolation verified (raw ids {raw_a} != {raw_b}; browser-scoped IDs prevent collisions)")
    finally:
        ext_a.stop()
        ext_b.stop()


def main():
    if not os.path.isfile(base.HOST_BIN) or not os.access(base.HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {base.HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-chrome-groups-")
    try:
        run_with_permission(root)
        run_without_permission(root)
        if os.environ.get("BLOODYTABS_SKIP_MULTI_GROUP_SMOKE") != "1":
            run_multi_profile(root)
        print("Chromium native group integration smoke: ok")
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
