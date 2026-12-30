#!/usr/bin/env python3
"""Real Firefox/Zen pinned-boundary move reliability smoke test.

Uses a temporary Gecko profile/HOME, the real shared adapter and native host.
Verifies that Gecko's silent no-op tabs.move result ([] for an invalid pinned
ordering) is reported as command_failed rather than successful, and verifies a
valid pinned cross-window move still succeeds on Firefox.
"""

import json
import os
import shutil
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import gecko_adapter_smoke as base  # noqa: E402
import native_group_gecko_smoke as ng  # noqa: E402


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "firefox"
    if which == "firefox":
        browser = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
    elif which == "zen":
        browser = os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"
    else:
        print("usage: gecko_move_reliability_smoke.py [firefox|zen]", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix=f"bt-{which}-move-")
    session = ng.GeckoSession(root, browser, which, base.EXTENSION_DIR, which)
    rid = 700
    try:
        connected = session.start()
        caps = connected.get("capabilities", {})
        assert caps.get("move_tab") is True, caps
        tui = session.tui
        poller = ng.SnapshotPoller(tui, start=800)
        session.add_tab("Move Pinned A")
        session.add_tab("Move Unpinned B")
        a = ng.wait_tab(poller, "Move Pinned A", "pinned A")
        b = ng.wait_tab(poller, "Move Unpinned B", "unpinned B")
        # Pin A.
        resp = ng.send_command(tui, rid := rid + 1, {"type": "set_pinned", "tab_id": a["id"], "pinned": True})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: True if (
                ng.tab_by_id(s, a["id"]) and ng.tab_by_id(s, a["id"]).get("pinned") is True
                and ng.tab_by_id(s, b["id"])
            ) else None,
            "pinned A snapshot",
        )
        before_a = ng.tab_by_id(snap, a["id"])
        before_b = ng.tab_by_id(snap, b["id"])
        # Moving unpinned B before pinned A is invalid in Gecko: raw
        # tabs.move resolves with [] and does nothing. Adapter must fail.
        mark = ng.msg_index(tui)
        resp = ng.send_command(tui, rid := rid + 1, {
            "type": "move_tab", "tab_id": b["id"], "window_id": b["window_id"], "index": 0,
        })
        assert resp["payload"]["ok"] is False, resp
        assert resp.get("error", {}).get("code") == "command_failed", resp
        assert "did not move" in resp.get("error", {}).get("message", ""), resp
        snap = ng.request_snapshot(tui, rid := rid + 1)
        after_a = ng.tab_by_id(snap, a["id"])
        after_b = ng.tab_by_id(snap, b["id"])
        assert after_a and after_a["window_id"] == before_a["window_id"]
        assert after_a["index"] == before_a["index"] and after_a["pinned"] is True
        assert after_b and after_b["window_id"] == before_b["window_id"]
        assert after_b["index"] == before_b["index"] and after_b["pinned"] is False
        assert [m for m in ng.messages_since(tui, mark) if m.get("payload", {}).get("type") == "tab_moved"] == []
        print(f"{which} pinned move: silent Gecko no-op rejected as command_failed")

        # Moving a pinned tab to a new window via windows.create({tabId})
        # silently unpins it in Gecko without a pinned-change event. The
        # adapter must still publish the actual updated tab state.
        session.add_tab("Move Pinned New Window")
        c = ng.wait_tab(poller, "Move Pinned New Window", "pinned C")
        resp = ng.send_command(tui, rid := rid + 1, {"type": "set_pinned", "tab_id": c["id"], "pinned": True})
        assert resp["payload"]["ok"] is True, resp
        poller.wait(
            lambda s: True if (
                ng.tab_by_id(s, c["id"]) and ng.tab_by_id(s, c["id"]).get("pinned") is True
            ) else None,
            "pinned C snapshot",
        )
        mark = ng.msg_index(tui)
        resp = ng.send_command(tui, rid := rid + 1, {"type": "move_tab_to_new_window", "tab_id": c["id"]})
        assert resp["payload"]["ok"] is True, resp
        snap = poller.wait(
            lambda s: True if (
                ng.tab_by_id(s, c["id"])
                and ng.tab_by_id(s, c["id"]).get("pinned") is False
            ) else None,
            "pinned C moved to new window and unpinned",
        )
        assert ng.tab_by_id(snap, c["id"])["pinned"] is False
        events = ng.messages_since(tui, mark)
        observed_unpin = any(
            m.get("payload", {}).get("type") == "tab_pinned"
            and m["payload"].get("tab_id") == c["id"]
            and m["payload"].get("pinned") is False
            for m in events
        ) or any(
            m.get("payload", {}).get("type") == "tab_updated"
            and m["payload"].get("tab", {}).get("id") == c["id"]
            and m["payload"]["tab"].get("pinned") is False
            for m in events
        )
        assert observed_unpin, "adapter did not report silent Gecko unpin after new-window move"
        print(f"{which} pinned move: new-window silent unpin reconciled by tab update")

        if which == "firefox":
            # Valid pinned cross-window move to the pinned block (index 0).
            resp = ng.send_command(tui, rid := rid + 1, {"type": "move_tab_to_new_window", "tab_id": b["id"]})
            assert resp["payload"]["ok"] is True, resp
            snap = poller.wait(
                lambda s: True if (
                    ng.tab_by_id(s, b["id"])
                    and ng.tab_by_id(s, b["id"]).get("window_id") != before_b["window_id"]
                ) else None,
                "unpinned B in new window",
            )
            dest_window = ng.tab_by_id(snap, b["id"])["window_id"]
            mark = ng.msg_index(tui)
            resp = ng.send_command(tui, rid := rid + 1, {
                "type": "move_tab", "tab_id": a["id"], "window_id": dest_window, "index": 0,
            })
            assert resp["payload"]["ok"] is True, resp
            snap = poller.wait(
                lambda s: True if (
                    ng.tab_by_id(s, a["id"])
                    and ng.tab_by_id(s, a["id"]).get("window_id") == dest_window
                    and ng.tab_by_id(s, a["id"]).get("index") == 0
                    and ng.tab_by_id(s, b["id"]).get("index") == 1
                ) else None,
                "pinned A moved into destination pinned block",
            )
            moved_a = ng.tab_by_id(snap, a["id"])
            assert moved_a["pinned"] is True, moved_a
            moved_events = [
                m for m in ng.messages_since(tui, mark)
                if m.get("payload", {}).get("type") == "tab_moved"
                and m["payload"].get("tab_id") == a["id"]
            ]
            assert moved_events, "expected tab_moved for valid pinned move"
            print("firefox pinned move: valid cross-window pinned move preserved pinned state")
        print(f"gecko move reliability smoke ({which}): ok")
        return 0
    finally:
        session.quit()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
