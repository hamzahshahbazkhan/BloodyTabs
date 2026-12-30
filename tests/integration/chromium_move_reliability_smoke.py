#!/usr/bin/env python3
"""Real Chromium move/lifecycle reliability smoke test.

Uses a temporary Chromium profile, the real MV3 adapter and native host, and
verifies two adapter reliability behaviors observed on Chromium 159:

1. `tabs.move` clamping within the pinned block is an honest command_failed
   instead of a false success followed by a core timeout.
2. A grouped tab moved across windows produces valid protocol frames (no
   transient `index: -1` rejected by the host) and reconciles both its window
   placement and ungrouped membership.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import chromium_adapter_smoke as cas  # noqa: E402


def main():
    if not os.path.isfile(cas.HOST_BIN) or not os.access(cas.HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {cas.HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-chromium-move-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    manifest = {
        "name": "com.bloodytabs.host",
        "description": "BloodyTabs move reliability smoke host",
        "path": os.path.abspath(cas.HOST_BIN),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{cas.EXTENSION_ID}/"],
    }
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    sock_path = os.path.join(root, "bridge.sock")
    port = cas.free_port()
    tui = cas.FakeTui(sock_path)
    env = os.environ.copy()
    env["BLOODYTABS_SOCKET"] = sock_path
    log = open(os.path.join(root, "chromium.log"), "w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            cas.CHROMIUM_BIN,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            f"--disable-extensions-except={cas.EXTENSION_DIR}",
            f"--load-extension={cas.EXTENSION_DIR}",
            f"--remote-debugging-port={port}",
            "--remote-allow-origins=*",
            "about:blank",
        ],
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )
    request_ids = [2000]

    def new_tab(title):
        url = "data:text/html,<title>%s</title>" % urllib.parse.quote(title)
        cas.http_json(port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")

    def snapshot():
        request_ids[0] += 1
        return cas.request_snapshot(tui, request_ids[0])

    def wait_snap(predicate, label, timeout=12.0):
        end = time.time() + timeout
        while time.time() < end:
            snap = snapshot()
            result = predicate(snap)
            if result:
                return result
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for {label}")

    def find_tab(snap, title, loaded=True):
        for tab in snap:
            if tab.get("title") != title:
                continue
            if loaded and tab.get("loading") is not False:
                continue
            return tab
        return None

    try:
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "browser_connected" for m in msgs),
            label="browser_connected",
        )
        for _ in range(80):
            try:
                cas.http_json(port, "/json/version")
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        new_tab("Move Pinned A")
        new_tab("Move Unpinned B")
        new_tab("Move Group C")
        new_tab("Move Group D")
        new_tab("Move New Window E")
        pinned = wait_snap(lambda s: find_tab(s, "Move Pinned A"), "pinned A")
        unpinned = wait_snap(lambda s: find_tab(s, "Move Unpinned B"), "unpinned B")
        g1 = wait_snap(lambda s: find_tab(s, "Move Group C"), "group C")
        g2 = wait_snap(lambda s: find_tab(s, "Move Group D"), "group D")
        e = wait_snap(lambda s: find_tab(s, "Move New Window E"), "new window E")

        pin_resp = cas.send_command(tui, 2100, {"type": "set_pinned", "tab_id": pinned["id"], "pinned": True})
        assert pin_resp["payload"]["ok"] is True, pin_resp
        wait_snap(
            lambda s: True if (find_tab(s, "Move Pinned A") or {}).get("pinned") is True else None,
            "pinned A state",
        )

        # 1. Pinned block clamp: Chromium returns a tab at index 1 instead of
        # requested index 0 and does not move it. Adapter must fail honestly.
        before = snapshot()
        mark = len(tui.messages)
        clamp = cas.send_command(
            tui,
            2101,
            {
                "type": "move_tab",
                "tab_id": unpinned["id"],
                "window_id": unpinned["window_id"],
                "index": 0,
            },
        )
        assert clamp["payload"]["ok"] is False, clamp
        assert clamp.get("error", {}).get("code") == "command_failed", clamp
        assert "index 1 instead of 0" in clamp.get("error", {}).get("message", ""), clamp
        after = snapshot()
        # Chromium may clamp the unpinned tab to the first legal slot after the
        # pinned tab, but it cannot place it before pinned A. The response must
        # still report the requested index mismatch honestly.
        assert find_tab(after, "Move Pinned A")["index"] == 0
        assert find_tab(after, "Move Pinned A")["pinned"] is True
        assert find_tab(after, "Move Unpinned B")["index"] >= 1
        assert not any(m.get("payload", {}).get("type") == "error" for m in tui.messages[mark:]), tui.messages[mark:]
        print("chromium: clamped pinned-boundary move rejected as command_failed")

        # 2. Grouped cross-window move emits no negative-index protocol frame.
        group_resp = cas.send_command(
            tui,
            2102,
            {"type": "create_tab_group", "tab_ids": [g1["id"], g2["id"]], "title": "Move Reliability"},
        )
        assert group_resp["payload"]["ok"] is True, group_resp
        group_id = group_resp["payload"].get("tab_group_id")
        assert group_id, group_resp
        wait_snap(
            lambda s: True if all(
                (find_tab(s, title) or {}).get("group_id") == group_id
                for title in ("Move Group C", "Move Group D")
            ) else None,
            "group membership",
        )
        move_new = cas.send_command(tui, 2103, {"type": "move_tab_to_new_window", "tab_id": e["id"]})
        assert move_new["payload"]["ok"] is True, move_new
        def e_in_new_window(s):
            tab = find_tab(s, "Move New Window E")
            return tab if tab and tab["window_id"] != e["window_id"] else None

        moved_e = wait_snap(e_in_new_window, "E in new window")
        dest_window = moved_e["window_id"]
        mark = len(tui.messages)
        move_group = cas.send_command(
            tui,
            2104,
            {
                "type": "move_tab",
                "tab_id": g1["id"],
                "window_id": dest_window,
                "index": 0,
            },
        )
        assert move_group["payload"]["ok"] is True, move_group
        def c_moved_and_ungrouped(s):
            tab = find_tab(s, "Move Group C")
            return tab if (
                tab
                and tab["window_id"] == dest_window
                and tab["index"] == 0
                and tab.get("group_id") is None
            ) else None

        moved_c = wait_snap(c_moved_and_ungrouped, "grouped C moved and ungrouped")
        assert moved_c["index"] == 0
        final = snapshot()
        assert find_tab(final, "Move New Window E")["index"] == 1
        assert find_tab(final, "Move Group D").get("group_id") == group_id
        frames = tui.messages[mark:]
        assert not any(m.get("payload", {}).get("type") == "error" for m in frames), frames
        transient = [
            m for m in frames
            if m.get("payload", {}).get("type") == "tab_updated"
            and m["payload"].get("tab", {}).get("id") == g1["id"]
        ]
        assert transient, frames
        assert all(
            m["payload"]["tab"].get("index") is None or m["payload"]["tab"].get("index", 0) >= 0
            for m in transient
        ), transient
        print("chromium: grouped cross-window move emitted valid frames and reconciled membership")

        # 3. Out-of-range destination index clamps to the window's valid max and
        # the adapter accepts the clamped result.
        before_dest = snapshot()
        dest_count = sum(1 for t in before_dest if t.get("window_id") == dest_window)
        # Cross-window append index equals the destination tab count.
        max_index = dest_count
        clamp_ok = cas.send_command(
            tui,
            2105,
            {
                "type": "move_tab",
                "tab_id": unpinned["id"],
                "window_id": dest_window,
                "index": 99,
            },
        )
        assert clamp_ok["payload"]["ok"] is True, clamp_ok
        def b_in_dest(s):
            tab = find_tab(s, "Move Unpinned B")
            return tab if tab and tab["window_id"] == dest_window else None

        moved_b = wait_snap(b_in_dest, "B moved with clamped index")
        assert moved_b["index"] == max_index, moved_b
        print("chromium: out-of-range destination index clamped honestly")
        print("all Chromium move reliability checks passed")
        return 0
    except Exception:
        try:
            log.flush()
            with open(os.path.join(root, "chromium.log"), encoding="utf-8", errors="replace") as f:
                print("--- chromium log tail ---", file=sys.stderr)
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
