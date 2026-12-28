# BloodyTabs Bug Backlog

Status values: `open`, `investigating`, `fixed`, `deferred`.

Severity values:

- **P0 — Critical:** wrong tab closed/moved/modified, data loss or dangerous
  state corruption, crashes or unrecoverable failures, security/permission
  problems.
- **P1 — Functional:** incorrect keyboard behavior, search or selection bugs,
  incorrect displayed state, inconsistent operations, broken navigation.
- **P2 — UX and polish:** visual imperfections, spacing/layout issues,
  interaction preferences, presentation issues.

Most Milestone 4 bug reports are intentionally deferred to a dedicated
stabilization milestone; Milestone 5 work does not silently expand into a
general bug-fixing pass.

## Reported issues

### BUG-001 — Tab identity behavior reported as "Tab ID not changing"

- **Description:** User report: "Workings: Tab ID not changing" (reported
  wording preserved; needs a concrete reproduction to disambiguate whether a
  tab identifier was expected to change, stay stable, or remap).
- **Expected behavior:** Tab identifiers should remain consistent across
  operations and accurately follow browser-side tab replacement.
- **Actual behavior:** User reported tab ID behavior not changing as expected.
- **Severity:** P1 — Functional
- **Affected component:** Chromium adapter tab identity / core model
- **Status:** fixed — Milestone 6.1 root cause identified: the user's running
  Chromium had cached an older loaded extension (0.1.0/pre-Milestone 4) that
  did not listen to `chrome.tabs.onReplaced`, so Blood never received
  `tab_replaced` when Chromium replaced a tab ID (for example during discard)
  and kept showing the stale ID. Extension 0.2.0 emits `tab_replaced`; real
  Chromium verification confirms the replacement ID reaches the snapshot and
  Blood remaps selection/marks/pending operations. See BUG-013.

### BUG-002 — Tab reordering does not work

- **Description:** User report: "reording not workign".
- **Expected behavior:** Reordering tabs through the TUI should update the
  visible order and/or browser tab order as supported by the adapter.
- **Actual behavior:** User reported that reordering is not working.
- **Severity:** P1 — Functional
- **Affected component:** TUI navigation / model / Chromium adapter
- **Status:** fixed — Milestone 6 adds physical `J`/`K` reordering via
  `move_tab` with pinned boundaries, core index reconciliation, and Manual sort
  following physical browser indices. Verified in mock tests and real Chromium.

### BUG-003 — Space multi-selection should use a visual-mode interaction

- **Description:** User report: "space thing is not good instaed it should be
  visual mode".
- **Expected behavior:** Selection should provide a clear visual-mode style
  interaction rather than only a direct Space toggle.
- **Actual behavior:** Space toggles stable-ID mark selection directly.
- **Severity:** P2 — UX and polish
- **Affected component:** TUI selection interaction
- **Status:** fixed — Milestone 6 adds `v` Vim-style visual selection (red dots
  + VISUAL indicator, incremental ranges, Esc cancel preserving Space marks,
  `v` retain) while keeping Space independent selection as required.

### BUG-004 — Move should support creating a new window and moving to it

- **Description:** User report: "should create a new window and move to it".
- **Expected behavior:** The move flow should allow creating a new browser
  window and moving the selected tab into it.
- **Actual behavior:** The move picker lists only existing destination windows
  other than the source window.
- **Severity:** P2 — UX and polish (feature interaction gap)
- **Affected component:** Move overlay / core operations / Chromium adapter
- **Status:** fixed — Milestone 6 adds a `New Window` target in the move picker
  using `move_tab_to_new_window` / `chrome.windows.create({tabId})`, verified
  against a real new Chromium window. Milestone 6.1 adds an explicit
  `move_tab_to_new_window` capability (default `false` for older adapters) so
  the picker option is hidden rather than sending an unknown command to a
  stale extension; extension 0.2.0 advertises it only when
  `chrome.windows.create` is available.

### BUG-005 — Chromium memory and CPU columns are not populated

- **Description:** User report: "memory and cpu display".
- **Expected behavior:** Resource columns should show real browser resource
  values when the browser exposes them.
- **Actual behavior:** Chromium reports `resource_metrics: false`; the TUI
  displays `—` rather than fabricating per-tab values.
- **Severity:** P2 — UX and polish
- **Affected component:** Resource metrics / Chromium adapter
- **Status:** deferred (Resource Monitoring milestone; not part of
  stabilization scope)

### BUG-006 — Better sorting modes are needed

- **Description:** User report: "better sorrings".
- **Expected behavior:** Provide useful, predictable sort modes beyond
  manual/name ordering.
- **Actual behavior:** Previously only Manual, Name A-Z and Name Z-A were
  available.
- **Severity:** P2 — UX and polish
- **Affected component:** TUI / model sorting
- **Status:** fixed — Milestone 5 adds Domain, Recent, Pinned and Active sort
  modes with deterministic ties and stable selection.

### BUG-007 — Sleep/discard does not sleep any tab

- **Description:** User report: "sleep bugs not sleeping any tab".
- **Expected behavior:** Pressing `s` on an eligible inactive tab should
  discard/sleep it and confirm the new state from browser events.
- **Actual behavior:** User reported no tab being put to sleep.
- **Severity:** P1 — Functional
- **Affected component:** Discard operation / Chromium adapter
- **Status:** fixed — Milestone 6 verified actual Chromium discard state:
  eligible inactive tabs (including pinned inactive tabs) become discarded and
  unloaded, active tabs are refused with a useful reason, tab-ID replacement is
  remapped, and wake via activation restores the tab. Milestone 6.1 found why
  the user's normal profile still appeared not to sleep: Chromium had cached
  the earlier loaded extension (0.1.0/pre-Milestone 4), which lacked the
  `tab_replaced` listener/discard verification and kept the stale tab ID after
  Chromium replaced it. In a clean temporary profile with extension 0.2.0,
  `chrome.tabs.query` reports `discarded: true` after `chrome.tabs.discard`
  and the TUI reconciles through `tab_replaced` → `tab_discarded` → success.
  Reload the extension in `chrome://extensions` after updating source; see
  BUG-013 and `docs/CHROMIUM.md`.

### BUG-008 — Enter does not switch the desktop workspace and focus there

- **Description:** User report: "enter does not take me to the workspac eand
  focurs there. but to be honest is it even possible in hyprland".
- **Expected behavior:** Activating a tab should focus its browser window and,
  where supported by the desktop environment, switch to that window's
  workspace.
- **Actual behavior:** Enter activates the tab and focuses the browser window,
  but does not switch the compositor/workspace to it.
- **Severity:** P1 — Functional
- **Affected component:** Platform/window-manager focus integration
- **Status:** deferred — Milestone 6 investigates and documents in
  `docs/PLATFORM.md`: Chromium browser-window focus works; OS workspace
  switching requires a separate platform adapter and must not hardcode
  Hyprland into the core.

### BUG-009 — "Tab no longer exists" while tab still exists (pin/pinned)

- **Description:** User note in `bugs.md`: "tab no longer exists bug even though
  the tab existe even while pinnign and not pinned".
- **Expected behavior:** Pinning/unpinning a tab that exists in the browser
  (including after Chromium discard ID replacement) should succeed; only truly
  stale IDs should fail with `stale_tab_id`.
- **Actual behavior (reported):** operation reported that the tab no longer
  exists even though it was still present, around pin/unpin.
- **Reproduction / verification:** Milestone 6 real-Chromium tests discard a
  tab (forcing a new Chromium local ID), verify `tab_replaced` remaps state,
  then pin and unpin the replacement ID successfully; the old ID fails
  explicitly as stale. Tab updates carrying index changes are also reconciled
  against peer indices and Manual order. Milestone 6.1 traced the user's
  "tab no longer exists" report to the cached 0.1.0 extension lacking the
  `tab_replaced` handler: the TUI kept the old ID and sent it on pin/unpin.
  With extension 0.2.0 loaded, the replacement ID is used and the stale ID is
  rejected explicitly.
- **Severity:** P1 — Functional
- **Affected component:** Chromium adapter tab identity / core pin & tab state
- **Status:** fixed — verified in clean real Chromium 159 with extension 0.2.0;
  users must reload the unpacked extension after updating (BUG-013).

### BUG-010 — Undo for closed tabs

- **Description:** User note in `bugs.md`: "there should be an undo button. that
  brings back the tab".
- **Expected behavior:** A keyboard command should restore the most recently
  closed tab from the browser.
- **Actual behavior:** Previously closing a tab was irreversible in BloodyTabs.
- **Implementation:** `u` in normal mode sends `restore_closed_tab`; Chromium
  uses `chrome.sessions.getRecentlyClosed` + `chrome.sessions.restore` (with
  minimal `sessions` permission) and reports a clear error when no recently
  closed tab exists. Blood reconciles the restored tab through authoritative
  `tab_created` events (new tab ID). Mock mode keeps a closed-tab stack.
- **Milestone 6.1 finding:** the user's "browser does not support reopening
  closed tabs" message came from the stale loaded 0.1.0 extension, whose
  capability object omitted `restore_closed` and whose granted permissions
  omitted `sessions`. Extension 0.2.0 advertises `restore_closed` only when
  the `chrome.sessions` API is present and returns a clear error if the API is
  unavailable (for example a stale manifest). Clean real Chromium confirms
  `chrome.sessions.restore` recreates the closed tab and `/json/list` shows it
  again; the TUI reconciles the new restored tab ID.
- **Severity:** P2 — UX and polish
- **Affected component:** Operations / Chromium adapter / TUI key dispatch
- **Status:** fixed — verified in Blood unit/mock tests and clean real Chromium
  159 with extension 0.2.0 (`stabilization_chromium_smoke.py`,
  `tui_stabilization_chromium_pty_smoke.py`). Reload extension after updates
  (BUG-013).

### BUG-011 — Fuzzy URL subsequence matched URL boilerplate

- **Description:** Discovered during Milestone 6 real-Chromium testing: with
  `data:` URL tabs, querying `TUI Delta` matched all four `TUI *` tabs because
  the token `delta` matched `data:text/html...` as an ordered subsequence.
- **Expected behavior:** A multi-word query should not match unrelated tabs
  through loose URL-boilerplate subsequences; URL matching remains useful for
  exact/prefix/consecutive substring queries.
- **Actual behavior before fix:** Four of five tabs appeared for `TUI Delta`.
- **Fix:** URL field matching now accepts exact, prefix, and consecutive
  substring matches only (no ordered URL subsequence). Added regression test
  in `search_tests.blood`.
- **Severity:** P1 — Functional (search correctness)
- **Affected component:** Blood fuzzy search (`search.blood`)
- **Status:** fixed

### BUG-012 — Physical move/pin index changes could leave peer indices stale

- **Description:** Discovered during stabilization review: `tab_updated` with a
  changed `index`/`window_id` replaced the tab record without shifting peer
  indices, and `Manual` sort displayed stale Vec order rather than physical
  browser tab order after `J`/`K`/pin moves.
- **Expected behavior:** Index updates from Chromium reconcile all peers, and
  Manual sort follows real physical window/tab order without mutating browser
  order.
- **Fix:** Added shared move-index reconciliation for `tab_updated` and
  `tab_moved`, stable window-order ranks, and physical index comparison in
  Manual sort. Verified with mock tests and real Chromium reorder/pin tests.
- **Severity:** P1 — Functional (incorrect order/state display)
- **Affected component:** Blood model sorting / tab index reconciliation
- **Status:** fixed

### BUG-013 — Stale loaded unpacked Chromium extension masked fixes

- **Description:** Milestone 6.1 audit triggered by user reports that Sleep,
  Undo, New Window, and protocol behavior still failed despite repository code
  and tests. The failures matched an older extension loaded in the user's
  running Chromium, not the repository source.
- **Evidence:**
  - The user's Chromium process started at 21:11 before the Milestone 6
    extension changes; `~/.config/chromium/Default/Preferences` showed the
    BloodyTabs extension allowed APIs were only `alarms`, `nativeMessaging`,
    `storage`, `tabs` — **no `sessions`** despite the checked-in manifest
    requesting it.
  - Chromium's `Service Worker/ScriptCache` for the extension contained a
    cached script with `set_discarded`/`chrome.tabs.discard` but no
    `tab_replaced`, `move_tab_to_new_window`, or `restore_closed` strings,
    matching the Milestone 3 extension (0.1.0).
  - The rebuilt `bloodytabs`/`bloodytabs-host` binaries and native-host
    manifest were current; the stale layer was specifically the extension
    loaded in Chromium.
- **Effect:** Old extension lacked `tabs.onReplaced`/`tab_replaced`; discard
  left the TUI with the old tab ID (appearing not to sleep and causing
  "tab no longer exists" on pin), lacked `restore_closed` and `sessions`, and
  rejected `move_tab_to_new_window`/`restore_closed_tab` as unknown payload
  types.
- **Fix / prevention:**
  - Bumped extension manifest version to `0.2.0`; `adapter_name` is now
    `bloodytabs-chromium-extension/0.2.0` for diagnostics.
  - Added explicit `move_tab_to_new_window` capability (default `false`) and
    dynamic `chrome.sessions`/`chrome.windows.create` capability checks so
    older/stale extension manifests fail clearly instead of receiving unknown
    commands.
  - Unknown incoming payload errors now include the offending type name and
    log context.
  - Documented mandatory `chrome://extensions` **Reload** after extension
    changes in `docs/CHROMIUM.md`; `install-chromium-host.sh` prints a reminder.
  - Added `protocol_compat_smoke.py` and clean-profile real Chromium checks;
    all integration harnesses launch fresh temporary profiles.
- **Severity:** P0 — Critical (deployment/runtime version skew made working
  operations appear broken and corrupted TUI tab identity after discard)
- **Affected component:** Chromium extension loading / native host integration
- **Status:** fixed — clean-profile real Chromium 159 with extension 0.2.0 and
  rebuilt host passes all operations. **Users must reload the unpacked
  extension once in their existing Chromium profile.**

### BUG-014 — Host rejected malformed browser frames without notifying the TUI

- **Description:** During the protocol audit, the native host decoded browser
  frames and on unknown payload types/malformed messages sent a protocol error
  only back to the browser, leaving the TUI with no error (pending operation
  would eventually time out).
- **Expected behavior:** Protocol errors should be surfaced to diagnostics and
  the TUI without disconnecting or corrupting state; the bridge should stay
  usable for valid messages.
- **Fix:** `native_host.blood` now converts a browser frame decode failure once,
  logs it, sends the protocol error envelope to the browser, and forwards the
  same error to the TUI socket. TUI-side errors are also logged. Unknown
  payload handling in extension 0.2.0 includes the type name. `native_host_pipe_smoke.py`
  verifies invalid JSON and unknown browser event types produce structured
  errors on both sides and that subsequent valid messages still flow.
- **Severity:** P1 — Functional (protocol diagnostics/error handling)
- **Affected component:** Blood native host bridge
- **Status:** fixed

## Known limitations observed in code and tests

These are not confirmed defects; they are honest current limitations recorded
for follow-up planning.

- Bulk move is not implemented; only single-tab move is available.
- Configurable keybindings and a command palette are not implemented.
- Platform/window-manager focus switching is not implemented; only Chromium
  browser-level window focus is requested.
- Chromium does not expose per-tab memory/CPU metrics through the extension
  APIs; those columns remain unavailable rather than estimated.
- Native host installation automation targets Linux/Chromium.
