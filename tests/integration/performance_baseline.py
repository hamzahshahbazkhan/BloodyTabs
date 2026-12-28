#!/usr/bin/env python3
"""Repeatable, measurement-only baseline for the interactive mock TUI.

Reports actual startup latency, idle CPU/RSS and input-to-render latency from
the built `bloodytabs` binary running in a PTY. It asserts only that the
baseline run itself stays functional; it does not invent or enforce arbitrary
performance thresholds. Use alongside the release search/sort benchmark:

  blood test --release -k "search and sorting latency" --show-output
"""

import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402

TUI_BIN = os.path.join(REPO, "bloodytabs")
TITLES = [
    "Blood Language Guide",
    "GitHub · anomalyco/blood",
    "Hacker News",
    "Terminal Graphics Protocols",
    "Linear · Active Issues",
    "YouTube Music",
    "Wikipedia",
    "Figma · BloodyTabs Mockups",
    "Proton Mail",
    "MDN Web Docs",
    "Localhost · BloodyTabs Dev",
    "Rust std::collections",
]


def proc_cpu_ticks(pid):
    raw = open(f"/proc/{pid}/stat", encoding="utf-8").read()
    fields = raw[raw.rfind(")") + 1:].split()
    return int(fields[11]) + int(fields[12])


def proc_rss_kb(pid):
    with open(f"/proc/{pid}/status", encoding="utf-8") as f:
        for line in f:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    return 0


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    started = time.perf_counter()
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--mock"], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 140, 0, 0))
    screen = TerminalScreen(30, 140)
    try:
        def drain(seconds=0.01):
            end = time.perf_counter() + seconds
            while time.perf_counter() < end:
                ready, _, _ = select.select([fd], [], [], 0.002)
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    return
                if not chunk:
                    return
                screen.feed(chunk)

        def selected_line():
            for line in screen.text().splitlines():
                if "▸" in line:
                    return line
            return ""

        def wait_for(text, timeout=5.0):
            end = time.perf_counter() + timeout
            while time.perf_counter() < end:
                if text in screen.text():
                    return True
                drain(0.01)
            raise AssertionError(f"timed out waiting for {text!r}\n{screen.text()}")

        wait_for("12 tabs")
        wait_for("LINK connected")
        startup_ms = (time.perf_counter() - started) * 1000.0
        # Let initial render settle before measuring idle usage.
        drain(1.0)
        ticks_before = proc_cpu_ticks(pid)
        rss_samples = []
        idle_start = time.perf_counter()
        while time.perf_counter() - idle_start < 3.0:
            rss_samples.append(proc_rss_kb(pid))
            drain(0.15)
        idle_elapsed = time.perf_counter() - idle_start
        ticks_after = proc_cpu_ticks(pid)
        clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        idle_cpu_percent = (ticks_after - ticks_before) / float(clk_tck) / idle_elapsed * 100.0
        idle_rss_mb = (sum(rss_samples) / len(rss_samples)) / 1024.0

        # Input-to-render: move down through the fixture and back up.
        current = 0
        latencies_ms = []
        for _ in range(22):
            if current == 0:
                direction = 1
            elif current == len(TITLES) - 1:
                direction = -1
            key = b"j" if direction > 0 else b"k"
            target = current + direction
            sample_start = time.perf_counter()
            os.write(fd, key)
            end = sample_start + 2.0
            while time.perf_counter() < end:
                drain(0.001)
                line = selected_line()
                if TITLES[target] in line:
                    latencies_ms.append((time.perf_counter() - sample_start) * 1000.0)
                    break
            else:
                raise AssertionError(f"no selection update to {TITLES[target]}")
            current = target
        ordered = sorted(latencies_ms)
        p95_index = min(len(ordered) - 1, int(round(len(ordered) * 0.95)) - 1)
        p95_ms = ordered[p95_index]
        average_ms = sum(latencies_ms) / len(latencies_ms)
        maximum_ms = max(latencies_ms)

        print(f"BASELINE startup_ms={startup_ms:.1f}")
        print(f"BASELINE idle_cpu_percent={idle_cpu_percent:.2f} idle_rss_mb={idle_rss_mb:.2f}")
        print(
            f"BASELINE input_to_render_ms_avg={average_ms:.2f} "
            f"p95={p95_ms:.2f} max={maximum_ms:.2f} samples={len(latencies_ms)}"
        )
        os.write(fd, b"q")
        drain(0.3)
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.3)
            waited, status = os.waitpid(pid, os.WNOHANG)
        assert waited == pid and os.waitstatus_to_exitcode(status) == 0, "TUI did not exit cleanly"
        return 0
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            waited, _ = os.waitpid(pid, os.WNOHANG)
            if waited == 0:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
