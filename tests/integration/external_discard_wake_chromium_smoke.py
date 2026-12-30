#!/usr/bin/env python3
"""Real Chromium regression test for externally/browser-discarded wake paths.

Chromium replaces a tab's local ID when discarding it. Activating a normal
background discarded tab reloads it as a side effect, but a discarded tab that
is already active and in the focused window requires an explicit reload:
tabs.update({active:true}) and windows.update({focused:true}) are both no-ops
in that state. This test reproduces that exact externally-discarded condition
and verifies BloodyTabs wake commands actually clear discarded state.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import chromium_adapter_smoke as cas  # noqa: E402

HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")


def sw_eval(port, expression):
    targets = json.loads(
        urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3).read()
    )
    worker = next(
        t for t in targets
        if t.get("type") == "service_worker" and cas.EXTENSION_ID in t.get("url", "")
    )
    cdp = cas.CDPClient(worker["webSocketDebuggerUrl"])
    try:
        result = cdp.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        if "exceptionDetails" in result:
            raise AssertionError(f"service worker eval failed: {result}")
        return result.get("result", {}).get("value")
    finally:
        cdp.close()


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: missing executable: {HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-ext-discard-wake-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs external discard/wake smoke host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{cas.EXTENSION_ID}/"],
        }, f)
    sock_path = os.path.join(root, "bridge.sock")
    port = cas.free_port()
    tui = cas.FakeTui(sock_path)
    env = os.environ.copy()
    env["BLOODYTABS_SOCKET"] = sock_path
    log_path = os.path.join(root, "chromium.log")
    log = open(log_path, "w", encoding="utf-8")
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
        f"--remote-debugging-port={port}",
        "--remote-allow-origins=*",
        "about:blank",
    ]
    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )
    next_request = 900

    def request_snapshot():
        nonlocal next_request
        next_request += 1
        rid = next_request
        tui.send({"version": 1, "request_id": rid, "payload": {"type": "request_snapshot"}})
        msg = tui.wait_for(
            lambda msgs, _: next(
                (
                    m for m in msgs
                    if m.get("request_id") == rid
                    and m.get("payload", {}).get("type") == "tab_snapshot"
                ),
                None,
            ),
            label=f"snapshot {rid}",
        )
        return msg["payload"]["tabs"]

    def wait_snapshot(predicate, label, timeout=10.0):
        end = time.time() + timeout
        while time.time() < end:
            tabs = request_snapshot()
            value = predicate(tabs)
            if value:
                return value
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for snapshot {label}")

    def send_command(payload):
        nonlocal next_request
        next_request += 1
        rid = next_request
        tui.send({"version": 1, "request_id": rid, "payload": payload})
        return tui.wait_for(
            lambda msgs, _: next(
                (
                    m
                    for m in msgs
                    if m.get("request_id") == rid
                    and m.get("payload", {}).get("type") in ("command_response", "error")
                ),
                None,
            ),
            label=f"command {payload.get('type')} {rid}",
        )

    def wait_event(type_name, predicate, label, timeout=10.0, start=0):
        def check(msgs, _):
            for m in msgs[start:]:
                payload = m.get("payload", {})
                if payload.get("type") == type_name and predicate(payload):
                    return m
            return None
        return tui.wait_for(check, timeout=timeout, label=label)

    try:
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_snapshot" for m in msgs),
            label="initial snapshot",
        )
        connected = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"),
                None,
            ),
            label="browser_connected",
        )
        assert connected["payload"]["adapter_name"] == "bloodytabs-chromium-extension/0.5.0", connected

        # --- Active/focused tab externally discarded (the failing wake case) --------
        local_id = sw_eval(
            port,
            "(async()=>{const t=await chrome.tabs.create({"
            "url:'data:text/html,<title>ExtWakeActive</title>',active:true});"
            "await chrome.windows.update(t.windowId,{focused:true});return t.id;})()",
        )
        active_before = wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("title") == "ExtWakeActive"
                    and t.get("active") is True
                    and t.get("discarded") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            "active ExtWakeActive loaded",
        )
        old_id = active_before["id"]
        event_start = len(tui.messages)
        discard_result = sw_eval(
            port,
            f"(async()=>{{const r=await chrome.tabs.discard({local_id});"
            "const t=await chrome.tabs.get(r.id);"
            "return {id:r.id,discarded:t.discarded,active:t.active};})()",
        )
        assert discard_result["discarded"] is True, discard_result
        assert discard_result["active"] is True, discard_result
        replaced = wait_event(
            "tab_replaced",
            lambda p: p.get("old_tab_id") == old_id,
            "external discard tab_replaced",
            start=event_start,
        )
        new_id = replaced["payload"]["new_tab_id"]
        assert new_id != old_id
        wait_event(
            "tab_discarded",
            lambda p: p.get("tab_id") == new_id and p.get("discarded") is True,
            "external discard tab_discarded",
            start=event_start,
        )
        discarded_tab = wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("id") == new_id
                    and t.get("discarded") is True
                    and t.get("active") is True
                    and all(old.get("id") != old_id for old in tabs)
                ),
                None,
            ),
            "active tab discarded under replacement id",
        )
        assert discarded_tab["discarded"] is True

        wake_start = len(tui.messages)
        wake = send_command({"type": "activate_tab", "tab_id": new_id})
        assert wake["payload"]["type"] == "command_response" and wake["payload"]["ok"] is True, wake
        wait_event(
            "tab_discarded",
            lambda p: p.get("tab_id") == new_id and p.get("discarded") is False,
            "active externally discarded wake tab_discarded false",
            start=wake_start,
        )
        woke = wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("id") == new_id
                    and t.get("active") is True
                    and t.get("discarded") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            "active externally discarded tab woke",
        )
        assert woke["title"] == "ExtWakeActive", woke
        print("chromium external discard/wake: active focused discarded tab woke via activate_tab")

        # --- Same edge case through set_discarded {discarded:false} ------------------
        local_now = int(new_id.split(":")[-1])
        second_discard = sw_eval(
            port,
            f"(async()=>{{const r=await chrome.tabs.discard({local_now});"
            "const t=await chrome.tabs.get(r.id);return {id:r.id,discarded:t.discarded,active:t.active};})()",
        )
        assert second_discard["discarded"] is True and second_discard["active"] is True, second_discard
        second_id = f"{new_id.rsplit(':', 1)[0]}:{second_discard['id']}"
        wait_snapshot(
            lambda tabs: next(
                (t for t in tabs if t.get("id") == second_id and t.get("discarded") is True),
                None,
            ),
            "second active external discard",
        )
        set_discarded = send_command({"type": "set_discarded", "tab_id": second_id, "discarded": False})
        assert set_discarded["payload"]["ok"] is True, set_discarded
        wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("id") == second_id
                    and t.get("discarded") is False
                    and t.get("active") is True
                    and t.get("loading") is False
                ),
                None,
            ),
            "set_discarded false woke active tab",
        )
        print("chromium external discard/wake: set_discarded false wake path verified")

        # --- Background inactive discarded tab wake remains working ------------------
        local_bg = sw_eval(
            port,
            "(async()=>{const t=await chrome.tabs.create({"
            "url:'data:text/html,<title>ExtWakeBg</title>',active:false});return t.id;})()",
        )
        bg_before = wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("title") == "ExtWakeBg"
                    and t.get("active") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            "background ExtWakeBg loaded",
        )
        bg_old = bg_before["id"]
        bg_discard = sw_eval(
            port,
            f"(async()=>{{const r=await chrome.tabs.discard({local_bg});"
            "const t=await chrome.tabs.get(r.id);return {id:r.id,discarded:t.discarded};})()",
        )
        assert bg_discard["discarded"] is True
        bg_new = f"{bg_old.rsplit(':', 1)[0]}:{bg_discard['id']}"
        wait_snapshot(
            lambda tabs: next(
                (t for t in tabs if t.get("title") == "ExtWakeBg" and t.get("discarded") is True),
                None,
            ),
            "background external discard",
        )
        bg_wake = send_command({"type": "activate_tab", "tab_id": bg_new})
        assert bg_wake["payload"]["ok"] is True, bg_wake
        wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("id") == bg_new
                    and t.get("discarded") is False
                    and t.get("active") is True
                    and t.get("loading") is False
                ),
                None,
            ),
            "background externally discarded tab woke",
        )
        print("chromium external discard/wake: background discarded tab wake verified")

        # --- Background non-activating wake via set_discarded false ----------------
        local_reload = sw_eval(
            port,
            "(async()=>{const t=await chrome.tabs.create({"
            "url:'data:text/html,<title>ExtWakeReload</title>',active:false});return t.id;})()",
        )
        wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("title") == "ExtWakeReload"
                    and t.get("active") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            "background ExtWakeReload loaded",
        )
        active_before_reload = wait_snapshot(
            lambda tabs: next((t for t in tabs if t.get("active") is True), None),
            "active tab before background reload wake",
        )
        focused_before = sw_eval(port, "chrome.windows.getLastFocused().then(w=>w.id)")
        reload_discard = sw_eval(
            port,
            f"(async()=>{{const r=await chrome.tabs.discard({local_reload});"
            "const t=await chrome.tabs.get(r.id);"
            "return {id:r.id,discarded:t.discarded,active:t.active};})()",
        )
        assert reload_discard["discarded"] is True, reload_discard
        reload_old = wait_snapshot(
            lambda tabs: next(
                (t for t in tabs if t.get("title") == "ExtWakeReload" and t.get("discarded") is True),
                None,
            ),
            "background ExtWakeReload discarded",
        )
        reload_new = reload_old["id"]
        reload_event_start = len(tui.messages)
        reload_wake = send_command({"type": "set_discarded", "tab_id": reload_new, "discarded": False})
        assert reload_wake["payload"]["ok"] is True, reload_wake
        wait_event(
            "tab_discarded",
            lambda p: p.get("tab_id") == reload_new and p.get("discarded") is False,
            "background set_discarded false tab_discarded",
            start=reload_event_start,
        )
        reloaded = wait_snapshot(
            lambda tabs: next(
                (
                    t for t in tabs
                    if t.get("title") == "ExtWakeReload"
                    and t.get("discarded") is False
                    and t.get("loading") is False
                ),
                None,
            ),
            "background ExtWakeReload woke",
        )
        assert reloaded["active"] is False, reloaded
        active_after_reload = wait_snapshot(
            lambda tabs: next((t for t in tabs if t.get("active") is True), None),
            "active tab after background reload wake",
        )
        assert active_after_reload["id"] == active_before_reload["id"], (active_after_reload, active_before_reload)
        assert active_after_reload["title"] == active_before_reload["title"], active_after_reload
        focused_after = sw_eval(port, "chrome.windows.getLastFocused().then(w=>w.id)")
        assert focused_after == focused_before, (focused_after, focused_before)
        with tui.lock:
            wake_messages = list(tui.messages[reload_event_start:])
        assert not any(
            m.get("payload", {}).get("type") == "tab_activated"
            and m.get("payload", {}).get("tab_id") == reload_new
            for m in wake_messages
        ), "background wake must not emit tab_activated"
        print("chromium external discard/wake: background set_discarded false preserves active tab and window focus")
        print("all external discard/wake Chromium integration tests passed")
        return 0
    except Exception:
        try:
            log.flush()
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                print(f.read()[-3000:], file=sys.stderr)
        except OSError:
            pass
        raise
    finally:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except OSError:
            pass
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                pass
        log.close()
        tui.close()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
