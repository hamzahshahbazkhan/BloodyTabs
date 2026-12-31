#!/usr/bin/env python3
"""Deterministic PTY regression test for M20 Phase 3 operations consistency.

Mock scenario: non-activating background wake through search Actions,
bulk-wake rejection, Flat move-picker New Group and existing native-group
destinations, and explicit Native group close-confirmation scope.

Bridge scenario: multi-browser Flat group destinations with explicit browser
ownership/no cross-browser mixing, authoritative AddTabsToGroup completion,
Native footer action gating on browser/window/group rows, and explicit
group/window/domain close-confirmation scope.
"""

import fcntl
import os
import pty
import select
import shutil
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
from tui_multi_browser_identity_pty_smoke import Bridge, connected, group, tab  # noqa: E402
from tui_short_terminal_modal_pty_smoke import Session, type_text  # noqa: E402


def line_with(s, needle):
    for line in s.text().splitlines():
        if needle in line:
            return line
    return ""


def mock_scenario():
    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        assert "Sleeping" in line_with(s, "Wikipedia")

        # Background wake through search Actions updates the row without
        # activating it or editing the search query.
        s.send(b"/")
        type_text(s, "Wikipedia")
        s.wait_for("1 of 12 tabs")
        s.wait_for("Wikipedia")
        s.send(b"\t")
        s.wait_for("Actions  ")
        s.send(b"w")
        s.wait_for("Woke Wikipedia")
        # Completed action returns to base mode with the query filter kept.
        s.wait_until(lambda t: "Actions  " not in t and "Filter  Wikipedia" in t, "wake returns base mode")
        s.wait_until(
            lambda t: not any("Wikipedia" in line and "Sleeping" in line for line in t.splitlines()),
            "Wikipedia row awake after background wake",
        )

        s.send(b"\x1b")
        s.wait_for("12 tabs")
        s.finish()
    finally:
        s.cleanup()

    # Bulk wake reloads eligible selected discarded tabs in the background.
    s_bulk = Session(rows=24, cols=100)
    try:
        s_bulk.wait_for("12 tabs")
        s_bulk.send(b"/")
        type_text(s_bulk, "is:discarded")
        s_bulk.wait_for("3 of 12 tabs")
        s_bulk.send(b"\t")
        s_bulk.wait_for("Actions  ")
        s_bulk.send(b" ")
        s_bulk.wait_for("1 marked")
        s_bulk.send(b"j")
        s_bulk.send(b" ")
        s_bulk.wait_for("2 marked")
        s_bulk.send(b"w")
        s_bulk.wait_for("Woke 2 tabs")
        s_bulk.wait_until(lambda t: "Actions  " not in t and "Filter  is:discarded" in t, "bulk wake returns base")
        assert "2 marked" not in s_bulk.text()
        # Only the 2 selected sleeping tabs woke; the third stays sleeping.
        assert sum(1 for line in s_bulk.text().splitlines() if "Sleeping" in line) >= 1
        s_bulk.send(b"q")
        deadline = time.time() + 4.0
        while time.time() < deadline:
            s_bulk.drain(0.05)
            waited, status = os.waitpid(s_bulk.pid, os.WNOHANG)
            if waited == s_bulk.pid:
                assert os.waitstatus_to_exitcode(status) == 0
                break
        else:
            raise AssertionError("bulk-wake TUI did not exit")
        s_bulk.cleanup()
    finally:
        s_bulk.cleanup()

    s = Session(rows=24, cols=100)
    try:
        s.wait_for("12 tabs")
        # Mark two source-window tabs and cancel the move picker; selection stays.
        s.send(b"\x1b[H")
        s.wait_for("Blood Language Guide")
        s.send(b"j")
        s.send(b"j")
        s.wait_for("Hacker News")
        s.send(b" ")
        s.send(b"j")
        s.wait_for("Terminal Graphics Protocols")
        s.send(b" ")
        s.wait_for("2 marked")
        s.send(b"m")
        s.wait_for("MOVE 2 TABS TO")
        s.wait_for("+ New Group")
        s.wait_for("+ New Window")
        s.send(b"\x1b")
        s.wait_for("Move cancelled")
        s.wait_until(lambda t: "2 marked" in t and "VISUAL" not in t, "marks preserved after picker cancel")

        # Create a new native group from the Flat move picker.
        s.send(b"m")
        s.wait_for("MOVE 2 TABS TO")
        s.send(b"j")
        s.wait_until(
            lambda t: any("▸" in line and "+ New Group" in line for line in t.splitlines()),
            "New Group target selected",
        )
        s.send(b"\r")
        s.wait_for("Created group")
        s.wait_until(lambda t: " marked" not in t, "marks consumed after group creation")

        # Add another ungrouped tab to the new group via the Flat group target.
        s.send(b"\x1b[H")
        for _ in range(4):
            s.send(b"j")
        s.wait_for("Linear · Active Issues")
        s.send(b"m")
        s.wait_for("MOVE 1 TAB TO")
        s.wait_for("GROUP Untitled")
        s.send(b"j")
        s.wait_until(
            lambda t: any("▸" in line and "GROUP Untitled" in line for line in t.splitlines()),
            "existing native group target selected",
        )
        s.send(b"\r")
        s.wait_for("Added tabs to group")

        # Native group close confirmation states group scope; Esc preserves it.
        s.send(b"T")
        s.wait_for("Native groups")
        s.wait_for("Mock Chromium")
        s.send(b"L")
        s.wait_for("WINDOW 1")
        s.wait_for("Untitled group")
        s.send(b"j")
        s.send(b"j")
        s.wait_until(lambda t: "Untitled group" in s.selected_line(["Untitled group"]), "group row selected")
        s.send(b"x")
        s.wait_for("Close 3 tabs in group Untitled group?")
        s.send(b"\x1b")
        s.wait_absent("Close 3 tabs in group Untitled group?")
        s.wait_until(lambda t: "Untitled group" in s.selected_line(["Untitled group"]), "group selection preserved after cancel")
        s.finish()
    finally:
        s.cleanup()


class P3Bridge(Bridge):
    def wait_for(self, predicate, timeout=8.0, label="message"):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                found = next((m for m in self.messages if predicate(m)), None)
            if found is not None:
                return found
            time.sleep(0.05)
        with self.lock:
            seen = [m.get("payload", {}).get("type") for m in self.messages]
        raise AssertionError(f"timed out waiting for {label}; saw {seen}")

    def count_payload(self, payload_type):
        with self.lock:
            return sum(1 for m in self.messages if m.get("payload", {}).get("type") == payload_type)


def bridge_scenario():
    root = tempfile.mkdtemp(prefix="bt-m20p3-pty-")
    sock_path = os.path.join(root, "bridge.sock")
    env = os.environ.copy()
    env.update({
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "BLOODYTABS_SOCKET": sock_path,
        "BLOODYTABS_DISCONNECT_GRACE_MS": "700",
    })
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(TUI_BIN, ["bloodytabs", "--multi"], env)
    rows, cols = 32, 220
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    screen = TerminalScreen(rows, cols)
    clients = []
    try:
        def drain(seconds=0.1):
            end = time.time() + seconds
            while time.time() < end:
                ready, _, _ = select.select([fd], [], [], 0.04)
                if not ready:
                    continue
                try:
                    chunk = os.read(fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                screen.feed(chunk)

        def wait_for(needle, seconds=8.0, present=True):
            end = time.time() + seconds
            while time.time() < end:
                if (needle in screen.text()) == present:
                    return True
                drain(0.1)
            state = "present" if present else "absent"
            raise AssertionError(f"waiting for {needle!r} {state}; screen:\n{screen.text()}")

        def wait_until(predicate, label, seconds=8.0):
            end = time.time() + seconds
            while time.time() < end:
                if predicate(screen.text()):
                    return True
                drain(0.1)
            raise AssertionError(f"timed out waiting for {label}; screen:\n{screen.text()}")

        def send(keys, pause=0.12):
            os.write(fd, keys if isinstance(keys, bytes) else keys.encode("utf-8"))
            drain(pause)

        def bridge_type(text):
            for ch in text:
                send(ch.encode("utf-8"), 0.04)
            drain(0.08)

        def footer_text():
            lines = screen.text().splitlines()
            return lines[-1] if lines else ""

        def picker_selected(needle):
            for line in screen.text().splitlines():
                if "▸" in line and needle in line:
                    return line
            return ""

        def picker_text():
            return "\n".join(line for line in screen.text().splitlines() if "│" in line)

        for _ in range(200):
            if os.path.exists(sock_path):
                break
            time.sleep(0.05)
        if not os.path.exists(sock_path):
            raise AssertionError("TUI bridge socket did not appear")
        a = P3Bridge(sock_path)
        b = P3Bridge(sock_path)
        clients = [a, b]
        a.send(connected("chr-a", "Chromium Alpha", "chromium"))
        b.send(connected("ffx-b", "Firefox Bravo", "firefox"))
        a.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("chr-a", "a1", "window-10", 0, "Alpha Selected"),
                tab("chr-a", "a2", "window-10", 1, "Alpha Grouped One", "g1"),
                tab("chr-a", "a3", "window-10", 2, "Alpha Grouped Two", "g1"),
                tab("chr-a", "a4", "window-20", 0, "Alpha Other Window"),
            ],
            "groups": [group("chr-a", "window-10", "Work")],
        }})
        b.send({"version": 1, "payload": {
            "type": "tab_snapshot",
            "tabs": [
                tab("ffx-b", "b1", "window-10", 0, "Bravo One"),
                tab("ffx-b", "b2", "window-10", 1, "Bravo Grouped", "bg1"),
            ],
            "groups": [{
                "id": "bg1", "browser_id": "ffx-b", "window_id": "window-10",
                "title": "Bravo Work", "color": "green", "collapsed": False,
            }],
        }})
        wait_for("2/2 connected")
        wait_for("6 tabs")
        wait_for("Alpha Selected")
        wait_for("Bravo One")

        # Flat move picker lists only same-browser same-window group targets with
        # explicit ownership, plus New Group and New Window.
        send(b"m")
        wait_for("MOVE 1 TAB TO")
        wait_for("FROM WINDOW chr1:10")
        wait_until(
            lambda _t: "WINDOW chr1:20" in picker_text()
            and "GROUP [chr1] Work" in picker_text()
            and "+ New Group" in picker_text()
            and "+ New Window" in picker_text()
            and "GROUP [ffx2]" not in picker_text()
            and "WINDOW ffx2" not in picker_text(),
            "browser-scoped Flat move destinations",
        )
        send(b"j")
        wait_until(lambda _t: "GROUP [chr1] Work" in picker_selected("GROUP [chr1] Work"), "group target selected")
        send(b"\r")
        cmd = a.wait_for(
            lambda m: m.get("payload", {}).get("type") == "add_tabs_to_group",
            label="add_tabs_to_group",
        )
        assert cmd["payload"]["group_id"] == "g1", cmd
        assert cmd["payload"]["tab_ids"] == ["a1"], cmd
        wait_for("Adding tabs to group Work")
        wait_for("Added tabs to group", present=False)
        a.send({"version": 1, "request_id": cmd["request_id"], "payload": {"type": "command_response", "ok": True}})
        a.send({"version": 1, "payload": {
            "type": "tab_updated",
            "tab": tab("chr-a", "a1", "window-10", 0, "Alpha Selected", "g1"),
        }})
        wait_for("Added tabs to group Work")
        assert a.count_payload("activate_tab") == 0
        assert b.count_payload("add_tabs_to_group") == 0

        # Native footer gating + explicit group/window/domain close scopes.
        send(b"T")
        wait_for("Native groups")
        wait_for("[chr1] Chromium Alpha")
        wait_for("[ffx2] Firefox Bravo")
        assert "create" not in footer_text(), footer_text()
        assert "ungroup tab" not in footer_text(), footer_text()
        send(b"L")
        wait_for("WINDOW chr1:10")
        wait_for("Work")
        wait_for("Alpha Grouped One")
        # Browser -> Window -> Group rows do not advertise tab-group actions.
        send(b"j")
        wait_until(lambda _t: "WINDOW chr1:10" in screen.text() and "WINDOW chr1:10" in next((l for l in screen.text().splitlines() if "▸" in l), ""), "window node selected")
        assert "create" not in footer_text(), footer_text()
        assert "ungroup tab" not in footer_text(), footer_text()
        send(b"j")
        wait_until(lambda _t: "Work" in next((l for l in screen.text().splitlines() if "▸" in l), ""), "group node selected")
        assert "create" not in footer_text(), footer_text()
        assert "ungroup tab" not in footer_text(), footer_text()
        send(b"x")
        wait_for("Close 3 tabs in group [chr1] Work?")
        send(b"\x1b")
        wait_for("Close 3 tabs in group [chr1] Work?", present=False)
        # Window scope next.
        send(b"k")
        wait_until(lambda _t: "WINDOW chr1:10" in next((l for l in screen.text().splitlines() if "▸" in l), ""), "window node reselected")
        send(b"x")
        wait_for("Close 3 tabs in WINDOW chr1:10?")
        send(b"\x1b")
        wait_for("Close 3 tabs in WINDOW chr1:10?", present=False)
        # Selected grouped tab row advertises create/ungroup context actions.
        send(b"j")
        send(b"j")
        wait_until(lambda _t: "Alpha Selected" in next((l for l in screen.text().splitlines() if "▸" in l), ""), "grouped member tab selected")
        assert "create" in footer_text(), footer_text()
        assert "ungroup tab" in footer_text(), footer_text()

        # Domain Tree group scope includes browser ownership.
        send(b"t")
        wait_for("Domain tree")
        wait_for("[chr1] shared.test")
        send(b"x")
        wait_for("Close 4 tabs in domain [chr1] shared.test?")
        send(b"\x1b")
        wait_for("Close 4 tabs in domain [chr1] shared.test?", present=False)

        # No activation command was ever emitted by these operation flows.
        assert a.count_payload("activate_tab") == 0
        assert b.count_payload("activate_tab") == 0

        send(b"q")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            waited, status = os.waitpid(pid, os.WNOHANG)
            if waited == pid:
                code = os.waitstatus_to_exitcode(status)
                assert code == 0, f"TUI exit code {code}"
                break
            drain(0.05)
        else:
            raise AssertionError("TUI did not exit cleanly")
        print("TUI M20 Phase 3 operations bridge PTY smoke: ok")
        return 0
    finally:
        for client in clients:
            try:
                client.close()
            except Exception:
                pass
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
        shutil.rmtree(root, ignore_errors=True)


def main():
    if not os.path.isfile(TUI_BIN) or not os.access(TUI_BIN, os.X_OK):
        print(f"error: missing executable: {TUI_BIN}", file=sys.stderr)
        return 2
    mock_scenario()
    print("TUI M20 Phase 3 operations mock PTY smoke: ok")
    bridge_scenario()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
