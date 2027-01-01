#!/usr/bin/env python3
"""Regression smoke test for fast first snapshot, persistent host reconnect and idle cost.

Drives the real bloodytabs TUI and real bloodytabs-host with a fake browser pipe:
- initial snapshot latency from TUI launch to first populated frame;
- native host stays alive waiting when TUI disappears;
- second TUI launch reconnects to the same host and gets a fresh snapshot quickly;
- idle CPU/fd/thread cost stays flat across the reconnect.
"""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
from startup_latency_audit import TuiProc, frame_bytes, recv_frame_stream, synthetic_connected  # noqa: E402

TUI_BIN = os.path.join(REPO, "bloodytabs")
HOST_BIN = os.path.join(REPO, "bloodytabs-host")


def proc_stat(pid):
    raw = open(f"/proc/{pid}/stat", encoding="utf-8").read()
    fields = raw[raw.rfind(")") + 1:].split()
    return int(fields[11]) + int(fields[12])


def proc_threads(pid):
    return len(os.listdir(f"/proc/{pid}/task"))


def proc_fds(pid):
    return len(os.listdir(f"/proc/{pid}/fd"))


def snapshot(browser_id, title):
    return {
        "version": 1,
        "payload": {
            "type": "tab_snapshot",
            "tabs": [{
                "id": f"{browser_id}:tab:{title.replace(' ', '-')}",
                "browser_id": browser_id,
                "window_id": f"{browser_id}:win:1",
                "index": 0,
                "title": title,
                "url": "https://startup.test/",
                "domain": "startup.test",
                "active": True,
                "pinned": False,
                "discarded": False,
                "audible": False,
                "loading": False,
                "last_accessed_ms": 1_700_000_000_000,
            }],
        },
    }


def main():
    for executable in (TUI_BIN, HOST_BIN):
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            print(f"error: missing executable: {executable}", file=sys.stderr)
            return 2
    help_result = subprocess.run(
        [TUI_BIN, "--help"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    assert help_result.returncode == 0, help_result.stderr
    assert "--multi      Connect to browser native-host bridges (default)" in help_result.stdout
    assert "--mock       Use the built-in synthetic mock adapter instead" in help_result.stdout
    root = tempfile.mkdtemp(prefix="bt-startup-reconnect-")
    sock_path = os.path.join(root, "bridge.sock")
    trace_path = os.path.join(root, "trace.log")
    host = None
    tuis = []
    stop = False
    try:
        env = os.environ.copy()
        env.update({
            "BLOODYTABS_SOCKET": sock_path,
            "BLOODYTABS_STARTUP_TRACE": trace_path,
        })
        host = subprocess.Popen(
            [HOST_BIN, "--socket", sock_path],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        host.stdin.write(frame_bytes(synthetic_connected("reconnect-browser", "Reconnect")))
        host.stdin.flush()

        titles = ["Startup Reconnect One", "Startup Reconnect Two"]
        hello_count = 0
        send_lock = threading.Lock()

        def host_reader():
            nonlocal hello_count
            try:
                while not stop:
                    msg = recv_frame_stream(host.stdout)
                    if msg.get("payload", {}).get("type") != "client_hello":
                        continue
                    with send_lock:
                        index = min(hello_count, len(titles) - 1)
                        title = titles[index]
                        hello_count += 1
                        host.stdin.write(frame_bytes(snapshot("reconnect-browser", title)))
                        host.stdin.flush()
            except Exception:
                return

        reader = threading.Thread(target=host_reader, daemon=True)
        reader.start()

        # The first launch omits the mode flag and clears the environment
        # override so the test exercises the unset browser-bridge default.
        tui1 = TuiProc(
            TUI_BIN,
            ["--socket", sock_path],
            sock_path,
            trace_path,
            [titles[0]],
            env_remove=("BLOODYTABS_ADAPTER",),
        )
        tuis.append(tui1)
        first_pop = tui1.wait_needle(titles[0], timeout=4.0)
        first_ms = (first_pop - tui1.t0) / 1_000_000.0
        assert first_ms < 500.0, f"initial populated frame too slow: {first_ms:.1f} ms"

        # Let idle settle, then check TUI/host CPU, fds and threads.
        time.sleep(0.25)
        tui_cpu0 = proc_stat(tui1.pid)
        host_cpu0 = proc_stat(host.pid)
        tui_fds0 = proc_fds(tui1.pid)
        host_fds0 = proc_fds(host.pid)
        host_threads0 = proc_threads(host.pid)
        time.sleep(0.5)
        tui_cpu_delta = proc_stat(tui1.pid) - tui_cpu0
        host_cpu_delta = proc_stat(host.pid) - host_cpu0
        assert tui_cpu_delta <= 2, f"TUI idle CPU ticks too high: {tui_cpu_delta}"
        assert host_cpu_delta <= 1, f"host idle CPU ticks too high: {host_cpu_delta}"
        assert proc_fds(tui1.pid) == tui_fds0, "TUI fd leak while idle"

        # Closing the TUI must leave the browser host alive waiting.
        tui1.quit()
        deadline = time.time() + 1.0
        while time.time() < deadline and host.poll() is not None:
            time.sleep(0.02)
        assert host.poll() is None, "native host exited instead of waiting for next TUI"
        time.sleep(0.1)
        host_wait_cpu0 = proc_stat(host.pid)
        time.sleep(0.4)
        host_wait_cpu_delta = proc_stat(host.pid) - host_wait_cpu0
        assert host_wait_cpu_delta <= 1, f"waiting host idle CPU ticks too high: {host_wait_cpu_delta}"

        # Second TUI launch reuses the same browser host and receives a fresh snapshot.
        tui2 = TuiProc(TUI_BIN, ["--multi", "--socket", sock_path], sock_path, trace_path, [titles[1]])
        tuis.append(tui2)
        reconnect_pop = tui2.wait_needle(titles[1], timeout=4.0)
        reconnect_ms = (reconnect_pop - tui2.t0) / 1_000_000.0
        assert reconnect_ms < 500.0, f"reconnected populated frame too slow: {reconnect_ms:.1f} ms"
        assert hello_count >= 2, f"expected fresh snapshot request on reconnect, got {hello_count}"
        assert host.poll() is None, "host unexpectedly exited during reconnect"
        time.sleep(0.1)
        assert proc_fds(host.pid) == host_fds0, f"host fd leak: {host_fds0} -> {proc_fds(host.pid)}"
        assert proc_threads(host.pid) == host_threads0, "host thread count changed across reconnect"

        final_host_fds = proc_fds(host.pid)
        final_host_threads = proc_threads(host.pid)
        tui2.quit()
        host.stdin.close()
        rc = host.wait(timeout=5)
        assert rc == 0, f"host exit code {rc}: {host.stderr.read().decode()}"
        print(
            f"startup reconnect smoke: ok (first {first_ms:.1f} ms, reconnect {reconnect_ms:.1f} ms, "
            f"idle_ticks tui={tui_cpu_delta} host={host_cpu_delta} host_wait={host_wait_cpu_delta}, "
            f"host_fds={final_host_fds} threads={final_host_threads})"
        )
        return 0
    finally:
        stop = True
        for tui in tuis:
            try:
                if tui.pid:
                    os.kill(tui.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                tui.stop = True
            except Exception:
                pass
        if host and host.poll() is None:
            try:
                host.kill()
                host.wait(timeout=2)
            except Exception:
                pass
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
