#!/usr/bin/env python3
"""Startup and first-snapshot latency audit for BloodyTabs.

Measures process launch -> initial TUI frame separately from launch -> first
populated browser frame, with optional BLOODYTABS_STARTUP_TRACE instrumentation
in the Blood TUI/native host and a temporary console-trace injection in a copy
of the Chromium extension (never modifying the repository extension).

Suites:
  real       Real headless Chromium profiles (browser-first warm/repeated/cold
             and multi-instance) with measured extension/transport phases.
  synthetic  Real bloodytabs host processes fed by a Python fake browser pipe
             for 0/10/100/1000/5000 tabs, single and two simultaneous
             instances, plus an asymmetric slow-second-instance check.

All browser data uses temporary profiles/HOME directories and is removed at the
end of each trial.
"""

import argparse
import fcntl
import json
import os
import pty
import random
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
EXTENSION_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"


def frame_bytes(obj):
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def read_exact_stream(stream, n):
    buf = b""
    while len(buf) < n:
        chunk = stream.read(n - len(buf))
        if not chunk:
            raise EOFError("pipe closed")
        buf += chunk
    return buf


def recv_frame_stream(stream):
    length = struct.unpack("<I", read_exact_stream(stream, 4))[0]
    return json.loads(read_exact_stream(stream, length).decode("utf-8"))


def free_port():
    s = __import__("socket").socket(__import__("socket").AF_INET, __import__("socket").SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def parse_trace(path):
    events = []
    if not os.path.exists(path):
        return events
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        if not line:
            continue
        parts = line.split(" ", 1)
        if len(parts) != 2:
            continue
        try:
            ns = int(parts[0])
        except ValueError:
            continue
        events.append((ns, parts[1]))
    events.sort(key=lambda item: item[0])
    return events


def first_trace(events, prefix, start_ns=None, end_ns=None):
    for ns, label in events:
        if (start_ns is None or ns >= start_ns) and (end_ns is None or ns <= end_ns) and label.startswith(prefix):
            return ns, label
    return None, None


def trace_ms(value, origin):
    return None if value is None else round((value - origin) / 1_000_000.0, 3)


class TuiProc:
    def __init__(self, tui_bin, args, sock_path, trace_path, needles=None, env_extra=None, env_remove=()):
        self.needles = [n.encode("utf-8") for n in (needles or [])]
        self.raw = bytearray()
        self.lock = threading.Lock()
        self.first_output = None
        self.initial_frame = None
        self.populated = {}
        self.stop = False
        env = os.environ.copy()
        env.update({
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            "BLOODYTABS_SOCKET": sock_path,
            "BLOODYTABS_STARTUP_TRACE": trace_path,
        })
        for name in env_remove:
            env.pop(name, None)
        if env_extra:
            env.update(env_extra)
        self.t0 = time.monotonic_ns()
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(tui_bin, ["bloodytabs"] + args, env)
        self.pid = pid
        self.fd = fd
        try:
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 36, 160, 0, 0))
        except OSError:
            pass
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        while not self.stop:
            try:
                ready, _, _ = select.select([self.fd], [], [], 0.01)
            except (OSError, ValueError):
                return
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                return
            if not chunk:
                return
            now = time.monotonic_ns()
            with self.lock:
                if self.first_output is None:
                    self.first_output = now
                self.raw.extend(chunk)
                if self.initial_frame is None and b"BloodyTabs" in self.raw:
                    self.initial_frame = now
                for needle in self.needles:
                    if needle not in self.populated and needle in self.raw:
                        self.populated[needle] = now

    def bytes_contain(self, needle):
        with self.lock:
            return needle.encode("utf-8") in self.raw

    def wait_needle(self, needle, timeout=12.0):
        end = time.time() + timeout
        encoded = needle.encode("utf-8")
        while time.time() < end:
            with self.lock:
                if encoded in self.raw:
                    return self.populated.get(encoded)
            time.sleep(0.002)
        raise AssertionError(f"TUI did not display {needle!r}; raw tail={bytes(self.raw[-1200:])!r}")

    def wait_populated(self, timeout=12.0):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if self.populated:
                    return self.populated
            time.sleep(0.002)
        raise AssertionError("TUI did not display any populated frame")

    def quit(self):
        try:
            os.write(self.fd, b"q")
        except OSError:
            pass
        end = time.time() + 5.0
        status = None
        while time.time() < end:
            try:
                waited, st = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                break
            if waited == self.pid:
                status = st
                break
            time.sleep(0.01)
        self.stop = True
        try:
            self.thread.join(timeout=0.3)
        except RuntimeError:
            pass
        try:
            os.close(self.fd)
        except OSError:
            pass
        if status is None:
            try:
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
            except OSError:
                pass
        return status


class BrowserProc:
    def __init__(self, chromium_bin, extension_dir, root, host_bin, trace_path, label, extra_urls=None):
        self.label = label
        self.profile = os.path.join(root, f"profile-{label}")
        manifest_dir = os.path.join(self.profile, "NativeMessagingHosts")
        os.makedirs(manifest_dir, exist_ok=True)
        with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
            json.dump({
                "name": "com.bloodytabs.host",
                "description": "BloodyTabs startup audit host",
                "path": os.path.abspath(host_bin),
                "type": "stdio",
                "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
            }, f)
        self.port = free_port()
        self.extension_events = []
        self.lock = threading.Lock()
        self.stop = False
        env = os.environ.copy()
        env.update({
            "BLOODYTABS_SOCKET": os.path.join(root, "bridge.sock"),
            "BLOODYTABS_STARTUP_TRACE": trace_path,
        })
        self.env = env
        self.log = open(os.path.join(root, f"chromium-{label}.log"), "wb")
        cmd = [
            chromium_bin,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--enable-logging=stderr",
            "--v=1",
            f"--user-data-dir={self.profile}",
            f"--disable-extensions-except={extension_dir}",
            f"--load-extension={extension_dir}",
            f"--remote-debugging-port={self.port}",
            "--remote-allow-origins=*",
        ] + (extra_urls or ["about:blank"])
        self.t0 = time.monotonic_ns()
        self.proc = subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            preexec_fn=os.setsid,
        )
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        for raw_line in self.proc.stdout:
            now = time.monotonic_ns()
            if b"BT_TRACE" in raw_line:
                match = re.search(rb"BT_TRACE ([A-Za-z0-9_]+)", raw_line)
                if match:
                    with self.lock:
                        self.extension_events.append((now, match.group(1).decode("ascii")))

    def wait_debug(self, timeout=15.0):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise AssertionError(f"Chromium {self.label} exited early: {self.proc.returncode}")
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=1).read()
                return
            except Exception:
                time.sleep(0.02)
        raise AssertionError(f"Chromium {self.label} debugging endpoint not ready")

    def new_tab(self, url):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/json/new?" + urllib.parse.quote(url, safe=""),
            method="PUT",
        )
        urllib.request.urlopen(req, timeout=10).read()

    def list_targets(self):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=5) as response:
                return json.loads(response.read())
        except Exception:
            return []

    def create_tabs(self, count, prefix):
        if count <= 0:
            return []
        titles = []
        for i in range(count):
            title = f"{prefix} {i}"
            titles.append(title)
            url = f"data:text/html,<title>{urllib.parse.quote(title)}</title>{urllib.parse.quote(title)}"
            self.new_tab(url)
        end = time.time() + 15.0
        while time.time() < end:
            present = {t.get("title") for t in self.list_targets()}
            if all(title in present for title in titles):
                break
            time.sleep(0.05)
        else:
            raise AssertionError(f"created tabs did not load in Chromium {self.label}")
        return titles

    def ext_events_between(self, start_ns, end_ns=None):
        with self.lock:
            return [(ns, label) for ns, label in self.extension_events
                    if ns >= start_ns and (end_ns is None or ns <= end_ns)]

    def kill(self):
        self.stop = True
        if self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
            except OSError:
                pass
            try:
                self.proc.wait(timeout=4)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except OSError:
                    pass
                try:
                    self.proc.wait(timeout=2)
                except Exception:
                    pass
        try:
            if self.proc.stdout:
                self.proc.stdout.close()
        except OSError:
            pass
        try:
            self.thread.join(timeout=0.5)
        except RuntimeError:
            pass
        try:
            self.log.close()
        except OSError:
            pass


def instrument_extension(src_dir, dest_dir):
    """Copy extension and inject console trace statements (measurement only)."""
    shutil.copytree(src_dir, dest_dir)
    bg_path = os.path.join(dest_dir, "background.js")
    bg = open(bg_path, encoding="utf-8").read()

    def replace_once(needle, replacement):
        nonlocal bg
        count = bg.count(needle)
        if count != 1:
            raise AssertionError(f"extension instrumentation marker count={count}: {needle!r}")
        bg = bg.replace(needle, replacement, 1)

    replace_once("'use strict';", "'use strict';\nconsole.log('BT_TRACE adapter_script_start');")
    replace_once(
        "function connectNative() {\n  if (activeConnection) return;\n  let port;",
        "function connectNative() {\n  if (activeConnection) return;\n  console.log('BT_TRACE connect_native_call');\n  let port;",
    )
    replace_once(
        "  const conn = { port, sequence: 0, lastGroups: new Map(), removedGroups: new Set() };\n  activeConnection = conn;",
        "  const conn = { port, sequence: 0, lastGroups: new Map(), removedGroups: new Set() };\n  activeConnection = conn;\n  console.log('BT_TRACE native_port_created');",
    )
    replace_once(
        "  port.onMessage.addListener((message) => {\n    enqueue(() => handleNativeMessage(conn, message));",
        "  port.onMessage.addListener((message) => {\n    if (message && message.payload && message.payload.type === 'client_hello') console.log('BT_TRACE client_hello_port_event');\n    enqueue(() => handleNativeMessage(conn, message));",
    )
    replace_once(
        "  port.onDisconnect.addListener(() => {\n    void chrome.runtime.lastError;",
        "  port.onDisconnect.addListener(() => {\n    console.log('BT_TRACE native_port_disconnect');\n    void chrome.runtime.lastError;",
    )
    replace_once(
        "async function sendConnected(conn) {\n  await refreshGroupCapabilities();\n  const browserId = await getBrowserId();",
        "async function sendConnected(conn) {\n  console.log('BT_TRACE send_connected_start');\n  await refreshGroupCapabilities();\n  const browserId = await getBrowserId();\n  console.log('BT_TRACE browser_id_ready');",
    )
    replace_once(
        "    capabilities: capabilities(),\n  });\n}",
        "    capabilities: capabilities(),\n  });\n  console.log('BT_TRACE browser_connected_posted');\n}",
    )
    replace_once(
        "async function sendSnapshot(conn, requestId = undefined) {\n  await ensureGroupCapabilities();\n  const browserId = await getBrowserId();",
        "async function sendSnapshot(conn, requestId = undefined) {\n  console.log('BT_TRACE send_snapshot_start');\n  await ensureGroupCapabilities();\n  const browserId = await getBrowserId();",
    )
    replace_once(
        "    tabs = await chrome.tabs.query({});",
        "    console.log('BT_TRACE tabs_query_start');\n    tabs = await chrome.tabs.query({});\n    console.log('BT_TRACE tabs_query_done');",
    )
    replace_once(
        "  postEnvelope(conn, payload, requestId);",
        "  postEnvelope(conn, payload, requestId);\n  console.log('BT_TRACE tab_snapshot_posted');",
    )
    replace_once(
        "  if (type === 'client_hello') {\n    await sendSnapshot(conn);",
        "  if (type === 'client_hello') {\n    console.log('BT_TRACE client_hello_received');\n    await sendSnapshot(conn);",
    )
    open(bg_path, "w", encoding="utf-8").write(bg)
    return dest_dir


def collect_metrics(t_origin, trace_events, ext_events, tui, needles, prefix_trace_start=None):
    start = prefix_trace_start if prefix_trace_start is not None else t_origin
    def ev(label):
        ns, _ = first_trace(trace_events, label, start)
        return ns
    def ext(label):
        for ns, name in ext_events:
            if ns >= start and name == label:
                return ns
        return None
    initial = getattr(tui, "initial_frame", None) if tui is not None else None
    if initial is None:
        initial = ev("initial_tui_frame_drawn")
    first_snap = ev("first_snapshot_frame_drawn")
    first_pop = ev("first_populated_frame_drawn")
    harness_pop = None
    if tui is not None and tui.populated:
        harness_pop = min(tui.populated.values())
    if first_pop is None:
        first_pop = first_snap
    return {
        "tui_process_started_ms": trace_ms(ev("tui_process_started"), t_origin),
        "transport_worker_started_ms": trace_ms(ev("transport_worker_started"), t_origin),
        "initial_tui_frame_ms": trace_ms(initial, t_origin),
        "initial_tui_frame_pty_ms": trace_ms(getattr(tui, "initial_frame", None) if tui else None, t_origin),
        "native_host_started_ms": trace_ms(ev("native_host_started"), t_origin),
        "native_host_socket_connected_ms": trace_ms(ev("native_host_socket_connected"), t_origin),
        "native_host_socket_reconnected_ms": trace_ms(ev("native_host_socket_reconnected"), t_origin),
        "native_host_connection_accepted_ms": trace_ms(ev("native_host_connection_accepted"), t_origin),
        "client_hello_port_event_ms": trace_ms(ext("client_hello_port_event"), t_origin),
        "client_hello_received_ms": trace_ms(ext("client_hello_received"), t_origin),
        "snapshot_request_sent_ms": trace_ms(ev("snapshot_request_forwarded_host"), t_origin),
        "tabs_query_start_ms": trace_ms(ext("tabs_query_start"), t_origin),
        "browser_snapshot_collected_ms": trace_ms(ext("tabs_query_done"), t_origin),
        "tab_snapshot_posted_ms": trace_ms(ext("tab_snapshot_posted"), t_origin),
        "browser_connected_worker_ms": trace_ms(ev("browser_connected_worker"), t_origin),
        "browser_connected_posted_ms": trace_ms(ext("browser_connected_posted"), t_origin),
        "snapshot_received_host_ms": trace_ms(ev("snapshot_received_host"), t_origin),
        "snapshot_forwarded_host_ms": trace_ms(ev("snapshot_forwarded_host"), t_origin),
        "snapshot_received_worker_ms": trace_ms(ev("snapshot_received_worker"), t_origin),
        "snapshot_entered_ui_ms": trace_ms(ev("snapshot_entered_ui"), t_origin),
        "snapshot_decoded_ms": trace_ms(ev("snapshot_decoded"), t_origin),
        "snapshot_reconciled_ms": trace_ms(ev("snapshot_reconciled"), t_origin),
        "first_snapshot_frame_ms": trace_ms(first_snap, t_origin),
        "first_populated_frame_ms": trace_ms(first_pop, t_origin),
        "first_populated_frame_pty_ms": trace_ms(harness_pop, t_origin),
        "ext_adapter_script_start_ms": trace_ms(ext("adapter_script_start"), t_origin),
        "ext_connect_native_call_ms": trace_ms(ext("connect_native_call"), t_origin),
        "ext_native_port_created_ms": trace_ms(ext("native_port_created"), t_origin),
    }


def run_real_case(tui_bin, host_bin, chromium_bin, extension_src, root_base, case, tabs, repeats, trace_dir):
    debug_on = False  # set by main via global-ish attr below if desired
    case_root = tempfile.mkdtemp(prefix=f"bt-start-{case}-", dir=root_base)
    trace_path = os.path.join(case_root, "trace.log")
    sock_path = os.path.join(case_root, "bridge.sock")
    ext_dir = instrument_extension(extension_src, os.path.join(case_root, "ext"))
    rows = []
    browsers = []
    prefix = "AuditTab"
    try:
        if case == "cold_tui_first":
            tui = TuiProc(tui_bin, ["--multi", "--socket", sock_path], sock_path, trace_path, ["about:blank"])
            t_launch = tui.t0
            end = time.time() + 8.0
            while time.time() < end and not os.path.exists(sock_path):
                time.sleep(0.002)
            browser = BrowserProc(chromium_bin, ext_dir, case_root, host_bin, trace_path, "a")
            browsers.append(browser)
            browser.wait_debug()
            browser.wait_debug()
            tui.wait_needle("about:blank", timeout=12.0)
            events = parse_trace(trace_path)
            data = collect_metrics(t_launch, events, browser.ext_events_between(t_launch - 500_000_000), tui, ["about:blank"])
            data.update({"case": case, "tabs": 0, "instances": 1, "browser_launch_ms": trace_ms(browser.t0, t_launch)})
            rows.append(data)
            tui.quit()
        elif case in ("warm_browser_first", "warm_repeated"):
            browser = BrowserProc(chromium_bin, ext_dir, case_root, host_bin, trace_path, "a")
            browsers.append(browser)
            browser.wait_debug()
            titles = browser.create_tabs(tabs, prefix) if tabs > 0 else []
            needle = titles[0] if titles else "about:blank"
            # Allow the extension/native host to finish browser startup before
            # launching the TUI (the browser is intentionally already running).
            time.sleep(1.2)
            trials = repeats if case == "warm_repeated" else 1
            for rep in range(trials):
                if rep > 0:
                    time.sleep(0.05 + 0.15 * rep)
                tui = TuiProc(tui_bin, ["--multi", "--socket", sock_path], sock_path, trace_path, [needle])
                t_launch = tui.t0
                tui.wait_needle(needle, timeout=8.0)
                events = parse_trace(trace_path)
                # Restrict to events from this launch onward.
                data = collect_metrics(t_launch, events, browser.ext_events_between(t_launch - 2_000_000), tui, [needle])
                data.update({"case": case, "trial": rep, "tabs": tabs, "instances": 1})
                rows.append(data)
                if rep + 1 < trials or case == "warm_repeated":
                    tui.quit()
                    time.sleep(0.05)
                else:
                    tui.quit()
        elif case == "warm_multi":
            titles_by_browser = []
            for label in ("a", "b"):
                browser = BrowserProc(chromium_bin, ext_dir, case_root, host_bin, trace_path, label)
                browsers.append(browser)
                browser.wait_debug()
                titles = browser.create_tabs(tabs, f"Audit{label.upper()}")
                titles_by_browser.append(titles[:1] if titles else ["about:blank"])
            time.sleep(1.2)
            needles = [titles_by_browser[0][0], titles_by_browser[1][0]]
            tui = TuiProc(tui_bin, ["--multi", "--socket", sock_path], sock_path, trace_path, needles)
            t_launch = tui.t0
            for needle in needles:
                tui.wait_needle(needle, timeout=10.0)
            events = parse_trace(trace_path)
            ext_events = []
            for browser in browsers:
                ext_events.extend(browser.ext_events_between(t_launch - 2_000_000))
            data = collect_metrics(t_launch, events, ext_events, tui, needles)
            data.update({"case": case, "tabs": tabs, "instances": 2,
                         "all_populated_pty_ms": trace_ms(max(tui.populated.values()), t_launch)})
            rows.append(data)
            tui.quit()
        else:
            raise AssertionError(f"unknown real case {case}")
    finally:
        for browser in browsers:
            browser.kill()
        shutil.rmtree(case_root, ignore_errors=True)
    return rows


def make_synthetic_snapshot(browser_id, count, prefix):
    tabs = []
    for i in range(count):
        tabs.append({
            "id": f"{browser_id}:tab:{i}",
            "browser_id": browser_id,
            "window_id": f"{browser_id}:win:{(i // 50) + 1}",
            "index": i % 50,
            "title": f"{prefix} Tab {i}",
            "url": f"https://startup-{i % 17}.example.test/{i}",
            "domain": f"startup-{i % 17}.example.test",
            "active": i == 0,
            "pinned": i % 11 == 0,
            "discarded": i % 13 == 0,
            "audible": False,
            "loading": False,
            "last_accessed_ms": 1_700_000_000_000 + i,
        })
    return {
        "version": 1,
        # Mirror the current adapters: `groups` is present on every snapshot
        # (empty array when none), which must stay on the strict fast decoder.
        "payload": {"type": "tab_snapshot", "tabs": tabs, "groups": []},
    }


def synthetic_connected(browser_id, label):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": f"Synthetic {label}",
            "adapter_name": "bloodytabs-startup-audit/0.1.0",
            "browser_family": "chromium",
            "capabilities": {
                "tab_events": True,
                "tab_snapshot": True,
                "activate_tab": True,
                "close_tab": True,
                "move_tab": True,
                "move_tab_to_new_window": True,
                "pin_tab": True,
                "discard_tab": True,
                "focus_window": True,
                "restore_closed": True,
                "resource_metrics": False,
                "host_metrics": False,
                "favicon_metadata": True,
                "last_accessed": True,
            },
        },
    }


def run_synthetic_case(tui_bin, host_bin, root_base, case, tabs, instances, slow_second_ms, trace_dir):
    case_root = tempfile.mkdtemp(prefix=f"bt-start-{case}-", dir=root_base)
    trace_path = os.path.join(case_root, "trace.log")
    sock_path = os.path.join(case_root, "bridge.sock")
    browser_ids = ["syn-a", "syn-b"][:instances]
    needles = []
    frames = {}
    connected_frames = {}
    for idx, browser_id in enumerate(browser_ids):
        label = chr(ord("A") + idx)
        connected_frames[browser_id] = frame_bytes(synthetic_connected(browser_id, label))
        snapshot = make_synthetic_snapshot(browser_id, tabs, f"Synthetic {label}")
        frames[browser_id] = frame_bytes(snapshot)
    hosts = []
    host_threads = []
    try:
        tui = TuiProc(tui_bin, ["--multi", "--socket", sock_path], sock_path, trace_path, needles)
        t_launch = tui.t0
        end = time.time() + 8.0
        while time.time() < end and not os.path.exists(sock_path):
            time.sleep(0.002)
        barrier = threading.Barrier(len(browser_ids))

        def host_driver(index, browser_id):
            env = os.environ.copy()
            env.update({
                "BLOODYTABS_SOCKET": sock_path,
                "BLOODYTABS_STARTUP_TRACE": trace_path,
            })
            proc = subprocess.Popen(
                [host_bin, "--socket", sock_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
            hosts.append(proc)
            try:
                proc.stdin.write(connected_frames[browser_id])
                proc.stdin.flush()
                # Read until the TUI worker greets with client_hello.
                deadline = time.time() + 8.0
                while time.time() < deadline:
                    msg = recv_frame_stream(proc.stdout)
                    if msg.get("payload", {}).get("type") == "client_hello":
                        break
                else:
                    return
                barrier.wait(timeout=5.0)
                if slow_second_ms > 0 and index == 1:
                    time.sleep(slow_second_ms / 1000.0)
                proc.stdin.write(frames[browser_id])
                proc.stdin.flush()
            except Exception:
                return

        for idx, browser_id in enumerate(browser_ids):
            thread = threading.Thread(target=host_driver, args=(idx, browser_id), daemon=True)
            host_threads.append(thread)
            thread.start()
        # Wait for every synthetic instance snapshot to reconcile and for the
        # frame that renders it (title visibility depends on viewport size).
        end = time.time() + 20.0
        while time.time() < end:
            events = parse_trace(trace_path)
            reconciled = sum(1 for ns, label in events if ns >= t_launch and label == "snapshot_reconciled")
            if reconciled >= instances:
                if tabs > 0:
                    frame_ns, _ = first_trace(events, "first_populated_frame_drawn", t_launch)
                else:
                    frame_ns, _ = first_trace(events, "first_snapshot_frame_drawn", t_launch)
                if frame_ns is not None:
                    break
            time.sleep(0.003)
        else:
            events = parse_trace(trace_path)
            raise AssertionError(f"synthetic timeout tabs={tabs} instances={instances}: {events[-20:]}")
        events = parse_trace(trace_path)
        data = collect_metrics(t_launch, events, [], tui, needles)
        data.update({
            "case": case,
            "tabs_per_instance": tabs,
            "instances": instances,
            "total_tabs": tabs * instances,
            "slow_second_ms": slow_second_ms,
        })
        if instances >= 2:
            snap_worker = [(ns, label) for ns, label in events if ns >= t_launch and label.startswith("snapshot_received_worker")]
            data["snapshot_worker_count"] = len(snap_worker)
            if len(snap_worker) >= 2:
                data["second_snapshot_received_worker_ms"] = trace_ms(snap_worker[1][0], t_launch)
            reconciled_events = [ns for ns, label in events if ns >= t_launch and label == "snapshot_reconciled"]
            if len(reconciled_events) >= 2:
                data["second_snapshot_reconciled_ms"] = trace_ms(reconciled_events[1], t_launch)
        tui.quit()
        for proc in hosts:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except OSError:
                pass
        for proc in hosts:
            try:
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except OSError:
                    pass
        for thread in host_threads:
            try:
                thread.join(timeout=0.5)
            except RuntimeError:
                pass
    finally:
        for proc in hosts:
            try:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=2)
            except Exception:
                pass
        shutil.rmtree(case_root, ignore_errors=True)
    return [data]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tui", default=os.path.join(DEFAULT_REPO, "bloodytabs"))
    parser.add_argument("--host", default=os.path.join(DEFAULT_REPO, "bloodytabs-host"))
    parser.add_argument("--extension", default=os.path.join(DEFAULT_REPO, "adapters", "chromium"))
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM_BIN", "chromium"))
    parser.add_argument("--suite", choices=["all", "real", "synthetic"], default="all")
    parser.add_argument("--real-tabs", default="0,10,100")
    parser.add_argument("--sizes", default="0,10,100,1000,5000")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--json-out", default="")
    parser.add_argument("--label", default="current")
    args = parser.parse_args()

    for executable in (args.tui, args.host):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    if not os.path.isdir(args.extension):
        print(f"error: missing extension directory: {args.extension}", file=sys.stderr)
        return 2
    temp_root = tempfile.mkdtemp(prefix="bt-startup-audit-")
    rows = []
    try:
        if args.suite in ("all", "real"):
            for tabs in [int(x) for x in args.real_tabs.split(",") if x.strip()]:
                rows.extend(run_real_case(args.tui, args.host, args.chromium, args.extension,
                                          temp_root, "cold_tui_first", tabs, args.repeats, temp_root))
                rows.extend(run_real_case(args.tui, args.host, args.chromium, args.extension,
                                          temp_root, "warm_browser_first", tabs, args.repeats, temp_root))
                rows.extend(run_real_case(args.tui, args.host, args.chromium, args.extension,
                                          temp_root, "warm_repeated", tabs, args.repeats, temp_root))
            rows.extend(run_real_case(args.tui, args.host, args.chromium, args.extension,
                                      temp_root, "warm_multi", 10, args.repeats, temp_root))
        if args.suite in ("all", "synthetic"):
            for tabs in [int(x) for x in args.sizes.split(",") if x.strip()]:
                for instances in (1, 2):
                    rows.extend(run_synthetic_case(args.tui, args.host, temp_root,
                                                   "synthetic", tabs, instances, 0, temp_root))
            rows.extend(run_synthetic_case(args.tui, args.host, temp_root,
                                           "synthetic_slow_second", 10, 2, 400, temp_root))
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
    output = {"label": args.label, "rows": rows}
    text = json.dumps(output, indent=2, sort_keys=True)
    if args.json_out:
        open(args.json_out, "w", encoding="utf-8").write(text + "\n")
    # Compact human summary.
    print(f"STARTUP AUDIT label={args.label} rows={len(rows)}")
    for row in rows:
        print("CASE " + " ".join(f"{k}={v}" for k, v in row.items() if v is not None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
