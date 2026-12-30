#!/usr/bin/env python3
"""Real Chromium service-worker-restart and browser-restart lifecycle smoke test.

Uses an isolated temporary Chromium profile and the real unpacked MV3 adapter
and native host. Verifies:
- extension service-worker restart (CDP target close, woken by a new tab
  event) keeps the browser-session browser_id, reconnects and sends a fresh
  snapshot;
- a real browser process restart on the same profile rotates the
  browser-session browser_id and replaces old state with the new session's
  snapshot.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)
import chromium_adapter_smoke as cas  # noqa: E402


def launch_chromium(profile, port, env):
    return subprocess.Popen(
        [
            cas.CHROMIUM_BIN,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            f"--disable-extensions-except={cas.EXTENSION_DIR}",
            f"--load-extension={cas.EXTENSION_DIR}",
            f"--remote-debugging-port={port}",
            "--remote-allow-origins=*",
            "about:blank",
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=os.setsid,
    )


def stop_chromium(proc):
    if proc is None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            pass
        try:
            proc.wait(timeout=3)
        except Exception:
            pass


def messages_of(tui, kind):
    with tui.lock:
        return [m for m in tui.messages if m.get("payload", {}).get("type") == kind]


def wait_devtools(port, proc):
    for _ in range(100):
        if proc.poll() is not None:
            raise AssertionError(f"Chromium exited early rc={proc.returncode}")
        try:
            cas.http_json(port, "/json/version")
            return
        except Exception:
            time.sleep(0.1)
    raise AssertionError("devtools endpoint did not become ready")


def main():
    if not os.path.isfile(cas.HOST_BIN) or not os.access(cas.HOST_BIN, os.X_OK):
        print(f"error: native host binary not executable: {cas.HOST_BIN}", file=sys.stderr)
        return 2
    root = tempfile.mkdtemp(prefix="bt-chromium-lifecycle-")
    profile = os.path.join(root, "profile")
    manifest_dir = os.path.join(profile, "NativeMessagingHosts")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "com.bloodytabs.host.json"), "w", encoding="utf-8") as f:
        json.dump({
            "name": "com.bloodytabs.host",
            "description": "BloodyTabs lifecycle smoke host",
            "path": os.path.abspath(cas.HOST_BIN),
            "type": "stdio",
            "allowed_origins": [f"chrome-extension://{cas.EXTENSION_ID}/"],
        }, f)
    sock_path = os.path.join(root, "bridge.sock")
    tui = cas.FakeTui(sock_path)
    env = os.environ.copy()
    env["BLOODYTABS_SOCKET"] = sock_path
    proc = None
    try:
        port = cas.free_port()
        proc = launch_chromium(profile, port, env)
        first = tui.wait_for(
            lambda msgs, _: next((m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"), None),
            timeout=15.0,
            label="initial browser_connected",
        )
        old_id = first["payload"]["browser_id"]
        tui.wait_for(
            lambda msgs, _: next((m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"), None),
            timeout=15.0,
            label="initial snapshot",
        )
        wait_devtools(port, proc)
        url = "data:text/html,<title>Lifecycle Tab</title>Lifecycle Tab"
        cas.http_json(port, "/json/new?" + urllib.parse.quote(url, safe=""), method="PUT")
        tui.wait_for(
            lambda msgs, _: any(
                m.get("payload", {}).get("type") == "tab_updated"
                and m.get("payload", {}).get("tab", {}).get("title") == "Lifecycle Tab"
                for m in msgs
            ),
            timeout=15.0,
            label="lifecycle tab loaded",
        )

        # Extension service-worker restart: close the service-worker target,
        # then wake the MV3 worker with a new tab event. Same browser-session
        # browser_id, fresh connection and full snapshot are expected.
        targets = json.loads(cas.http_json(port, "/json/list"))
        sw = next(
            (t for t in targets if t.get("type") == "service_worker" and cas.EXTENSION_ID in t.get("url", "")),
            None,
        )
        assert sw and sw.get("webSocketDebuggerUrl"), targets
        before_connected = len(messages_of(tui, "browser_connected"))
        before_snapshots = len(messages_of(tui, "tab_snapshot"))
        cas.http_json(port, "/json/close/" + sw["id"])
        # Creating a browser tab wakes the restarted MV3 service worker, which
        # runs its top-level ensureConnected() and reconnects the native host.
        time.sleep(0.4)
        wake_url = "data:text/html,<title>Wake Tab</title>Wake Tab"
        cas.http_json(port, "/json/new?" + urllib.parse.quote(wake_url, safe=""), method="PUT")
        reloaded = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) > before_connected else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"]),
            timeout=20.0,
            label="browser_connected after service-worker restart",
        )
        assert reloaded[-1]["payload"]["browser_id"] == old_id, reloaded[-1]
        snap_after_reload = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) > before_snapshots else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"]),
            timeout=20.0,
            label="snapshot after service-worker restart",
        )
        assert any(
            t.get("title") == "Lifecycle Tab" and t.get("browser_id") == old_id
            for t in snap_after_reload[-1]["payload"].get("tabs", [])
        ), snap_after_reload[-1]
        print("chromium lifecycle: service-worker restart reconnected with same browser_id and fresh snapshot")

        # Browser process restart on the same profile: session identity must
        # rotate and old tabs must not be carried into the new snapshot.
        before_connected = len(messages_of(tui, "browser_connected"))
        before_snapshots = len(messages_of(tui, "tab_snapshot"))
        stop_chromium(proc)
        proc = None
        new_port = cas.free_port()
        proc = launch_chromium(profile, new_port, env)
        new_connected = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) > before_connected else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "browser_connected"]),
            timeout=20.0,
            label="browser_connected after restart",
        )
        new_id = new_connected[-1]["payload"]["browser_id"]
        assert new_id != old_id, (old_id, new_id)
        new_snapshot = tui.wait_for(
            lambda msgs, _: (
                lambda arr: arr if len(arr) > before_snapshots else None
            )([m for m in msgs if m.get("payload", {}).get("type") == "tab_snapshot"]),
            timeout=20.0,
            label="snapshot after restart",
        )
        tabs = new_snapshot[-1]["payload"].get("tabs", [])
        assert all(t.get("browser_id") == new_id for t in tabs), tabs
        assert all(t.get("title") != "Lifecycle Tab" for t in tabs), tabs
        print("chromium lifecycle: browser restart rotated browser_id and replaced old snapshot state")
        print("chromium lifecycle smoke: ok")
        return 0
    finally:
        stop_chromium(proc)
        tui.close()
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
