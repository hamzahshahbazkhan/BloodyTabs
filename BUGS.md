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
- **Status:** investigating — original wording still needs a concrete
  reproduction; Milestone 6 verified real Chromium discard tab-ID replacement
  (`tab_replaced`), pin/unpin on the replacement ID, and stale-old-ID rejection.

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
  against a real new Chromium window.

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
  remapped, and wake via activation restores the tab. The reported "no tab
  sleeps" failure was not reproduced on Chromium 159 after the verified path;
  verification was strengthened against replacement/ambiguous discard results.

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
  against peer indices and Manual order. The exact original sequence was not
  available to reproduce verbatim, but the ID-remap/pin-after-replace path is
  now covered and verified.
- **Severity:** P1 — Functional
- **Affected component:** Chromium adapter tab identity / core pin & tab state
- **Status:** fixed (verified for discard-replacement and pin/unpin paths); keep
  open if a different reproduction is found.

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
- **Severity:** P2 — UX and polish
- **Affected component:** Operations / Chromium adapter / TUI key dispatch
- **Status:** fixed — verified in Blood unit/mock tests and real Chromium
  (`stabilization_chromium_smoke.py`, `tui_stabilization_chromium_pty_smoke.py`).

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
