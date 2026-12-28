#!/usr/bin/env python3
"""Real Chromium 159 + Linux /proc integration test for resource metrics.

Launches Chromium with the temporary profile, extension, and Blood native
host. Enables host metrics sampling through the same protocol message the TUI
uses, checks browser/process memory and CPU deltas against Linux /proc, verifies
stale/disable behavior, and measures host collector overhead.
"""

import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import chromium_adapter_smoke as cas  # noqa: E402

HOST_BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "bloodytabs-host")
EXTENSION_DIR = os.path.join(REPO, "adapters", "chromium")
CHROMIUM_BIN = os.environ.get("CHROMIUM_BIN", "chromium")
INTERVAL_MS = int(os.environ.get("METRICS_TEST_INTERVAL_MS", "500"))


def read_proc_cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return f.read().decode("utf-8", "replace").replace("\0", " ")
    except OSError:
        return ""


def read_proc_stat(pid):
    try:
        raw = open(f"/proc/{pid}/stat", encoding="utf-8").read()
    except OSError:
        return None
    close = raw.rfind(")")
    if close < 0:
        return None
    fields = raw[close + 1:].split()
    return fields


def read_proc_ppid(pid):
    fields = read_proc_stat(pid)
    return int(fields[1]) if fields and len(fields) > 1 else None


def read_host_cpu_ticks(pid):
    fields = read_proc_stat(pid)
    if not fields or len(fields) < 15:
        return None
    return int(fields[11]) + int(fields[12])


def read_proc_rss_bytes(pid):
    try:
        with open(f"/proc/{pid}/statm", encoding="utf-8") as f:
            fields = f.read().split()
        return int(fields[1]) * 4096
    except (OSError, IndexError, ValueError):
        return None


def profile_pids(profile):
    pids = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        cmd = read_proc_cmdline(pid)
        if profile in cmd:
            pids.append(pid)
    return pids


def find_browser_pid(profile):
    matches = []
    for pid in profile_pids(profile):
        cmd = read_proc_cmdline(pid)
        if "--type=" not in cmd:
            matches.append(pid)
    assert len(matches) == 1, f"expected one browser root process, got {matches}"
    return matches[0]


def find_host_pid(browser_pid):
    matches = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        cmd = read_proc_cmdline(pid)
        if "bloodytabs-host" in cmd and read_proc_ppid(pid) == browser_pid:
            matches.append(pid)
    assert matches, f"no bloodytabs-host child of browser pid {browser_pid}"
    return matches[0]


def wait_for(predicate, label, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        result = predicate()
        if result:
            return result
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for {label}")


def main():
    if not os.path.isfile(HOST_BIN) or not os.access(HOST_BIN, os.X_OK):
        print(f"error: missing executable: {HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-chromium-metrics-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs metrics smoke host",
            "path": os.path.abspath(HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{cas.EXTENSION_ID}/"],
        }, f)
    sock_path = os.path.join(root, "bridge.sock")
    port = cas.free_port()
    tui = cas.FakeTui(sock_path)
    env = os.environ.copy()
    env["BLOODYTABS_SOCKET"] = sock_path
    env["BLOODYTABS_METRICS_INTERVAL_MS"] = str(INTERVAL_MS)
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
        connected = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"),
                None,
            ),
            label="browser_connected",
        )
        caps = connected["payload"]["capabilities"]
        assert caps["resource_metrics"] is False, caps
        assert caps["host_metrics"] is True, caps
        assert connected["payload"]["adapter_name"] == "bloodytabs-chromium-extension/0.4.1", connected
        tui.wait_for(
            lambda msgs, _: any(m.get("payload", {}).get("type") == "tab_snapshot" for m in msgs),
            label="initial tab snapshot",
        )
        browser_pid = find_browser_pid(profile)
        host_pid = find_host_pid(browser_pid)
        host_ticks_before = read_host_cpu_ticks(host_pid)
        assert host_ticks_before is not None

        enable_rid = 900
        enable_started = time.perf_counter()
        tui.send({
            "version": 1,
            "request_id": enable_rid,
            "payload": {"type": "set_metrics_sampling", "enabled": True},
        })
        ack = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == enable_rid),
                None,
            ),
            label="metrics enable ack",
        )
        assert ack["payload"]["type"] == "command_response" and ack["payload"]["ok"] is True, ack
        first = tui.wait_for(
            lambda msgs, _: next(
                (
                    m
                    for m in msgs
                    if m.get("payload", {}).get("type") == "metrics_snapshot"
                ),
                None,
            ),
            label="first metrics snapshot",
        )
        initial_latency_ms = (time.perf_counter() - enable_started) * 1000.0
        first_metrics = first["payload"]["metrics"]
        assert first_metrics["timestamp_ms"] > 0, first_metrics
        assert first_metrics["process_count"] >= 2, first_metrics
        processes = first_metrics["processes"]
        assert len(processes) == first_metrics["process_count"], first_metrics
        browser_mem = first_metrics["browser_memory"]
        assert browser_mem is not None, first_metrics
        assert browser_mem["unit"] == "bytes"
        assert browser_mem["scope"] == "browser"
        assert browser_mem["shared"] is True
        # Browser total is a sum of process RSS; shared pages may be counted
        # more than once, so the aggregate is explicitly marked estimated.
        assert browser_mem["estimated"] is True
        assert browser_mem["value"] > 0
        # First sample has no CPU baseline and must not be fabricated as zero.
        assert first_metrics["browser_cpu"] is None, first_metrics
        snap_pids = set()
        process_mem_sum = 0
        for process in processes:
            pid = process["pid"]
            snap_pids.add(pid)
            assert read_proc_cmdline(pid), f"snapshot process {pid} not live in /proc"
            assert profile in read_proc_cmdline(pid), f"process {pid} does not belong to profile"
            assert process["memory"] is not None, process
            mem = process["memory"]
            assert mem["unit"] == "bytes" and mem["scope"] == "process" and mem["shared"] is True
            assert mem["estimated"] is False
            assert mem["value"] > 0
            process_mem_sum += mem["value"]
            assert process["cpu"] is None, process
        assert process_mem_sum == browser_mem["value"], (process_mem_sum, browser_mem["value"])
        assert browser_pid in snap_pids, (browser_pid, snap_pids)

        # Compare real Linux RSS readings for the live process tree.
        live_rss_sum = 0
        compared = 0
        for process in processes:
            rss = read_proc_rss_bytes(process["pid"])
            if rss is not None:
                compared += 1
                live_rss_sum += rss
                reported = process["memory"]["value"]
                tolerance = max(reported * 0.35, 16 * 1024 * 1024)
                assert abs(reported - rss) <= tolerance, (process["pid"], reported, rss)
        assert compared >= 2
        assert abs(browser_mem["value"] - live_rss_sum) <= max(browser_mem["value"] * 0.35, 32 * 1024 * 1024)
        print(
            f"chromium metrics: first sample {first_metrics['process_count']} processes, "
            f"{browser_mem['value'] / 1048576:.1f} MB RSS reported vs {live_rss_sum / 1048576:.1f} MB live"
        )

        # Wait for a later sample and verify CPU delta values are populated.
        snapshots = []
        def at_least_two_snapshots():
            msgs = [
                m["payload"]["metrics"]
                for m in tui.messages
                if m.get("payload", {}).get("type") == "metrics_snapshot"
            ]
            return msgs if len(msgs) >= 2 else None

        snapshots = tui.wait_for(lambda _m, _c: at_least_two_snapshots(), label="second metrics snapshot", timeout=6.0)
        second_metrics = snapshots[1]
        assert second_metrics["timestamp_ms"] > first_metrics["timestamp_ms"], second_metrics
        assert second_metrics["browser_cpu"] is not None, second_metrics
        browser_cpu = second_metrics["browser_cpu"]
        assert browser_cpu["unit"] == "permille"
        assert browser_cpu["scope"] == "browser"
        assert browser_cpu["shared"] is True
        assert browser_cpu["estimated"] is False
        cpu_processes = [p for p in second_metrics["processes"] if p.get("cpu") is not None]
        assert cpu_processes, second_metrics
        for process in cpu_processes:
            assert process["cpu"]["unit"] == "permille", process
            assert process["cpu"]["scope"] == "process", process
            assert process["cpu"]["shared"] is True, process
        print("chromium metrics: second sample CPU delta and process metrics verified")

        # Measure host collector overhead over several samples.
        measure_start = time.perf_counter()
        while time.perf_counter() - measure_start < max(3.0, (INTERVAL_MS / 1000.0) * 3.0):
            time.sleep(0.1)
        measure_elapsed = time.perf_counter() - measure_start
        host_ticks_after = read_host_cpu_ticks(host_pid)
        assert host_ticks_after is not None
        clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        host_cpu_percent = (host_ticks_after - host_ticks_before) / float(clk_tck) / measure_elapsed * 100.0
        samples = [
            m["payload"]["metrics"]
            for m in tui.messages
            if m.get("payload", {}).get("type") == "metrics_snapshot"
        ]
        assert len(samples) >= 4, len(samples)
        avg_interval_ms = (
            (samples[-1]["timestamp_ms"] - samples[0]["timestamp_ms"]) / float(len(samples) - 1)
        )
        assert INTERVAL_MS * 0.7 <= avg_interval_ms <= INTERVAL_MS * 1.5, avg_interval_ms
        assert host_cpu_percent < 25.0, host_cpu_percent
        print(
            f"chromium metrics: {len(samples)} samples, avg interval {avg_interval_ms:.0f} ms, "
            f"host CPU overhead {host_cpu_percent:.2f}% of one core, initial latency {initial_latency_ms:.0f} ms"
        )

        # Disabling sampling stops host collection cleanly.
        disable_rid = 901
        tui.send({
            "version": 1,
            "request_id": disable_rid,
            "payload": {"type": "set_metrics_sampling", "enabled": False},
        })
        disable_ack = tui.wait_for(
            lambda msgs, _: next(
                (m for m in msgs if m.get("request_id") == disable_rid),
                None,
            ),
            label="metrics disable ack",
        )
        assert disable_ack["payload"]["ok"] is True, disable_ack
        count_after_disable = len([
            m for m in tui.messages if m.get("payload", {}).get("type") == "metrics_snapshot"
        ])
        time.sleep(1.2)
        count_later = len([
            m for m in tui.messages if m.get("payload", {}).get("type") == "metrics_snapshot"
        ])
        assert count_later == count_after_disable, (count_after_disable, count_later)
        print("chromium metrics: disable stops sampling verified")
        print("all Chromium metrics integration tests passed")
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
