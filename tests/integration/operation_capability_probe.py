#!/usr/bin/env python3
"""Real-browser capability probe for operations introduced/verified in M20 Phase 3.

Probes, against an actual headless browser and its WebExtension API surface:

* background wake via `tabs.reload(discardedTabId)` (does it clear discarded
  state without activating the tab or focusing another window, preserving
  tab/window identity, and which events fire);
* native tab-group move/membership behavior: `tabGroups.move`, moving a group
  to another window, moving a member out, adding an ungrouped tab to an
  existing group, creating a new group, cross-window group-add behavior,
  missing destination window, atomic rejection of a batch with a missing tab,
  and stale group IDs.

Usage:
  python3 tests/integration/operation_capability_probe.py chromium
  python3 tests/integration/operation_capability_probe.py firefox
  python3 tests/integration/operation_capability_probe.py zen
  python3 tests/integration/operation_capability_probe.py chromium --output /tmp/probe.json

Result JSON is printed on stdout. Browser binaries can be overridden with
CHROMIUM_BIN / FIREFOX_BIN / ZEN_BIN. Chromium uses the built native host and
unpacked `adapters/chromium` extension; Firefox/Zen install a temporary probe
extension via Marionette and do not require the BloodyTabs adapter.
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(SCRIPT_DIR))
sys.path.insert(0, SCRIPT_DIR)

PROBE_JS = r"""
(async () => {
  const api = globalThis.chrome || globalThis.browser;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const out = { ua: navigator.userAgent, wake: {}, groupMove: {} };
  const tabInfo = t => t ? ({
    id: t.id, title: t.title, windowId: t.windowId, index: t.index,
    active: t.active, discarded: t.discarded, status: t.status,
    groupId: t.groupId === undefined ? null : t.groupId, pinned: t.pinned,
  }) : null;
  const allTabs = async () => (await api.tabs.query({})).map(tabInfo);
  const findTitle = async title => (await api.tabs.query({})).find(t => t.title === title);
  const waitFor = async (fn, ms = 8000, label = 'condition') => {
    const end = Date.now() + ms;
    let last = null;
    while (Date.now() < end) {
      try { const v = await fn(); last = v; if (v) return v; } catch (e) { last = String(e && e.message || e); }
      await sleep(100);
    }
    throw new Error('timeout ' + label + ' last=' + JSON.stringify(last));
  };
  const activeInfo = async () => ({
    activeTabs: (await api.tabs.query({ active: true })).map(tabInfo),
    focusedWindow: (await api.windows.getLastFocused()).id,
  });
  const pageUrl = title => '__PAGE_URL__' + title;
  const makeTab = async (title, windowId, active = false) => {
    const props = { url: pageUrl(title), active };
    if (windowId !== undefined) props.windowId = windowId;
    const created = await api.tabs.create(props);
    const tab = await waitFor(async () => {
      const t = await api.tabs.get(created.id);
      return t && t.title === title && t.status === 'complete' && t.discarded !== true ? t : null;
    }, 10000, 'tab load ' + title);
    return tab;
  };
  const errorText = e => String(e && e.message || e);

  // ---------- Background wake probe ----------
  try {
    const active = await makeTab('P3 Wake Active', undefined, true);
    const target = await makeTab('P3 Wake Target', active.windowId, false);
    const originalTargetId = target.id;
    await api.tabs.discard(target.id);
    await sleep(400);
    const discarded = await waitFor(async () => {
      const t = await findTitle('P3 Wake Target');
      return t && t.discarded === true ? t : null;
    }, 8000, 'discard target');
    const discardedId = discarded.id;
    const beforeActive = await activeInfo();
    const events = [];
    const onActivated = info => events.push({ type: 'activated', tabId: info.tabId, windowId: info.windowId });
    const onUpdated = (tabId, change) => {
      if (tabId === discardedId && change && (
        Object.prototype.hasOwnProperty.call(change, 'discarded')
        || Object.prototype.hasOwnProperty.call(change, 'status')
      )) {
        events.push({ type: 'updated', tabId, change });
      }
    };
    api.tabs.onActivated.addListener(onActivated);
    api.tabs.onUpdated.addListener(onUpdated);
    let reloadError = null;
    try { await api.tabs.reload(discardedId); } catch (e) { reloadError = errorText(e); }
    const woke = await waitFor(async () => {
      let t = null;
      try { t = await api.tabs.get(discardedId); } catch (_) { t = await findTitle('P3 Wake Target'); }
      return t && t.discarded === false && t.status === 'complete' ? t : null;
    }, 10000, 'background wake complete');
    await sleep(300);
    api.tabs.onActivated.removeListener(onActivated);
    api.tabs.onUpdated.removeListener(onUpdated);
    const afterActive = await activeInfo();
    out.wake = {
      reloadType: typeof api.tabs.reload,
      originalTargetId,
      discardReplacedTabId: discardedId !== originalTargetId,
      discardedBefore: tabInfo(discarded),
      reloadError,
      woke: tabInfo(woke),
      beforeActive,
      afterActive,
      sameId: woke.id === discardedId,
      sameWindow: woke.windowId === discarded.windowId,
      sameIndex: woke.index === discarded.index,
      remainedInactive: woke.active === false,
      activeTabsPreserved: JSON.stringify(beforeActive.activeTabs.map(t => t.id)) === JSON.stringify(afterActive.activeTabs.map(t => t.id)),
      focusedWindowPreserved: beforeActive.focusedWindow === afterActive.focusedWindow,
      events,
      noActivationEvent: !events.some(e => e.type === 'activated' && e.tabId === discardedId),
    };
    let missingError = null;
    try { await api.tabs.reload(999999999); } catch (e) { missingError = errorText(e); }
    out.wake.missingTabReloadError = missingError;
  } catch (e) {
    out.wake.error = errorText(e);
  }

  // ---------- Tab group / move probe ----------
  try {
    const baseWin = (await api.windows.getLastFocused()).id;
    out.groupMove = { baseWindow: baseWin, tabGroupsMoveType: api.tabGroups ? typeof api.tabGroups.move : 'undefined' };
    const a = await makeTab('P3 GM A', baseWin);
    const b = await makeTab('P3 GM B', baseWin);
    const c = await makeTab('P3 GM C', baseWin);
    const d = await makeTab('P3 GM D', baseWin);
    const e = await makeTab('P3 GM E', baseWin);
    const g1 = await api.tabs.group({ tabIds: [a.id, b.id] });
    const g2 = await api.tabs.group({ tabIds: [c.id, d.id] });
    out.groupMove.created = { g1, g2 };
    const second = await api.windows.create({ url: pageUrl('P3 GM W2 A'), focused: false });
    await sleep(700);
    const w2Tabs = await api.tabs.query({ windowId: second.id });
    const w2a = await waitFor(async () => (await api.tabs.query({ windowId: second.id }))
      .find(t => t.title === 'P3 GM W2 A' && t.status === 'complete') || w2Tabs[0], 8000, 'second window tab');
    const w2b = await makeTab('P3 GM W2 B', second.id);
    out.groupMove.windows = { baseWin, secondWin: second.id };

    // Whole group move to another window.
    const beforeMove = await activeInfo();
    const membersBefore = (await api.tabs.query({ groupId: g1 })).map(t => t.id).sort();
    out.groupMove.tabGroupsMoveAvailable = typeof api.tabGroups.move === 'function';
    if (typeof api.tabGroups.move === 'function') {
      try {
        const result = await api.tabGroups.move(g1, { windowId: second.id, index: 1 });
        out.groupMove.wholeGroupMove = { ok: true, result: result && typeof result === 'object' ? result : String(result) };
      } catch (err) {
        out.groupMove.wholeGroupMove = { ok: false, error: errorText(err) };
      }
      await sleep(900);
      const afterMove = await activeInfo();
      const movedMembers = await api.tabs.query({ windowId: second.id });
      const inGroup = movedMembers.filter(t => t.groupId === g1).map(t => t.id).sort();
      let group = null;
      try { group = await api.tabGroups.get(g1); } catch (err) { group = { error: errorText(err) }; }
      out.groupMove.afterWholeGroupMove = {
        group,
        membersInSecondWindow: inGroup,
        sameMemberIds: JSON.stringify(inGroup) === JSON.stringify(membersBefore),
        activeTabsPreserved: JSON.stringify(beforeMove.activeTabs.map(t => t.id)) === JSON.stringify(afterMove.activeTabs.map(t => t.id)),
        focusedWindowPreserved: beforeMove.focusedWindow === afterMove.focusedWindow,
        tabs: (await allTabs()).map(t => ({ id: t.id, title: t.title, windowId: t.windowId, groupId: t.groupId, index: t.index })),
      };
    } else {
      out.groupMove.wholeGroupMove = { available: false };
    }

    // Add an ungrouped tab into an existing same-window group (g2 stayed in base window).
    const targetWindow = (await api.tabs.get(e.id)).windowId;
    try {
      const r = await api.tabs.group({ groupId: g2, tabIds: [e.id] });
      out.groupMove.ungroupedIntoExistingGroup = { ok: true, result: r };
    } catch (err) {
      out.groupMove.ungroupedIntoExistingGroup = { ok: false, error: errorText(err), targetWindow };
    }
    await sleep(600);
    const eAfter = await api.tabs.get(e.id);
    out.groupMove.ungroupedIntoExistingGroup.after = tabInfo(eAfter);

    // Move a grouped member out across windows via tabs.move; check whether it ungroups.
    let memberOutTarget = c;
    let moveWindow = baseWin === second.id ? second.id : second.id;
    if (c.windowId === moveWindow) moveWindow = baseWin;
    let memberBefore = null;
    try { memberBefore = await api.tabs.get(c.id); } catch (err) { memberBefore = { error: errorText(err) }; }
    try {
      const moved = await api.tabs.move(c.id, { windowId: moveWindow, index: 0 });
      out.groupMove.memberOut = { ok: true, result: (Array.isArray(moved) ? moved : [moved]).map(tabInfo) };
    } catch (err) {
      out.groupMove.memberOut = { ok: false, error: errorText(err) };
    }
    await sleep(700);
    let memberAfter = null;
    try { memberAfter = await api.tabs.get(c.id); } catch (err) { memberAfter = { error: errorText(err) }; }
    out.groupMove.memberOut.after = tabInfo(memberAfter);
    out.groupMove.memberOut.before = tabInfo(memberBefore);

    // Same-window reorder of a grouped member records before/after membership.
    try {
      const beforeReorder = await api.tabs.get(d.id);
      const moved = await api.tabs.move(d.id, { windowId: beforeReorder.windowId, index: 0 });
      out.groupMove.sameWindowReorder = {
        ok: true,
        result: (Array.isArray(moved) ? moved : [moved]).map(tabInfo),
        before: tabInfo(beforeReorder),
      };
      await sleep(500);
      const afterReorder = await api.tabs.get(d.id);
      out.groupMove.sameWindowReorder.after = tabInfo(afterReorder);
      out.groupMove.sameWindowReorder.groupPreserved = afterReorder.groupId === beforeReorder.groupId;
    } catch (err) {
      out.groupMove.sameWindowReorder = { ok: false, error: errorText(err) };
    }

    // Cross-window add: ungrouped tab in base window into g1 (now in second window).
    const crossTab = await makeTab('P3 GM Cross', baseWin);
    const beforeCross = tabInfo(crossTab);
    const groupWindow = (await api.tabs.get(a.id)).windowId;
    let crossGroup = g1;
    if (groupWindow === beforeCross.windowId) {
      // g1 did not move (e.g. failed/unsupported tabGroups.move); use g2 in base
      // and a tab in the second window to still exercise cross-window add.
      const opposite = beforeCross.windowId === second.id ? baseWin : second.id;
      const alt = await makeTab('P3 GM Cross Alt', opposite);
      try {
        const r = await api.tabs.group({ groupId: g2, tabIds: [alt.id] });
        out.groupMove.crossWindowIntoExisting = { ok: true, result: r };
      } catch (err) {
        out.groupMove.crossWindowIntoExisting = { ok: false, error: errorText(err) };
      }
      await sleep(700);
      out.groupMove.crossWindowIntoExisting.before = tabInfo(alt);
      out.groupMove.crossWindowIntoExisting.after = tabInfo(await api.tabs.get(alt.id));
      out.groupMove.crossWindowIntoExisting.groupWindow = groupWindow;
    } else {
      try {
        const r = await api.tabs.group({ groupId: crossGroup, tabIds: [crossTab.id] });
        out.groupMove.crossWindowIntoExisting = { ok: true, result: r };
      } catch (err) {
        out.groupMove.crossWindowIntoExisting = { ok: false, error: errorText(err) };
      }
      await sleep(700);
      out.groupMove.crossWindowIntoExisting.before = beforeCross;
      out.groupMove.crossWindowIntoExisting.after = tabInfo(await api.tabs.get(crossTab.id));
      out.groupMove.crossWindowIntoExisting.groupWindow = groupWindow;
    }

    // Create a new group from normally ungrouped tabs.
    try {
      const f = await makeTab('P3 GM New F', baseWin);
      const g = await makeTab('P3 GM New G', baseWin);
      const fresh = await api.tabs.group({ tabIds: [f.id, g.id] });
      out.groupMove.newGroup = { ok: true, result: fresh };
      await sleep(400);
      out.groupMove.newGroup.after = [tabInfo(await api.tabs.get(f.id)), tabInfo(await api.tabs.get(g.id))];
    } catch (err) {
      out.groupMove.newGroup = { ok: false, error: errorText(err) };
    }

    // Destination window disappears: create + remove a window then attempt group move.
    try {
      const doomed = await api.windows.create({ url: pageUrl('P3 Doomed'), focused: false });
      const doomedId = doomed.id;
      await api.windows.remove(doomedId);
      await sleep(500);
      if (typeof api.tabGroups.move === 'function') {
        try {
          const r = await api.tabGroups.move(g2, { windowId: doomedId, index: 0 });
          out.groupMove.destinationMissing = { ok: true, result: r };
        } catch (err) {
          out.groupMove.destinationMissing = { ok: false, error: errorText(err) };
        }
      } else {
        out.groupMove.destinationMissing = { available: false };
      }
    } catch (err) {
      out.groupMove.destinationMissing = { ok: false, error: errorText(err) };
    }

    // Batch with a missing tab id must reject atomically (valid tab not moved).
    try {
      const valid = await makeTab('P3 GM Atomic', baseWin);
      const validBefore = tabInfo(valid);
      let batchResult = null;
      try {
        const r = await api.tabs.group({ groupId: g2, tabIds: [valid.id, 999999999] });
        batchResult = { ok: true, result: r };
      } catch (err) {
        batchResult = { ok: false, error: errorText(err) };
      }
      await sleep(500);
      let still = null;
      try { still = tabInfo(await api.tabs.get(valid.id)); } catch (err) { still = { error: errorText(err) }; }
      out.groupMove.partialBatch = { ...batchResult, before: validBefore, after: still };
    } catch (err) {
      out.groupMove.partialBatch = { ok: false, error: errorText(err) };
    }

    // Stale group id: ungroup all remaining members then attempt group-add/move.
    try {
        const staleA = await makeTab('P3 GM Stale A', baseWin);
      const staleB = await makeTab('P3 GM Stale B', baseWin);
      const stale = await api.tabs.group({ tabIds: [staleA.id, staleB.id] });
      const staleTabs = (await api.tabs.query({ groupId: stale })).map(t => t.id);
      for (const id of staleTabs) { try { await api.tabs.ungroup(id); } catch (_) {} }
      await sleep(500);
      let staleAdd = null;
      try {
        const r = await api.tabs.group({ groupId: stale, tabIds: [staleTabs[0]] });
        staleAdd = { ok: true, result: r };
      } catch (err) {
        staleAdd = { ok: false, error: errorText(err) };
      }
      let staleMove = null;
      if (typeof api.tabGroups.move === 'function') {
        try {
          const r = await api.tabGroups.move(stale, { windowId: baseWin, index: 0 });
          staleMove = { ok: true, result: r };
        } catch (err) {
          staleMove = { ok: false, error: errorText(err) };
        }
      } else {
        staleMove = { available: false };
      }
      out.groupMove.staleGroup = { staleGroupId: stale, staleAdd, staleMove };
    } catch (err) {
      out.groupMove.staleGroup = { ok: false, error: errorText(err) };
    }
  } catch (e) {
    out.groupMove.error = errorText(e);
  }
  out.crossBrowserNativeMove = false;
  return out;
})()
"""


def probe_value(result):
    if "exceptionDetails" in result:
        raise AssertionError(f"service worker eval failed: {result}")
    return result.get("result", {}).get("value")


def run_chromium(browser_bin):
    os.environ.setdefault("CHROMIUM_BIN", browser_bin)
    import native_group_chromium_smoke as ng
    import chromium_adapter_smoke as cas
    # chromium_adapter_smoke treats sys.argv[1] as its host path when imported
    # as a script; this CLI uses argv[1] for the browser selector, so pin the
    # built host path explicitly.
    cas.HOST_BIN = os.path.join(REPO, "bloodytabs-host")
    root = tempfile.mkdtemp(prefix="bt-p3-probe-chr-")
    session = ng.BrowserSession(root, "probe", cas.EXTENSION_DIR)
    try:
        try:
            session.start()
        except Exception:
            try:
                if os.path.exists(session.log_path):
                    with open(session.log_path, encoding="utf-8", errors="replace") as f:
                        print(f.read()[-3000:], file=sys.stderr)
            except OSError:
                pass
            raise
        targets = json.loads(ng.http_json(session.port, "/json/list"))
        worker = next(t for t in targets if t.get("type") == "service_worker" and cas.EXTENSION_ID in t.get("url", ""))
        cdp = cas.CDPClient(worker["webSocketDebuggerUrl"])
        cdp.sock.settimeout(90)
        try:
            expression = PROBE_JS.replace(
                "const pageUrl = title => '__PAGE_URL__' + title;",
                "const pageUrl = title => 'data:text/html,' + encodeURIComponent('<title>' + title + '</title>' + title);",
            )
            res = cdp.call("Runtime.evaluate", {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": True,
            })
            return probe_value(res)
        finally:
            cdp.close()
    finally:
        try:
            session.stop()
        except Exception:
            pass
        shutil.rmtree(root, ignore_errors=True)


def run_gecko(browser_arg, browser_bin):
    import gecko_adapter_smoke as base
    root = tempfile.mkdtemp(prefix=f"bt-p3-probe-{browser_arg}-")
    ext = os.path.join(root, "ext")
    os.makedirs(ext)
    manifest = {
        "manifest_version": 3,
        "name": "BloodyTabs Operation Probe",
        "version": "0.1.0",
        "permissions": ["tabs", "tabGroups"],
        "host_permissions": ["http://127.0.0.1/*"],
        "background": {"scripts": ["background.js"]},
        "browser_specific_settings": {"gecko": {"id": "p3probe@bloodytabs.test"}},
    }
    with open(os.path.join(ext, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    result_holder = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/page/"):
                title = urllib.parse.unquote(self.path.split("/page/", 1)[1])
                body = ("<!doctype html><title>" + title + "</title><pre>" + title + "</pre>").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("content-length", "0"))
            result_holder["data"] = self.rfile.read(length).decode("utf-8")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bg = PROBE_JS.replace("__PAGE_URL__", f"http://127.0.0.1:{port}/page/")
    # Wrap the probe body so it posts JSON back to the local probe server.
    bg_wrapped = (
        "(async () => {\n"
        "  const __probe = " + bg.strip() + ";\n"
        "  const __out = await __probe;\n"
        "  try { await fetch('http://127.0.0.1:" + str(port) + "/result', {method:'POST', headers:{'content-type':'application/json'}, body: JSON.stringify(__out)}); } catch (e) {}\n"
        "})();\n"
    )
    with open(os.path.join(ext, "background.js"), "w", encoding="utf-8") as f:
        f.write(bg_wrapped)
    profile = os.path.join(root, "profile")
    home = os.path.join(root, "home")
    os.makedirs(profile)
    os.makedirs(home)
    mport = base.free_port()
    with open(os.path.join(profile, "user.js"), "w", encoding="utf-8") as f:
        f.write(
            f'user_pref("marionette.port", {mport});\n'
            'user_pref("browser.startup.page", 0);\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
            'user_pref("toolkit.telemetry.enabled", false);\n'
            'user_pref("extensions.autoDisableScopes", 0);\n'
            'user_pref("xpinstall.signatures.required", false);\n'
        )
    env = os.environ.copy()
    env.update({
        "HOME": home,
        "XDG_CONFIG_HOME": os.path.join(home, ".config"),
        "XDG_CACHE_HOME": os.path.join(home, ".cache"),
        "MOZ_HEADLESS": "1",
        "MOZ_CRASHREPORTER_DISABLE": "1",
        "MOZ_DISABLE_AUTO_SAFE_MODE": "1",
        "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
    })
    log = open(os.path.join(root, "browser.log"), "wb")
    proc = subprocess.Popen(
        [browser_bin, "--headless", "--no-remote", "--profile", profile, "--marionette"],
        env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    raw = None
    mn = None
    try:
        raw = base.connect_marionette(mport, proc)
        mn = base.Marionette(raw)
        greeting = mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        mn.command("WebDriver:NewSession", {"capabilities": {}})
        mn.command("Marionette:SetContext", {"value": "chrome"})
        mn.command("Addon:Install", {"path": ext, "temporary": True})
        deadline = time.time() + 90.0
        while time.time() < deadline and "data" not in result_holder:
            time.sleep(0.2)
        if "data" not in result_holder:
            raise AssertionError("gecko probe did not return a result")
        result = json.loads(result_holder["data"])
        result["browserArg"] = browser_arg
        return result
    finally:
        if mn is not None:
            try:
                mn.command("Marionette:Quit", {"flags": []})
            except Exception:
                pass
        if raw is not None:
            try:
                raw.close()
            except Exception:
                pass
        if proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        log.close()
        server.shutdown()
        shutil.rmtree(root, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Probe real browser wake/group-move capabilities")
    parser.add_argument("browser", choices=["chromium", "firefox", "zen"])
    parser.add_argument("--output", help="write JSON result to this path")
    parser.add_argument("--chromium-bin", default=os.environ.get("CHROMIUM_BIN", "chromium"))
    parser.add_argument("--firefox-bin", default=os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox")
    parser.add_argument("--zen-bin", default=os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser")
    args = parser.parse_args()
    if args.browser == "chromium":
        result = run_chromium(args.chromium_bin)
    elif args.browser == "firefox":
        result = run_gecko("firefox", args.firefox_bin)
    else:
        result = run_gecko("zen", args.zen_bin)
    text = json.dumps(result, indent=2)
    print(text)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    # Clear summary for CI logs.
    wake = result.get("wake", {})
    group = result.get("groupMove", {})
    print(
        "SUMMARY",
        args.browser,
        "wake_ok=" + str(bool(wake.get("woke") and wake.get("remainedInactive") and wake.get("activeTabsPreserved") and wake.get("focusedWindowPreserved"))),
        "tabGroupsMove=" + str(group.get("tabGroupsMoveAvailable")),
        "wholeGroupMove=" + str((group.get("wholeGroupMove") or {}).get("ok")),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
