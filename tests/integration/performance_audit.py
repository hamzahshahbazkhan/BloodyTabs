#!/usr/bin/env python3
"""Measurement-only audit of BloodyTabs lifecycle, input and soak behavior.

Exercises the built `bloodytabs --mock` binary through a real PTY:
- repeated launch/first-frame/shutdown timing (first run vs page-cache-warm runs)
- idle CPU/RSS/thread/fd sampling and idle output bytes
- navigation, search typing/clearing, visual range, move-picker and resource
  monitor key latency
- a deterministic rapid-interaction stress/soak check followed by a final
  responsiveness and idle sample

It prints measured values and checks only functional assertions. It does not
enforce performance thresholds or invent numbers.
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
TUI_BIN = os.path.join(REPO, "bloodytabs")

sys.path.insert(0, SCRIPT_DIR)
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402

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


def proc_status_field(pid, prefix):
    with open(f"/proc/{pid}/status", encoding="utf-8") as f:
        for line in f:
            if line.startswith(prefix):
                return int(line.split()[1])
    return 0


def proc_fd_count(pid):
    try:
        return len(os.listdir(f"/proc/{pid}/fd"))
    except OSError:
        return 0


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    idx = max(0, min(len(ordered) - 1, int(round(len(ordered) * fraction)) - 1))
    return ordered[idx]


class Session:
    def __init__(self, rows=30, cols=140):
        self.rows = rows
        self.cols = cols
        self.output = b""
        self.screen = TerminalScreen(rows, cols)
        self.exited = False
        self.status = None
        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["COLORTERM"] = "truecolor"
        self.started = time.perf_counter()
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(TUI_BIN, ["bloodytabs", "--mock"], env)
        fcntl.ioctl(
            self.fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", rows, cols, 0, 0),
        )

    def pump(self, timeout=0.0005):
        ready, _, _ = select.select([self.fd], [], [], timeout)
        if not ready:
            return False
        got = False
        while True:
            ready, _, _ = select.select([self.fd], [], [], 0.0)
            if not ready:
                break
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.output += chunk
            self.screen.feed(chunk)
            got = True
        return got

    def drain(self, seconds=0.01):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            self.pump(min(0.0005, max(0.0, end - time.perf_counter())))

    def text(self):
        return self.screen.text()

    def wait_until(self, predicate, label, timeout=5.0):
        end = time.perf_counter() + timeout
        while time.perf_counter() < end:
            if predicate(self.text()):
                return (time.perf_counter() - self.started) * 1000.0
            self.pump(0.0005)
        raise AssertionError(f"timed out waiting for {label}; screen:\n{self.text()}")

    def wait_for(self, needle, timeout=5.0):
        return self.wait_until(lambda t: needle in t, needle, timeout)

    def send(self, keys):
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        self.drain(0.002)

    def measure(self, keys, predicate, label, timeout=3.0):
        self.drain(0.002)
        start = time.perf_counter()
        os.write(self.fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
        end = start + timeout
        while time.perf_counter() < end:
            self.pump(0.0005)
            if predicate(self.text()):
                return (time.perf_counter() - start) * 1000.0
        raise AssertionError(f"timed out measuring {label}; screen:\n{self.text()}")

    def selected_line(self):
        for line in self.text().splitlines():
            if "▸" in line:
                return line
        return ""

    def picker_selected_line(self):
        for line in self.text().splitlines():
            if "▸" not in line or not ("WINDOW " in line or "New Group" in line or "New Window" in line):
                continue
            marker_at = line.find("▸")
            border_at = line.find("│")
            if border_at >= 0 and marker_at < border_at:
                continue
            return line
        return ""

    def wait_usable(self, timeout=5.0):
        first = self.wait_until(lambda t: "BloodyTabs" in t, "first frame", timeout)
        usable = self.wait_until(
            lambda t: "12 tabs" in t
            and "Mock Chromium" in t
            and "Blood Language Guide" in self.selected_line(),
            "usable tab list",
            timeout,
        )
        return first, usable

    def shutdown(self, timeout=3.0):
        start = time.perf_counter()
        if not self.exited:
            os.write(self.fd, b"q")
        end = start + timeout
        while time.perf_counter() < end:
            self.pump(0.0005)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
            if waited == self.pid:
                self.exited = True
                self.status = status
                elapsed = (time.perf_counter() - start) * 1000.0
                self.drain(0.01)
                return elapsed
        raise AssertionError("TUI did not exit on q")

    def cleanup(self):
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


def verify_clean_exit(session):
    code = os.waitstatus_to_exitcode(session.status)
    assert code == 0, f"TUI exited with {code}"
    assert b"\x1b[?1049l" in session.output, "alternate screen not restored"
    assert b"\x1b[?25h" in session.output, "cursor not restored"


def lifecycle_and_soak():
    print("AUDIT lifecycle_begin")
    for run in range(1, 6):
        s = Session(30, 140)
        try:
            first_ms, usable_ms = s.wait_usable()
            shutdown_ms = s.shutdown()
            verify_clean_exit(s)
            cold = "true" if run == 1 else "false"
            print(
                f"AUDIT startup run={run} coldish={cold} "
                f"first_frame_ms={first_ms:.2f} usable_frame_ms={usable_ms:.2f} "
                f"shutdown_ms={shutdown_ms:.2f}"
            )
        finally:
            s.cleanup()

    s = Session(30, 140)
    try:
        s.wait_usable()
        s.drain(0.5)
        rss_samples = []
        ticks_before = proc_ticks(s.pid)
        threads_before = proc_status_field(s.pid, "Threads:")
        fds_before = proc_fd_count(s.pid)
        output_before = len(s.output)
        idle_start = time.perf_counter()
        while time.perf_counter() - idle_start < 10.0:
            rss_samples.append(proc_rss_kb(s.pid))
            s.pump(0.05)
        idle_elapsed = time.perf_counter() - idle_start
        ticks_after = proc_ticks(s.pid)
        clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        cpu_percent = (ticks_after - ticks_before) / float(clk_tck) / idle_elapsed * 100.0
        rss_avg = sum(rss_samples) / len(rss_samples) / 1024.0
        rss_min = min(rss_samples) / 1024.0
        rss_max = max(rss_samples) / 1024.0
        output_idle = len(s.output) - output_before
        threads_after_idle = proc_status_field(s.pid, "Threads:")
        fds_after_idle = proc_fd_count(s.pid)
        print(
            f"AUDIT idle_soak seconds={idle_elapsed:.2f} cpu_percent={cpu_percent:.2f} "
            f"rss_mb_avg={rss_avg:.2f} rss_mb_min={rss_min:.2f} rss_mb_max={rss_max:.2f} "
            f"rss_delta_mb={(rss_samples[-1] - rss_samples[0]) / 1024.0:.2f} "
            f"threads={threads_after_idle} fds={fds_after_idle} idle_output_bytes={output_idle}"
        )

        # Deterministic rapid interaction stress/soak.
        stress_start = time.perf_counter()
        output_start = len(s.output)
        rss_before_stress = proc_rss_kb(s.pid) / 1024.0
        fds_before_stress = proc_fd_count(s.pid)
        threads_before_stress = proc_status_field(s.pid, "Threads:")
        queries = ["github", "proton", "window:2", "is:pinned", "domain:github.com", "rust"]
        for i in range(20):
            s.send(b"/")
            s.wait_until(lambda t: "Type to filter" in t, "stress search open")
            query = queries[i % len(queries)]
            s.send(query)
            s.wait_for(query + "▌")
            s.send(b"\x1b")
            s.wait_until(
                lambda t: "/ Search" in t and "12 tabs" in t,
                "stress search cleared",
            )
        sort_labels = [
            "Name A-Z",
            "Name Z-A",
            "Domain ↑",
            "Recently used ↓",
            "Oldest first ↑",
            "Pinned first",
            "Active first",
            "Manual order",
        ]
        for _ in range(4):
            for label in sort_labels:
                s.send(b"n")
                s.wait_for(label)
        for _ in range(20):
            s.send(b"gg")
            s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "stress visual anchor")
            s.send(b"v")
            s.wait_for("VISUAL")
            s.send(b"j")
            s.wait_for("VISUAL · 2 marked")
            s.send(b"\x1b")
            s.wait_until(lambda t: "VISUAL" not in t, "stress visual cancelled")
        s.send(b"gg")
        s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "stress picker anchor")
        for _ in range(25):
            s.send(b"m")
            s.wait_for("Move 1 tab")
            s.send(b"j")
            s.send(b"j")
            s.wait_until(lambda t: "New Window" in s.picker_selected_line(), "stress picker down")
            s.send(b"k")
            s.send(b"k")
            s.wait_until(lambda t: "WINDOW 2" in s.picker_selected_line(), "stress picker up")
            s.send(b"\x1b")
            s.wait_until(lambda t: "Move 1 tab" not in t and "Move cancelled" in t, "stress picker closed")
        for _ in range(20):
            s.send(b"4")
            s.wait_for("RESOURCE MONITOR")
            s.wait_for("LIVE")
            s.send(b"\x1b")
            s.wait_until(lambda t: "RESOURCE MONITOR" not in t and "12 tabs" in t, "stress resource closed")
        for _ in range(15):
            s.send(b"G")
            s.wait_until(lambda t: "Rust std::collections" in s.selected_line(), "stress G")
            s.send(b"gg")
            s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "stress gg")
        stress_elapsed = (time.perf_counter() - stress_start) * 1000.0
        rss_after_stress = proc_rss_kb(s.pid) / 1024.0
        fds_after_stress = proc_fd_count(s.pid)
        threads_after_stress = proc_status_field(s.pid, "Threads:")
        output_stress = len(s.output) - output_start

        # Confirm responsiveness and settle briefly after stress.
        responsive_ms = s.measure(
            b"j",
            lambda t: "GitHub · anomalyco/blood" in s.selected_line(),
            "post-stress responsiveness",
        )
        s.send(b"k")
        s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "post-stress reset")
        s.drain(0.5)
        ticks_before_post = proc_ticks(s.pid)
        post_start = time.perf_counter()
        s.drain(2.0)
        post_elapsed = time.perf_counter() - post_start
        ticks_after_post = proc_ticks(s.pid)
        post_cpu = (ticks_after_post - ticks_before_post) / float(clk_tck) / post_elapsed * 100.0
        rss_after_soak = proc_rss_kb(s.pid) / 1024.0
        print(
            f"AUDIT stress elapsed_ms={stress_elapsed:.1f} rss_before_mb={rss_before_stress:.2f} "
            f"rss_after_mb={rss_after_stress:.2f} rss_delta_mb={rss_after_stress - rss_before_stress:.2f} "
            f"fds_before={fds_before_stress} fds_after={fds_after_stress} "
            f"threads_before={threads_before_stress} threads_after={threads_after_stress} "
            f"output_bytes={output_stress} post_responsive_ms={responsive_ms:.2f}"
        )
        print(
            f"AUDIT post_stress_idle seconds={post_elapsed:.2f} cpu_percent={post_cpu:.2f} "
            f"rss_mb={rss_after_soak:.2f}"
        )
        shutdown_ms = s.shutdown()
        verify_clean_exit(s)
        print(
            f"AUDIT soak_session shutdown_ms={shutdown_ms:.2f} "
            f"threads_idle={threads_after_idle} fds_idle={fds_after_idle}"
        )
    finally:
        s.cleanup()


def input_responsiveness():
    s = Session(14, 100)
    try:
        s.wait_usable()
        s.drain(0.2)

        line_samples = []
        current = 0
        for _ in range(22):
            if current == 0:
                direction = 1
            elif current == len(TITLES) - 1:
                direction = -1
            key = b"j" if direction > 0 else b"k"
            target = current + direction
            elapsed = s.measure(
                key,
                lambda t, title=TITLES[target]: title in s.selected_line(),
                f"line move to {TITLES[target]}",
            )
            line_samples.append(elapsed)
            current = target
        print(
            f"AUDIT input line_move_ms_avg={sum(line_samples) / len(line_samples):.2f} "
            f"p95={percentile(line_samples, 0.95):.2f} max={max(line_samples):.2f} "
            f"samples={len(line_samples)}"
        )

        g_samples = []
        gg_samples = []
        for _ in range(5):
            g_samples.append(
                s.measure(
                    b"G",
                    lambda t: "Rust std::collections" in s.selected_line(),
                    "G last",
                )
            )
            gg_samples.append(
                s.measure(
                    b"gg",
                    lambda t: "Blood Language Guide" in s.selected_line(),
                    "gg first",
                )
            )
        home_ms = s.measure(
            b"\x1b[F",
            lambda t: "Rust std::collections" in s.selected_line(),
            "End last",
        )
        home_first_ms = s.measure(
            b"\x1b[H",
            lambda t: "Blood Language Guide" in s.selected_line(),
            "Home first",
        )
        page_down_ms = s.measure(
            b"\x1b[6~",
            lambda t: "Blood Language Guide" not in s.selected_line(),
            "PageDown",
        )
        page_up_ms = s.measure(
            b"\x1b[5~",
            lambda t: "Blood Language Guide" in s.selected_line(),
            "PageUp",
        )
        print(
            f"AUDIT input G_ms_avg={sum(g_samples) / len(g_samples):.2f} "
            f"gg_ms_avg={sum(gg_samples) / len(gg_samples):.2f} "
            f"end_ms={home_ms:.2f} home_ms={home_first_ms:.2f} "
            f"page_down_ms={page_down_ms:.2f} page_up_ms={page_up_ms:.2f}"
        )
        s.send(b"gg")
        s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "reset first")

        # Search typing/clearing. The search row shows the accumulated query.
        search_open = s.measure(b"/", lambda t: "Type to filter" in t, "open search")
        type_samples = []
        query = ""
        for ch in "github":
            query += ch
            elapsed = s.measure(
                ch.encode(),
                lambda t, q=query: (q + "▌") in t,
                f"search type {query}",
            )
            type_samples.append(elapsed)
        s.wait_until(lambda t: "1 of 12 tabs" in t and "GitHub" in t, "search result rendered")
        clear_ms = s.measure(
            b"\x1b",
            lambda t: "/ Search" in t
            and "12 tabs" in t
            and "Blood Language Guide" in s.selected_line(),
            "search cleared",
        )
        print(
            f"AUDIT input search_open_ms={search_open:.2f} "
            f"search_type_ms_avg={sum(type_samples) / len(type_samples):.2f} "
            f"search_type_ms_max={max(type_samples):.2f} "
            f"search_type_total_ms={sum(type_samples):.2f} clear_ms={clear_ms:.2f}"
        )

        visual_open = s.measure(
            b"v",
            lambda t: "VISUAL · 1 marked" in t,
            "visual open",
        )
        visual_steps = []
        for step in range(1, 11):
            elapsed = s.measure(
                b"j",
                lambda t, count=step + 1: f"VISUAL · {count} marked" in t,
                f"visual extend {step}",
            )
            visual_steps.append(elapsed)
        visual_cancel = s.measure(
            b"\x1b",
            lambda t: "VISUAL" not in t,
            "visual cancel",
        )
        print(
            f"AUDIT input visual_open_ms={visual_open:.2f} "
            f"visual_step_ms_avg={sum(visual_steps) / len(visual_steps):.2f} "
            f"visual_step_ms_max={max(visual_steps):.2f} "
            f"visual_cancel_ms={visual_cancel:.2f}"
        )

        s.send(b"gg")
        s.wait_until(lambda t: "Blood Language Guide" in s.selected_line(), "move picker anchor")
        move_open_samples = []
        move_nav_samples = []
        move_close_samples = []
        for _ in range(5):
            move_open_samples.append(
                s.measure(
                    b"m",
                    lambda t: "Move 1 tab" in t and "FROM WINDOW 1" in t,
                    "move picker open",
                )
            )
            move_nav_samples.append(
                s.measure(
                    b"j",
                    lambda t: "New Group" in s.picker_selected_line(),
                    "move picker group down",
                )
            )
            move_nav_samples.append(
                s.measure(
                    b"j",
                    lambda t: "New Window" in s.picker_selected_line(),
                    "move picker down",
                )
            )
            move_nav_samples.append(
                s.measure(
                    b"k",
                    lambda t: "New Group" in s.picker_selected_line(),
                    "move picker group up",
                )
            )
            move_nav_samples.append(
                s.measure(
                    b"k",
                    lambda t: "WINDOW 2" in s.picker_selected_line(),
                    "move picker up",
                )
            )
            move_close_samples.append(
                s.measure(
                    b"\x1b",
                    lambda t: "Move 1 tab" not in t and "Move cancelled" in t,
                    "move picker close",
                )
            )
        print(
            f"AUDIT input move_picker_open_ms_avg={sum(move_open_samples) / len(move_open_samples):.2f} "
            f"move_picker_nav_ms_avg={sum(move_nav_samples) / len(move_nav_samples):.2f} "
            f"move_picker_close_ms_avg={sum(move_close_samples) / len(move_close_samples):.2f}"
        )

        resource_open_samples = []
        resource_close_samples = []
        for _ in range(5):
            resource_open_samples.append(
                s.measure(
                    b"4",
                    lambda t: "RESOURCE MONITOR" in t and "LIVE" in t,
                    "resource open",
                )
            )
            resource_close_samples.append(
                s.measure(
                    b"\x1b",
                    lambda t: "RESOURCE MONITOR" not in t and "12 tabs" in t,
                    "resource close",
                )
            )
        shutdown_ms = s.shutdown()
        verify_clean_exit(s)
        print(
            f"AUDIT input resource_open_ms_avg={sum(resource_open_samples) / len(resource_open_samples):.2f} "
            f"resource_close_ms_avg={sum(resource_close_samples) / len(resource_close_samples):.2f} "
            f"shutdown_ms={shutdown_ms:.2f}"
        )
    finally:
        s.cleanup()


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    lifecycle_and_soak()
    input_responsiveness()
    print("performance audit PTY run: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
