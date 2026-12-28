# Platform Focus and Workspace Investigation (Milestone 6)

## What works today

`Enter` (and search-result `Enter`) sends the protocol `activate_tab` command.
On Chromium the extension:

1. Activates the target tab with `chrome.tabs.update(id, { active: true })`.
2. Focuses the tab's browser window with
   `chrome.windows.update(windowId, { focused: true })`.

This raises/focuses the browser window through Chromium's own APIs. It does not
switch the desktop environment to the workspace/desktop containing that window.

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

Implementation options for Milestone 14 (platform integration):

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

Milestone 6 does not claim workspace switching works; only browser-level window
focus is implemented and verified.
