#!/usr/bin/env python3
"""Real Zen Browser workspace snapshot and inactive-operation smoke test.

Uses a temporary Zen profile/HOME, temporary extension install, the real
shared Firefox/Zen adapter and real bloodytabs-host against a fake TUI socket.
Verifies the M15 fixes: known inactive-workspace tabs are retained in snapshots,
genuine closures/events still remove them, inactive-workspace workspace/group
mutations are rejected honestly, inactive group removal uses verified members,
and a browser restart gets a new session-scoped browser_id.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gecko_adapter_smoke as base

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOST_BIN = os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "firefox")
EXTENSION_ID = "bloodytabs@bloodytabs.dev"
ZEN_BIN = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"


def chrome(mn, script):
    result = mn.command("WebDriver:ExecuteScript", {"script": script, "args": []})
    if isinstance(result, dict) and "value" in result:
        return result["value"]
    return result


def msg_mark(tui):
    with tui.lock:
        return len(tui.messages)


def messages_since(tui, mark):
    with tui.lock:
        return list(tui.messages[mark:])


class Runner:
    def __init__(self, root, browser_bin):
        self.root = root
        self.browser_bin = browser_bin
        self.home = os.path.join(root, "home")
        self.profile = os.path.join(root, "profile")
        os.makedirs(self.home)
        os.makedirs(self.profile)
        self.sock_path = os.path.join(root, "bridge.sock")
        self.tui = base.FakeTui(self.sock_path)
        self.proc = None
        self.sock = None
        self.mn = None
        self.log = None
        self.rid = 900
        manifest_dir = os.path.join(self.home, ".mozilla", "native-messaging-hosts")
        os.makedirs(manifest_dir)
        with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs Zen workspace smoke host",
                "path": os.path.abspath(HOST_BIN),
                "type": "stdio",
                "allowed_extensions": [EXTENSION_ID],
            }, f)

    def launch(self, startup_page=0, session_restore=False, browser_connected_count=1):
        port = base.free_port()
        prefs = (
            f'user_pref("marionette.port", {port});\n'
            f'user_pref("browser.startup.page", {startup_page});\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
            'user_pref("toolkit.telemetry.enabled", false);\n'
            'user_pref("extensions.autoDisableScopes", 0);\n'
            'user_pref("xpinstall.signatures.required", false);\n'
        )
        if session_restore:
            prefs += (
                'user_pref("browser.sessionstore.resume_from_crash", true);\n'
                'user_pref("browser.sessionstore.max_resumed_crashes", 10);\n'
                'user_pref("browser.sessionstore.restore_on_demand", false);\n'
                'user_pref("browser.tabs.warnOnClose", false);\n'
            )
        with open(os.path.join(self.profile, "user.js"), "w", encoding="utf-8") as f:
            f.write(prefs)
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
        self.log = open(os.path.join(self.root, f"browser-{browser_connected_count}.log"), "wb")
        self.proc = subprocess.Popen(
            [self.browser_bin, "--headless", "--no-remote", "--profile", self.profile, "--marionette"],
            env=env, stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        self.sock = base.connect_marionette(port, self.proc)
        self.mn = base.Marionette(self.sock)
        greeting = self.mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        self.mn.command("WebDriver:NewSession", {"capabilities": {}})
        self.mn.command("Marionette:SetContext", {"value": "chrome"})
        self.mn.command("Addon:Install", {"path": EXTENSION_DIR, "temporary": True})
        connected = self.tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"),
                None,
            ) if sum(1 for m in msgs if m.get("payload", {}).get("type") == "browser_connected") >= browser_connected_count else None,
            label="browser_connected",
        )
        payload = connected["payload"]
        assert payload.get("browser_family") == "zen", payload
        assert payload.get("browser_id", "").startswith("zen-"), payload
        return payload

    def quit(self):
        if self.mn is not None:
            try:
                self.mn.command("Marionette:Quit", {"flags": []})
            except Exception:
                pass
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        if self.proc is not None:
            try:
                if self.proc.poll() is None:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                    self.proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self.log is not None:
            try:
                self.log.close()
            except OSError:
                pass
        self.mn = None
        self.sock = None
        self.proc = None

    def command(self, payload, timeout=12.0):
        self.rid += 1
        rid = self.rid
        self.tui.send({"version": 1, "request_id": rid, "payload": payload})
        msg = self.tui.wait_for(
            lambda msgs: next(
                (m for m in msgs if m.get("request_id") == rid
                 and m.get("payload", {}).get("type") in ("command_response", "error")),
                None,
            ),
            timeout=timeout,
            label=f"response {payload.get('type')}",
        )
        return msg

    def snapshot(self, predicate=None, label="snapshot", timeout=12.0):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            self.rid += 1
            rid = self.rid
            self.tui.send({"version": 1, "request_id": rid, "payload": {"type": "request_snapshot"}})
            msg = self.tui.wait_for(
                lambda msgs: next(
                    (m for m in msgs if m.get("request_id") == rid
                     and m.get("payload", {}).get("type") == "tab_snapshot"),
                    None,
                ),
                timeout=max(1.0, end - time.time()),
                label=label,
            )
            last = msg["payload"]
            if predicate is None or predicate(last):
                return last
            time.sleep(0.15)
        raise AssertionError(f"snapshot predicate not met for {label}: {json.dumps(last)}")

    def close(self):
        self.quit()
        self.tui.close()


def tab_by_title(snapshot, title):
    return next((t for t in snapshot.get("tabs", []) if t.get("title") == title), None)


def group_by_id(snapshot, group_id):
    return next((g for g in snapshot.get("groups", []) if g.get("id") == group_id), None)


def run(root):
    if not os.path.isfile(ZEN_BIN):
        raise AssertionError(f"missing Zen executable: {ZEN_BIN}")
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        raise AssertionError(f"missing host executable: {HOST_BIN}")
    runner = Runner(root, ZEN_BIN)
    try:
        connected = runner.launch()
        first_browser_id = connected["browser_id"]
        mn = runner.mn

        # Initial workspace already has one tab; create workspace 2 and tabs in it.
        chrome(mn, """
          const s = Services.scriptSecurityManager.getSystemPrincipal();
          gBrowser.addTab('data:text/html,<title>WS1-A</title>WS1-A', { triggeringPrincipal: s });
          return true;
        """)
        ws1 = chrome(mn, """
          return (async()=>{
            await gZenWorkspaces.promiseInitialized;
            return gZenWorkspaces.getWorkspaces()[0];
          })()
        """)
        runner.snapshot(lambda s: tab_by_title(s, "WS1-A") is not None, "WS1-A tab")
        ws2 = chrome(mn, """
          return (async()=>{
            const w = await gZenWorkspaces.createAndSaveWorkspace('M15 Workspace', undefined, false);
            await new Promise(r=>setTimeout(r,400));
            if (gZenWorkspaces.activeWorkspace !== w.uuid) {
              await gZenWorkspaces.changeWorkspaceWithID(w.uuid);
              await new Promise(r=>setTimeout(r,350));
            }
            return w;
          })()
        """)
        chrome(mn, """
          const s = Services.scriptSecurityManager.getSystemPrincipal();
          gBrowser.addTab('data:text/html,<title>WS2-A</title>WS2-A', { triggeringPrincipal: s });
          gBrowser.addTab('data:text/html,<title>WS2-B</title>WS2-B', { triggeringPrincipal: s });
          return true;
        """)
        snap = runner.snapshot(
            lambda s: tab_by_title(s, "WS2-A") is not None and tab_by_title(s, "WS2-B") is not None,
            "WS2 tabs",
        )
        ws2_a = tab_by_title(snap, "WS2-A")
        ws2_b = tab_by_title(snap, "WS2-B")
        assert ws2_a and ws2_b, snap

        # Group WS2-A while WS2 is active.
        resp = runner.command({"type": "create_tab_group", "tab_ids": [ws2_a["id"]], "title": "WS2 Group", "color": "green"})
        assert resp["payload"]["ok"] is True, resp
        ws2_group_id = resp["payload"]["tab_group_id"]
        snap = runner.snapshot(
            lambda s: group_by_id(s, ws2_group_id) is not None
            and tab_by_title(s, "WS2-A").get("group_id") == ws2_group_id,
            "WS2 group",
        )

        # Switch back to WS1: inactive-workspace tabs must still be present in
        # snapshots (tracked + verified with tabs.get), including membership.
        chrome(mn, f"return (async()=>{{await gZenWorkspaces.changeWorkspaceWithID('{ws1['uuid']}'); await new Promise(r=>setTimeout(r,350)); return true;}})()")
        snap = runner.snapshot(
            lambda s: tab_by_title(s, "WS1-A") is not None
            and tab_by_title(s, "WS2-A") is not None
            and tab_by_title(s, "WS2-B") is not None,
            "inactive workspace tabs retained",
        )
        ws1_a = tab_by_title(snap, "WS1-A")
        ws2_a = tab_by_title(snap, "WS2-A")
        ws2_b = tab_by_title(snap, "WS2-B")
        assert ws2_a.get("group_id") == ws2_group_id, snap
        assert group_by_id(snap, ws2_group_id)["title"] == "WS2 Group", snap
        print("zen workspace: inactive-workspace snapshot retention verified")

        # Unsafe operations against inactive-workspace tabs/groups must fail
        # honestly with command_failed (not stale_tab_id and not success).
        for label, payload in (
            ("pin", {"type": "set_pinned", "tab_id": ws2_b["id"], "pinned": True}),
            ("move", {"type": "move_tab", "tab_id": ws2_b["id"], "window_id": ws2_b["window_id"], "index": 0}),
            ("move new window", {"type": "move_tab_to_new_window", "tab_id": ws2_b["id"]}),
            ("create group", {"type": "create_tab_group", "tab_ids": [ws2_b["id"]]}),
            ("add active tab to inactive group", {"type": "add_tabs_to_group", "group_id": ws2_group_id, "tab_ids": [ws1_a["id"]]}),
        ):
            resp = runner.command(payload)
            assert resp["payload"]["ok"] is False, (label, resp)
            assert resp.get("error", {}).get("code") == "command_failed", (label, resp)
        snap = runner.snapshot(
            lambda s: tab_by_title(s, "WS2-B") is not None
            and tab_by_title(s, "WS2-B").get("pinned") is False
            and tab_by_title(s, "WS1-A").get("group_id") is None
            and tab_by_title(s, "WS2-A").get("group_id") == ws2_group_id,
            "inactive operations left state untouched",
        )
        print("zen workspace: inactive tab/group mutations rejected without side effects")

        # Metadata update on an inactive group works; removing the inactive
        # group ungroups its verified known members instead of returning a
        # false-success no-op.
        resp = runner.command({"type": "update_tab_group", "group_id": ws2_group_id, "title": "WS2 Renamed"})
        assert resp["payload"]["ok"] is True, resp
        runner.snapshot(
            lambda s: group_by_id(s, ws2_group_id)
            and group_by_id(s, ws2_group_id).get("title") == "WS2 Renamed",
            "inactive group update",
        )
        resp = runner.command({"type": "remove_tab_group", "group_id": ws2_group_id})
        assert resp["payload"]["ok"] is True, resp
        snap = runner.snapshot(
            lambda s: group_by_id(s, ws2_group_id) is None
            and tab_by_title(s, "WS2-A") is not None
            and tab_by_title(s, "WS2-A").get("group_id") is None,
            "inactive group removed keeping tabs",
        )
        print("zen workspace: inactive group update/removal verified")

        # Active-workspace operations still work.
        resp = runner.command({"type": "set_pinned", "tab_id": ws1_a["id"], "pinned": True})
        assert resp["payload"]["ok"] is True, resp
        runner.snapshot(lambda s: tab_by_title(s, "WS1-A").get("pinned") is True, "active pin")
        resp = runner.command({"type": "set_pinned", "tab_id": ws1_a["id"], "pinned": False})
        assert resp["payload"]["ok"] is True, resp

        # Inactive tab close still emits authority and removes from snapshots.
        resp = runner.command({"type": "close_tab", "tab_id": ws2_b["id"]})
        assert resp["payload"]["ok"] is True, resp
        snap = runner.snapshot(
            lambda s: tab_by_title(s, "WS2-B") is None and tab_by_title(s, "WS2-A") is not None,
            "inactive close",
        )
        print("zen workspace: active operations and inactive close verified")

        # Restart the browser with session restore; storage.session clears, so
        # the adapter must report a new browser_id and must not reuse old state.
        runner.quit()
        runner.tui.close()
        ros = Runner.__new__(Runner)
        ros.__dict__.update(runner.__dict__)
        ros.tui = base.FakeTui(os.path.join(root, "bridge2.sock"))
        ros.sock_path = ros.tui.path
        ros.proc = None
        ros.sock = None
        ros.mn = None
        ros.log = None
        ros.rid = 1400
        # update native host socket env via BLOODYTABS_SOCKET in launch env
        runner = ros
        connected2 = runner.launch(startup_page=3, session_restore=True, browser_connected_count=1)
        assert connected2["browser_id"] != first_browser_id, (connected2, first_browser_id)
        snap2 = runner.snapshot(label="post-restart snapshot")
        assert snap2.get("tabs"), snap2
        for tab in snap2["tabs"]:
            assert tab["browser_id"] == connected2["browser_id"], tab
        print("zen workspace: browser restart uses a fresh session browser_id and no old snapshots")
    finally:
        runner.close()


def main():
    root = tempfile.mkdtemp(prefix="bt-zen-workspace-")
    try:
        run(root)
        print("zen workspace smoke: ok")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
