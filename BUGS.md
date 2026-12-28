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
- **P3 — Low-risk polish/fidelity:** minor inconsistencies or synthetic-fixture
  fidelity gaps with no data-loss or wrong-target risk.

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

### BUG-015 — Tab creation/close left peer indices stale

- **Severity:** P1 — Functional (incorrect order/index labels and reorder bounds)
- **Steps to reproduce:** In real Chromium insert a tab at a non-final index
  (for example `chrome.tabs.create({index: 1})` or restore a closed tab into the
  middle), or close a middle tab; then inspect the TUI `Idx` column or press
  `J`/`K` on a shifted tab.
- **Expected behavior:** Remaining peers in the same window have contiguous
  updated `index` values; reordering and Manual sort use the new physical
  positions.
- **Actual behavior:** Peers kept their old indices after `tab_created` /
  `tab_closed`, producing duplicate/gapped index labels; `K`/`J` could report
  "window edge" or target the wrong index after a close.
- **Root cause:** Blood's `TabCreated`/`TabClosed` handlers pushed/removed the
  record without shifting peer indices. Real Chromium emits only `tab_created`
  for an inserted tab (verified via service-worker probe) and only `tab_closed`
  on removal; it does not send peer index updates.
- **Reproduced:** Real Chromium TUI (PTY) and deterministic Blood model test.
- **Fix:** Shift same-window peers `>= inserted index` on `TabCreated` and
  `> closed index` on `TabClosed`. Tests: `stabilization_tests.blood`
  (`tab create and close...`) and real Chromium
  `tui_stabilization_chromium_pty_smoke.py` (insert/close checks plus J/K).
- **Status:** fixed

### BUG-016 — Move picker could silently retarget Enter to another window

- **Severity:** P1 — Functional (could move a tab to the wrong destination)
- **Steps to reproduce:** Open `m` with multiple destination windows; select a
  destination (or leave one selected); close that window (or another target
  window that shifts list positions) before pressing Enter.
- **Expected behavior:** Preserve selection by destination window identity; if
  the selected destination disappears, cancel the move with a clear message.
- **Actual behavior:** `refresh_move_targets` kept the numeric `move_selected`
  index after rebuilding the list, so Enter could point at a different window
  or at `New Window` and create a new window silently.
- **Root cause:** `refresh_move_targets` rebuilt `move_targets` and only
  clamped `move_selected` by length; it did not preserve target identity or
  re-derive the source window from live tab state.
- **Reproduced:** Deterministic mock/core `operations_tests.blood` (selected
  target disappearing and non-selected window closing).
- **Fix:** Refresh derives source window from live tab state; preserves the
  selected target by `window_id`/`is_new_window`; cancels if that destination
  is gone. Tests in `operations_tests.blood`.
- **Status:** fixed

### BUG-017 — Reconnect left stale "Browser disconnected" status

- **Severity:** P2 — UX/state reporting
- **Steps to reproduce:** Connect to an adapter, disconnect cleanly, then
  reconnect with the same or restarted browser.
- **Expected behavior:** After reconnect the status bar no longer displays the
  stale disconnect message and shows reconnection state.
- **Actual behavior:** `LINK connected` returned, but status remained
  `Browser disconnected` until another action overwrote it.
- **Root cause:** `BrowserConnected` updated connection fields/capabilities
  but never cleared/replaced the disconnect status message.
- **Reproduced:** Deterministic model test (`model_tests.blood`).
- **Fix:** On reconnect (previous session existed while disconnected, or
  browser ID changed) set status info `Browser reconnected`. Test updated in
  `model_tests.blood`.
- **Status:** fixed

### BUG-018 — Sort tie-breakers used Vec arrival order instead of physical order

- **Severity:** P2 — Functional (inconsistent deterministic ordering)
- **Steps to reproduce:** Have equal-title/equal-key tabs whose `state.tabs`
  arrival order differs from physical window/index order (for example after
  live moves/insertions), then sort by Name/Domain/Recent/Pinned/Active.
- **Expected behavior:** Documentation promises Manual physical order as final
  tie-breaker in every sort mode.
- **Actual behavior:** Tie branches called `compare_manual_index(left,right)`
  on the internal Vec indices rather than comparing `window_rank`/`index`.
- **Root cause:** Manual comparator duplicated physical comparison only in the
  `.Manual` branch; other modes used raw array position.
- **Reproduced:** Deterministic `search_tests.blood` with reversed physical
  indices.
- **Fix:** Added `compare_manual_order` and used it for Manual and every tie;
  regression test in `search_tests.blood`.
- **Status:** fixed

### BUG-019 — Snapshot while undo was pending failed restore as stale tab

- **Severity:** P2 — Protocol/async edge case
- **Steps to reproduce:** Dispatch `restore_closed_tab` (press `u`), and deliver
  a `tab_snapshot` before the restore response/`tab_created` event.
- **Expected behavior:** Restore remains pending because it has no target tab ID
  yet; a snapshot must not fail it as "tab no longer exists".
- **Actual behavior:** `reconcile_snapshot_pending` treated the empty restore
  `tab_id` as missing and failed the operation immediately.
- **Root cause:** Generic `!exists` branch did not exempt `.Restore`.
- **Reproduced:** Deterministic `stabilization_tests.blood` (protocol permits
  unsolicited snapshots; not observed in normal TUI steady-state path).
- **Fix:** Keep `.Restore` pending through snapshot reconciliation; regression
  test in `stabilization_tests.blood`.
- **Status:** fixed

### BUG-020 — Close confirmation retained IDs of externally closed tabs

- **Severity:** P2 — Incorrect error state after browser events
- **Steps to reproduce:** Mark two tabs, press `x` to open confirmation, close
  one or both tabs externally in Chromium, then press Enter/Esc.
- **Expected behavior:** Closed tab IDs are pruned from the confirmation; count
  updates; if none remain, confirmation cancels cleanly with no failed close.
- **Actual behavior:** `confirm_ids` kept stale IDs; confirming attempted to
  close non-existent tabs and reported failure for tabs already gone.
- **Root cause:** `TabClosed`/`TabSnapshot` did not prune `confirm_ids`.
- **Reproduced:** Deterministic `stabilization_tests.blood`.
- **Fix:** Added `prune_confirm_ids` called on close/snapshot; closes overlay
  with warning when no confirmed tabs remain. Regression test added.
- **Status:** fixed

### BUG-021 — Mock new-window capability/event behavior diverged from Chromium

- **Severity:** P2 — Capability contract / mock consistency
- **Steps to reproduce:** Send `MoveTabToNewWindow` to mock with
  `move_tab=true` and `move_tab_to_new_window=false`; or move an inactive tab to
  a new window in mock and compare TUI active state/events.
- **Expected behavior:** Mock rejects unsupported capability with
  `unsupported_capability`; moving to a new window emits activation/focus events
  consistent with real Chromium (`tab_moved`, `tab_activated`,
  `window_focused`) and leaves old-window active state coherent.
- **Actual behavior:** Mock checked `capabilities.move_tab` instead of
  `move_tab_to_new_window`, and set the moved tab active without emitting
  `tab_activated` (or promoting an old-window tab when moving the active tab),
  leaving TUI state inconsistent with adapter state until a snapshot.
- **Root cause:** Capability branch was not updated for the new field; event
  emission was incomplete compared with real Chromium probe.
- **Reproduced:** Deterministic `stabilization_tests.blood` + mock adapter.
- **Fix:** Check the correct capability, emit old-window/new-window activation
  and focus events, reconcile helper event indices. Regression tests added.
- **Status:** fixed

### BUG-022 — Mock pin command does not physically reorder pinned tabs

- **Severity:** P3 — Synthetic-fixture fidelity gap
- **Steps to reproduce:** Compare pinning/unpinning tabs in real Chromium with
  `bloodytabs --mock`: Chromium emits `tab_pinned` then `tab_moved` and moves
  pinned tabs to the front pinned block (probe: pin moves to pinned count
  index; unpin moves after remaining pinned block). Mock only flips `pinned` and
  emits `tab_pinned`; its fixture also starts with an unpinned tab before a
  pinned tab.
- **Expected behavior:** Mock would ideally reproduce pinned-front ordering
  and `tab_moved` events so mock Manual order matches Chromium.
- **Actual behavior:** Mock Manual order does not change on pin/unpin; a
  snapshot after pin still has old physical index order.
- **Root cause:** Synthetic fixture predates the physical-order model and
  `SetPinned` mock branch was not updated.
- **Reproduced:** Real Chromium event probe + mock deterministic inspection.
- **Proposed next step / deferral:** Redesign the mock fixture to place pinned
  tabs contiguously first, implement index reorder + `TabMoved` event, and
  update event-order/PTY tests that currently rely on the old fixture order.
  Deferred as P3 because real Chromium path is correct and the mock is an
  explicitly synthetic fixture; changing fixture ordering broadly affects
  existing tests.
- **Status:** deferred

### BUG-023 — Bridge protocol error was overwritten by immediate disconnect status

- **Severity:** P3 — Error-reporting polish
- **Steps to reproduce:** Force the TUI worker to emit `.AdapterError` for an
  invalid bridge frame length/UTF-8, immediately followed by
  `.AdapterDisconnected`.
- **Expected behavior:** The specific protocol/error diagnostic remains visible
  in the status bar while `LINK disconnected` shows transport state.
- **Actual behavior:** `mark_adapter_disconnected` set status to
  `Browser disconnected`, overwriting the error text with no pending operation.
- **Root cause:** Disconnect handlers unconditionally replaced any non-pending
  status with the generic disconnect message.
- **Reproduced:** Deterministic `app_tests.blood`.
- **Fix:** Preserve an existing `.Error` status when clearing a no-pending
  disconnect; the link indicator still reports disconnected. Regression test
  added.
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

## Audit inventory — potential issues requiring reproduction

These are not confirmed defects yet; they need a concrete reproduction before
being treated as bugs.

- **BUG-024 — Concurrent external move during pending Move (P2 potential):**
  `confirm_move_event` updates a pending Move's desired window/index to any
  matching `tab_moved` event for the same tab. If the browser/user moves the
  tab independently while the command is in flight, the pending operation may
  report success for a different final position. Next step: reproduce with a
  real Chromium move racing a TUI move and decide whether to correlate command
  target strictly or accept last-authoritative state. (Mock manipulation can
  synthesize the event sequence, but no real-race reproduction yet.)
- **BUG-025 — Restore confirmation from unrelated `tab_created` (P2 potential):**
  `confirm_restore_created` marks any pending undo confirmed on the next
  `tab_created`. An unrelated new tab created while restore is pending could
  complete confirmation early. Next step: reproduce a real Chromium race and,
  if material, correlate restored sessions/tabs or snapshot diff.
- **BUG-026 — Out-of-order `tab_discarded` before `tab_replaced` (P2 potential):**
  Chromium 159 emits replacement before discard state; Blood assumes that
  order. Other Chromium versions or event coalescing could reverse them,
  dropping state for an unknown ID. Next step: capture event ordering on
  additional Chromium versions before adding deferred-ID reconciliation.

## Audit inventory — missing product features / gaps (not bugs)

- Bulk move/reorder for multi-selected tabs is not implemented; `m` and `J/K`
  operate on the selected tab only. Documented in Known limitations.
- Visual mode does not execute `x`/`p`/`s`/`m`/`u` directly; users press `v` to
  retain the range as marks and then act (or use Space marks). This is
  deliberate current interaction rather than a mis-operation, but is a gap
  versus full Vim-style operator-pending visual mode.
- No command palette, configurable keybindings, persisted settings, or direct
  focus-window keybinding (the protocol `focus_window` command is implemented
  in adapters but unused by the TUI because Enter activates+focuses the tab's
  window already).
- No configurable search syntax for quoted multi-word literals or negation.
- macOS/Windows native-host installers are not implemented (Linux/Chromium
  installer only).
- Undo restores Chromium's most recently closed `sessions` entry, which may be
  a closed window/group rather than a single tab; UI wording says "restored
  closed tab".
- Mock fixture intentionally does not simulate Chromium's discarded-tab ID
  replacement or all window/focus side effects; `TabReplaced` is tested via
  explicit protocol events and real Chromium.

## Audit inventory — intentional limitations / optional improvements

- **Intentional:** Chromium does not expose per-tab memory/CPU through extension
  APIs, so metrics stay unavailable rather than estimated (BUG-005); OS
  workspace switching is deferred behind a future platform adapter (BUG-008);
  unpacked extensions must be reloaded after updates (BUG-013).
- **Optional performance improvements (not user-visible bugs):** `refresh_rows`
  allocates a temporary presence map on every event; repeated batch events can
  trigger several full visible-list rebuilds. A reusable scratch set or batch
  coalescing could reduce allocations for very large tab sets; existing
  benchmark tests show interactive search/sort stays fast.
- **Optional diagnostics:** Extension connection logs are visible only via the
  service-worker DevTools console; TUI could surface adapter version in the
  summary/status for faster stale-extension diagnosis.
