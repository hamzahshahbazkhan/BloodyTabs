# Platform Focus, Installation, and Workspace Status

## Current supported platform status (Milestone 18)

- **Verified platform:** Linux x86-64 only, with the browser versions recorded
  in [BROWSERS.md](BROWSERS.md) (Chromium 159.0.8154.112, Firefox 162.0.2, Zen
  Browser 1.28b experimental). Platform claims are limited to behavior exercised
  in this environment.
- **Native-host installation:** Linux user-level manifest registration scripts
  are provided under `scripts/` with atomic writes, safe check/uninstall
  behavior, and temporary-directory tests. They register only the browser
  native-messaging manifest; they do not install browsers, extensions, or
  system packages, and they do not discover arbitrary distro-specific browser
  paths.
- **Unsupported platforms:** macOS and Windows launchers, native-host
  installers, platform collectors, and verification do not exist. Do not
  assume support or create speculative installers for them.
- **Desktop/window-manager integration:** browser-window focus works where the
  browser API supports it; OS/compositor workspace switching remains deferred
  (BUG-008). The core does not call compositor CLIs directly and remains
  window-manager/terminal agnostic.
- **Desktop frontend:** optional Raycast-like frontend remains a future
  direction after M18–M21, not part of current release scope. No Quickshell or
  Electron integration is present.
- **Troubleshooting/install recovery:** see
  [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for missing manifests, permissions,
  bridge socket errors, stale extensions, safe uninstall, and unsupported
  platform limits.

## Historical Milestone 6 investigation: what works today

Explicit `Enter` in the normal tab list sends the protocol `activate_tab`
command (Search Enter first only focuses the TUI search result; a separate
second Enter activates explicitly). On Chromium the extension:

1. Activates the target tab with `chrome.tabs.update(id, { active: true })`.
2. Focuses the tab's browser window with
   `chrome.windows.update(windowId, { focused: true })`.

This raises/focuses the browser window through Chromium's own APIs. It does not
switch the desktop environment to the workspace/desktop containing that window.

## Correctness-recovery focus findings (post-M20)

`Enter` on a selected tab/window already does the browser-supported part:
activates the tab, focuses its browser window, and sends authoritative
`tab_activated`/`window_focused` events; window/session restoration also
refocuses the prior browser window. No desktop workspace switching is attempted
by the core. Without compositor integration there is no portable
window-to-workspace mapping; the TUI remains WM-agnostic. An optional future
Hyprland adapter using supported IPC could query/monitor workspaces and move or
focus a matched client, but mapping browser local window IDs to Hyprland
addresses is not exposed by WebExtension APIs (matching by class/title/PID is
ambiguous across profiles/windows), so such an adapter must stay external,
optional, capability-gated and honest on failure. No Hyprland/Quickshell
dependency or core change was added.

## What is missing

BUG-008 in `BUGS.md` reports that pressing `Enter` activates a tab and focuses
Chromium, but Hyprland (and other compositors) may keep the user on a different
workspace. Workspace/window switching is an OS/compositor concern, not a browser
tab API.

## Architectural boundary

The Blood core must remain window-manager and desktop agnostic. The missing
layer is a **platform adapter** with an optional capability interface such as:

- `focus_browser_window(browser_window_hint)` — focus/raise a browser window.
- `switch_to_window_workspace(window)` — switch the active workspace/desktop
  when the environment supports it.
- `capabilities()` — explicit support flags so the core can skip unsupported
  operations without hardcoding Hyprland.

Chromium's browser window identity is currently scoped to Chromium's local
window ID. A future platform adapter will need a mapping strategy (window title,
process/PID, or platform window metadata) without leaking compositor-specific
commands into `core/state.blood`/`core/events.blood`/`ui/app.blood`.

Historical options for the deferred platform integration (originally planned
Milestone 14; BUG-008 remains open/deferred; not implemented in M18):

- Linux: compositor-specific adapters (Hyprland IPC, KDE KWin, GNOME Shell,
  wlroots-dependent tools) behind one Blood interface, with a no-op fallback.
- macOS: AppleScript/Accessibility window focus and Space limitations documented.
- Windows: Win32 window focus and virtual desktop limitations documented.

The core TUI should never call `hyprctl` or another compositor CLI directly; any
integration belongs in a platform adapter/service layer.

## Verification plan for the future adapter

1. Unit tests with a fake platform adapter verifying capability checks and
   fallback when workspace switching is unsupported.
2. Real Chromium + adapter integration test verifying browser window focus.
3. Optional environment-specific smoke tests on Hyprland/KDE/GNOME verifying
   workspace switching only when the compositor adapter is installed and
   available; otherwise report "focused browser window (workspace switching
   unavailable)" honestly.
4. Ensure failure to switch workspace does not report tab activation failure.

Workspace switching is not claimed to work; only browser-level window focus is
implemented and verified. This limitation remains unchanged after M18 and is
tracked as BUG-008. macOS/Windows support remains unimplemented and unverified.
