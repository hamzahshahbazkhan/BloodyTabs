#!/usr/bin/env python3
"""Measurement-only memory and reconnect audit for the built Chromium-bridge TUI.

Uses fresh TUI processes per scale to avoid allocator high-water from larger
snapshots contaminating smaller scales. Reports VmRSS, VmHWM, RssAnon and
RssFile separately; RSS is process resident memory, not heap attribution.
Also exercises large-to-small snapshot replacement, empty-snapshot clearing,
and repeated reconnect cycles with fresh snapshots.
"""

import os
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from performance_ipc_audit import (  # noqa: E402
    BridgeSession,
    connected_envelope,
    frame_bytes,
    make_tabs,
    snapshot_envelope,
    TUI_BIN,
)


def proc_mem_kb(pid):
    wanted = {
        "VmRSS:": "rss",
        "VmHWM:": "hwm",
        "RssAnon:": "anon",
        "RssFile:": "file",
    }
    out = {"rss": 0, "hwm": 0, "anon": 0, "file": 0}
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8") as f:
            for line in f:
                for prefix, key in wanted.items():
                    if line.startswith(prefix):
                        out[key] = int(line.split()[1])
    except OSError:
        pass
    return out


def mem_line(label, pid):
    m = proc_mem_kb(pid)
    return (
        f"{label} rss_mb={m['rss'] / 1024.0:.2f} "
        f"hwm_mb={m['hwm'] / 1024.0:.2f} "
        f"anon_mb={m['anon'] / 1024.0:.2f} file_mb={m['file'] / 1024.0:.2f}"
    )


def open_bridge():
    s = BridgeSession(30, 140)
    s.connect_socket()
    return s


def fresh_scale_audit():
    for n in (100, 1000, 5000, 10000):
        browser_id = f"mem-scale-{n}"
        s = open_bridge()
        try:
            s.send_raw(frame_bytes(connected_envelope(browser_id)))
            s.wait_until(lambda t: "0 tabs" in t and "LINK connected" in t, "empty connected")
            s.pump(0.05)
            base = proc_mem_kb(s.pid)
            tabs = make_tabs(n, title_prefix=f"Memory Tab {n}", browser_id=browser_id)
            elapsed_ms, frame_len = connect_and_snapshot_existing(s, browser_id, tabs)
            s.pump(0.1)
            m = proc_mem_kb(s.pid)
            print(
                f"AUDIT mem_fresh tabs={n} frame_bytes={frame_len} ingest_ms={elapsed_ms:.2f} "
                f"empty_rss_mb={base['rss'] / 1024.0:.2f} "
                f"rss_mb={m['rss'] / 1024.0:.2f} hwm_mb={m['hwm'] / 1024.0:.2f} "
                f"anon_mb={m['anon'] / 1024.0:.2f} file_mb={m['file'] / 1024.0:.2f} "
                f"delta_rss_kb={m['rss'] - base['rss']}"
            )
        finally:
            s.shutdown()
            s.cleanup()


def connect_and_snapshot_existing(s, browser_id, tabs):
    snapshot_raw = frame_bytes(snapshot_envelope(tabs))
    start = time.perf_counter()
    s.send_raw(snapshot_raw)
    count = len(tabs)
    marker = tabs[0]["title"]
    s.wait_until(
        lambda t, c=count, m=marker: f"{c} tabs" in t and m in t,
        f"snapshot {count}",
        timeout=20.0,
    )
    return (time.perf_counter() - start) * 1000.0, len(snapshot_raw)


def transition_audit():
    browser_id = "mem-transition"
    s = open_bridge()
    try:
        s.send_raw(frame_bytes(connected_envelope(browser_id)))
        s.wait_until(lambda t: "0 tabs" in t and "LINK connected" in t, "transition empty")
        s.pump(0.05)
        print(f"AUDIT mem_transition stage=empty_connected {mem_line('', s.pid).strip()}")

        tabs_big = make_tabs(10000, title_prefix="Memory Big", browser_id=browser_id)
        connect_and_snapshot_existing(s, browser_id, tabs_big)
        s.pump(0.1)
        print(f"AUDIT mem_transition stage=snapshot_10000 {mem_line('', s.pid).strip()}")

        tabs_small = make_tabs(100, title_prefix="Memory Small", browser_id=browser_id)
        snapshot_raw = frame_bytes(snapshot_envelope(tabs_small))
        start = time.perf_counter()
        s.send_raw(snapshot_raw)
        s.wait_until(lambda t: "100 tabs" in t and "Memory Small 0" in t, "small snapshot")
        small_ms = (time.perf_counter() - start) * 1000.0
        s.pump(0.2)
        print(
            f"AUDIT mem_transition stage=snapshot_100 apply_ms={small_ms:.2f} "
            f"{mem_line('', s.pid).strip()}"
        )

        empty_raw = frame_bytes(snapshot_envelope([]))
        start = time.perf_counter()
        s.send_raw(empty_raw)
        s.wait_until(lambda t: "0 tabs" in t, "empty snapshot")
        empty_ms = (time.perf_counter() - start) * 1000.0
        s.pump(0.2)
        print(
            f"AUDIT mem_transition stage=snapshot_0 apply_ms={empty_ms:.2f} "
            f"{mem_line('', s.pid).strip()}"
        )

        # Browser identity change clears retained model caches, then snapshot clears
        # any remaining allocated presentation vectors.
        s.send_raw(frame_bytes(connected_envelope("mem-transition-other")))
        s.pump(0.1)
        print(f"AUDIT mem_transition stage=browser_changed {mem_line('', s.pid).strip()}")

        # Repeated large-to-small replacement stability.
        for cycle in range(3):
            tabs_cycle = make_tabs(5000, title_prefix=f"Memory Cycle {cycle}", browser_id="mem-transition-other")
            connect_and_snapshot_existing(s, "mem-transition-other", tabs_cycle)
            small_cycle = make_tabs(100, title_prefix=f"Small Cycle {cycle}", browser_id="mem-transition-other")
            s.send_raw(frame_bytes(snapshot_envelope(small_cycle)))
            s.wait_until(lambda t, c=cycle: f"Small Cycle {c} 0" in t, f"cycle small {cycle}")
            s.pump(0.05)
            print(f"AUDIT mem_transition stage=cycle_{cycle}_small {mem_line('', s.pid).strip()}")
    finally:
        s.shutdown()
        s.cleanup()


def reconnect_audit():
    browser_id = "mem-reconnect"
    s = open_bridge()
    try:
        s.send_raw(frame_bytes(connected_envelope(browser_id)))
        s.wait_until(lambda t: "0 tabs" in t and "LINK connected" in t, "reconnect empty")
        s.pump(0.05)
        initial = proc_mem_kb(s.pid)
        print(f"AUDIT mem_reconnect stage=initial {mem_line('', s.pid).strip()}")
        for cycle in range(5):
            tabs = make_tabs(5000, title_prefix=f"Reconnect {cycle}", browser_id=browser_id)
            snapshot_raw = frame_bytes(snapshot_envelope(tabs))
            s.close_socket()
            s.wait_for("LINK disconnected", timeout=5.0)
            s.connect_socket()
            s.send_raw(frame_bytes(connected_envelope(browser_id)))
            start = time.perf_counter()
            s.send_raw(snapshot_raw)
            s.wait_until(
                lambda t, c=cycle: "LINK connected" in t and "5000 tabs" in t and f"Reconnect {c} 0" in t,
                f"reconnect cycle {cycle}",
                timeout=20.0,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            s.pump(0.05)
            m = proc_mem_kb(s.pid)
            print(
                f"AUDIT mem_reconnect cycle={cycle} recover_ms={elapsed_ms:.2f} "
                f"rss_mb={m['rss'] / 1024.0:.2f} hwm_mb={m['hwm'] / 1024.0:.2f} "
                f"anon_mb={m['anon'] / 1024.0:.2f}"
            )
        after = proc_mem_kb(s.pid)
        print(
            f"AUDIT mem_reconnect summary rss_initial_mb={initial['rss'] / 1024.0:.2f} "
            f"rss_after_mb={after['rss'] / 1024.0:.2f} "
            f"rss_delta_kb={after['rss'] - initial['rss']}"
        )
    finally:
        s.shutdown()
        s.cleanup()


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    fresh_scale_audit()
    transition_audit()
    reconnect_audit()
    print("performance memory audit: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
