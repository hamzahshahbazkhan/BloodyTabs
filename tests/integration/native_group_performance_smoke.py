#!/usr/bin/env python3
"""Measurement-only real-Chromium native group performance audit.

Measures extension startup with/without the tabGroups permission, snapshot
latency with no groups and with a 100-tab/10-group workload, group command and
event-delivery latency, idle browser-tree CPU/protocol wakeups, and browser
reconnect/re-snapshot latency. Prints actual measured values; it only asserts
functional correctness and does not enforce arbitrary latency thresholds.
"""

import json
import os
import shutil
import signal
import socket
import statistics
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
import native_group_chromium_smoke as smoke  # noqa: E402


class TimedTui:
    def __init__(self, path):
        self.path = path
        self.messages = []
        self.received_at = []
        self.connections = []
        self.connection_count = 0
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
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
            with self.cond:
                self.connection_count += 1
                self.connections.append(conn)
                self.cond.notify_all()
            try:
                conn.sendall(base.frame({
                    "version": 1,
                    "payload": {
                        "type": "client_hello",
                        "client_name": "BloodyTabs-GroupPerf",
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
                msg = base.recv_frame(conn)
            except socket.timeout:
                continue
            except (OSError, EOFError, ValueError):
                return
            now = time.perf_counter()
            with self.cond:
                self.messages.append(msg)
                self.received_at.append(now)
                self.cond.notify_all()

    def send(self, obj):
        with self.lock:
            conn = self.connections[-1]
        conn.sendall(base.frame(obj))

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

    def wait_for(self, start_index, predicate, timeout=15.0, label="condition"):
        end = time.time() + timeout
        with self.cond:
            while True:
                for i in range(start_index, len(self.messages)):
                    if predicate(self.messages[i]):
                        return self.messages[i], self.received_at[i], i
                remaining = end - time.time()
                if remaining <= 0:
                    raise AssertionError(f"timed out waiting for {label}")
                self.cond.wait(min(remaining, 0.25))

    def close(self):
        self.stop = True
        self.drop_connections()
        self.server.close()


class ChromiumSession:
    def __init__(self, root, label, extension_dir, browser_id=None):
        self.root = root
        self.label = label
        self.extension_dir = extension_dir
        self.profile = os.path.join(root, f"perf-profile-{label}")
        self.port = None
        self.proc = None
        self.tui = None
        self.log = None
        self.sock_path = os.path.join(root, f"perf-{label}.sock")

    def start(self):
        os.makedirs(os.path.join(self.profile, "NativeMessagingHosts"), exist_ok=True)
        with open(os.path.join(self.profile, "NativeMessagingHosts", "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs group performance host",
                "path": os.path.abspath(base.HOST_BIN),
                "type": "stdio",
                "allowed_origins": [f"chrome-extension://{base.EXTENSION_ID}/"],
            }, f)
        self.port = base.free_port()
        self.tui = TimedTui(self.sock_path)
        env = os.environ.copy()
        env["BLOODYTABS_SOCKET"] = self.sock_path
        self.log = open(os.path.join(self.root, f"perf-{self.label}.log"), "w", encoding="utf-8")
        cmd = [
            base.CHROMIUM_BIN,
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
        t0 = time.perf_counter()
        self.proc = subprocess.Popen(
            cmd, env=env, stdout=self.log, stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        connected, connected_at, _ = self.tui.wait_for(
            0,
            lambda m: m.get("payload", {}).get("type") == "browser_connected",
            timeout=20.0,
            label=f"{self.label} connected",
        )
        snapshot, snapshot_at, _ = self.tui.wait_for(
            0,
            lambda m: m.get("payload", {}).get("type") == "tab_snapshot",
            timeout=20.0,
            label=f"{self.label} initial snapshot",
        )
        end = time.time() + 10.0
        while time.time() < end:
            try:
                base.http_json(self.port, "/json/version")
                break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("devtools port not ready")
        return connected["payload"], snapshot["payload"], (connected_at - t0) * 1000.0, (snapshot_at - t0) * 1000.0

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


def send_command(tui, request_id, payload, timeout=15.0):
    start_index = len(tui.messages)
    sent = time.perf_counter()
    tui.send({"version": 1, "request_id": request_id, "payload": payload})
    msg, at, _ = tui.wait_for(
        start_index,
        lambda m: m.get("request_id") == request_id and m.get("payload", {}).get("type") == "command_response",
        timeout=timeout,
        label=f"command response {payload.get('type')}",
    )
    return msg, (at - sent) * 1000.0


def request_snapshot(tui, request_id, timeout=15.0):
    start_index = len(tui.messages)
    sent = time.perf_counter()
    tui.send({"version": 1, "request_id": request_id, "payload": {"type": "request_snapshot"}})
    msg, at, _ = tui.wait_for(
        start_index,
        lambda m: m.get("request_id") == request_id and m.get("payload", {}).get("type") == "tab_snapshot",
        timeout=timeout,
        label=f"snapshot {request_id}",
    )
    return msg["payload"], (at - sent) * 1000.0


def wait_snapshot(tui, request_id_ref, predicate, label, timeout=20.0):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        request_id_ref[0] += 1
        last, _ = request_snapshot(tui, request_id_ref[0])
        if predicate(last):
            return last
        time.sleep(0.05)
    raise AssertionError(f"timed out waiting for snapshot {label}; last={json.dumps(last)[:1000]}")


def percentiles(values):
    ordered = sorted(values)
    if not ordered:
        return 0.0, 0.0, 0.0
    median = statistics.median(ordered)
    p95_idx = min(len(ordered) - 1, max(0, int(round(len(ordered) * 0.95)) - 1))
    return median, ordered[p95_idx], max(ordered)


def proc_ticks_map():
    clk = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
    result = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            raw = open(f"/proc/{name}/stat", encoding="utf-8").read()
        except OSError:
            continue
        rparen = raw.rfind(")")
        comm = raw[raw.find("(") + 1:rparen]
        fields = raw[rparen + 2:].split()
        if len(fields) < 13:
            continue
        ppid = int(fields[1])
        ticks = int(fields[11]) + int(fields[12])
        result[int(name)] = (ppid, ticks, comm)
    return result, clk


def tree_ticks(root_pid):
    procs, clk = proc_ticks_map()
    children = {}
    for pid, (ppid, ticks, comm) in procs.items():
        children.setdefault(ppid, []).append(pid)
    seen = set()
    stack = [root_pid]
    total = 0
    host_total = 0
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        entry = procs.get(pid)
        if entry:
            total += entry[1]
            if entry[2] == "bloodytabs-host":
                host_total += entry[1]
        stack.extend(children.get(pid, []))
    return total, host_total, clk


def startup_trials(root, label, extension_dir, count=3):
    connects = []
    snapshots = []
    for i in range(count):
        session = ChromiumSession(root, f"{label}-{i}", extension_dir)
        try:
            connected, snapshot, connect_ms, snapshot_ms = session.start()
            caps = connected.get("capabilities", {})
            assert "tab_group_metadata" in caps
            if caps.get("tab_group_metadata"):
                assert "groups" in snapshot
            else:
                assert "groups" not in snapshot
            connects.append(connect_ms)
            snapshots.append(snapshot_ms)
        finally:
            session.stop()
    return statistics.median(connects), statistics.median(snapshots), connects, snapshots


def measure_idle(tui, session, seconds=2.0):
    time.sleep(1.5)
    with tui.lock:
        messages_before = len(tui.messages)
    ticks_before, host_before, clk = tree_ticks(session.proc.pid)
    started = time.perf_counter()
    time.sleep(seconds)
    elapsed = time.perf_counter() - started
    ticks_after, host_after, _ = tree_ticks(session.proc.pid)
    with tui.lock:
        messages_after = len(tui.messages)
    return {
        "protocol_messages": messages_after - messages_before,
        "browser_tree_cpu_percent": (ticks_after - ticks_before) / float(clk) / elapsed * 100.0,
        "host_cpu_percent": (host_after - host_before) / float(clk) / elapsed * 100.0,
        "host_ticks": host_after - host_before,
    }


def run_main_measurement(root):
    session = ChromiumSession(root, "main", base.EXTENSION_DIR)
    result = {}
    try:
        connected, initial_snapshot, connect_ms, snapshot_ms = session.start()
        caps = connected["capabilities"]
        assert caps.get("tab_group_metadata") is True
        tui = session.tui
        browser_id = connected["browser_id"]
        assert initial_snapshot.get("groups") == []
        result["startup_connect_ms"] = connect_ms
        result["startup_snapshot_ms"] = snapshot_ms

        # Empty snapshot latency.
        empty_latencies = []
        for i in range(20):
            _, latency = request_snapshot(tui, 1000 + i)
            empty_latencies.append(latency)
        result["empty_snapshot"] = percentiles(empty_latencies)
        result["idle_empty"] = measure_idle(tui, session, seconds=2.0)

        # Build a real 100-tab / 10-group workload.
        for i in range(100):
            title = f"Perf Tab {i:03d}"
            url = "data:text/html,<title>" + urllib.parse.quote(title) + "</title>" + urllib.parse.quote(title)
            base.http_json(session.port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")
        # Close the initial about:blank target, leaving 100 workload tabs.
        targets = json.loads(base.http_json(session.port, "/json/list"))
        for target in targets:
            if target.get("url") == "about:blank":
                try:
                    base.http_json(session.port, "/json/close/" + target["id"])
                except Exception:
                    pass
                break
        rid = [2000]
        workload_snapshot = wait_snapshot(
            tui, rid,
            lambda s: len(s.get("tabs", [])) == 100
            and len({t.get("window_id") for t in s.get("tabs", [])}) == 1
            and all(t.get("loading") is False for t in s.get("tabs", [])),
            "100 loaded tabs in one window",
            timeout=45.0,
        )
        tabs = workload_snapshot["tabs"]
        assert len(tabs) == 100

        create_latencies = []
        group_ids = []
        colors = ["blue", "green", "red", "yellow", "purple", "pink", "cyan", "orange", "grey", "blue"]
        for g in range(10):
            subset = tabs[g * 10:(g + 1) * 10]
            rid[0] += 1
            msg, latency = send_command(
                tui, rid[0],
                {
                    "type": "create_tab_group",
                    "tab_ids": [t["id"] for t in subset],
                    "title": f"Perf Group {g}",
                    "color": colors[g],
                },
            )
            assert msg["payload"]["ok"] is True, msg
            create_latencies.append(latency)
            group_ids.append(msg["payload"]["tab_group_id"])
        result["create_group"] = percentiles(create_latencies)
        workload_snapshot = wait_snapshot(
            tui, rid,
            lambda s: len(s.get("groups", [])) == 10
            and len([t for t in s.get("tabs", []) if t.get("group_id")]) == 100,
            "10 groups / 100 grouped tabs",
            timeout=20.0,
        )
        result["workload_tabs"] = len(workload_snapshot.get("tabs", []))
        result["workload_groups"] = len(workload_snapshot.get("groups", []))

        # Snapshot latency with many groups.
        snapshot_latencies = []
        for i in range(20):
            _, latency = request_snapshot(tui, 3000 + i)
            snapshot_latencies.append(latency)
        result["grouped_snapshot"] = percentiles(snapshot_latencies)

        # Metadata update command + event latency.
        gid0 = group_ids[0]
        update_resp_latencies = []
        update_event_latencies = []
        for i in range(10):
            start_index = len(tui.messages)
            rid[0] += 1
            title = f"Perf Renamed {i % 2}"
            sent = time.perf_counter()
            tui.send({
                "version": 1,
                "request_id": rid[0],
                "payload": {"type": "update_tab_group", "group_id": gid0, "title": title},
            })
            msg, resp_at, _ = tui.wait_for(
                start_index,
                lambda m, want=rid[0]: m.get("request_id") == want and m.get("payload", {}).get("type") == "command_response",
                timeout=15.0,
                label="update response",
            )
            assert msg["payload"]["ok"] is True, msg
            update_resp_latencies.append((resp_at - sent) * 1000.0)
            _, ev_at, _ = tui.wait_for(
                start_index,
                lambda m, want=title: m.get("payload", {}).get("type") == "tab_group_updated"
                and m.get("payload", {}).get("group", {}).get("id") == gid0
                and m.get("payload", {}).get("group", {}).get("title") == want,
                timeout=15.0,
                label="update event",
            )
            update_event_latencies.append((ev_at - sent) * 1000.0)
        result["update_group_response"] = percentiles(update_resp_latencies)
        result["update_group_event"] = percentiles(update_event_latencies)

        # Membership remove/add command + event latency.
        member_tab = tabs[0]["id"]
        add_resp_latencies = []
        add_event_latencies = []
        remove_resp_latencies = []
        remove_event_latencies = []
        for cycle in range(5):
            start_index = len(tui.messages)
            rid[0] += 1
            sent = time.perf_counter()
            tui.send({
                "version": 1,
                "request_id": rid[0],
                "payload": {"type": "remove_tabs_from_group", "tab_ids": [member_tab]},
            })
            msg, resp_at, _ = tui.wait_for(
                start_index,
                lambda m, want=rid[0]: m.get("request_id") == want and m.get("payload", {}).get("type") == "command_response",
                timeout=15.0,
                label="remove tabs response",
            )
            assert msg["payload"]["ok"] is True, msg
            remove_resp_latencies.append((resp_at - sent) * 1000.0)
            _, ev_at, _ = tui.wait_for(
                start_index,
                lambda m: m.get("payload", {}).get("type") == "tab_updated"
                and m.get("payload", {}).get("tab", {}).get("id") == member_tab
                and m.get("payload", {}).get("tab", {}).get("group_id") is None,
                timeout=15.0,
                label="remove tabs membership event",
            )
            remove_event_latencies.append((ev_at - sent) * 1000.0)

            start_index = len(tui.messages)
            rid[0] += 1
            sent = time.perf_counter()
            tui.send({
                "version": 1,
                "request_id": rid[0],
                "payload": {"type": "add_tabs_to_group", "group_id": gid0, "tab_ids": [member_tab]},
            })
            msg, resp_at, _ = tui.wait_for(
                start_index,
                lambda m, want=rid[0]: m.get("request_id") == want and m.get("payload", {}).get("type") == "command_response",
                timeout=15.0,
                label="add tabs response",
            )
            assert msg["payload"]["ok"] is True, msg
            add_resp_latencies.append((resp_at - sent) * 1000.0)
            _, ev_at, _ = tui.wait_for(
                start_index,
                lambda m: m.get("payload", {}).get("type") == "tab_updated"
                and m.get("payload", {}).get("tab", {}).get("id") == member_tab
                and m.get("payload", {}).get("tab", {}).get("group_id") == gid0,
                timeout=15.0,
                label="add tabs membership event",
            )
            add_event_latencies.append((ev_at - sent) * 1000.0)
        result["add_group_tabs_response"] = percentiles(add_resp_latencies)
        result["add_group_tabs_event"] = percentiles(add_event_latencies)
        result["remove_group_tabs_response"] = percentiles(remove_resp_latencies)
        result["remove_group_tabs_event"] = percentiles(remove_event_latencies)

        # Idle: no protocol messages/wakeups, browser tree and host CPU ticks.
        result["idle_workload"] = measure_idle(tui, session, seconds=3.0)

        # Reconnect with active groups: time to reconnect and fresh snapshot.
        with tui.lock:
            old_connections = tui.connection_count
            old_snapshots = sum(1 for m in tui.messages if m.get("payload", {}).get("type") == "tab_snapshot")
        drop_index = len(tui.messages)
        drop_at = time.perf_counter()
        tui.drop_connections()
        end = time.time() + 15.0
        with tui.cond:
            while tui.connection_count <= old_connections:
                remaining = end - time.time()
                if remaining <= 0:
                    raise AssertionError("reconnect timed out")
                tui.cond.wait(min(remaining, 0.25))
            reconnect_at = time.perf_counter()
        snapshot_msg, snapshot_at, _ = tui.wait_for(
            drop_index,
            lambda m: m.get("payload", {}).get("type") == "tab_snapshot"
            and len(m.get("payload", {}).get("groups", [])) == 10,
            timeout=15.0,
            label="reconnect grouped snapshot",
        )
        # The predicate above cannot use dynamic count reliably; wait for fresh grouped snapshot another way.
        result["reconnect_connection_ms"] = (reconnect_at - drop_at) * 1000.0
        result["reconnect_snapshot_ms"] = (snapshot_at - drop_at) * 1000.0
        assert len(snapshot_msg["payload"].get("groups", [])) == 10
        assert len([t for t in snapshot_msg["payload"].get("tabs", []) if t.get("group_id")]) == 100

        # Remove one group command latency after reconnect.
        rid[0] += 1
        start_index = len(tui.messages)
        sent = time.perf_counter()
        tui.send({
            "version": 1,
            "request_id": rid[0],
            "payload": {"type": "remove_tab_group", "group_id": gid0},
        })
        msg, resp_at, _ = tui.wait_for(
            start_index,
            lambda m, want=rid[0]: m.get("request_id") == want and m.get("payload", {}).get("type") == "command_response",
            timeout=15.0,
            label="remove group response",
        )
        assert msg["payload"]["ok"] is True, msg
        _, ev_at, _ = tui.wait_for(
            start_index,
            lambda m: m.get("payload", {}).get("type") == "tab_group_removed"
            and m.get("payload", {}).get("group_id") == gid0,
            timeout=15.0,
            label="remove group event",
        )
        result["remove_group_response"] = (resp_at - sent) * 1000.0
        result["remove_group_event"] = (ev_at - sent) * 1000.0
        final_snapshot = wait_snapshot(
            tui, rid,
            lambda s: len(s.get("groups", [])) == 9 and len(s.get("tabs", [])) == 100,
            "after removing one group",
            timeout=15.0,
        )
        assert len([t for t in final_snapshot["tabs"] if t.get("group_id")]) == 90
        result["browser_id"] = browser_id
        return result
    finally:
        session.stop()


def fmt_stat(name, stats):
    median, p95, maximum = stats
    return f"{name}_median_ms={median:.3f} {name}_p95_ms={p95:.3f} {name}_max_ms={maximum:.3f}"


def main():
    if not os.path.isfile(base.HOST_BIN) or not os.access(base.HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {base.HOST_BIN}", file=sys.stderr)
        return 2
    if shutil.which(base.CHROMIUM_BIN) is None and not os.path.isfile(base.CHROMIUM_BIN):
        print(f"error: Chromium binary not found: {base.CHROMIUM_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-group-perf-")
    try:
        with_perm_ext = base.EXTENSION_DIR
        without_perm_ext = smoke.make_without_permission_extension(root)
        with_connect, with_snapshot, wc, ws = startup_trials(root, "withperm", with_perm_ext, count=3)
        no_connect, no_snapshot, nc, ns = startup_trials(root, "noperm", without_perm_ext, count=3)
        print(f"GROUP_PERF startup_with_permission connect_median_ms={with_connect:.1f} snapshot_median_ms={with_snapshot:.1f} connects={','.join(f'{v:.1f}' for v in wc)} snapshots={','.join(f'{v:.1f}' for v in ws)}")
        print(f"GROUP_PERF startup_without_permission connect_median_ms={no_connect:.1f} snapshot_median_ms={no_snapshot:.1f} connects={','.join(f'{v:.1f}' for v in nc)} snapshots={','.join(f'{v:.1f}' for v in ns)}")
        result = run_main_measurement(root)
        print(f"GROUP_PERF workload tabs={result['workload_tabs']} groups={result['workload_groups']}")
        print(f"GROUP_PERF startup_main connect_ms={result['startup_connect_ms']:.1f} snapshot_ms={result['startup_snapshot_ms']:.1f}")
        print("GROUP_PERF empty_snapshot " + fmt_stat("empty_snapshot", result["empty_snapshot"]))
        print("GROUP_PERF grouped_100tabs_10groups " + fmt_stat("grouped_snapshot", result["grouped_snapshot"]))
        print("GROUP_PERF create_group " + fmt_stat("create_group", result["create_group"]))
        print("GROUP_PERF update_group_response " + fmt_stat("update_group_response", result["update_group_response"]))
        print("GROUP_PERF update_group_event " + fmt_stat("update_group_event", result["update_group_event"]))
        print("GROUP_PERF add_group_tabs_response " + fmt_stat("add_group_tabs_response", result["add_group_tabs_response"]))
        print("GROUP_PERF add_group_tabs_event " + fmt_stat("add_group_tabs_event", result["add_group_tabs_event"]))
        print("GROUP_PERF remove_group_tabs_response " + fmt_stat("remove_group_tabs_response", result["remove_group_tabs_response"]))
        print("GROUP_PERF remove_group_tabs_event " + fmt_stat("remove_group_tabs_event", result["remove_group_tabs_event"]))
        print(f"GROUP_PERF remove_group_response_ms={result['remove_group_response']:.3f} remove_group_event_ms={result['remove_group_event']:.3f}")
        ie = result["idle_empty"]
        iw = result["idle_workload"]
        print(f"GROUP_PERF idle_empty protocol_messages={ie['protocol_messages']} browser_tree_cpu_percent={ie['browser_tree_cpu_percent']:.2f} host_cpu_percent={ie['host_cpu_percent']:.2f} host_ticks={ie['host_ticks']}")
        print(f"GROUP_PERF idle_workload protocol_messages={iw['protocol_messages']} browser_tree_cpu_percent={iw['browser_tree_cpu_percent']:.2f} host_cpu_percent={iw['host_cpu_percent']:.2f} host_ticks={iw['host_ticks']}")
        print(f"GROUP_PERF reconnect connection_ms={result['reconnect_connection_ms']:.1f} snapshot_ms={result['reconnect_snapshot_ms']:.1f}")
        print("native group performance audit: ok")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
