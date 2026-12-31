# BloodyTabs Bug Backlog

Status values: `open`, `investigating`, `fixed`, `deferred`, `limitation`
(documented by-design or accepted current boundary).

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
- **Actual behavior:** Chromium's extension API does not expose reliable
  per-tab/per-window CPU or memory attribution (`resource_metrics: false`), so
  tab rows continue to display `—` rather than fabricating per-tab values.
- **Milestone 7 implementation:** The `r` resource dashboard now displays real
  Linux host measurements for the Chromium browser process tree collected by
  the native host from `/proc`: browser CPU from schedstat deltas (permille of
  one core, first sample unavailable until baseline), browser memory as
  process-tree RSS sum (estimated/shared because RSS can double-count shared
  pages), verified process count, and shared per-process browser/zygote/GPU/
  utility/renderer RSS/CPU rows. Per-tab attribution remains unavailable and
  is displayed as `N/A`/`—`; no browser total is shown as a per-tab value.
- **Verification:** Deterministic mock tests for CPU deltas/reset/restart,
  freshness, missing/stale/estimated/shared values and sorting; real Chromium
  159 + Linux `/proc` test `chromium_metrics_smoke.py` (browser/process RSS
  matched live `/proc` readings within tolerance; second-sample CPU delta;
  disable stops sampling); TUI dashboard PTY tests in mock and real Chromium. Collector
  overhead measured ~0.2% of one core at default 2 s interval.
- **Severity:** P2 — UX and polish
- **Affected component:** Resource metrics / Chromium adapter / Linux native host
- **Status:** fixed (Milestone 7; per-tab/window attribution remains an honest
  Chromium API limitation)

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
- **Resolution (Milestone 6.3):** Updated the synthetic fixture so pinned tabs
  are a valid contiguous block at the front (`tab-1`, `tab-2`), implemented
  Chromium-matching pin/unpin reordering in the mock adapter, and emitted
  `tab_pinned` followed by `tab_moved` when the physical index changes. The
  ordering formula matches real Chromium probes: the moved tab lands after the
  count of other pinned tabs in its window (both pin and unpin), with peer
  indices shifted. Added deterministic mock tests checking event order, peer
  indices, snapshots and selection-ID preservation. Updated existing fixture
  expectations (pinned filter/sort, bulk pin, pinned reorder boundary) to the
  corrected Chromium-valid fixture rather than masking errors.
- **Status:** fixed (Milestone 6.3)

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

### BUG-024 — Concurrent external move could confirm the wrong pending move

- **Severity:** P1 — Functional (incorrect operation confirmation/target)
- **Root cause:** `confirm_move_event` replaced a pending Move's
  `desired_window`/`desired_index` with any `tab_moved` or index-changing
  `tab_updated` event for the same tab. A concurrent browser/user move could
  therefore mark an unrelated event as confirmation, after which a command
  response reported success for the wrong position. The same helper also
  accepted any move to `window_id != source_window` as New Window confirmation,
  so an external move into another existing window could falsely confirm a
  pending New Window operation.
- **Reproduction (deterministic controlled ordering):** With a pending Move to
  `window-2` index 2, inject an external `tab_moved` to `window-1` index 0 and
  then a correlated success response. Previously this finished as success at
  the wrong position. Regression tests:
  `operations_tests.blood` — external move cannot confirm pending move;
  external move to existing window cannot confirm new-window move; snapshot
  confirms pending new-window only when tab is in a window absent from the
  prior snapshot.
- **Fix:** Move confirmation now requires the observed window/index to equal the
  originally requested target; external events never rewrite the target.
  New Window confirmation tracks an observed `expected_window` and only accepts
  a destination window that did not contain another tab (or did not exist in
  the previous snapshot for snapshot reconciliation). Snapshot confirmation for
  New Window checks the prior snapshot's window set.
- **Regression verification:** deterministic Blood tests above; existing real
  Chromium move/reorder/new-window suites still pass. Normal real Chromium
  `tab_moved` events for valid targets match; racing external moves are not
  directly forceable through Chrome's public API so controlled event ordering
  is the deterministic proof.
- **Remaining limitation:** If Chromium clamps a requested move to a different
  index due to a concurrent window change, strict confirmation reports a timeout
  rather than false success. A concurrent external move into an unrelated
  brand-new window while a New Window command is pending is still
  indistinguishable without created-window metadata in the command response.
- **Status:** fixed (Milestone 6.3)

### BUG-025 — Any `tab_created` event could confirm undo

- **Severity:** P1 — Functional (false success / incorrect confirmation)
- **Root cause:** `confirm_restore_created` marked any pending Restore confirmed
  on the next `tab_created`, regardless of which tab was created. No session or
  tab identity was carried in the restore response.
- **Reproduction (deterministic controlled ordering):** Dispatch `u`, inject an
  unrelated `tab_created`, then inject a restore response with metadata for the
  actual restored tab ID. Previously success was reported immediately on the
  unrelated event; now the operation remains pending until the matching
  restored tab is observed. Tests in `stabilization_tests.blood`:
  `unrelated tab creation cannot confirm a pending undo`,
  `window restore requires all restored tab identities...`,
  `restored tab present in authoritative snapshot confirms pending undo`,
  `legacy restore response without metadata...`.
- **Fix:** Added optional `CommandResponse.restored = RestoreResult { kind,
  tab_ids, window_id? }`. The Chromium extension extracts the exact restored
  entry's `sessionId`, restores that session ID, and returns the restored
  `tab`/`window` shape and new tab IDs. Blood records observed `tab_created`
  IDs while restore is pending and confirms only when every reported restored
  tab ID has been observed or is present in an authoritative snapshot. Legacy
  responses without metadata confirm on their correlated success response
  instead of using unrelated events.
- **Real Chromium verification:** `stabilization_chromium_smoke.py` verifies the
  restore response metadata for a tab and for a closed two-tab window matches
  the actual restored Chromium tabs/window and `/json/list` titles.
- **Remaining limitation:** Older adapters that omit `restored` metadata fall
  back to response-success confirmation and cannot provide per-tab event
  correlation. Chromium's `sessions` API does not expose a reliable separate
  closed-tab-group kind; window-shaped multi-tab entries are reported as
  windows with a tab count.
- **Status:** fixed (Milestone 6.3)

### BUG-026 — `tab_discarded`/`tab_replaced` event ordering and replacement reconciliation

- **Severity:** P1 — Functional (state loss/stale IDs under reordered events)
- **Root cause:** Blood applied `tab_discarded` only to an existing table row
  and dropped events for unknown replacement IDs; `tab_replaced` only handled
  replacement-before-discard ordering; out-of-order closure events for the new
  ID were ignored; missing replacement events during snapshot reconciliation
  left stale IDs and pending operations on the old ID. There was no alias or
  deferred-event mechanism.
- **Reproduction and regression coverage (deterministic controlled ordering):**
  All six required orderings are covered in `stabilization_tests.blood` and
  `operations_tests.blood`:
  1. replacement before discard (existing test + normal real Chromium path);
  2. discard before replacement with pending discard — deferred state applied
     after replacement, selection/marks/pending IDs remapped;
  3. both events during pending operations including response-before/after
     variants;
  4. duplicate discard/replacement/close events — idempotent, no duplicate
     tabs, duplicates ignored;
  5. missing events followed by authoritative snapshot — snapshot infers a
     replaced discarded tab by unique same window/index/URL match, remaps
     selection/marks/pending IDs, and confirms pending discard from actual
     snapshot state;
  6. tab closure during replacement reconciliation — closure of new ID before
     replacement removes the tab and fails pending discard cleanly; late close
     of old ID resolves alias and closes the replacement tab.
- **Fix:** Added bounded deferred-discard, deferred-closure and replacement-alias
  caches to `AppState`; alias-aware resolution for delete/discard/move/pin/
  activate events; snapshot replacement inference for discarded ID changes;
  cleanup of caches on snapshot/disconnect/browser reset; and closure-during-
  replacement handling.
- **Real Chromium verification:** Chromium 159 real discard/ID-replacement flows
  remain verified by adapter/TUI suites. Public Chrome APIs currently emit
  replacement before discard; reverse order and missing events are tested
  deterministically without claiming Chromium produces them naturally.
- **Remaining limitation:** A pre-replacement `tab_updated` carrying an unknown
  new ID (not `tab_discarded`) is not buffered; it is ignored until replacement
  or snapshot. No real Chromium reproduction has been observed.
- **Status:** fixed (Milestone 6.3)

### BUG-027 — Undo session selection race and misleading restored-item wording

- **Severity:** P2 — Incorrect UX/lifecycle semantics
- **Root cause:** The extension queried `getRecentlyClosed({maxResults:1})` only
  to check non-emptiness, then called `sessions.restore()` without the queried
  `sessionId`. Another close between query and restore could change which item
  was restored. The TUI always reported `Restored closed tab`, even when
  Chromium restored a multi-tab window/group-shaped entry.
- **Reproduction:** Real Chromium sessions probe showed `getRecentlyClosed`
  returns `tab` or `window` entries with `sessionId`, and
  `restore(sessionId)` returns the restored shape with new tab IDs (window
  restore returned two tabs). Existing extension UI always reported tab.
- **Fix:** Extension now captures `entry.tab.sessionId`/`entry.window.sessionId`
  and passes it explicitly to `sessions.restore(sessionId)`; builds
  `RestoreResult` from the actual returned shape; Blood stores kind/tab IDs and
  displays `Restored closed window (N tabs)` vs `Restored closed tab`, with
  `Restoring closed tab/window…` and accurate confirming text. Help/docs now say
  “Undo last closed tab/window”.
- **Regression verification:** deterministic window/tab undo status tests in
  `stabilization_tests.blood`; real Chromium tab and multi-tab window restore
  tests in `stabilization_chromium_smoke.py`; TUI status check remains real
  Chromium PTY.
- **Remaining limitation:** Chromium `sessions` API does not expose a reliable
  tab-group vs window distinction in tested Chromium 159; window-shaped entries
  are described as windows with tab count rather than claiming group identity.
- **Status:** fixed (Milestone 6.3)

### BUG-028 — Selected tabs stayed selected and visual operators were indirect

- **Description:** User note in `bugs.md`: "after the action has been done on
  the selected tabs. they should automatically be unselected and go to the
  base mode"; audit also noted visual mode did not execute `x`/`p`/`s`/`m`/`u`
  directly and bulk move/reorder were single-tab only.
- **Expected behavior:** Visual range supports direct `x` close, `p` pin/unpin,
  `s` discard, `m` move, `u` undo, and `J`/`K` reorder; bulk move/reorder work
  on all selected stable IDs; after completion the selection clears and the UI
  returns to base mode.
- **Fix:** Added direct visual actions and auto-unselect on completion while
  keeping selection during confirmation/pending work. Bulk close/pin/discard
  retain guards and aggregate reporting. Bulk move/reorder use a Blood-side
  `MoveSequence` coordinator over existing single-tab protocol commands,
  preserving relative order, pinned boundaries, destination disappearance and
  partial-failure reporting. Visual selection now survives sorting/filtering by
  stable ID and distinguishes red visual-range dots from amber independent
  Space marks. Mock external move now reconciles peer indices deterministically.
- **Regression verification:** Blood tests for visual actions, selection
  lifecycle, bulk workflows/move/reorder, delayed and response-before-event
  ordering, external moves/closures, destination disappearance, and mock index
  reconciliation; real Chromium 159 PTY test
  `tui_multitab_chromium_pty_smoke.py` verifies visual pin/unpin/discard/close,
  bulk move to existing/new window, and bulk reorder.
- **Remaining limitation:** Bulk move/reorder issues one existing single-tab
  protocol command at a time and therefore applies sequentially rather than
  as one atomic multi-tab browser operation; partial failures are reported as
  counts and the final observed browser state is authoritative. No protocol
  extension was added.
- **Status:** fixed (Milestone 6.4 / task track Milestone 7)

### BUG-029 — External/browser discard wake failed for an active/focused tab

- **Description:** User note in `bugs.md`: "if the sleep is from browser the
  wake is not workiing properly".
- **Reproduction:** Real Chromium 159 discarding an active/focused tab through
  the browser API (not BloodyTabs' `set_discarded` command) replaces the local
  tab ID with a new discarded tab. `activate_tab`/`w` then returned success but
  never emitted `tab_discarded: false`; the tab stayed discarded while marked
  active, leaving BloodyTabs pending wake unresolved/timeout.
- **Root cause:** The Chromium extension woke discarded tabs implicitly through
  `chrome.tabs.update({active:true})` and `chrome.windows.update({focused:true})`.
  For a tab already active in the focused window both calls are no-ops, so
  Chromium never reloaded the discarded contents. Background-window/inactive
  discarded tabs worked because activation/focus changed state.
- **Fix:** Shared `activateAndWakeTab` extension helper performs activation and
  focus, re-reads the tab, and if it is still discarded calls
  `chrome.tabs.reload` explicitly. Used by both `activate_tab` (TUI `w`) and
  `set_discarded {discarded:false}`. Discarded state now displays as Sleeping
  even when Chromium also marks that unloaded tab active. Extension version
  bumped to 0.4.1.
- **Verification:** Real Chromium 159 integration
  `external_discard_wake_chromium_smoke.py` reproduces active/focused
  discard + replacement ID + wake, verifies `tab_discarded:false` and snapshot,
  plus `set_discarded false` and background discarded wake; real TUI PTY test
  `tui_stabilization_chromium_pty_smoke.py` discards the active/focused tab
  externally, presses `w`, confirms `Woke TUI Beta` and Active state; Blood
  regression covers replacement/selected-ID/pending response-before-event
  confirmation. Existing discard/replace/wake tests remain passing.
- **Severity:** P1 — Functional operation reliability
- **Affected component:** Chromium extension activation/wake / Blood wake pending
- **Status:** fixed (Milestone 8.1)

### BUG-030 — Selection lifecycle blindly cleared failed, skipped and unrelated selections

- **Severity:** P1 — Functional (selection/retry correctness)
- **Description:** Pending operations, bulk batches and move/reorder sequences
  stored a boolean `clear_selection` set whenever any selection existed. Every
  finalizer called `clear_selection_state`, clearing all Space marks and the
  entire visual range after any completion, including partial/total failures,
  skipped tabs and operations (activate/wake/restore) that did not act on the
  selected tabs.
- **Expected behavior:** Only selection IDs successfully consumed by the
  operation are removed. Full success clears the consumed selection and exits
  visual/base mode; partial success consumes successful IDs and preserves
  failed/skipped selections for inspection/retry; total failure preserves the
  retryable/inspectable selection; cancellation and pending work preserve it;
  restore exits any active visual session without clearing independent Space
  marks; unrelated marks remain untouched; replaced stable IDs remap consumed
  tracking.
- **Reproduced/regression coverage:** Deterministic Blood tests in
  `tests/unit/selection_lifecycle_tests.blood` cover single success with
  unrelated mark, failure/timeout/late-response preservation, visual total
  failure retry, visual and mark partial failure with failed-mark conversion,
  unrelated-mark preservation, pending duplicate suppression and unrelated
  events, confirmation/move overlay cancel and key isolation, repeated confirm
  Enter, restore success/failure with independent marks, external closure
  during pending visual batch, replacement during pending batch, disconnect and
  partial move-sequence interruption, filtered hidden selections, visual
  partial move failure, snapshot reconciliation, and old visual session
  completion not exiting a new visual session. Updated existing partial-failure
  expectations in `tests/unit/operations_tests.blood` and
  `tests/unit/move_operations_tests.blood`. Real Chromium PTY coverage in
  `tests/integration/tui_stabilization_chromium_pty_smoke.py` verifies
  confirmation cancel preserving visual selection and external closure pruning
  a visual range without leaving visual mode.
- **Fix:** Added consumed-ID tracking to `BulkBatch`/`MoveSequence` (succeeded
  IDs remapped on `tab_replaced`), target-ID consumption for single operations,
  visual session tokens so unrelated new visual sessions are untouched, and
  selective selection helpers (`remove_selection_ids`,
  `exit_visual_selection`, `keep_visual_as_marks_and_exit`). Pending selection
  stays intact until terminal outcomes; disconnect cancels queued sequence
  members before failing pending operations; TabClosed processing prunes/checks
  selection before pending outcomes so operation failure status is not hidden
  behind a visual-prune warning.
- **Remaining limitation:** Skipped tabs (for example an active tab skipped by
  discard safety) remain selected for inspection/retry even if not currently
  eligible; they are pruned normally when externally closed/replaced.
- **Status:** fixed (Milestone 8.3)

### BUG-031 — Repeated confirmation/overlay keys could reopen or leak into base actions

- **Severity:** P2 — Interaction reliability (duplicate/overlay key leak)
- **Description:** Pressing `x` again while a bulk close was pending reopened
  the close confirmation because the pending check never ran before opening the
  overlay. Repeated `Enter` after confirming an overlay could fall through to a
  base `Enter` activation before the operation settled. Opening the move
  picker for tabs with a pending move still accepted an overlay that could not
  dispatch.
- **Expected behavior:** Confirmation/move overlays consume keys, never mutate
  selection while open, cancel without side effects, and cannot reopen or
  redispatch duplicate commands while the same operation is pending. Repeated
  confirm Enter must not trigger the next base action before the operation
  settles.
- **Reproduced/regression coverage:** Deterministic tests in
  `tests/unit/selection_lifecycle_tests.blood` (repeated confirm Enter,
  repeated x while pending, move overlay cancel/duplicate Enter/m while
  pending) plus existing duplicate-dispatch tests.
- **Fix:** `open_close_confirmation` ignores selections whose close is already
  pending; `open_move_overlay` and bulk move dispatchers reject pending move
  targets; a small `suppress_enter_until_event` guard consumes repeated Enter
  immediately after overlay confirmation until the operation settles, another
  key is pressed, or dispatch is idle. No new confirmation framework was added.
- **Remaining limitation:** `Esc` still cascades one layer per press (cancel
  overlay/visual, then clear marks, then quit) because that layered behavior is
  existing and intentionally covered by tests; only duplicate dispatch/leak of
  `Enter` and action keys is suppressed.
- **Status:** fixed (Milestone 8.3)

### BUG-032 — Large-list navigation lacked first/last/page jumps and lost cursor after clearing search

- **Severity:** P2 — UX/navigation consistency (user note: "navigation could
  still be better")
- **Description:** Only `j`/`k` and arrow keys moved the tab cursor. There were
  no `gg`/`G`, Home/End or PageUp/PageDown bindings, page movement had no
  viewport-derived step, and clearing a search filter left the cursor on the
  first auto-selected result instead of restoring the pre-filter tab when it
  still existed.
- **Expected behavior:** Line movement clamps within filtered/sorted results;
  `gg`/Home and `G`/End jump to first/last visible results; PageUp/PageDown move
  by approximately one derived viewport with overlap; visual navigation extends
  the stable-ID range without exiting visual mode; Space marks stay independent;
  filtering hides selected tabs without deleting marks, and clearing the query
  restores the pre-filter cursor target if it still exists. Overlay keys remain
  isolated and `g` prefix cancels cleanly.
- **Reproduced/regression coverage:** Deterministic tests in
  `tests/unit/navigation_tests.blood` cover first/last, Home/End, `gg`/`G`,
  prefix cancellation, boundaries, derived viewport/small/large heights/resize,
  empty/single-tab lists, filtered/sorted navigation, cursor restoration,
  replacement/closure of remembered IDs, visual range extension through all
  navigation keys, independent Space marks, cross-window tabs/external
  move/replace/closure/cross-window operations, search-mode navigation, overlay
  isolation, move-picker page jumps, and 5000-tab lists. Real PTY coverage in
  `tests/integration/tui_navigation_mock_pty_smoke.py` verifies actual terminal
  key sequences for G/gg, Home/End, PageUp/PageDown, visual page navigation and
  filter-clear cursor restoration.
- **Fix:** Added `gg`/`G`, Home/End and page navigation helpers with
  `tab_list_body_rows`/`navigation_page_step` shared with the draw layout;
  tracked `filter_return_id` for hidden filtered cursors with restoration on
  clear and remap/closure handling; exposed terminal resize events and recorded
  the rendered viewport height; added move-picker page/Home/End movement and
  documented keys in help/README.
- **Remaining limitation:** Search mode keeps `j`/`k`/`g`/`G` as query text;
  Up/Down/PageUp/PageDown/Home/End navigate results while typing. `Esc` keeps
  its existing layered cancel order (overlay/visual/filter/marks/quit).
- **Status:** fixed (Milestone 8.4)

### BUG-033 — Visual-mode navigation rescanned all tabs per cursor move

- **Severity:** P2 — Performance/scalability of frequent navigation
- **Description:** `visual_cursor_moved` recomputed status selection count via
  `effective_selection_ids`, which called `find_tab_index` for every marked and
  visual selected ID on every `j`/`k` move and also allocated a selection array
  per render. Large visual ranges degraded navigation to roughly
  O(selection × tabs) per move.
- **Expected behavior:** Ordinary and visual range navigation should depend on
  selection size (or stay constant for the common visual-only/mark-only cases)
  without rescanning all tabs or rebuilding selection arrays per key/render.
- **Evidence:** Release `navigation latency` benchmark (same host; temporary
  pre-optimization selection implementation vs optimized implementation):
  average visual-range move at 100/500/1000/5000 tabs was
  ~19,745 / 102,214 / 147,382 / 146,675 ns before versus
  ~297 / 518 / 525 / 505 ns after (single release run each, noisy shared
  machine; regression direction is structural). Line/page/filtered navigation
  stayed at single-digit to low-teen nanoseconds per move.
- **Fix:** Kept selection lists pruned/remapped against live stable IDs and
  made `effective_selection_ids`/`effective_selection_count` linear in
  selection size for common single-mode cases, with allocation-free union
  counting for small overlap and a map fallback for large dual selections.
  `move_selection_to_slot` centralizes line/page/jump updates; no sorting,
  filtering or tab rescanning occurs on ordinary navigation.
- **Regression coverage:** Navigation unit/PTY tests above plus
  `tests/bench/navigation_bench_tests.blood` measuring repeated movement, page
  movement, filtered navigation, visual range growth, search filtering and
  keypress-to-render latency at 100/500/1000/5000 tabs.
- **Status:** fixed (Milestone 8.4)

### BUG-034 — Chronological sorting lacked oldest-first direction and clear direction labels

- **Severity:** P2 — UX/sorting completeness (user note: "sorting could be
  oldtest to latest as well")
- **Description:** The only chronological sort was `Recent`, which used
  `last_accessed_ms` newest-first. There was no oldest-first mode and the
  single-word `recent` label did not state its timestamp meaning or direction.
- **Expected behavior:** Both chronological directions use the existing
  `last_accessed_ms` (last access/activation time, not creation time)
  semantics; newest-first and oldest-first are discoverable and clearly
  labelled; equal timestamps use deterministic physical manual tie-breaking;
  missing timestamps sort last in both directions and are never treated as
  zero or fabricated; sorting preserves stable cursor/visual/Space-mark
  identity, works with search/filtering, does not mutate pinned flags or
  browser order, and does not add window separators or grouping.
- **Reproduced/regression coverage:** Deterministic tests in
  `tests/unit/sort_tests.blood` cover newest/oldest order including `Some(0)`,
  missing timestamps, equal-timestamp physical tie-breaking and external
  moves, cursor/visual/Space-mark preservation, filtered and fuzzy queries,
  mixed pinned/unpinned behavior and Pinned mode boundary, `tab_updated` /
  `tab_created` / `tab_replaced` / `tab_activated` / snapshot timestamp
  behavior, mock restore metadata, cycle order, repeated direction switching,
  5000-tab sorting, and UI labels/help. Existing model/app/search/navigation
  tests and mock/Chromium PTY sort cycles were updated for the extra mode.
  Real Chromium integration `tests/integration/sort_timestamps_chromium_smoke.py`
  verifies snapshot, create/update, activation refresh, window move,
  replacement, close/restore, consecutive snapshot and reconnect timestamp
  behavior. `tests/bench/sort_bench_tests.blood` measures both directions,
  repeated switching, active search, visual selection and mixed pinned state
  at 100/500/1000/5000 tabs.
- **Fix:** Added `SortMode.Oldest` (`oldest ↑`) after `Recent` (`recent ↓`) in
  the `n` cycle with ascending `last_accessed_ms` comparator and missing last;
  kept physical manual tie-break and existing mode semantics; exposed
  `set_sort` helper; updated help/README/SEARCH/CHROMIUM docs and benchmarks.
  No new keybinding or UI framework was added.
- **Remaining limitation:** See BUG-035 for Chromium activation event timestamp
  refresh behavior and unavailable creation timestamps.
- **Status:** fixed (Milestone 8.5)

### BUG-035 — Chromium activation/replacement events do not carry refreshed lastAccessed timestamps

- **Severity:** P3 — Timestamp freshness limitation (deferred; no fabrication)
- **Description:** Real Chromium 159 probe and integration
  `sort_timestamps_chromium_smoke.py` confirm Chromium updates
  `chrome.tabs.Tab.lastAccessed` on activation (and activation caused by
  moving to a new window) and gives restored tabs fresh browser timestamps, but
  `chrome.tabs.onActivated` supplies only `tabId`/`windowId`; the extension's
  `tab_activated` event carries no timestamp, and `tab_replaced` carries only
  old/new IDs. The core therefore preserves the last known
  `last_accessed_ms` on those events rather than inventing one.
- **Expected behavior:** Keep browser-provided timestamps accurate without
  fabricating values or adding unnecessary browser calls; users should know
  that the authoritative snapshot/next `tab_updated` reconciles refreshed
  timestamps.
- **Reproduction/verification:** Real Chromium probe and
  `sort_timestamps_chromium_smoke.py`: activating a tab changes snapshot
  `last_accessed_ms` while `tab_activated` has no timestamp; restore supplies a
  new timestamp; consecutive snapshots are stable; reconnect snapshot carries
  values.
- **Workaround:** Request/refresh snapshot or reconnect to reconcile latest
  browser values; sorting with existing cached timestamps remains
  deterministic. Chromium's extension API does not expose a reliable tab
  creation timestamp, so no separate creation-time mode is offered.
- **Status:** deferred — intentionally no extra `chrome.tabs.get` polling/call
  solely for sorting data; revisit only if protocol carries optional event
  timestamps or Chromium supplies them in activation/replacement events.

### BUG-036 — Browser windows were not visually distinguishable in the main tab list

- **Severity:** P2 — UX/visual hierarchy (user note: "some seperator between
  the winodwin in ht epinned mode sor that there is distiction")
- **Description:** The flat table showed a short `Win` column only at very wide
  widths; users could not immediately distinguish which browser window each
  tab belonged to, and sorted views gave no indication of window transitions or
  repeated runs.
- **Expected behavior:** Every contiguous visible window run has a compact,
  distinguishable one-line header with a stable fallback label, tab count
  (visible/total under filtering), optional pinned count, text active marker
  and a continuation marker if a global sort splits a window into multiple
  runs. Manual order remains naturally contiguous; global sort meaning is
  never distorted to create sections; headers never become selectable rows or
  break `j`/`k`, jumps, page movement, visual ranges or Space marks; no
  fabricated window titles, separators, empty headers or extra browser polling.
- **Reproduced/regression coverage:** Deterministic tests in
  `tests/unit/window_sections_tests.blood` cover fallback labels/counts/active
  markers, one-window/one-tab-single-window-many-tab cases, manual contiguous
  sections, all global sort modes and continued interleaving, filtering one tab
  or removing an entire window, external moves/creation/closure/replacement/
  snapshot/reconnect/restart, window-focus changes and fallback, navigation
  skipping headers, visual ranges and marks across windows, header-aware page
  lines, narrow/resized rendering and 5000 tabs. Mock PTY
  `tests/integration/tui_window_sections_mock_pty_smoke.py` verifies rendered
  headers/counts, move updates, `continued` sorted headers, filtering out a
  window, and active-window text changes through real keys.
  `tests/bench/window_sections_bench_tests.blood` measures rendering/navigation
  with headers and filtering/sorting across 100/1000/5000 tabs and 8 windows.
- **Fix:** Added cached `WindowSection` metadata (`label`, ordered/visible/total
  counts, pinned toggles, active/continued flags), cached display-row mapping
  with one header per contiguous run, active-window fallback from
  `window_focused`/active tab, header-aware scroll centering and page movement,
  and a compact one-line header renderer that hides secondary metadata at
  narrow widths while retaining labels and active text. Updated existing
  PTY/unit row expectations and docs.
- **Design decision:** Sorting remains global; window sections adapt to the
  resulting order rather than regrouping tabs window-first. No domain tree,
  native tab groups or other grouping was added.
- **Status:** fixed (Milestone 8.6)

### BUG-037 — Move picker destination rows were inconsistent and selection could retarget

- **Severity:** P2 — UX and interaction reliability
- **Description:** The move picker built each event-target list by scanning all
  tabs, showed existing windows and `New Window` through different ad-hoc row
  formats, did not expose active/pinned destination metadata consistently, only
  supported basic line/Page navigation, and could silently retarget a
  destination whose window disappeared while the picker remained open. Direct
  single-tab moves to a tab's current window also did not report a clean skip.
- **Expected behavior:** Existing destinations and `New Window` share a
  consistent aligned row layout with stable identity, clear active state,
  cached tab/pinned counts where available and responsive narrow-width
  degradation; navigation supports `j`/`k`, arrows, `gg`/`G`, Home/End and
  viewport-derived PageUp/PageDown; Esc cancels without touching selection;
  destination changes refresh counts/active markers, missing selected
  destinations are resolved explicitly with a visible warning (or cancel when
  no destination exists) rather than silently retargeting Enter; already-
  destination tabs are skipped and reported; repeated Enter/pending guards and
  sequential `MoveSequence` semantics remain intact.
- **Reproduced/regression coverage:** `tests/unit/move_picker_tests.blood`
  covers unified metadata/rows/New Window identity, full navigation and key
  isolation, live refresh/count/pin/active/new-window updates, selected and
  non-selected destination disappearance, single-window/unsupported capability
  cases, single/bulk already-destination skips, success/partial/total failure
  and duplicate confirmation, disconnect partial outcomes and 5000-tab cached
  metadata. Existing move/operations/selection tests were updated for the new
  labels. `tests/integration/tui_move_picker_mock_pty_smoke.py` verifies
  rendered rows, navigation, Esc cancellation preserving visual selection,
  single existing-window move, visual bulk move to a new window and narrow
  layout through a real PTY. Real Chromium single/multi-window and new-window
  move PTY/adapter suites were re-run. `tests/bench/move_picker_bench_tests.blood`
  measures opening, navigation, destination switching/rendering and bulk
  initiation across 1/5/20/100 windows and 100/1000/5000 tabs separately from
  browser latency.
- **Fix:** Added cached target metadata (`count_text`, `pinned_text`,
  `tab_count`, `pinned_count`, `active`, stable `window_id`/`is_new_window`),
  built existing targets from cached `window_order`/window counts and unified
  overlay layout/rendering with responsive columns; reused `g`-prefix/navigation
  helpers in picker mode and derived PageUp/PageDown step from the picker
  viewport. `refresh_move_targets` now preserves selected identity on live
  updates, explicitly selects the nearest surviving real window (or `New Window`
  when none remain) with a warning, and cancels if no destination remains.
  Move dispatch uses cached window metadata instead of full-tab scans and
  reports single-tab already-destination skips clearly. Sequential non-atomic
  sequence execution and partial-failure selection behavior are preserved.
- **Design decision:** No fabricated Chromium window titles were added; the
  stable `WINDOW <short id>` fallback is shared between section headers and
  picker rows. Destination fallback is always explicit and visible rather than
  silently keeping a stale index.
- **Status:** fixed (Milestone 8.7)

### BUG-038 — Browser metadata change leaves active browser-text search results stale

- **Severity:** P1 — Functional (post-M9 audit classification: Medium;
  metadata-change workflow is uncommon on current Chromium/mock adapters)
- **Affected component:** `core/events.blood` `BrowserConnected`, `core/state.blood`
  `rebuild_visible`, browser-field search scoring
- **Description:** `BrowserConnected` updates `browser_label`/`browser_id` but
  does not invalidate or rebuild visible search results when the browser ID is
  unchanged. Plain-text search scores include browser name + browser ID, so a
  previously matching query can stay matched after a name change and a query
  for the new name can stay empty. Sort/filter state remains otherwise valid.
- **Reproduction:** with browser ID `stable-id`, label `Old Browser`, tabs
  present, query `oldbrowser` (visible contains all matching tabs), apply
  `browser_connected` with same ID and name `New Browser`; visible still
  contains the old-name matches (confirmed failing regression reproduction in
  audit). Reverse: start with query `newbrowser` (0 matches) and update to
  `New Browser`; visible remains empty until another rebuild.
- **Root cause:** browser metadata fields are not represented in the event
  relevance/query invalidation path for `BrowserConnected`.
- **User-visible impact:** stale or missing results/scores/order for plain-text
  queries containing browser name/id after metadata changes/reconnects where
  the browser identity string remains the same.
- **Recommended fix:** detect changed `browser_label`/`browser_id` in
  `BrowserConnected` and rebuild visible results (at least when an active text
  plan depends on browser text), while keeping existing browser-changed
  clear-tabs + snapshot flow.
- **Resolution (Milestone 10 prerequisite):** `BrowserConnected` now detects
  changed browser ID/label metadata and rebuilds active filtered/ranked results
  when tabs are present; browser-ID change still clears tabs and pending work
  first.
- **Regression test:** `tests/unit/search_tests.blood` — same-ID browser-name
  change invalidates old-name matches and makes new-name matches visible/ranked
  in both directions.
- **Status:** fixed — Milestone 10 prerequisite

### BUG-039 — Structural `tab_updated` with missing index leaves peer indices stale or duplicated

- **Severity:** P1 — Functional (post-M9 audit classification: Medium;
  protocol allows optional index, current Chromium/mock always supply indices
  in normal operation)
- **Affected component:** `core/events.blood` `TabUpdated` /
  `reconcile_move_indices`, `core/state.blood` manual order/reorder targeting
- **Description:** structural `TabUpdated` only calls `reconcile_move_indices`
  when the new index is `Some`, and `reconcile_move_indices` ignores a
  same-window `old_index == None` transition. Assigning an index to a tab that
  previously had `.None` does not shift peers (duplicate index), and moving a
  tab with an old/new missing index can leave gaps/stale peers in the old
  window. Manual ordering/reorder/move calculations can then target the wrong
  slot or report edge skips.
- **Reproduction:** one window with physical tabs `b:(index 0)`,
  `c:(index 1)`, `a:(index None)`; apply `TabUpdated` for `a` with
  `index: Some(0)`; peers remain `b:0`, `c:1` while `a:0` (confirmed failing
  reproduction in audit) and manual visible order is wrong (`b,a,c`). Related:
  structural update to a new window with `index: None` skips old-window peer
  compaction.
- **Root cause:** missing optional-index cases in move-index reconciliation;
  no reconciliation call for structural updates whose new index is `None`.
- **User-visible impact:** incorrect manual order, duplicate/gapped physical
  indices, unreliable reorder/move target selection for protocol-compliant
  adapters/events where index is absent or transitions to/from absent.
- **Recommended fix:** make index reconciliation accept optional old/new
  indices: treat insertion into a known slot as shifting peers, removal/missing
  slot as compacting peers, and invoke reconciliation whenever a structural
  window/index change occurs; preserve authoritative snapshot indices.
- **Resolution (Milestone 10 prerequisite):** `reconcile_move_indices` now takes
  optional old/new indices and handles same-window and cross-window
  `None -> Some`, `Some -> None` and `None -> None` transitions; structural
  `TabUpdated` invokes reconciliation whenever window or index changes.
- **Regression test:** `tests/unit/reconciliation_tests.blood` covers same-window
  `None -> Some` insertion/manual order, same-window `Some -> None` compaction,
  cross-window `Some -> None` old-window compaction and cross-window
  `None -> Some` insertion.
- **Status:** fixed — Milestone 10 prerequisite

### BUG-040 — Zero-tab/offline empty state shows filter-miss guidance and wrong Esc hint

- **Severity:** P2 — UX and polish (post-M9 audit classification: Low;
  misleading text/instruction in an uncommon empty/offline state)
- **Affected component:** `ui/app.blood` `draw_empty_state`
- **Description:** when `tabs` and `query` are both empty, the empty state
  claims `No tabs match the current filter`, suggests trying another
  title/domain/status, and says `Esc clear search` even though Esc quits when
  no query/selection exists. This appears during Chromium startup before the
  first snapshot and after closing the last tab in mock mode.
- **Reproduction:** launch `./bloodytabs --chromium` before the browser/host
  connects (or empty the tab list in mock mode) and inspect the body/footer.
- **Root cause:** `draw_empty_state` only distinguishes `search_error` vs
  non-error and assumes a non-empty filter-miss state.
- **User-visible impact:** misleading explanation and destructive-looking quit
  instruction in zero-tab/offline states; no data mutation.
- **Recommended fix:** branch on `state.query.len()==0 && state.tabs.len()==0`,
  showing an honest "No tabs"/offline/waiting message and the actual quit
  affordance.
- **Regression test required:** render zero-tab connected/disconnected/offline
  states and assert no filter-miss/`Esc clear search` wording; keep existing
  filtered-no-match and invalid-filter empty states unchanged.
- **Resolution (post-M11 stabilization):** `draw_empty_state` now branches on
  zero tabs with an empty query, showing connected `No open tabs` or
  disconnected `Browser not connected` waiting text and an `Esc / q quit` hint.
  Filtered-no-match and invalid-filter empty states retain their existing
  wording and clear-search hint.
- **Regression test:** `tests/unit/app_tests.blood` —
  `zero-tab connected and disconnected empty states avoid filter guidance`.
- **Status:** fixed — post-M11 stabilization

### BUG-041 — Wide-terminal summary still displays “Milestone 6”

- **Severity:** P3 — Low-risk polish (post-M9 audit classification: Low)
- **Affected component:** `ui/app.blood` `draw_summary`
- **Description:** summary row at terminal widths >=140 renders the literal
  `BloodyTabs · Milestone 6` after Milestone 9 completion.
- **Reproduction:** run the TUI at width >=140 columns; inspect summary row.
- **Root cause:** hardcoded stale milestone literal not updated after later
  milestones.
- **User-visible impact:** cosmetic stale branding/version context; no
  behavioral effect.
- **Recommended fix:** remove the milestone literal or use a maintained
  version/product label.
- **Regression test required:** render a 140-column summary and assert no
  stale milestone text (or assert the maintained label).
- **Resolution (post-M11 stabilization):** replaced the hardcoded milestone
  literal with the maintained `BloodyTabs · tab manager` product label.
- **Regression test:** `tests/unit/app_tests.blood` —
  `wide summary uses maintained product label instead of stale milestone`.
- **Status:** fixed — post-M11 stabilization

### BUG-042 — Bulk operations silently dropped work past the pending-operation cap

- **Severity:** P1 — Functional (post-M9 audit classification: High; large
  bulk selections are a supported 5k–10k-tab workflow and the UI reported
  success while leaving selected tabs untouched)
- **Affected component:** `core/operations.blood` `dispatch_close_tabs`,
  `dispatch_pin_tabs`, `dispatch_discard_tabs`, `finalize_batch`
- **Description:** bulk dispatch stopped starting commands at
  `MAX_PENDING_OPERATIONS` (256) but ignored `begin_pending`'s `.None` result.
  Dropped IDs were never counted as failed/skipped, so a batch of e.g. 300
  selected tabs dispatched 256, reported `Closed 256 tabs` with
  `StatusKind.Success`, and omitted the 44 untouched tabs from the counts.
- **Reproduction:** select 300 tabs and dispatch close/pin/discard; only 256
  pending operations are created. Earlier behavior produced a success status
  with no skipped/failed count for the remaining 44 (confirmed by code audit
  and added regression test).
- **Root cause:** ignored `begin_pending` failure in the three bulk loops.
- **User-visible impact:** large bulk operations silently failed to act on
  part of the selection while claiming success; selected tabs could remain
  open/pinned/discarded contrary to the reported result.
- **Fix:** count every bulk ID whose command cannot start as `.Skipped`; the
  final batch now reports `N of M tabs · K skipped` with Warning status and
  preserves unconsumed selections; single-tab dispatch reports an explicit
  too-many-pending error defensively.
- **Regression test:** `tests/unit/operations_tests.blood` — 300-tab bulk
  close/pin/discard assert 256 started operations and 44 counted skipped.
- **Status:** fixed — post-M9 product audit

### BUG-043 — Bulk pin could report success while an opposite pin was pending

- **Severity:** P1 — Functional (post-M9 audit classification: High; false
  success consumes selection and leaves final tab state contradicting the
  reported operation)
- **Affected component:** `core/operations.blood` `dispatch_pin_tabs` /
  `bulk_pin_target`
- **Description:** the bulk “already at desired pinned state” shortcut ran
  before checking for an existing pending pin operation on that tab. With a
  delayed response/event, pinning pinned tab A alone (`unpin A` pending) and
  then bulk-pinning marked A+B chose target `true`; A was counted as an
  immediate success without dispatching, the batch reported `Pinned 2 tabs`
  and consumed selection, then the earlier unpin completed and left A unpinned.
- **Reproduction:** with delayed mock response/event, select pinned tab A,
  press `p` (pending unpin), mark A+B (B unpinned), press `p`; audit regression
  test reproduces pre-fix false success. Final state after all responses/events
  had A unpinned despite `Pinned 2 tabs`.
- **Root cause:** pending-operation check ordered after cached-state success
  shortcut in `dispatch_pin_tabs`.
- **User-visible impact:** misleading success status, consumed selection and
  final pinned state that contradicts the later operation; also affects
  mixed-selection overlap with in-flight pin/unpin requests.
- **Fix:** skip any tab with a pending pin operation before applying the
  already-at-target shortcut; count it skipped and report partial warning,
  preserving selection for retry/inspection.
- **Regression test:** `tests/unit/operations_tests.blood` — delayed unpin of
  A then bulk pin A+B yields one skipped tab, one sent command, Warning partial
  status `1 of 2 tabs · 1 skipped`, and consistent final pinned states.
- **Status:** fixed — post-M9 product audit

### BUG-044 — Restore response metadata can override replacement remapping and time out

- **Severity:** P1 — Functional (post-M9 audit classification: Medium; rare
  replacement between restored-tab creation and delayed response)
- **Affected component:** `core/operations.blood` `apply_command_response` /
  `state_confirms_op(.Restore)`, `core/events.blood` `remap_tab_references`
- **Description:** `remap_tab_references` remaps pending restore expected and
  observed IDs after a `tab_replaced` event, but `apply_command_response`
  later overwrites `restore_expected_ids` with raw response metadata without
  resolving aliases. If restored tab `r1` is created, replaced `r1→r2`, then
  delayed response arrives with expected `["r1"]`, confirmation checks `r1`
  against observed `r2`/live `r2`, never matches, and the successful restore
  times out as failed.
- **Reproduction (event ordering):** dispatch `u`/restore, delay response;
  receive `tab_created r1`; receive `tab_replaced r1→r2`; receive successful
  restore response carrying `restored.tab_ids=["r1"]`; pending restore remains
  unconfirmed until timeout despite `r2` existing (confirmed failing audit
  reproduction: pending count 1 after response instead of 0).
- **Root cause:** response metadata not passed through replacement-alias
  resolution/invalidation before storing expected IDs.
- **User-visible impact:** false restore failure/timeout and blocked retry;
  potential user confusion (operation actually succeeded).
- **Recommended fix:** resolve each restored expected ID through current
  replacement aliases (and/or remap against observed IDs) when applying
  response metadata before confirmation.
- **Regression test required:** delayed restore response with created→replaced
  tab ID confirms success for the replacement tab and does not time out.
- **Resolution (post-M11 stabilization):** restore response metadata now
  resolves each expected tab ID through `resolve_tab_alias` before storing it,
  so a delayed response carrying the pre-replacement ID confirms the live
  replacement tab instead of waiting until timeout.
- **Regression test:** `tests/unit/reconciliation_tests.blood` —
  `delayed restore response resolves replacement aliases`.
- **Status:** fixed — post-M11 stabilization

### BUG-045 — Kitty key-release events corrupt `g` prefix and confirmation suppression

- **Severity:** P1 — Functional (post-M9 audit classification: High; real Kitty
  terminals emit release events, breaking `gg` navigation and defeating the
  BUG-031 repeated-Enter overlay guard)
- **Affected component:** `ui/input.blood` `handle_key`
- **Description:** The TUI runtime enables Kitty flags 31, which reports
  `KEY_RELEASE` events to the `on_event` callback. `handle_key` did not ignore
  releases before mutating `g_prefix`/`suppress_enter_until_event`: the release
  of the first `g` cleared the prefix before the second press, so `gg` never
  jumped; the release of the confirming Enter cleared the suppression flag and
  allowed a repeated Enter press to leak into base-list actions while a close or
  move was pending.
- **Reproduction:** `handle_key(press g); handle_key(release g); handle_key(press g)`
  leaves selection unmoved with `g_prefix` toggled off; confirming a bulk close
  with delayed response then sending a release followed by press can dispatch the
  underlying list action instead of being suppressed (confirmed in audit tests).
- **Root cause:** release events were routed through stateful prefix/suppression
  handling despite `tui.matches_chord` returning false for releases.
- **User-visible impact:** broken `gg` navigation on Kitty/release-reporting
  terminals; repeated-Enter confirmation leakage while operations are pending.
- **Fix:** ignore all `KEY_RELEASE` events at the start of `handle_key`; also
  tightened modified Ctrl-C handling to require the intended Ctrl-only chord.
- **Regression test:** `tests/unit/app_tests.blood` key-release `gg`/Ctrl-C test
  and `tests/unit/operations_tests.blood` pending-confirmation release test.
- **Status:** fixed — post-M9 product audit

### BUG-046 — Resource-view help shortcut failed with Kitty shifted `?`

- **Severity:** P2 — UX and polish (post-M9 audit classification: Low; help key
  unreachable from the resource monitor on Kitty/release terminals)
- **Affected component:** `ui/input.blood` resource-view branch
- **Description:** Normal view used `symbol_key_is(ev, '?')`, accepting shifted
  symbol input, while resource view used `key_is(ev, '?')`, which requires exact
  zero modifiers. Under Kitty flags 31, Shift+`/` arrives as code `?` with
  `MOD_SHIFT`, so `?` did nothing despite the footer advertising it.
- **Reproduction:** set `resource_view = true` and send
  `Key { code: '?', mods: MOD_SHIFT, kind: KEY_PRESS }`; previously returned
  `.None` and left `help_visible` false.
- **User-visible impact:** resource-monitor help cannot be opened on modern
  Kitty terminals.
- **Fix:** use `symbol_key_is(ev, '?')` in resource view.
- **Regression test:** `tests/unit/metrics_tests.blood` resource-view shifted
  help test.
- **Status:** fixed — post-M9 product audit

### BUG-047 — Invalid bridge frame length permanently killed the Chromium worker

- **Severity:** P1 — Reliability (post-M9 audit classification: High; a single
  malformed bridge frame broke reconnect until TUI restart)
- **Affected component:** `transport/chromium_client.blood`
  `handle_connection` / `chromium_worker`
- **Description:** `.InvalidLength` emitted `AdapterError` and set
  `keep_going = false`, which propagated out of `handle_connection`; the worker
  then left its accept loop and closed its poller. The listener fd stayed open
  and new host connections could queue in the backlog, but nothing accepted or
  sent `client_hello` again. `.InvalidUtf8` already recovered by dropping only
  the connection.
- **Reproduction:** connect a fake host to `bloodytabs --chromium`, read the
  `client_hello`, send a zero-length frame, close, then reconnect; before the
  fix the second connection received no `client_hello` and timed out.
- **User-visible impact:** TUI remained visibly disconnected forever after a
  malformed bridge frame; required quitting and restarting BloodyTabs.
- **Fix:** treat invalid length like invalid UTF-8: report `AdapterError`, mark
  only the current connection disconnected, close/deregister it, and reactivate
  the listener; keep worker running unless the UI sink fails.
- **Regression test:** `tests/integration/transport_resilience_smoke.py` invalid
  frame reconnect test.
- **Status:** fixed — post-M9 product audit

### BUG-048 — Socket listener unlinked arbitrary non-socket paths

- **Severity:** P1 — Data loss (post-M9 audit classification: High;
  `--socket`/`BLOODYTABS_SOCKET` could delete a user's regular file)
- **Affected component:** `transport/ipc.blood` `open_listener`
- **Description:** Any failed `connect(path)` probe was assumed to mean a stale
  socket, so `unlink_quiet(path)` was called without checking file type or
  ownership. Running `bloodytabs --chromium --socket /path/to/file` deleted a
  regular file before attempting to listen.
- **Reproduction:** create a regular file `/tmp/bt-probe`, run
  `bloodytabs --chromium --socket /tmp/bt-probe`; before the fix the file was
  unlinked and startup failed. Added smoke test confirms the file content is
  preserved.
- **Root cause:** no `lstat`/kind/owning-UID check before unlinking.
- **User-visible impact:** arbitrary user-file deletion when a socket override
  points at an existing file; stale sockets owned by other users could also be
  removed.
- **Fix:** only unlink when `lstat` reports a Unix socket owned by the current
  effective UID; non-sockets, symlinks and other-owner sockets are left untouched
  and startup fails cleanly.
- **Regression test:** `tests/integration/transport_resilience_smoke.py`
  non-socket path preservation and owned stale socket replacement.
- **Status:** fixed — post-M9 product audit

### BUG-049 — Socket frame sends ignored short writes

- **Severity:** P2 — Reliability (post-M9 audit classification: Medium; partial
  writes can corrupt framing, especially for multi-megabyte snapshots)
- **Affected component:** `transport/native_host.blood`,
  `transport/chromium_client.blood`
- **Description:** Normal host-to-TUI, TUI-to-host and error/to-TUI socket
  paths called a single `std.sys.Net.send` and treated it as complete; the
  Chromium client sent `client_hello` once on a nonblocking socket and also
  treated `WouldBlock`/short write as fatal. A partial send drops bytes, leaving
  the receiver waiting while subsequent frames are misread as length prefixes.
- **Root cause:** send return byte counts were ignored instead of looping to
  completion.
- **User-visible impact:** possible bridge de-synchronization/disconnect under
  backpressure or large snapshot transfers.
- **Fix:** added a send-all loop using `send_from` with offsets for the host
  paths; Chromium client queues `client_hello` into its existing outgoing buffer
  and flushes it with the same `WouldBlock`/offset-aware loop.
- **Regression test coverage:** existing `native_host_pipe_smoke.py`,
  `performance_host_audit.py` large-frame forwarding, plus new
  `transport_resilience_smoke.py` reconnect path.
- **Status:** fixed — post-M9 product audit

### BUG-050 — Browser-derived strings reached the terminal unsanitized

- **Severity:** P1 — Security/UX (post-M9 audit classification: High; webpage
  titles/domains or adapter strings could inject terminal control sequences)
- **Affected component:** `ui/app.blood`, `ui/resource_view.blood`
- **Description:** Dynamic tab titles, domains, window labels, status messages,
  search query/error text and process-type labels were rendered with
  `v.text`/`v.span`, bypassing the TUI's `text_untrusted` sanitizer. A title
  containing e.g. `ESC [2J` or OSC sequences is emitted directly to the terminal
  by the renderer.
- **Reproduction:** inject a tab title/domain/process type with `\u{1b}[2J` or
  OSC bytes and draw the list/dashboard; rendered grid text previously contained
  raw ESC bytes. Audit regression asserts painted output contains no ESC.
- **Root cause:** sanitization was not applied to dynamic external text leaves
  or rich-text spans.
- **User-visible impact:** malicious or accidental browser titles can clear,
  recolor or otherwise control the terminal, including clipboard/OSC abuse.
- **Fix:** use `v.text_untrusted` for dynamic leaves (row title/domain/window,
  window header label, status message, move-overlay source/target labels,
  resource process rows/source) and sanitize dynamic rich spans (`query`,
  `search_error`, `source_label`) through a helper before `v.span`.
- **Regression test:** `tests/unit/app_tests.blood` browser-derived sanitization
  test and `tests/unit/metrics_tests.blood` process text sanitization assertions.
- **Status:** fixed — post-M9 product audit

### BUG-051 — Mock disconnect leaves delayed commands/events/metrics deliverable

- **Severity:** P2 — Mock fidelity/test reliability (post-M9 audit classification:
  Medium; mock-only, real Chromium transport does not deliver frames after close)
- **Affected component:** `adapters/mock/adapter.blood` `MockTransport.disconnect`,
  `core/metrics.blood`, `ui/resource_view.blood`
- **Description:** `disconnect` queues `Disconnected` at delay 0 but leaves the
  existing queued messages intact. Delayed command responses/events from before
  the disconnect (and delayed `MetricsSnapshot`s) still drain afterward, so
  `apply_envelope` can mutate tab state while disconnected and delayed metrics
  can repopulate the dashboard after `Disconnected` cleared them.
  `apply_metrics_snapshot` also has no connected/capability gate.
- **Reproduction:** enable metrics with `metrics_delay_ms > 0`, disconnect before
  the sample is due, advance/drain; the late snapshot populates `state.metrics`
  despite `DISCONNECTED`. Similarly send a command with delayed events, then
  disconnect and drain.
- **User-visible impact:** mock/demo and tests can observe post-disconnect tab
  mutations or resource rows despite a disconnected status.
- **Recommended fix:** clear pending mock queue entries before queuing
  `Disconnected` (or cancel entries whose due time is after disconnect), and
  gate accepting metrics snapshots on `state.connected`/metrics capability.
- **Regression test required:** delayed command + disconnect produces no later
  events; delayed metrics snapshot after disconnect does not repopulate.
- **Resolution (post-M11 stabilization):** `MockTransport.disconnect` clears
  queued delayed frames before queueing `Disconnected`, matching real transport
  close semantics. `apply_metrics_snapshot_for` now rejects snapshots unless
  the target browser is connected and advertises metrics capability.
- **Regression test:** `tests/mock/mock_adapter_tests.blood` —
  `mock disconnect drops queued delayed commands events and metrics`;
  `tests/unit/metrics_tests.blood` —
  `metrics snapshots require a connected browser with metrics capability`.
- **Status:** fixed — post-M11 stabilization

### BUG-052 — Mock `set_discarded false` diverges from Chromium wake/focus behavior

- **Severity:** P3 — Mock fidelity (post-M9 audit classification: Low; mock-only
  observable state differs from Chromium)
- **Affected component:** `adapters/mock/adapter.blood` `SetDiscarded` wake branch
- **Description:** Chromium's `set_discarded: false` path calls
  `activateAndWakeTab`, activating/focusing the tab and reloading if needed, and
  emits activation/window focus effects. The mock only clears `discarded` and
  emits `TabDiscarded`, leaving active/focused state unchanged.
- **User-visible impact:** direct `set_discarded false` tests against mock and
  Chromium observe different active/focused state.
- **Recommended fix:** mirror Chromium wake semantics in mock (discarded clear,
  activation/window focus events, active state) and add parity assertions.
- **Resolution (post-M11 stabilization):** mock `set_discarded(false)` now
  clears discarded, activates the tab inside its window, focuses that window,
  and emits `tab_activated`, `tab_discarded(false)` and `window_focused`.
- **Regression test:** `tests/mock/mock_adapter_tests.blood` —
  `mock set_discarded false wakes, activates and focuses window`.
- **Status:** fixed — post-M11 stabilization

### BUG-053 — Long process-type rows over-padded with ten spaces

- **Severity:** P3 — Cosmetic (post-M9 audit classification: Low; only custom
  process types length >= 10)
- **Affected component:** `ui/resource_view.blood` `format_process_line`
- **Description:** Padding formula `10 - (len if len < 10 else 0)` yielded
  `10` spaces for every type length >= 10 instead of `0`.
- **Fix:** `10 - min(len, 10)`.
- **Regression test:** `tests/unit/metrics_tests.blood` long process-type row
  asserts a single two-space separator before `mem`.
- **Status:** fixed — post-M9 product audit

### BUG-054 — Resource search caret display always at end of query

- **Severity:** P3 — UX polish (post-M9 audit classification: Low; editing works
  but the visible caret does not reflect `TextInputState` cursor position)
- **Affected component:** `ui/app.blood` `draw_search`
- **Description:** Search renders `state.query` plus a trailing caret always,
  although Left/Right are forwarded to `TextInputState.handle_key`, allowing
  mid-query insertion. After moving the caret left and typing, the inserted text
  appears in the middle while the drawn caret remains at the end.
- **Recommended fix:** render the query with caret at the input caret offset
  (splitting before/after spans), preserving sanitization and width.
- **Resolution (post-M11 stabilization):** active search rendering now clamps
  the `TextInputState` caret offset to the query, splits the query at that UTF-8
  boundary, and renders sanitized before/after spans around the caret.
- **Regression test:** `tests/unit/app_tests.blood` —
  `search caret renders at the edited cursor offset`.
- **Status:** fixed — post-M11 stabilization

### BUG-055 — Chromium background extension validator accepts shapes host rejects

- **Severity:** P3 — Contract drift (post-M9 audit classification: Low/Observation;
  the native host validates/strips frames first on the normal path)
- **Affected component:** `adapters/chromium/background.js` `validateIncoming`
- **Description:** The extension accepts unknown top-level/payload fields and
  arbitrary `error.code` strings, while the Blood protocol/host decoder rejects
  unknown fields (except validated fast-path fallbacks) and validates the
  `ErrorCode` enum. A direct-port message to the extension behaves differently
  from the same frame through the host.
- **Recommended fix:** align extension validation (or document intentional
  permissiveness) and extend `protocol_compat_smoke.py` static checks.
- **Resolution (post-M11 stabilization):** Chromium and shared Firefox/Zen
  validators now reject unknown envelope/payload/`ProtocolError` fields,
  non-integer `sequence`, and unknown error codes; they also validate optional
  error `tab_id`/`field` types. `protocol_compat_smoke.py` checks the error-code
  set and strict field checks statically and exercises both validators with
  Node when available.
- **Regression test:** `tests/integration/protocol_compat_smoke.py` — strict
  validator acceptance/rejection checks.
- **Status:** fixed — post-M11 stabilization

### BUG-056 — Zen default window-sync conflicts with normal per-window move semantics

- **Severity:** P2 — Browser compatibility (Zen Browser experimental)
- **Affected component:** `adapters/firefox/background.js` shared Gecko adapter;
  Zen Browser 1.28b default profile (`zen.window-sync.enabled=true`)
- **Description:** Verified on real Zen 1.28b: default Zen window sync can
  mirror workspace tabs into new windows, `tabs.move` across windows can return
  a different mirrored tab ID, `onDetached`/`onAttached` may be absent, and
  `onRemoved` can fire for counterpart tabs. Zen also legitimately starts with
  `tabs.query({}) == []` (hidden empty tab), offsets indices by the hidden slot,
  and emits `onUpdated` for `tabId:-1`.
- **User-visible impact:** Tab counts can include mirrored tabs and
  cross-window move/new-window operations may not follow Firefox's single-window
  behavior while Zen window sync is enabled. Basic BrowserConnected/snapshot/
  event/pin flow is verified; Zen support is marked experimental rather than
  claiming full parity.
- **Mitigation/documentation:** Adapter ignores invalid IDs and tolerates empty
  snapshots; docs/ZEN.md documents the verified path and gaps and recommends
  `zen.window-sync.enabled=false` for predictable cross-window moves. No
  fabricated dedupe/logical-tab model is used.
- **Revalidated (post-M11 stabilization):** still applies on real Zen 1.28b;
  no dedupe/logical-tab change or claim of full window-sync support. Keep
  documented as experimental with `zen.window-sync.enabled=false` mitigation.
- **Revalidated (Milestone 12 Phase 3 native groups):** real Zen 1.28b group
  smoke tests verify same-window create/update/add/remove/ungroup, snapshots,
  intermediate updates, cross-window rejection, closures, reconnect and
  no-permission fallback. With default `zen.window-sync.enabled=true`, opening
  an additional window while a workspace group exists mirrors grouped tabs and
  group metadata into the new window and exposes the **same raw group ID in
  multiple windows** (`NativeTabGroup.window_id` differs). The v1 protocol group
  identity is browser-instance-scoped only, so this mirrored duplicate cannot be
  represented distinctly by the current command/group-ID contract; the adapter
  passes actual browser state through rather than fabricating dedupe IDs or
  silently moving tabs. Grouping itself did not cause unexpected tab movement
  or duplicate creation within a single window, and invalid Zen `tab:-1`
  updates are now ignored. Keep BUG-056 open/experimental; recommend
  `zen.window-sync.enabled=false` for deterministic group/window behavior.
- **Revalidated (Milestone 12 Phase 4 Native Groups TUI):** the view detects
  the same browser-scoped raw group ID appearing across multiple group
  entries/windows and marks every involved row `ambiguous ID across windows`;
  rename/color/native collapse/expand/remove-group actions are rejected locally
  with an explicit error and add-picker targets are shown disabled with the
  reason. It does not guess a target window or fabricate distinct IDs. Real
  Firefox/Zen PTY tests cover single-window full and permission-less flows;
  Zen default workspace mirroring remains experimental.
- **Revalidated (post-M12 reliability audit):** still an open browser
  compatibility limitation; exact-window group storage and ambiguity checks now
  prevent duplicate-window metadata from being overwritten or dispatched
  unsafely (BUG-060), but mirrored Zen workspace state itself is not deduplicated
  or represented as a distinct logical-tab model. `zen.window-sync.enabled=false`
  remains the deterministic-workflow recommendation.
- **Revalidated (M14 investigation):** real Zen 1.28b experiments reproduce
  duplicate raw group IDs across synced windows, mirror tab ID/removal
  propagation, and `tabs.move` returning the destination mirror ID without
  detach/attach events. Zen exposes no WebExtension workspace/mirror identity
  API (only `runtime.getBrowserInfo().zen`); workspace UUIDs exist only in
  internal `gZenWorkspaces`/DOM state. A tuple
  `(browser_instance_id, workspace_id, window_id, group_id)` is therefore not
  constructible reliably from supported APIs, and even an internal UUID would
  not define canonical/mirror identity or operation semantics. No heuristic
  dedupe or internal-API dependency was added. See
  `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md`.
- **Revalidated (post-M20 stabilization + correctness recovery restore probe):**
  real Zen 1.28b probing shows `sessions.restore` works in single-window
  sessions (preserving active tab/focus after adapter correction) and with
  `zen.window-sync.enabled=false`, but with default window sync and multiple
  windows it can place/activate a restored tab in another synced window and
  leave an `about:blank` placeholder in the original window. Since supported
  APIs expose no window-sync setting or mirror identity, the shared Gecko
  adapter keeps single-window Zen restore available and refuses multi-window
  restore with explicit `unsupported_capability`; no internal Zen API was used.
  Firefox and Chromium restore remain supported with background active/focus
  correction and vanished-window relocation into an existing window. See
  `docs/STABILIZATION.md` and `docs/ZEN.md`.
- **Revalidated (post-M20 correctness-recovery manual audit):** real Zen 1.28b
  group close + undo restores the closed tabs, but one restored member can land
  outside the active workspace; group repair now includes all restored members
  and reports `group membership not restored` honestly (instead of silently
  creating a split/partial group and claiming success). No unsupported
  cross-workspace grouping is attempted.
- **Status:** open — documented compatibility limitation (Milestone 11,
  revalidated Milestone 12 Phases 3–4, post-M12 audit, M14 investigation,
  post-M20 stabilization and correctness-recovery restore probes)

### BUG-057 — Cross-instance move/reorder targets skip tabs in other browsers

- **Severity:** P3 — Intended capability limitation
- **Affected component:** `core/move.blood` mixed-browser move sequences
- **Description:** A destination window belongs to one browser instance. Mixed
  move/reorder selections containing tabs from another instance skip those tabs
  with explicit skipped counts rather than attempting to migrate tabs between
  browsers or silently dropping selection.
- **User-visible impact:** None beyond explicit skipped reporting; cross-browser
  tab migration is not a v1 protocol capability.
- **Revalidated (post-M11 stabilization):** still the intended limitation; no
  cross-browser tab migration added.
- **Revalidated (post-M12 reliability audit):** mixed-browser move source
  ownership is preserved through the move overlay/confirmation path (BUG-058);
  historical move/reorder skip semantics are unchanged. Native group
  same-window/browser validation is a separate group-operation contract, not a
  restatement of this bug.
- **Revalidated (M14 investigation):** real Chromium 159/Firefox 162/Zen 1.28b
  experiments confirm WebExtension tab APIs are profile/process scoped and
  `tabs.move` cannot address another browser instance, profile or family.
  Cross-instance transfer can only be URL recreation plus optional source
  closure (not an equivalent native move and not atomic). Recommendation is to
  keep this move/reorder skip limitation and consider a separately named,
  capability-gated copy-to-browser action only as future design; do not
  repurpose BUG-057 or silently turn moves into recreation. See
  `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md`.
- **Status:** limitation — by design (Milestone 11, revalidated M14 investigation)

### BUG-058 — Browser-scoped identity and pending reconciliation could mutate wrong state

- **Severity:** P0 — Critical (wrong-tab/group mutation and cross-instance state corruption risk)
- **Affected component:** `core/state.blood`, `core/events.blood`, `core/operations.blood`, `core/move.blood`, `core/domain_tree.blood`, `core/native_groups_view.blood`, `ui/input.blood`
- **Description:** After multi-browser and native-group work, several paths
  still used unscoped raw tab IDs or globally shared reconciliation caches when
  browser identity was known: raw duplicate tab events could fall back to the
  first matching tab, targeted snapshots could accept an unknown source or
  records owned by another browser, unchanged targeted snapshots could rewrite
  `tabs` and misalign rows/indices, pending/selection/mark/visual/move/batch
  refs and view keys remapped globally, protocol errors could fail another
  browser's pending operation, replacement aliases/deferred events crossed
  instances, membership-only `AddGroupTabs` could confirm from an unrelated
  snapshot, stale capability reports left group row/search caches stale, and
  the move overlay re-derived a single source browser from mixed selection.
- **Fix:** Owner-scoped tab lookup whenever browser context exists (even after
  ambiguity sets shrink); wrong-source raw events rejected; targeted snapshots
  validate source/ownership and preserve unchanged tab/cache alignment;
  browser-scoped replacement aliases/deferred events and per-browser disconnect
  cache cleanup; composite/style-aware selection remaps across state and
  Domain Tree/Native Groups keys; source-aware protocol errors; captured move
  source browser in overlay confirmation; capability-change cache refresh;
  membership-only pending confirmation guarded against metadata/ambiguity.
- **Regression tests:** `tests/unit/multi_browser_tests.blood`,
  `tests/unit/native_groups_tests.blood`,
  `tests/unit/native_groups_view_tests.blood`,
  `tests/unit/domain_tree_tests.blood`.
- **Status:** fixed — post-M12 reliability audit

### BUG-059 — Stale view/filter/overlay state after restart, removal, or clamped navigation

- **Severity:** P1 — Functional
- **Affected component:** `core/events.blood`, `core/domain_tree.blood`, `core/native_groups_view.blood`, `ui/input.blood`, `core/native_groups_overlay.blood`
- **Description:** Single-browser restart replacement cleared old tabs but kept
  a stale `browser_filter_id`, hiding the replacement browser's tabs; snapshot
  group removal did not close a Native Groups overlay or warn like the event
  path; Domain Tree clamped filtered navigation could drop `return_key`;
  native-group `x/p/s/m` only fell back to a selected leaf tab instead of the
  selected group/window/browser node's tabs; TUI collapse sets retained keys for
  removed groups/domains; capability changes did not refresh derived group
  membership/search.
- **Fix:** Clear stale single-browser filter on replacement; close/warn on
  snapshot group removal; clear filtered return key on clamped tree moves;
  node-action fallback uses selected node tabs; prune invalid collapse keys on
  rebuild; refresh group caches on capability changes.
- **Regression tests:** `tests/unit/multi_browser_tests.blood`,
  `tests/unit/native_groups_view_tests.blood`,
  `tests/unit/domain_tree_tests.blood`, `tests/unit/native_groups_tests.blood`.
- **Status:** fixed — post-M12 reliability audit

### BUG-060 — Native-group duplicate/ambiguity and stale-target overlay hazards

- **Severity:** P1 — Functional (wrong-group modification risk)
- **Affected component:** `core/native_groups.blood`, `core/native_groups_overlay.blood`, `core/native_groups_view.blood`, `adapters/mock/adapter.blood`
- **Description:** Duplicate group metadata records across windows could be
  overwritten/removed ambiguously, same raw group ID spanning windows was not
  uniformly treated as ambiguous across every dispatch path, AddPicker/
  RemoveConfirm/Rename/Color could act on stale/removed/metadata-missing/pending
  targets, removed-group tombstones were unbounded, and the mock did not clean
  empty group metadata, promote active tabs by physical index, clear orphan
  group IDs on restore, or suppress default-style no-op metadata updates.
- **Fix:** Exact-window lookup/upsert/removal preserving duplicate records;
  duplicate metadata and cross-window membership ambiguity block update/remove/
  add dispatch; created duplicate appends; update on unique record records
  window moves; row group metadata lookup window-specific; overlay targets
  revalidate metadata/ambiguity/pending and close on external/snapshot removal
  with warning; tombstone cap 1024; collapse-key pruning; mock fidelity fixes.
- **Regression tests:** `tests/unit/native_groups_tests.blood`,
  `tests/unit/native_groups_view_tests.blood`,
  `tests/mock/native_group_mock_tests.blood`.
- **Status:** fixed — post-M12 reliability audit

### BUG-061 — Protocol validators accepted empty IDs and disagreed across adapters

- **Severity:** P1 — Functional contract safety
- **Affected component:** `protocol/protocol.blood`, `adapters/chromium/background.js`, `adapters/firefox/background.js`
- **Description:** Empty required IDs were accepted in several events,
  commands, responses/errors and `Tab`/`ClientHello`/`BrowserConnected` fields;
  the fast snapshot decoder could bypass validation; JavaScript validators
  accepted empty `error.tab_id` and mapped several wrong-type required fields
  to `missing_field` instead of `invalid_message`, differing from Blood.
- **Fix:** Blood validates non-empty required IDs across all payloads and
  falls back to generic rejection when fast-path snapshot IDs are empty;
  Chromium/Firefox/Zen validators enforce non-empty `error.tab_id` and aligned
  required-id/boolean/non-negative-index/string-field error codes and
  `client_name`/`client_version`.
- **Regression tests:** `tests/protocol/protocol_tests.blood`,
  `tests/integration/protocol_compat_smoke.py` (including Node validator cases
  when Node is available).
- **Status:** fixed — post-M12 reliability audit (extends BUG-055)

### BUG-062 — Transport/host failure paths could drop sessions, retain invalid peers, or unlink a replaced socket

- **Severity:** P1 — Reliability
- **Affected component:** `transport/chromium_client.blood`, `transport/native_host.blood`, `transport/ipc.blood`, `main.blood`
- **Description:** An unnamed probe-socket close could be reported as a browser
  disconnect or affect a live peer; a newer connection for the same browser
  could trigger a false disconnect; invalid-UTF-8 frames left connections alive;
  malformed TUI frame length or TUI write failure could terminate the native
  host instead of reconnecting the TUI bridge; TUI shutdown unlinked the socket
  path even if another process had replaced it; worker idle polling used a
  50 ms timeout and flush notified disconnects inline.
- **Fix:** Ignore unnamed probe disconnects, retire superseded same-browser
  connections without false disconnect, close/remove invalid-UTF-8 and invalid
  length connections, reconnect/wait on TUI bridge loss, drop malformed TUI
  frames without exiting the host, verify socket ownership/liveness before
  shutdown cleanup, notify disconnect after flush in the worker loop, and use a
  200 ms idle poll timeout.
- **Regression tests:** `tests/integration/transport_resilience_smoke.py`,
  `tests/integration/multi_browser_worker_smoke.py`,
  `tests/integration/native_host_pipe_smoke.py`.
- **Status:** fixed — post-M12 reliability audit

### BUG-063 — Retired disconnected browser instances and cached tabs are retained

- **Severity:** P2 — Resource/resource-lifecycle limitation
- **Affected component:** `core/browsers.blood`, `core/events.blood`, `core/state.blood`, `core/operations.blood`, `core/move.blood`, UI tick handling
- **Description:** Preserving a disconnected instance and its tabs is useful
  for status/cached viewing, but when a browser restarts with a new
  `browser_id` while another instance remains present, the old disconnected
  instance and its cached tabs remained in state/browser filters until process
  exit. Only the single-browser restart replacement path retired the old
  instance. Owner-scoped checks prevented wrong-target operations, but repeated
  restarts could accumulate stale entries/memory.
- **Resolution (Milestone 13):** added explicit Connected → Disconnected grace
  → Retired lifecycle. `BrowserInstance` records `disconnected_at_ms` and a
  monotonic `disconnect_deadline_ms`; disconnect starts a default 30,000 ms
  grace period (`BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100–3,600,000 ms;
  malformed/missing uses default). Duplicate disconnect events do not extend the
  deadline. A reconnect with the exact `browser_id` before retirement clears the
  deadline and preserves cached tabs/groups/capabilities/selection; a reconnect
  after retirement starts a fresh instance and does not merge old state. The
  existing periodic 200 ms UI tick runs `tick_browser_lifecycle`; on expiry
  `retire_browser_instance` atomically cancels/fails owned pending operations,
  move sequences and outbound frames, closes owned overlays, removes owned tabs,
  groups, tombstones, aliases/deferred events, metrics/browser entry and stale
  filter/return/selection references, then rebuilds rows, visible state, Domain
  Tree and Native Groups caches. Other browser instances and duplicate raw IDs
  are untouched. Legacy single-browser replacement remains immediate for
  compatibility; distinct browser IDs of the same family stay independent.
- **Regression tests:** `tests/unit/browser_lifecycle_tests.blood` (grace
  retention/expiry, before/exact/after reconnect, duplicate disconnect, changed
  snapshot reconciliation, cleanup of marks/visual/aliases/deferred/outbound/
  move sequences/filter/views, two same-family profiles, 25 rapid restart and
  reload cycles, Domain Tree rebuild + Tick redraw, pending-operation failure)
  and `tests/integration/browser_lifecycle_smoke.py` (real TUI bridge PTY:
  duplicate replacement connection, stale close suppression, grace visibility,
  reconnect recovery, retirement disappearance, Native Groups updates, new
  profile independence).
- **Status:** fixed — Milestone 13

### BUG-064 — Bridge worker has no hard cap on live connections or queued outgoing bytes

- **Severity:** P2 — Resource/availability limitation
- **Affected component:** `transport/chromium_client.blood`, `transport/bridge_limits.blood`, `transport/framing.blood`, `core/config.blood`
- **Description:** Accepted Unix peers were restricted to the current UID and
  dead connections were removed each poll, but the worker's live connection
  vector and each connection's outgoing byte buffer had no hard upper bound.
  A local same-UID process that connected repeatedly or stopped reading could
  cause descriptor/memory growth. Normal native-host traffic is small and
  bounded per frame.
- **Resolution (Milestone 13):**
  - **Connections:** default maximum **16** live bridge connections
    (`BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, clamped **2–64**; malformed/missing
    uses default). Excess accepted peers are closed immediately without evicting
    healthy existing browsers; live count is computed from connection state on
    every accept; accepts are bounded to 64 per poll iteration.
  - **Queued outgoing bytes:** per-connection hard maximum default **2 MiB**
    (`BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped **4 KiB–64 MiB**).
    `BridgeOutgoingQueue` accounts only unsent bytes (including partial frames),
    uses overflow-safe admission, rejects an entire frame when adding it would
    exceed the limit, updates accounting after short writes, compacts consumed
    prefixes after WouldBlock, and clears on dead-connection removal. A queue
    overflow disconnects only that slow/stalled peer; the existing disconnect
    notification fails its owned pending work and unrelated browsers continue.
  - **Frames/input:** existing hard limits remain `NATIVE_INCOMING_LIMIT` 16 MiB
    (browser→TUI; 10,000-tab snapshot measured 2,888,349 bytes) and
    `NATIVE_OUTGOING_LIMIT` 1 MiB (TUI→browser). `pop_frame` rejects zero/oversized
    declared lengths before payload allocation; worker reads into a reusable
    64 KiB scratch buffer so an invalid length header cannot force a large
    allocation, and marks invalid length/UTF-8 peers dead for cleanup.
  - **Fairness/cleanup:** outbound routing is bounded to 256 frames per poll
    iteration with zero-timeout continuation for remaining internal queues;
    partial writes/WouldBlock/errors, EOF, malformed UTF-8/length, duplicate
    browser connections, replaced sockets and worker shutdown all close peers
    and clear counters/queues through the existing poll/close path.
- **Regression tests:** `tests/unit/bridge_limits_tests.blood` (defaults/clamps/
  overflow parsing for all three env vars, connection-limit boundaries, queue
  below/at/above limit, partial writes, WouldBlock, compaction/recovery/cleanup,
  slow vs healthy queue isolation and repeated growth attempts),
  `tests/protocol/framing_tests.blood` (oversized declared length rejected
  without payload, truncated buffer preserved as NeedMore), and
  `tests/integration/bridge_limits_smoke.py` (controlled Unix socket PTY:
  connection cap rejection without eviction, slot release, 64 rapid
  connect/disconnect cycles, oversized header close before payload, truncated
  frame cleanup, slow non-reading peer with healthy peer updates, clean
  shutdown).
- **Status:** fixed — Milestone 13

### BUG-065 — Zen WebExtension `tabs.query` exposes only the active workspace and no workspace identity

- **Severity:** P2 — Browser compatibility limitation (Zen Browser 1.28b)
- **Affected component:** `adapters/firefox/background.js` shared Gecko adapter; Zen Browser workspaces
- **Description:** M14 experiments on real Zen 1.28b verified that
  `browser.tabs.query({})` returns only tabs in the currently active workspace,
  while tabs in inactive workspaces are omitted from enumeration (though
  `tabs.get(id)` can resolve an already-known numeric ID). `tabs.Tab` and
  `tabs.TabGroup` expose no workspace ID, and no public WebExtension workspace
  API exists in Zen 1.28b; internal `gZenWorkspaces`/`zen-workspace-id` state is
  not a supported extension contract. Snapshot/search/group views therefore
  cannot reliably enumerate inactive-workspace tabs through standard APIs.
- **Mitigation/documentation (M14):** the adapter passed through the browser's
  actual query results and did not probe IDs or scrape internal state;
  documented in `docs/ZEN.md` and the M14 investigation report. Track upstream
  Zen for a supported workspace API before attempting cross-workspace
  enumeration or workspace-aware group identity.
- **M15 clarification/partial mitigation:** the adapter now tracks only tab IDs
  it has already observed during the current browser session (query results and
  tab events) in `browser.storage.session`, verifies those known IDs with
  `tabs.get` when building snapshots, and includes still-live known tabs even
  when they are outside the active workspace (BUG-066). It still does not probe
  unknown IDs, scrape internal state, or enumerate tabs never observed in the
  active workspace, so BUG-065 remains open. Known inactive tabs stay present
  across snapshot/request/reconnect; active-workspace-only mutations that would
  corrupt Zen workspace placement are rejected honestly (BUG-068/BUG-069). See
  `docs/M15_ZEN_SNAPSHOT_RECONCILIATION_AUDIT.md`.
- **Status:** open — discovered by M14 investigation; confirmed by real Zen
  1.28b experiment and installed source/runtime inspection (M15 partial
  mitigation does not close the enumeration/identity limitation)

### BUG-066 — Zen active-workspace-only snapshots were treated as authoritative full replacements

- **Severity:** P1 — Functional/state loss (Zen Browser 1.28b)
- **Affected component:** `adapters/firefox/background.js` (Zen path); core
  snapshot reconciliation consumed the resulting incomplete `tab_snapshot`
- **Description:** In the M15 baseline, `sendSnapshot` mapped only the result of
  `browser.tabs.query({})` into `tab_snapshot`. On Zen 1.28b that query returns
  only the active workspace's tabs. The core correctly treats a protocol
  `tab_snapshot` as a full replacement for its owner, so on reconnect or
  correlated `request_snapshot` every previously known inactive-workspace tab
  was deleted from BloodyTabs state, pruning selection/marks/visual state and
  pending operations and dropping tab group membership for those tabs. Workspace
  switches themselves emit no tab-creation/removal events, and the isolated
  table queries confirmed active-only snapshots after switching.
- **Reproduction (isolated/temporary Zen profile; verified against 1.28b):**
  1. Create a second workspace; create tabs WS1-A in Space and WS2-A/WS2-B in
     the second workspace.
  2. Switch active workspace and issue a protocol `request_snapshot` (or let a
     TUI/native-host connection trigger `client_hello`).
  3. Observe `tab_snapshot` contains only active-workspace tabs. Feeding the
     same sequence through core reconciliation removes the other workspace's
     previously known tabs; after reconnect/request snapshot, marks/selection
     referencing them are pruned.
- **Root cause:** Zen's active-workspace-scoped enumeration was sent through a
  protocol message whose semantics are complete replacement; the adapter did
  not preserve/verify previously observed tabs. Core's full-snapshot semantics
  are intentional for Chromium/Firefox and are not weakened.
- **Fix (M15):** the shared Gecko adapter records observed Zen tab IDs in
  `browser.storage.session` (cleared on browser restart) and updates tracking
  from tab events, query results, and snapshots. For Zen snapshots it adds active
  query tabs, verifies previously tracked IDs absent from the query via
  `tabs.get`, includes those still alive, and removes IDs that no longer
  resolve. Explicit `onRemoved` untracks IDs; Firefox/Chromium snapshot behavior
  is unchanged. Core snapshot semantics remain full replacement (no workspace
  ID or generic partial-snapshot field added).
- **Regression tests:** `tests/integration/zen_adapter_mock_smoke.py`/
  `.js` (deterministic snapshot union, hidden verified tab retention, offline
  removal, background reload, renewed browser-session ID),
  `tests/integration/zen_workspace_smoke.py` (real Zen 1.28b), and
  `tests/unit/zen_workspace_tests.blood` (snapshot/reconciliation state).
- **Status:** fixed — Milestone 15

### BUG-067 — Gecko browser_id persisted across browser restarts while tab IDs were recycled

- **Severity:** P1 — Functional/state correctness (Firefox 162.0.2 and Zen
  1.28b shared adapter)
- **Affected component:** `adapters/firefox/background.js` `getBrowserId`;
  interaction with core reconnect/grace replacement paths
- **Description:** The Gecko adapter stored its `browser_id` token in
  `browser.storage.local`. WebExtension tab IDs are browser-session-scoped and
  restart at small integers (Zen 1.28b verified: old ids 1–4 became 1–4 in a
  new tab mapping after restart). A quick browser restart while BloodyTabs kept
  the disconnected browser instance within its 30 s grace period reconnected
  with the same `browser_id`; snapshot replacement reused matching raw IDs, so
  old selection/marks/visual references could silently point at different newly
  restored tabs, and hidden inactive tabs could retain stale session IDs.
- **Reproduction (verified on Zen 1.28b; shared adapter path also affects
  Firefox 162):** in one temp profile create two workspaces/tabs, mark/select a
  tab, quit and restart the same profile with session restore within the grace
  window, then compare browser-connects/snapshots. Pre-fix the same `browser_id`
  and recycled raw tab IDs were reported; post-fix a fresh browser-session token
  is generated and old cached tabs are retired/replaced by ownership rather than
  raw ID collision.
- **Fix (M15):** store `browserInstanceToken` in `browser.storage.session`
  (same lifecycle semantics as Chromium), ignore the old `storage.local` token,
  and keep the token stable across native-host/background reloads within the
  same browser session. Existing core new-ID replacement/grace-retirement paths
  handle old state safely. Documentation updated in `docs/FIREFOX.md`,
  `docs/ZEN.md`, `docs/PROTOCOL.md`, `docs/ARCHITECTURE.md`.
- **Regression tests:** `tests/integration/zen_adapter_mock_smoke.js`
  (stable ID across background reload; fresh ID on cleared storage session),
  `tests/integration/zen_workspace_smoke.py` (real Zen restart),
  `tests/unit/zen_workspace_tests.blood` (new browser ID with recycled raw IDs
  does not remap marks/selection/visual/pending). Existing lifecycle tests pass.
- **Status:** fixed — Milestone 15

### BUG-068 — Zen inactive-workspace tab/group mutations could cross workspaces or misreport errors

- **Severity:** P1 — Functional/workspace placement correctness (Zen 1.28b)
- **Affected component:** `adapters/firefox/background.js` command handlers
  (`set_pinned`, `move_tab`, `move_tab_to_new_window`, group create/add)
- **Description:** M15 real Zen experiments showed that operating on a known
  inactive-workspace tab through `tabs.get` often succeeded at the WebExtension
  layer but produced unsafe browser state:
  - pinning an inactive tab made it appear in the active workspace query and
    disappear from its own workspace query;
  - `tabs.move` on an inactive tab pulled it into the active workspace tab
    surface/index; moving it to a new window rewrote its internal workspace
    attribute to the active workspace;
  - adding an active-workspace tab to an inactive-workspace group succeeded and
    hid/moved the active tab under the inactive group, creating a group spanning
    workspaces;
  - creating a group on an inactive tab was rejected as `stale_tab_id`
    ("tab no longer exists") because window revalidation used `tabs.query({
    windowId })`, which omits inactive-workspace tabs, even though the tab
    existed.
- **Reproduction:** in a temp Zen 1.28b profile create WS1 and WS2 tabs plus a
  WS2 group; switch to WS1; send `set_pinned`, `move_tab`,
  `move_tab_to_new_window`, `create_tab_group` with a known WS2 scoped tab id,
  and `add_tabs_to_group` adding a WS1 tab to the WS2 group. Pre-fix inspect
  adapter `ok` responses and subsequent snapshots/internal workspace tabs.
- **Fix (M15):** Zen-specific active-workspace guards use
  `tabs.query({ windowId })` to verify a target tab is present in its window's
  active workspace before pin/move/move-to-new-window; group create window
  revalidation returns `command_failed` (not `stale_tab_id`) for an existing
  hidden tab; add-tabs-to-group rejects targets or existing group members
  outside the active workspace and rejects groups with no active members.
  Firefox/Chromium paths are unchanged. Safe inactive operations remain
  supported: activate (switches workspace), close, discard/wake, group metadata
  update, ungroup known tabs, and tracked-member group removal.
- **Regression tests:** `tests/integration/zen_workspace_smoke.py` (real Zen:
  guards fail `command_failed` without state change; active pin still works),
  `tests/integration/zen_adapter_mock_smoke.js` (deterministic verification no
  unsafe browser `tabs.group` call), existing Firefox/Zen native group smokes.
- **Status:** fixed — Milestone 15

### BUG-069 — `remove_tab_group` on an inactive Zen workspace group returned false success

- **Severity:** P2 — Functional/honest failure (Zen 1.28b)
- **Affected component:** `adapters/firefox/background.js`
  `collectGroupMemberTabs` / `handleRemoveTabGroup`
- **Description:** Group member discovery used `tabs.query({})`, which on Zen
  returns only active-workspace tabs. For a group in an inactive workspace,
  members were reported empty, so `handleRemoveTabGroup` answered
  `command_response ok:true` without ungrouping any tabs or removing the group.
  Core reconciliation would wait for the group to disappear and time out, but
  the adapter had already claimed success.
- **Reproduction:** temp Zen 1.28b profile; create a group containing WS2-A,
  switch to WS1, send `remove_tab_group` for the WS2 group's scoped ID. Pre-fix
  response was `ok:true` while the group and membership remained unchanged.
- **Fix (M15):** `collectGroupMemberTabs` now augments the active query with
  verified previously tracked Zen tab IDs via `tabs.get`, so removing an
  inactive group ungroups its known member tabs (verified real Zen operation).
  If group metadata still exists but no member tabs are accessible (for example
  an inactive group with unknown members after a browser restart), the adapter
  returns `command_failed` instead of false success; the existing Zen metadata
  lag path after a successful ungroup still acknowledges success.
- **Regression tests:** `tests/integration/zen_workspace_smoke.py` (real Zen:
  inactive group update and removal keep member tabs open; mock test asserts
  `tabs.ungroup` called with tracked hidden members). Existing gecko native
  group smokes confirm active group behavior unchanged.
- **Status:** fixed — Milestone 15

### BUG-070 — Adapter accepted browser move no-ops and clamped placements as success

- **Severity:** P1 — False success / stuck pending operations (Chromium 159, Firefox 162, Zen 1.28b)
- **Affected component:** `adapters/chromium/background.js` and
  `adapters/firefox/background.js` `handleCommand` `move_tab`
- **Description:** Both adapters called `tabs.move` and posted
  `command_response ok:true` without verifying the returned moved-tab record.
  Chromium returns a single Tab object for a single-tab move and can clamp an
  unpinned destination index before the pinned block (for example request
  index 0, return index 1). Gecko returns an array and returns `[]` for an
  invalid pinned ordering move without moving the tab or emitting events.
  Treating these results as success left core waiting for a move event/timeout
  or reporting success for a different index.
- **Reproduction:** real headless Chromium 159 with a pinned tab at index 0 and
  an unpinned tab: `move_tab` requesting index 0 returned `ok:true` pre-fix while
  the tab stayed at or clamped to index 1 and core waited 5 s. Real Firefox 162
  and Zen 1.28b pinned/unpinned ordering: invalid cross-pinned-block move
  returned `ok:true` with no movement/events pre-fix.
- **Fix (M16):** Added shared move-result validation in both adapters accepting
  either a single Tab object with numeric `id` or a non-empty array, and
  rejecting empty/null results, unexpected destination windows, and unexpected
  returned indices with `command_failed` instead of `ok:true`. Out-of-range
  indices that clamp to the adapter's computed destination maximum are accepted
  at the clamped index; impossible pinned-boundary placements fail honestly.
- **Regression tests:** `tests/integration/adapter_reliability_mock_smoke.js`
  (both adapters: empty/object/array/wrong-index/wrong-window move results),
  `tests/integration/chromium_move_reliability_smoke.py` (real Chromium clamped
  pinned-boundary rejection and out-of-range clamped success),
  `tests/integration/gecko_move_reliability_smoke.py` (real Firefox/Zen silent
  `[]` no-op rejected as `command_failed`).
- **Status:** fixed — Milestone 16

### BUG-071 — Cross-window pinned moves targeted an index after destination unpinned tabs

- **Severity:** P1 — Core/browser move mismatch (Firefox 162, Zen 1.28b; also affects Chromium semantics)
- **Affected component:** `core/move.blood` cross-window move destination index
  in `dispatch_move_tabs_existing_for_browser`, `confirm_move_overlay` fallback,
  and `advance_move_sequence` (including New Window follow-up tabs)
- **Description:** Cross-window moves always appended at the destination's full
  tab count (`dest_count`). For a pinned source tab moving into a destination
  that already has unpinned tabs (or only unpinned tabs), that index is after
  the unpinned block. Firefox/Zen require pinned tabs to stay in the front
  pinned block and silently reject such a move with `[]`; Chromium clamps
  unpinned moves differently and cross-window moves unpin, so the target index
  must still be valid in the destination pinned contract.
- **Reproduction:** mock/real state with pinned `tab-1` in window-1 and only
  unpinned tabs in window-2: pre-fix core sent `MoveTab index = 4` (full
  destination count) instead of index 0 (destination pinned count), producing
  the Gecko silent no-op now detected by BUG-070; bulk New Window follow-up
  pinned tabs similarly appended after an already-moved unpinned tab.
- **Fix (M16):** Added `move_append_index_for` to choose destination pinned
  count for pinned source tabs and destination tab count for unpinned source
  tabs, used by existing-window single/bulk/fallback paths and New Window
  sequence follow-up moves. Chromium's cross-window unpin behavior remains
  reflected by its events/snapshot; Gecko pinned moves preserve pin at the valid
  index.
- **Regression tests:** `tests/unit/move_operations_tests.blood`
  (pinned single move, existing pinned destination plus pinned/unpinned source,
  move-overlay source fallback, mixed pinned/unpinned bulk New Window sequence),
  `tests/integration/gecko_move_reliability_smoke.py` (real Firefox pinned
  cross-window move into destination pinned block).
- **Status:** fixed — Milestone 16

### BUG-072 — Queued events from a replaced adapter connection could precede the new connection's `browser_connected`

- **Severity:** P1 — Lifecycle/event ordering corruption on reconnect
- **Affected component:** `adapters/chromium/background.js` and
  `adapters/firefox/background.js` `withConnection`
- **Description:** `withConnection` resolved `activeConnection` only when the
  queued task executed. Browser events queued while a native port was being
  replaced could therefore execute after the replacement connection was
  installed, posting stale `tab_updated` (or other) frames to the new port
  before `sendConnected` posted `browser_connected` and before the fresh
  snapshot. Core could receive events from the old browser connection before
  the replacement's connection/snapshot baseline.
- **Reproduction:** deterministic Node VM probe with a slow native command
  holding the adapter queue, an `onUpdated` event queued behind it, forced port
  disconnect/reconnect, and resolution of the slow command: pre-fix the new port
  received `tab_updated` before `browser_connected` in both adapters; fixed
  builds receive only the new connection's `browser_connected` followed by
  events after reconnect.
- **Fix (M16):** `withConnection` now captures the observing connection before
  enqueueing and drops the task if `activeConnection` no longer matches when it
  runs. Queued `handleNativeMessage` already has the same stale-connection guard
  and post paths already verify the target connection, preserving ordering on a
  live connection and authoritative replacement snapshots.
- **Regression tests:** `tests/integration/adapter_reliability_mock_smoke.py` /
  `.js` (both adapters: stale queued event dropped across reconnect, first frame
  on replacement is `browser_connected`, later new-connection events still flow).
- **Status:** fixed — Milestone 16

### BUG-073 — Gecko new-window move silently unpinned a pinned tab without publishing updated state

- **Severity:** P2 — Stale core pin/window state after move (Firefox 162, Zen 1.28b)
- **Affected component:** `adapters/firefox/background.js` `move_tab_to_new_window`
- **Description:** `browser.windows.create({ tabId })` on Gecko 162/Zen 1.28b
  moves a pinned tab to the new window and silently clears its pinned flag,
  emitting `tab_moved`/focus/activation events but no `tab_pinned` or
  `tab_updated` pinned change. Core retained `pinned=true` and could show wrong
  pinned ordering/counts until a later snapshot; Zen also reported the moved
  tab at a mirror/window-sync-dependent index.
- **Reproduction:** real Firefox 162 and Zen 1.28b adapter harness: pin a tab,
  send `move_tab_to_new_window`; pre-fix response `ok:true`, events contained
  `tab_moved` without any pinned/tab update, and the next snapshot showed
  `pinned:false`. Raw `windows.create` probe confirmed Chromium instead emits
  `onUpdated pinned:false`, so the Chromium adapter did not need this
  compensation.
- **Fix (M16):** After successful Gecko `windows.create({tabId})`, the adapter
  reads `tabs.get` and posts a full `tab_updated` with refreshed state (pin,
  group, window/index) in addition to the command response. This lets core
  confirm the pending new-window operation from authoritative state while
  preserving Gecko/Zen browser semantics rather than inventing a pin-preservation
  operation.
- **Regression tests:** `tests/integration/adapter_reliability_mock_smoke.js`
  (Gecko adapter publishes refreshed unpinned/new-window tab record),
  `tests/integration/gecko_move_reliability_smoke.py firefox` and `zen` (real
  new-window silent unpin reconciled by `tab_updated`).
- **Status:** fixed — Milestone 16

### BUG-074 — Chromium adapter emitted invalid `tab_updated` with `index: -1` during grouped cross-window moves

- **Severity:** P2 — Protocol frame rejected by host/validator (Chromium 159)
- **Affected component:** `adapters/chromium/background.js` (also normalized in
  `adapters/firefox/background.js` for safety) `toProtocolTab`
- **Description:** During a grouped-tab cross-window move Chromium emits an
  intermediate `tabs.onUpdated` (`groupId` change) whose tab record still has
  the old `windowId` and transient `index: -1` (detached/no index yet). The
  adapter forwarded `index: -1` in `tab_updated`; protocol `Tab.index` is an
  optional `u64`, so `bloodytabs-host` rejected the frame as `invalid_message`
  (`expected u64`) and forwarded an error to the TUI, dropping the membership
  update until the snapshot. Chromium pinned/group transitions can also expose
  similar transient negative indices.
- **Reproduction:** real headless Chromium 159 adapter harness: create a native
  group, move a grouped tab into another window; pre-fix TUI received protocol
  error `field index: expected u64` from the host and host logged rejected
  browser protocol message. Fixed adapter sends `tab_updated` with `index:null`
  and `tab_moved` with the final valid index, with no protocol errors.
- **Fix (M16):** `toProtocolTab` normalizes numeric indices to `null` unless
  they are safe non-negative integers. `index:null` already means unknown/no
  index in protocol v1 and core's `TabUpdated` structural reconciliation handles
  it, so the interim update is valid and the final move/follow-up snapshot
  remains authoritative. Protocol schema unchanged.
- **Regression tests:** `tests/integration/adapter_reliability_mock_smoke.js`
  (both adapters normalize transient index `-1` to `null`),
  `tests/integration/chromium_move_reliability_smoke.py` (real Chromium grouped
  cross-window move produces no protocol error frames, valid frames, and
  ungrouped destination placement).
- **Status:** fixed — Milestone 16

### BUG-075 — Source-attributed snapshots accepted wrong-owner records and duplicate composite tab identities

- **Severity:** P1 — Cross-instance state corruption / identity corruption
- **Affected component:** `core/events.blood` `TabSnapshot` reconciliation
- **Description:** Two snapshot-validation gaps were confirmed. First, owner
  validation only ran for multi-browser targeted snapshots, so a
  source-attributed snapshot in a single-browser session could replace that
  browser's tabs with records whose `browser_id` belonged to another/unknown
  instance. Second, a source-attributed snapshot could contain duplicate
  `(browser_id, id)` records, violating unique composite tab identity and
  making lookup/selection ambiguous.
- **Reproduction:** deterministic Blood tests: connect `chr-a`, apply a valid
  `chr-a` snapshot, then apply a `chr-a`-sourced snapshot containing a
  `chr-b` tab (pre-fix accepted and replaced state) or two tabs with the same
  `chr-a` id (pre-fix accepted duplicates). Legacy untargeted fixture
  snapshots without a connection source retain their existing
  first-occurrence compatibility semantics.
- **Fix (M17):** Snapshot owner validation now runs whenever a connection
  source is known (including single-browser sessions), validating both tabs
  and groups. Source-attributed snapshots reject duplicate composite
  `(browser_id, id)` identities with `invalid_message` before mutating state.
- **Regression tests:** `tests/unit/reliability_adversarial_tests.blood`
  (`M17 single browser rejects snapshot records owned by another instance`,
  `M17 snapshot with duplicate composite tab identity is rejected`); existing
  `stable_id_index_tests.blood` legacy duplicate test remains passing.
- **Status:** fixed — Milestone 17

### BUG-076 — Frames from unknown, disconnected, or retired browser sources could mutate state

- **Severity:** P1 — Lifecycle/source isolation
- **Affected component:** `core/events.blood` `apply_envelope_inner`
- **Description:** Source validation was per-handler and incomplete. A frame
  arriving with a source id that was not a known browser instance (including a
  browser retired after the last instance disappeared, or an unknown source
  while another browser survived) could create tabs/groups or replace state
  through `tab_event_allowed`/`group_event_allowed`/single-browser snapshot
  paths. Likewise, events/snapshots from a browser known to be disconnected
  during its grace window could still mutate cached state before reconnect.
- **Reproduction:** deterministic Blood tests: retire the last browser, then
  apply `TabCreated`, `TabSnapshot`, and `TabGroupCreated` frames from the
  retired source (pre-fix recreated state); separately disconnect a browser
  and apply `TabCreated`/`TabUpdated`/`TabSnapshot` before `BrowserConnected`
  (pre-fix mutated cached tab title/state).
- **Fix (M17):** Central source guard in `apply_envelope_inner`: mutating
  events/snapshots require the named source to be a known and currently
  connected instance. `BrowserConnected` (new/reconnect), `Disconnected`,
  `Error`, and app-control/response frames retain their explicit handling.
  Invalid frames record `invalid_message` and return false without mutation.
- **Regression tests:** `tests/unit/reliability_adversarial_tests.blood`
  (`M17 events from retired or unknown browser sources are rejected`,
  `M17 disconnected source cannot mutate cached state before reconnect`);
  existing lifecycle/multi-browser tests remain passing.
- **Status:** fixed — Milestone 17

### BUG-077 — Replacement aliases and deferred reconciliation caches captured reused raw tab IDs

- **Severity:** P1 — Wrong-tab action/data loss on raw ID reuse
- **Affected component:** `core/events.blood` replacement aliases,
  `resolve_tab_alias_for`, deferred closure/discard ledgers, `TabCreated`
- **Description:** Replacement aliases (`old -> new`) were resolved without
  checking whether the requested raw ID was live again, and were not cleared
  when a new tab reused an old raw ID. A late close/update for the reused ID
  could resolve through the old alias to the replacement tab and close/mutate
  the wrong tab. Similarly, a deferred closure stored for an unknown raw ID
  survived a later `TabCreated` reusing that ID; a subsequent legitimate
  replacement of the new tab was treated as the old deferred closure and the
  new tab was closed instead of renamed.
- **Reproduction:** deterministic Blood tests: replace `a` -> `b`, create a
  new tab with raw id `a`, then close `a` (pre-fix closed `b`/left `a`);
  store a close event for unknown `ghost`, create a new tab `ghost`, then
  replace `ghost` -> `ghost-new` (pre-fix closed `ghost` instead of renaming).
- **Fix (M17):** `resolve_tab_alias_for` now treats a live tab ID as
  authoritative before following aliases; `TabCreated` clears deferred
  closure/discard entries and replacement aliases whose old id matches the
  newly created raw id; snapshots prune aliases whose old id is live. Stale
  deferred ledgers are also cleaned when a tab id becomes live.
- **Regression tests:** `tests/unit/reliability_adversarial_tests.blood`
  (`M17 replacement alias does not capture a live tab reusing the old id`,
  `M17 stale deferred closure does not close a reused id after create and
  replace`); existing reconciliation/restoration alias tests pass.
- **Status:** fixed — Milestone 17

### BUG-078 — Selection, marks, visual and overlay references could migrate to another browser when duplicate raw IDs appeared

- **Severity:** P1 — Wrong-tab selection/marks across browser instances
- **Affected component:** `core/state.blood` `refresh_rows` /
  selection-state normalization
- **Description:** Selection and mark references are stored as raw tab ids
  until an id becomes ambiguous across browser instances. If a user selected
  or marked a tab while only one browser had raw id `shared`, and a second
  browser instance later exposed the same raw id, the stored references
  remained raw `shared`. If the first browser's tab then disappeared, prune and
  action lookup resolved `shared` to the unrelated tab in the second browser,
  silently migrating selection/marks/visual/overlay state.
- **Reproduction:** deterministic Blood tests: connect `chr-a`, snapshot tab
  `shared`, select/mark it (and extend a visual range), connect `chr-b` with
  duplicate raw id `shared` (pre-fix `selected_id == "shared"` and
  `marked == ["shared"]`); remove `chr-a`'s tab (pre-fix the mark/selection
  could resolve to `chr-b`'s tab).
- **Fix (M17):** After `refresh_rows` computes `ambiguous_tab_ids`, normalize
  all live selection-state references to composite
  `browser_id|tab_id` form for ambiguous ids: selected/filter-return, marks,
  visual anchor/selection, move source/selection, confirm ids, pending
  selection refs, batch/sequence succeeded ids, group overlay target ids, and
  Domain Tree / Native Groups selected/return keys. Existing refs already
  scoped or unique remain unchanged.
- **Regression tests:** `tests/unit/reliability_adversarial_tests.blood`
  (`M17 selection and marks become browser-scoped when a duplicate raw id
  appears`, `M17 visual selection refs scope on ambiguity and ignore
  unrelated browser removal`); existing deterministic stable-id tests pass.
- **Status:** fixed — Milestone 17

### BUG-079 — Tab replacement did not remap open native group overlay targets

- **Severity:** P2 — Stale overlay target action failure after tab replacement
- **Affected component:** `core/events.blood` `remap_tab_references`
- **Description:** `TabReplaced` remapped marks, selection, pending operations,
  browser/group mutations and several overlay references but omitted
  `state.group_overlay.tab_ids`. Closing a tab for Chrome discard-ID
  replacement while the Native Groups Create/Add overlay was open left the
  overlay targeting the old dead raw id; confirming then failed with "tab no
  longer exists" instead of operating on the replacement tab.
- **Reproduction:** deterministic Blood test: open native group create overlay
  for marked tab `t1`, apply `TabReplaced t1 -> t1-new` (pre-fix overlay
  targets remained `["t1"]`), confirm overlay (pre-fix dispatch failed); fixed
  overlay targets `["t1-new"]` and dispatches `CreateTabGroup` for it.
- **Fix (M17):** `remap_tab_references` now remaps
  `state.group_overlay.tab_ids` using the same browser-aware selection-ref
  remapping as marks/visual/confirm ids.
- **Regression tests:** `tests/unit/reliability_adversarial_tests.blood`
  (`M17 tab replacement remaps open native group overlay targets`); existing
  Native Groups overlay tests pass.
- **Status:** fixed — Milestone 17

### BUG-080 — Native-host installers followed manifest symlinks and overwrote unrecognized files

- **Severity:** P0 — Security/filesystem safety (unexpected overwrite outside the intended manifest file)
- **Affected component:** `scripts/install-chromium-host.sh`,
  `scripts/install-firefox-host.sh`, `scripts/install-zen-host.sh`
- **Description:** The Linux native-host installers opened the target
  `com.bloodytabs.host.json` path with direct shell redirection and did not
  check for symlinks or existing unrelated manifest content. A symlink at the
  manifest path caused the target file outside the browser configuration
  directory to be overwritten; an unrelated regular file at that path was also
  replaced without confirmation. Writes were non-atomic and lacked safe
  uninstall/check behavior.
- **Reproduction:** On the pre-M18 `install-chromium-host.sh`, a temporary
  profile had `NativeMessagingHosts/com.bloodytabs.host.json` symlinked to a
  separate sentinel file. Running the installer with a fake executable host
  returned success, left the symlink in place, and replaced the sentinel with
  the generated manifest instead of refusing. Code inspection showed the same
  unconditional overwrite for a regular unrelated file.
- **Fix (M18):** Shared `scripts/lib/host-install-common.sh` safety helpers now
  refuse symlinks, directories, non-regular files, and files that are not a
  recognized BloodyTabs manifest for the target browser; validate absolute
  executable host paths; JSON-escape paths; write a temporary file in the same
  directory, set mode `0644`, and atomically rename; make reinstall/upgrade
  idempotent; and add `--help`, `--check`/`--status`, and `--uninstall` with
  ownership verification. Uninstall removes only a recognized manifest and
  preserves unrelated files, directories, binaries, extensions, and profiles.
- **Regression tests:** `tests/integration/release_tooling_smoke.py`
  (isolated temp-directory install, idempotent reinstall, upgrade, check,
  permission failure, unrelated-file refusal, symlink refusal for
  install/check/uninstall with outside-sentinel preservation, and safe
  uninstall for both Chromium and shared Firefox/Zen paths).
- **Status:** fixed — Milestone 18

### BUG-081 — Native-host diagnostics accepted malformed JSON manifests as valid

- **Severity:** P2 — Diagnostics/misleading validation state
- **Affected component:** `scripts/lib/host-install-common.sh` (shared
  manifest ownership/validation helper used by installer `--check`,
  `--uninstall`, and `scripts/check-installation.sh`)
- **Description:** The M18 shared manifest check recognized ownership by
  matching individual text markers (`name`, `type`, allowed extension/origin)
  and extracted the `path` line without requiring syntactically valid JSON. A
  truncated or malformed manifest containing those marker lines was reported
  as `ok` by `--check`, although a browser would reject the JSON manifest.
- **Reproduction:** Isolated temporary Chromium profile with a truncated
  `com.bloodytabs.host.json` containing the BloodyTabs name/type/path and an
  unterminated `allowed_origins` array: pre-fix
  `install-chromium-host.sh --check` returned exit `0` and printed `ok: ...`
  for the malformed manifest.
- **Fix (M18 Phase 2):** Added shared JSON loading/validation
  (`bt_load_manifest_json`) that parses UTF-8 JSON, requires the exact expected
  key set/types/values for the target browser, validates non-empty control-free
  path strings, and is used consistently for install ownership checks, check
  diagnostics, and uninstall verification. A dependency-free canonical
  manifest fallback is retained for environments without Python 3. Malformed
  JSON is now rejected with an explicit "not valid JSON or is not a recognized
  BloodyTabs" diagnostic and is not overwritten/removed as an unrelated file.
- **Regression tests:** `tests/integration/release_tooling_smoke.py` malformed
  manifest check/install/uninstall refusal assertions; real-browser
  `release_real_browser_smoke.py` exercises valid manifests, missing
  executable recovery, and ambiguous-manifest refusal across Chromium,
  Firefox, and Zen; manual reproduction confirms the malformed manifest now
  exits nonzero.
- **Status:** fixed — Milestone 18 Phase 2

### BUG-082 — Short-terminal modal shortcuts act without visible overlay or targets

- **Severity:** P1 — Functional (modal input acts on invisible/undisclosed targets and traps keys)
- **Affected component:** `ui/app.blood` (`draw`, help/move/close overlays),
  `ui/input.blood` (`handle_key_inner` form/overlay modal guards),
  `ui/native_groups_view.blood` (`draw_native_group_overlay` AddPicker/form
  layouts), `core/state.blood` (shared terminal-row/viewport helpers),
  `core/move.blood` (`move_overlay_layout`, selection visibility/confirm/nav),
  `core/native_groups_overlay.blood` (`native_group_add_picker_layout`, target/
  form visibility/confirm/nav), `core/operations.blood`
  (`close_confirmation_content_rows`/visible guard)
- **Description:** Modal draw is gated on `total_rows >= 5ui16`, and target rows
  can collapse to zero at small content heights while modal key handling stays
  active. The move picker layout computes target rows only when
  `content_rows > 3`; the Native Groups add picker renders its target list only
  when `content_rows > 4` but still renders its footer and accepts Enter. Help
  mode can also be entered below the overlay draw threshold, leaving input
  trapped with no visible help or footer.
- **Reproduction (mock PTY):** Launch `./bloodytabs --mock` at 80×5, press `m`,
  then `Enter`: the picker shows only its heading/source/divider (no
  destination) yet the selected tab moves from `WINDOW 1` to `WINDOW 2`. At
  80×4, `m` followed by `Enter` moves the tab with no overlay drawn at all; `?`
  followed by `j`/Home leaves the screen unchanged and navigation keys are
  ignored with no visible help state. At 90×6 Native Groups, create a group,
  open the add picker for another tab, resize to 6 rows, and press `Enter`: the
  overlay shows no target group row yet the tab is added to the hidden selected
  group.
- **Expected behavior:** Modal confirmation must not execute unless the overlay
  and selected target are visibly rendered; hidden overlays must not capture
  keys. Short terminals should show an explicit compact/blocked state or refuse
  modal entry with feedback.
- **Impact:** Unintended tab move/add-group to an undisclosed destination, or a
  trapped keyboard state on short terminal panes. No crash or data loss, but
  live browser state can change without visible confirmation.
- **Fix (M19 Phase 2):** Added shared `effective_terminal_rows`,
  `picker_scroll_start` and `picker_index_visible` helpers used by draw,
  navigation, and confirmation. MovePicker and Native Groups AddPicker layouts
  now keep one selected target row visible in compact short-terminal modes
  (scroll viewport follows the selection), reject navigation when no target row
  can be shown, and reject Enter confirmation when the selected target is not
  visible; rejected confirmation keeps the overlay open with an explicit error
  without retargeting or dispatching. Help is always rendered while active and
  shows a compact close legend at tiny heights while preserving ?/Esc/q exits
  and modal input isolation. Close confirmation and Native Group form overlays
  render a visible too-short fallback, reject clipped confirmation, and ignore
  hidden title/color input; Esc and Ctrl-C remain reachable. Modal draw/input
  share height/visibility predicates and no new mutable viewport state is
  stored; normal heights keep existing layouts and behavior.
- **Regression tests:** `tests/unit/move_picker_tests.blood` (short-terminal
  visibility/navigation/boundaries, invisible confirm rejection, normal/short
  rescaling, empty target list, exact confirmed destination identity);
  `tests/unit/native_groups_view_tests.blood` (AddPicker short navigation and
  resize, invisible confirm rejection/identity, empty targets, clipped form
  rejection/input consumption for Create/Rename/Color/RemoveConfirm);
  `tests/unit/app_tests.blood` (help visibility/isolation/recovery and resize,
  clipped close confirmation rejection/cancel/dispatch); and
  `tests/integration/tui_short_terminal_modal_pty_smoke.py` (real PTY at
  80×5/80×4/80×2/90×6 with live resize, move/add confirmation, invisible
  rejection, help recovery, and clipped form rejection).
- **Status:** fixed — M19 Phase 2

## Known limitations observed in code and tests

These are not confirmed defects; they are honest current limitations recorded
for follow-up planning.

- Configurable keybindings and a command palette are not implemented.
- Platform/window-manager focus switching is not implemented; only Chromium
  browser-level window focus is requested.
- Chromium does not expose reliable per-tab/per-window memory or CPU metrics
  through the extension APIs; those tab columns remain unavailable (`—`) rather
  than estimated. Milestone 7 adds real browser/process-tree metrics on Linux
  through the native host resource dashboard (`r`).
- Native host installation automation targets Linux (Chromium profile manifest
  plus shared Firefox/Zen `~/.mozilla` manifest); macOS/Windows installers are
  not implemented.
- Milestone 12 native groups implement protocol contracts (Phase 1),
  core/mock behavior (Phase 2), real Chromium/Firefox/Zen adapter
  permissions/runtime capability detection/snapshots/events/commands (Phase 3,
  verified on Chromium 159, Firefox 162 and Zen 1.28b), and the separate Native
  Groups TUI view (Phase 4, verified with unit/mock/bridge and real browser PTY
  tests). Zen default window-sync workspace mirroring can expose mirrored
  group/tab state with the same raw group ID in multiple windows, which the
  browser-scoped v1 group identity cannot represent distinctly; the TUI marks
  and blocks unsafe operations explicitly, and BUG-056 remains open/experimental.
  Native Groups UI state/folds/selection are not persisted across restarts, and
  no configurable keybindings or generic command palette are implemented.
- Zen Browser 1.28b basic adapter path is verified, but default window-sync/
  workspace behavior is experimental (BUG-056); Firefox/Zen permanent unsigned
  installation is not supported in release Firefox.
- Browser disconnect grace defaults to 30 seconds and is tick-driven (~200 ms
  UI poll cadence); retirement therefore occurs at the first lifecycle tick at
  or after the deadline. Grace and bridge limits are configurable only through
  environment variables (no in-app settings UI).
- Bridge resource limits default to 16 live connections and 2 MiB queued bytes
  per connection; same-UID local peers are still trusted to some degree within
  those bounds, and large valid frames remain bounded by the existing 16 MiB
  protocol frame limit.
- Resource metrics are collected per browser instance (native host parent
  process tree) and the dashboard displays the selected/current instance rather
  than a combined all-browser total. No cross-browser aggregate is inferred.
- Domain Tree registrable-domain grouping uses a curated built-in multi-label
  public/private suffix table rather than a full Public Suffix List dependency;
  uncommon multi-label suffixes may use deterministic last-two-label fallback,
  and IDNA hosts display in canonical ASCII form. See `docs/DOMAIN_TREE.md`.
- Legacy untargeted snapshot fixtures without a connection source retain
  first-occurrence duplicate raw-ID compatibility; source-attributed browser
  frames enforce known/connected source ownership and unique composite tab
  identity (M17).
- Firefox/Zen temporary-addon reload through Gecko `AddonManager.reload()`
  re-registers the temporary extension and produces a new browser-session
  `browser_id`/fresh instance; normal same-session native-host/background-port
  reconnect retains the ID, and real browser restart rotates it as designed.
  See `docs/M17_END_TO_END_RELIABILITY_AUDIT.md`.

## Audit inventory — potential issues requiring reproduction

Previously listed BUG-024, BUG-025 and BUG-026 were reproduced with controlled
deterministic event ordering and fixed in Milestone 6.3; full entries are above.
No uninvestigated potential bug remains from that inventory. Remaining edge
limitations are noted inside the fixed entries and Known limitations (New Window
concurrent unrelated-new-window correlation, unknown pre-replacement
`tab_updated`, legacy restore metadata fallback, tab-group vs window shape in
Chromium `sessions`, and legitimate browser-specific move pinning differences:
Chromium unpins cross-window moved tabs while Gecko preserves pin only at valid
pinned-block indices and Zen window-sync may mirror moves).

## Audit inventory — missing product features / gaps (not bugs)

- Bulk move/reorder and direct visual operators (`x`/`p`/`s`/`m`/`u`/`J`/`K`)
  were completed in Milestone 6.4 (task track Milestone 7); see BUG-028.
- No command palette, configurable keybindings, persisted settings, or direct
  focus-window keybinding (the protocol `focus_window` command is implemented
  in adapters but unused by the TUI because Enter activates+focuses the tab's
  window already).
- No configurable search syntax for quoted multi-word literals or negation.
- macOS/Windows native-host installers are not implemented (Linux/Chromium
  installer only).
- Undo restores Chromium's most recently closed `sessions` entry, which may be
  a closed window or a window-shaped tab-group entry rather than a single tab.
  The UI now reports restored window with tab count when Chromium returns a
  window shape; Chromium does not expose a reliable separate tab-group kind in
  tested version 159.
- Mock fixture intentionally does not simulate Chromium's discarded-tab ID
  replacement or all window/focus side effects; `TabReplaced` is tested via
  explicit protocol events and real Chromium.

## Audit inventory — intentional limitations / optional improvements

- **Intentional:** Chromium does not expose reliable per-tab/per-window
  memory/CPU through extension APIs, so tab columns stay unavailable rather
  than estimated; Linux browser process-tree metrics are collected separately
  by the native host and shown in the resource dashboard (BUG-005); OS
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
