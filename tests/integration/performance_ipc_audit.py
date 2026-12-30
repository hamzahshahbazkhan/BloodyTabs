#!/usr/bin/env python3
"""Measurement-only IPC audit for the built TUI's Chromium bridge path.

Launches `bloodytabs --chromium --socket <path>` in a PTY, connects a small
Python fake bridge using the native-messaging length-prefixed JSON framing,
and measures real TUI snapshot ingestion, event delivery, event bursts,
activation request/response round trips, delayed-response behavior and bridge
reconnect overhead. All measurements are end-to-end through the real TUI
process, PTY output and Unix socket; synthetic browser data is used instead of
Chromium. Functional assertions accompany each measurement.
"""

import fcntl
import json
import os
import pty
import select
import signal
import socket
import struct
import sys
import tempfile
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
TUI_BIN = os.path.join(REPO, "bloodytabs")

sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402

CAPABILITIES = {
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
    "resource_metrics": True,
    "host_metrics": True,
    "favicon_metadata": True,
    "last_accessed": True,
}


def frame_bytes(obj):
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def proc_ticks(pid):
    raw = open(f"/proc/{pid}/stat", encoding="utf-8").read()
    fields = raw[raw.rfind(")") + 1:].split()
    return int(fields[11]) + int(fields[12])


def proc_rss_kb(pid):
    with open(f"/proc/{pid}/status", encoding="utf-8") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    return 0


def pct(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    idx = max(0, min(len(ordered) - 1, int(round(len(ordered) * fraction)) - 1))
    return ordered[idx]


def make_tabs(count, window_count=20, title_prefix="IPC Tab", browser_id="fake-chromium"):
    tabs = []
    for i in range(count):
        title = f"{title_prefix} {i}"
        tabs.append({
            "id": f"ipc-tab-{i}",
            "browser_id": browser_id,
            "window_id": f"window-{(i % window_count) + 1}",
            "index": i // window_count,
            "title": title,
            "url": f"https://ipc.example/{i}",
            "domain": "ipc.example",
            "active": i == 0,
            "pinned": i % 11 == 0,
            "discarded": i % 13 == 0,
            "audible": False,
            "loading": False,
            "last_accessed_ms": 1_700_000_000_000 + i * 1000,
        })
    return tabs


class BridgeSession:
    def __init__(self, rows=30, cols=140):
        self.root = tempfile.mkdtemp(prefix="bt-perf-ipc-")
        self.sock_path = os.path.join(self.root, "bridge.sock")
        self.rows = rows
        self.cols = cols
        self.screen = TerminalScreen(rows, cols)
        self.output = b""
        self.sock = None
        self.sock_buf = b""
        self.incoming = []
        self.exited = False
        self.status = None
        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        env["BLOODYTABS_SOCKET"] = self.sock_path
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(TUI_BIN, ["bloodytabs", "--chromium", "--socket", self.sock_path], env)
        fcntl.ioctl(
            self.fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", rows, cols, 0, 0),
        )
        end = time.time() + 5.0
        while time.time() < end and not os.path.exists(self.sock_path):
            self.pump(0.01)
        assert os.path.exists(self.sock_path), "TUI socket did not appear"

    def pump(self, timeout=0.0005):
        read_fds = [self.fd]
        if self.sock is not None:
            read_fds.append(self.sock)
        ready, _, _ = select.select(read_fds, [], [], timeout)
        for fd in ready:
            if fd == self.fd:
                while True:
                    ready_more, _, _ = select.select([self.fd], [], [], 0.0)
                    if not ready_more:
                        break
                    try:
                        chunk = os.read(self.fd, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    self.output += chunk
                    self.screen.feed(chunk)
            elif fd is self.sock:
                try:
                    chunk = self.sock.recv(65536)
                except OSError:
                    chunk = b""
                if not chunk:
                    try:
                        self.sock.close()
                    except OSError:
                        pass
                    self.sock = None
                    continue
                self.sock_buf += chunk
                while len(self.sock_buf) >= 4:
                    length = struct.unpack("<I", self.sock_buf[:4])[0]
                    if len(self.sock_buf) < 4 + length:
                        break
                    body = self.sock_buf[4:4 + length]
                    self.sock_buf = self.sock_buf[4 + length:]
                    self.incoming.append(json.loads(body.decode("utf-8")))

    def text(self):
        return self.screen.text()

    def selected_line(self):
        for line in self.text().splitlines():
            if "▸" in line:
                return line
        return ""

    def wait_until(self, predicate, label, timeout=10.0):
        end = time.time() + timeout
        while time.time() < end:
            if predicate(self.text()):
                return True
            self.pump(0.0005)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def wait_for(self, needle, timeout=10.0):
        return self.wait_until(lambda t: needle in t, needle, timeout)

    def connect_socket(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(5.0)
        sock.connect(self.sock_path)
        sock.setblocking(False)
        self.sock = sock
        self.sock_buf = b""
        self.wait_frame(lambda msg: msg.get("payload", {}).get("type") == "client_hello", "client_hello")
        return sock

    def wait_frame(self, predicate, label, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            for i, msg in enumerate(self.incoming):
                if predicate(msg):
                    return self.incoming.pop(i)
            self.pump(0.0005)
        raise AssertionError(f"timed out waiting for frame {label}")

    def send_raw(self, raw):
        assert self.sock is not None, "bridge socket is not connected"
        self.sock.setblocking(True)
        try:
            self.sock.sendall(raw)
        finally:
            self.sock.setblocking(False)

    def send_obj(self, obj):
        self.send_raw(frame_bytes(obj))

    def send_keys(self, keys):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))

    def shutdown(self, timeout=5.0):
        start = time.perf_counter()
        if not self.exited:
            self.send_keys(b"q")
        end = time.time() + timeout
        while time.time() < end:
            self.pump(0.0005)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
            if waited == self.pid:
                self.exited = True
                self.status = status
                elapsed = (time.perf_counter() - start) * 1000.0
                self.pump(0.01)
                return elapsed
        raise AssertionError("TUI did not exit on q")

    def close_socket(self):
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        self.sock_buf = b""

    def cleanup(self):
        self.close_socket()
        try:
            os.close(self.fd)
        except OSError:
            pass
        if not self.exited:
            try:
                waited, _ = os.waitpid(self.pid, os.WNOHANG)
                if waited == 0:
                    os.kill(self.pid, signal.SIGKILL)
                    os.waitpid(self.pid, 0)
            except OSError:
                pass
        try:
            for name in os.listdir(self.root):
                os.unlink(os.path.join(self.root, name))
            os.rmdir(self.root)
        except OSError:
            pass


def connected_envelope(browser_id):
    return {
        "version": 1,
        "payload": {
            "type": "browser_connected",
            "browser_id": browser_id,
            "browser_name": "Fake Chromium",
            "adapter_name": "fake-bridge/0.1",
            "capabilities": CAPABILITIES,
        },
    }


def snapshot_envelope(tabs):
    return {"version": 1, "payload": {"type": "tab_snapshot", "tabs": tabs}}


def event_envelope(payload, sequence=None):
    obj = {"version": 1, "payload": payload}
    if sequence is not None:
        obj["sequence"] = sequence
    return obj


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    s = BridgeSession(30, 140)
    try:
        s.connect_socket()

        # Snapshot ingestion across scales, each from an empty browser session.
        for n in (100, 1000, 5000, 10000):
            # Keep one bridge browser identity so each snapshot reflects the
            # current authoritative tab count rather than accumulating tabs
            # from separate browser instances.
            browser_id = "fake-ipc"
            tabs = make_tabs(n, title_prefix="IPC Snapshot", browser_id=browser_id)
            connected_raw = frame_bytes(connected_envelope(browser_id))
            snapshot_raw = frame_bytes(snapshot_envelope(tabs))
            s.send_raw(connected_raw)
            start = time.perf_counter()
            s.send_raw(snapshot_raw)
            s.wait_until(
                lambda t, count=n: f"{count} tabs" in t and "LINK connected" in t and "IPC Snapshot" in s.selected_line(),
                f"snapshot {n} rendered",
                timeout=20.0,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            print(
                f"AUDIT ipc snapshot tabs={n} frame_bytes={len(snapshot_raw)} "
                f"ingest_ms={elapsed_ms:.2f} rss_mb={proc_rss_kb(s.pid) / 1024.0:.2f}"
            )

        # Event delivery at 5000 tabs.
        n = 5000
        s.send_raw(frame_bytes(connected_envelope("fake-ipc")))
        tabs = make_tabs(n, title_prefix="IPC Event", browser_id="fake-ipc")
        s.send_raw(frame_bytes(snapshot_envelope(tabs)))
        s.wait_until(
            lambda t: "5000 tabs" in t and "IPC Event 0" in s.selected_line(),
            "event baseline snapshot",
        )
        event_samples = []
        for i in range(12):
            updated = dict(tabs[0])
            updated["title"] = f"IPC Event Marker {i}"
            raw = frame_bytes(event_envelope({"type": "tab_updated", "tab": updated}, sequence=i + 1))
            start = time.perf_counter()
            s.send_raw(raw)
            marker = updated["title"]
            s.wait_until(lambda t, m=marker: m in s.selected_line(), f"event marker {i}")
            event_samples.append((time.perf_counter() - start) * 1000.0)
        print(
            f"AUDIT ipc tab_event tabs=5000 avg_ms={sum(event_samples) / len(event_samples):.2f} "
            f"p95_ms={pct(event_samples, 0.95):.2f} max_ms={max(event_samples):.2f} "
            f"samples={len(event_samples)}"
        )

        # High-volume event burst; final marker confirms FIFO processing.
        burst_count = 100
        burst_frames = []
        for i in range(burst_count):
            updated = dict(tabs[(i * 17) % n])
            updated["title"] = f"IPC Burst {i}"
            burst_frames.append(frame_bytes(event_envelope({"type": "tab_updated", "tab": updated}, sequence=100 + i)))
        final_tab = dict(tabs[0])
        final_tab["title"] = "IPC Burst Final"
        burst_frames.append(frame_bytes(event_envelope({"type": "tab_updated", "tab": final_tab}, sequence=200)))
        start = time.perf_counter()
        s.send_raw(b"".join(burst_frames))
        s.wait_until(lambda t: "IPC Burst Final" in s.selected_line(), "burst final marker", timeout=20.0)
        burst_ms = (time.perf_counter() - start) * 1000.0
        total_events = burst_count + 1
        print(
            f"AUDIT ipc event_burst tabs=5000 events={total_events} total_ms={burst_ms:.2f} "
            f"avg_ms={burst_ms / total_events:.3f}"
        )

        # Activation request/response round trip (3 rounds).
        roundtrip_samples = []
        outbound_samples = []
        for i in range(3):
            title = f"IPC Activate {i}"
            updated = dict(tabs[0])
            updated["title"] = title
            s.send_raw(frame_bytes(event_envelope({"type": "tab_updated", "tab": updated})))
            s.wait_until(lambda t, m=title: m in s.selected_line(), f"activate title {i}")
            s.send_keys(b"gg")
            s.wait_until(lambda t, m=title: m in s.selected_line(), f"activate anchor {i}")
            start = time.perf_counter()
            s.send_keys(b"\r")
            request = s.wait_frame(
                lambda msg: msg.get("payload", {}).get("type") == "activate_tab",
                "activate_tab outbound",
            )
            outbound_ms = (time.perf_counter() - start) * 1000.0
            req_id = request["request_id"]
            tab_id = request["payload"]["tab_id"]
            window_id = updated["window_id"]
            s.send_obj({
                "version": 1,
                "request_id": req_id,
                "payload": {"type": "command_response", "ok": True},
            })
            s.send_obj(event_envelope({"type": "tab_activated", "tab_id": tab_id, "window_id": window_id}))
            s.wait_until(lambda t, m=title: f"Activated {m}" in t, f"activations complete {i}")
            total_ms = (time.perf_counter() - start) * 1000.0
            outbound_samples.append(outbound_ms)
            roundtrip_samples.append(total_ms)
        print(
            f"AUDIT ipc activation_roundtrip tabs=5000 outbound_avg_ms={sum(outbound_samples) / len(outbound_samples):.2f} "
            f"total_avg_ms={sum(roundtrip_samples) / len(roundtrip_samples):.2f} "
            f"samples={len(roundtrip_samples)}"
        )

        # Delayed response: pending UI must remain responsive until response+event.
        title = "IPC Delayed Activation"
        updated = dict(tabs[0])
        updated["title"] = title
        s.send_raw(frame_bytes(event_envelope({"type": "tab_updated", "tab": updated})))
        s.wait_until(lambda t: title in s.selected_line(), "delayed title")
        s.send_keys(b"gg")
        s.wait_until(lambda t: title in s.selected_line(), "delayed anchor")
        start = time.perf_counter()
        s.send_keys(b"\r")
        request = s.wait_frame(
            lambda msg: msg.get("payload", {}).get("type") == "activate_tab",
            "delayed activate outbound",
        )
        req_id = request["request_id"]
        tab_id = request["payload"]["tab_id"]
        # While the command is pending, move selection to the second tab.
        move_start = time.perf_counter()
        s.send_keys(b"j")
        s.wait_until(lambda t: "IPC Event 20" in s.selected_line() or "IPC Tab 1" in s.selected_line()
                     or "IPC Event 1" in s.selected_line() or "IPC Activate" in s.selected_line(), "pending navigation")
        pending_move_ms = (time.perf_counter() - move_start) * 1000.0
        target_time = start + 0.200
        while time.perf_counter() < target_time:
            s.pump(0.002)
        response_sent = time.perf_counter()
        s.send_obj({
            "version": 1,
            "request_id": req_id,
            "payload": {"type": "command_response", "ok": True},
        })
        s.send_obj(event_envelope({"type": "tab_activated", "tab_id": tab_id, "window_id": updated["window_id"]}))
        s.wait_until(lambda t, m=title: f"Activated {m}" in t, "delayed activation confirmed")
        confirmed_ms = (time.perf_counter() - response_sent) * 1000.0
        total_delayed_ms = (time.perf_counter() - start) * 1000.0
        print(
            f"AUDIT ipc delayed_response delay_ms=200.00 pending_navigation_ms={pending_move_ms:.2f} "
            f"confirm_after_response_ms={confirmed_ms:.2f} total_ms={total_delayed_ms:.2f}"
        )

        # Reconnect/recovery overhead (5 cycles), each with a 1000-tab snapshot
        # from the same browser identity (the slower reapply/reconciliation path).
        reconnect_samples = []
        reconnect_browser = "fake-reconnect"
        connected_raw = frame_bytes(connected_envelope(reconnect_browser))
        for i in range(5):
            reconnect_tabs = make_tabs(
                1000,
                title_prefix=f"IPC Reconnect {i}",
                browser_id=reconnect_browser,
            )
            snapshot_raw = frame_bytes(snapshot_envelope(reconnect_tabs))
            marker = f"IPC Reconnect {i} 0"
            s.close_socket()
            s.wait_for("LINK disconnected", timeout=5.0)
            start = time.perf_counter()
            s.connect_socket()
            s.send_raw(connected_raw)
            s.send_raw(snapshot_raw)
            s.wait_until(
                lambda t, m=marker: "LINK connected" in t and "1000 tabs" in t and m in s.selected_line(),
                f"reconnect {i}",
                timeout=10.0,
            )
            reconnect_samples.append((time.perf_counter() - start) * 1000.0)
        print(
            f"AUDIT ipc reconnect tabs=1000 avg_ms={sum(reconnect_samples) / len(reconnect_samples):.2f} "
            f"max_ms={max(reconnect_samples):.2f} min_ms={min(reconnect_samples):.2f} "
            f"samples={len(reconnect_samples)}"
        )

        # Idle behavior while connected over the bridge.
        s.pump(0.5)
        ticks_before = proc_ticks(s.pid)
        output_before = len(s.output)
        rss_samples = []
        idle_start = time.perf_counter()
        while time.perf_counter() - idle_start < 5.0:
            rss_samples.append(proc_rss_kb(s.pid))
            s.pump(0.05)
        idle_elapsed = time.perf_counter() - idle_start
        ticks_after = proc_ticks(s.pid)
        clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        idle_cpu = (ticks_after - ticks_before) / float(clk_tck) / idle_elapsed * 100.0
        idle_rss = sum(rss_samples) / len(rss_samples) / 1024.0
        print(
            f"AUDIT ipc idle_soak seconds={idle_elapsed:.2f} cpu_percent={idle_cpu:.2f} "
            f"rss_mb={idle_rss:.2f} idle_output_bytes={len(s.output) - output_before}"
        )

        # Ensure no runaway pending operations remain before shutdown.
        assert "IPC Reconnect 4 0" in s.selected_line()
        shutdown_ms = s.shutdown()
        code = os.waitstatus_to_exitcode(s.status)
        assert code == 0, f"TUI exited with {code}"
        assert b"\x1b[?1049l" in s.output and b"\x1b[?25h" in s.output, "terminal not restored"
        print(f"AUDIT ipc shutdown_ms={shutdown_ms:.2f}")
        print("performance audit IPC run: ok")
        return 0
    finally:
        s.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
