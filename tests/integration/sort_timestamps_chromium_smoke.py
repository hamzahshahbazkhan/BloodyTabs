#!/usr/bin/env python3
"""Real Chromium timestamp behavior coverage for chronological sorting.

Verifies that `last_accessed_ms` comes from Chromium's `tab.lastAccessed`,
survives snapshots/moves/reconnects, changes on activation and restored tabs
in fresh browser snapshots, and is never fabricated by the protocol layer.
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

HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: missing executable: {HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-sort-timestamps-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs sort timestamp smoke host",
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
    try:
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_snapshot" for m in msgs),
            label="initial snapshot",
        )
        for _ in range(80):
            try:
                cas.http_json(port, "/json/version")
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools endpoint never became ready")

        request_ids = [8100]

        def snapshot():
            request_ids[0] += 1
            return cas.request_snapshot(tui, request_ids[0])

        def command(payload):
            request_ids[0] += 1
            return cas.send_command(tui, request_ids[0], payload)

        def wait_tab(title):
            return cas.wait_snapshot(
                tui,
                lambda tabs: next(
                    (t for t in tabs if t.get("title") == title and t.get("loading") is False),
                    None,
                ),
                request_ids,
                f"tab {title}",
            )

        def by_id(tabs, tab_id):
            return next(t for t in tabs if t.get("id") == tab_id)

        for title in ("SortTsA", "SortTsB", "SortTsC"):
            url = "data:text/html,<title>%s</title>" % title
            cas.http_json(port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")
            time.sleep(0.1)
        a = wait_tab("SortTsA")
        b = wait_tab("SortTsB")
        c = wait_tab("SortTsC")
        for tab in (a, b, c):
            assert isinstance(tab.get("last_accessed_ms"), int) and tab["last_accessed_ms"] > 0, tab
        assert a["last_accessed_ms"] <= b["last_accessed_ms"] <= c["last_accessed_ms"], (a, b, c)
        created_ids = {a["id"], b["id"], c["id"]}
        with tui.lock:
            messages = list(tui.messages)
        created = [
            m["payload"]["tab"]
            for m in messages
            if m.get("payload", {}).get("type") == "tab_created"
            and m.get("payload", {}).get("tab", {}).get("id") in created_ids
        ]
        assert any(isinstance(t.get("last_accessed_ms"), int) and t["last_accessed_ms"] > 0 for t in created), created
        updated = [
            m["payload"]["tab"]
            for m in messages
            if m.get("payload", {}).get("type") == "tab_updated"
            and m.get("payload", {}).get("tab", {}).get("id") in created_ids
            and m.get("payload", {}).get("tab", {}).get("title") in ("SortTsA", "SortTsB", "SortTsC")
        ]
        assert any(isinstance(t.get("last_accessed_ms"), int) and t["last_accessed_ms"] > 0 for t in updated), updated
        print("chromium sort timestamps: snapshot/create/update timestamps verified")

        # Activation changes browser lastAccessed; fresh snapshots carry the update.
        old_a = a["last_accessed_ms"]
        old_b = b["last_accessed_ms"]
        old_c = c["last_accessed_ms"]
        activate = command({"type": "activate_tab", "tab_id": a["id"]})
        assert activate["payload"]["ok"] is True, activate
        activated = cas.wait_event(
            tui,
            "tab_activated",
            lambda p: p.get("tab_id") == a["id"],
            "SortTsA activated",
        )
        assert "last_accessed_ms" not in activated["payload"], activated
        a_active = cas.wait_snapshot(
            tui,
            lambda tabs: next(
                (t for t in tabs if t.get("id") == a["id"] and t.get("active") is True),
                None,
            ),
            request_ids,
            "SortTsA active snapshot",
        )
        assert a_active["last_accessed_ms"] > old_a, (old_a, a_active["last_accessed_ms"])
        tabs = snapshot()
        assert by_id(tabs, b["id"])["last_accessed_ms"] == old_b
        assert by_id(tabs, c["id"])["last_accessed_ms"] == old_c
        print("chromium sort timestamps: activation lastAccessed refresh verified via snapshot")

        # Moving to a new window keeps the browser timestamp intact.
        move = command({"type": "move_tab_to_new_window", "tab_id": a["id"]})
        assert move["payload"]["ok"] is True, move
        moved_event = cas.wait_event(
            tui,
            "tab_moved",
            lambda p: p.get("tab_id") == a["id"] and p.get("window_id") != a["window_id"],
            "SortTsA moved window",
        )
        new_a_window = moved_event["payload"]["window_id"]
        moved_a = cas.wait_snapshot(
            tui,
            lambda ts: next(
                (t for t in ts if t.get("id") == a["id"] and t.get("window_id") == new_a_window),
                None,
            ),
            request_ids,
            "SortTsA moved snapshot",
        )
        # Moving the active tab into a new window activates it there, so Chrome
        # may refresh lastAccessed; it must remain a real browser timestamp.
        assert isinstance(moved_a.get("last_accessed_ms"), int), moved_a
        assert moved_a["last_accessed_ms"] >= a_active["last_accessed_ms"], (moved_a, a_active)
        print("chromium sort timestamps: window move keeps browser lastAccessed valid")

        # Make C active in the original window so B is eligible for discard.
        activate_c = command({"type": "activate_tab", "tab_id": c["id"]})
        assert activate_c["payload"]["ok"] is True, activate_c
        cas.wait_event(
            tui,
            "tab_activated",
            lambda p: p.get("tab_id") == c["id"],
            "SortTsC activated before discard",
        )
        c_active = cas.wait_snapshot(
            tui,
            lambda tabs: next(
                (t for t in tabs if t.get("id") == c["id"] and t.get("active") is True),
                None,
            ),
            request_ids,
            "SortTsC active snapshot",
        )
        old_c = c_active["last_accessed_ms"]
        assert old_c >= c["last_accessed_ms"]

        # Discard replacement exposes a valid browser timestamp for the new ID.
        discard = command({"type": "set_discarded", "tab_id": b["id"], "discarded": True})
        assert discard["payload"]["ok"] is True, discard
        replaced = cas.wait_event(
            tui,
            "tab_replaced",
            lambda p: p.get("old_tab_id") == b["id"],
            "SortTsB replacement",
        )
        new_b_id = replaced["payload"]["new_tab_id"]
        new_b = cas.wait_snapshot(
            tui,
            lambda ts: next(
                (t for t in ts if t.get("id") == new_b_id and t.get("discarded") is True),
                None,
            ),
            request_ids,
            "SortTsB replaced discarded",
        )
        assert isinstance(new_b.get("last_accessed_ms"), int) and new_b["last_accessed_ms"] >= old_b, new_b
        print("chromium sort timestamps: replacement timestamp verified")

        # Closing and restoring a tab gives a browser-supplied timestamp.
        time.sleep(0.05)
        close = command({"type": "close_tab", "tab_id": c["id"]})
        assert close["payload"]["ok"] is True, close
        cas.wait_snapshot(
            tui,
            lambda ts: True if all(t.get("id") != c["id"] for t in ts) else None,
            request_ids,
            "SortTsC closed",
        )
        restore = command({"type": "restore_closed_tab"})
        assert restore["payload"]["ok"] is True, restore
        restored_ids = restore["payload"]["restored"]["tab_ids"]
        assert len(restored_ids) >= 1, restore
        restored_id = restored_ids[0]
        cas.wait_event(
            tui,
            "tab_created",
            lambda p: p.get("tab", {}).get("id") == restored_id,
            "restored SortTsC created",
        )
        restored = cas.wait_snapshot(
            tui,
            lambda ts: next(
                (t for t in ts if t.get("id") == restored_id and t.get("loading") is False),
                None,
            ),
            request_ids,
            "restored SortTsC snapshot",
        )
        assert isinstance(restored.get("last_accessed_ms"), int), restored
        assert restored["last_accessed_ms"] > old_c, (old_c, restored["last_accessed_ms"])
        print("chromium sort timestamps: restored tab timestamp verified")

        # Consecutive snapshots are stable, and reconnect carries timestamps.
        before = snapshot()
        time.sleep(0.1)
        after = snapshot()
        before_by_id = {t["id"]: t.get("last_accessed_ms") for t in before}
        after_by_id = {t["id"]: t.get("last_accessed_ms") for t in after}
        assert before_by_id == after_by_id
        with tui.lock:
            old_connections = tui.connection_count
            old_snapshots = sum(1 for m in tui.messages if m.get("payload", {}).get("type") == "tab_snapshot")
        tui.drop_connections()
        tui.wait_for(
            lambda _msgs, count: count > old_connections,
            timeout=10.0,
            label="reconnected host for timestamp snapshot",
        )
        tui.wait_for(
            lambda msgs, _: sum(1 for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot") > old_snapshots,
            timeout=10.0,
            label="fresh snapshot after reconnect",
        )
        reconnected = snapshot()
        active_tabs = [t for t in reconnected if t.get("title") in ("SortTsA", "SortTsB", "SortTsC", "about:blank")]
        assert active_tabs
        for tab in active_tabs:
            assert isinstance(tab.get("last_accessed_ms"), int) and tab["last_accessed_ms"] > 0, tab
        print("chromium sort timestamps: snapshot stability and reconnect verified")
        print("all Chromium chronological timestamp integration tests passed")
        return 0
    except Exception:
        try:
            log.flush()
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                tail = f.read()[-3000:]
            print("--- chromium log tail ---", file=sys.stderr)
            print(tail, file=sys.stderr)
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
        try:
            tui.close()
        except OSError:
            pass
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
