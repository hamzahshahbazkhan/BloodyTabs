# M16 — Cross-Browser Adapter Reliability and Lifecycle Audit

**Milestone:** M16 correctness audit and fixes
**Status:** Complete — confirmed defects fixed; legacy limitations preserved
**Baseline:** M15 `8ecb43310c6c2430833c75fc09f581e5b4fec73c` (fixes `8d0e04fc8d6e1d6268252ceee10db6a3ea57b449`)
**Date:** 2026-12-30
**Repository:** `/home/friday/Projects/BloodyTabs`

Evidence labels used in this report:

- **[Verified experimentally]** — observed on an installed browser with isolated temporary profiles/extensions/HOME directories.
- **[Observed version-specific]** — observed on the recorded build; other builds may change.
- **[Inferred from current implementation]** — consequence of audited BloodyTabs code/tests, not independently reproduced in a browser.
- **[Unverified / requires further research]** — not established by this audit.

All browser experiments used temporary profiles, temporary `HOME` directories,
temporary unpacked extension installs and local test pages under
`/tmp/opencode/m16`; no personal profile or user file was touched. Production
changes are limited to the two adapters and `core/move.blood`; protocol v1 is
unchanged. `BUGS.md`, browser docs, testing docs and this report document the
findings. Pre-existing untracked `.gitattributes` and lowercase `bugs.md` were
not modified or staged.

## 1. Executive summary

M16 started from the accepted M15 baseline (BUG-066..069 fixed; BUG-065 open;
BUG-056/BUG-057 preserved; protocol v1 unchanged) and audited adapter, core,
transport and protocol lifecycle/event ordering across Chromium 159, Firefox
162 and Zen 1.28b.

**Five production correctness defects were confirmed and fixed** (BUG-070..074):

1. **BUG-070:** Both adapters accepted browser `tabs.move` no-ops/clamped
   placements as `ok:true`. Chromium returns a single `Tab` object and can clamp
   an impossible pinned-boundary index; Gecko returns an array and returns `[]`
   without moving for an invalid pinned ordering. Both now validate the move
   result and report empty/rejected/mismatched placements as `command_failed`.
2. **BUG-071:** Core cross-window moves always appended at the destination's
   full tab count, placing pinned tabs after destination unpinned tabs.
   Firefox/Zen silently reject that ordering (now caught by BUG-070) and pinned
   state/order was wrong. Core now targets the destination pinned count for
   pinned source tabs and the full destination count for unpinned source tabs,
   including single, bulk, move-overlay fallback and New Window follow-up moves.
3. **BUG-072:** Adapter `withConnection` resolved `activeConnection` only when a
   queued task executed. Queued events from a replaced native port could post
   to the replacement connection before `browser_connected`/fresh snapshot.
   Events now capture the observing connection and are dropped if that
   connection was replaced.
4. **BUG-073:** Gecko `windows.create({tabId})` moves a pinned tab to a new
   window and silently unpins it without a pinned-change/update event (verified
   Firefox 162 and Zen 1.28b). The shared Gecko adapter now reads `tabs.get`
   after success and publishes a refreshed `tab_updated`.
5. **BUG-074:** Chromium emits a transitional `onUpdated` with `index: -1` while
   a grouped tab is being detached for a cross-window move. The Chromium adapter
   forwarded `index: -1` in `tab_updated`; the host/protocol validator rejected
   the frame (`expected u64`). Negative/non-safe indices now map to protocol
   `index: null` (known "no index yet"), which core already reconciles.

No protocol schema change, no new dependency, no cross-browser transfer or
copy feature, no Zen workspace ID/navigation, no undocumented Zen API use, and
no UI change was added. Legitimate browser differences are preserved: Chromium
unpins a cross-window moved pinned tab and reports it through events; Gecko
preserves pin only at a valid pinned-block index; Zen window-sync mirroring
remains BUG-056. BUG-065 remains open; BUG-057 remains a documented limitation.

## 2. Scope and requirements

In scope:

- Build a Chromium 159 / Firefox 162 / Zen 1.28b semantics matrix for adapter
  and core behavior relevant to lifecycle, event ordering, move/reorder,
  pin/discard, restore, groups, capability/permission detection and
  transport/native-host boundaries.
- Audit adapter event queue/connection lifecycle, core snapshot/event/pending
  reconciliation, transport source attribution, and native-group/restore
  interaction.
- Fix only experimentally or deterministically confirmed correctness defects
  without forcing cross-browser APIs to behave identically.
- Add deterministic and real-browser regression coverage for every fix.
- Update docs/`BUGS.md` and record honest evidence, limitations, non-goals and
  performance impact.

Out of scope (preserved from M13–M15 and the M16 brief):

- Cross-browser tab transfer/copy, Zen workspace ID/navigation/internals,
  speculative compatibility frameworks, browser API dependencies, UI changes,
  protocol v1 changes without necessity.
- Closing BUG-056, BUG-057 or BUG-065 without new evidence/upstream support.
- Resolving unrelated legacy limitations recorded in `BUGS.md`.

## 3. Exact versions and environment

**[Verified experimentally unless noted]**

| Component | Version / identity |
| --- | --- |
| Chromium | `159.0.8154.112` (Linux x86-64, headless, temporary profile) |
| Firefox | Mozilla Firefox `162.0.2`, build ID `20261221130345` (Linux x86-64, headless) |
| Zen Browser | `1.28b`, Gecko `162.0.2`, build ID `20261222114315` (Linux x86-64, headless; default window sync) |
| Native host | repository `bloodytabs-host` built from M16 tree |
| Adapters | `adapters/chromium` `0.5.0`; shared `adapters/firefox` `0.2.0` |
| OS | Arch Linux x86-64 |
| Test transport | real native messaging manifest in temporary profile/`HOME`, fake TUI Unix socket or real `bloodytabs` PTY |

All browser sessions used temporary profiles and temporary extension
manifests; raw probe results and temporary experiment scripts lived under
`/tmp/opencode/m16` and were not committed. Real browser integration tests use
the committed harnesses under `tests/integration/`.

## 4. Experimental methods

1. **Raw API probes:** temporary probe extension + Marionette/CDP captured
   `tabs`/`windows`/`tabGroups` return values and event ordering on real
   Chromium 159, Firefox 162 and Zen 1.28b (pin/unpin event order, move return
   shapes, pinned-boundary clamping/no-op, cross-window moves, new-window pinned
   move, grouped-tab cross-window move, restore/discard/wake).
2. **Real adapter harnesses:** real repository adapter + real `bloodytabs-host`
   against a fake TUI Unix socket, capturing exact protocol frames, command
   responses, event order and snapshots on Chromium, Firefox and Zen.
3. **Deterministic adapter mock:** Node VM with mocked WebExtension APIs
   (`tests/integration/adapter_reliability_mock_smoke.js`) reproducing stale
   queued events across connection replacement, move-result shapes,
   negative-index normalization and Gecko silent-unpin reconciliation for both
   adapters. Zen-specific mock behavior remains covered by
   `tests/integration/zen_adapter_mock_smoke.js`.
4. **Core deterministic tests:** Blood unit tests for pinned cross-window
   indices, existing-window single/bulk/fallback and New Window mixed
   pin/unpin sequences, plus existing move failure/selection tests.
5. **Real integration smokes:** existing Chromium/Firefox/Zen adapter, native
   group, workspace, stabilization, timestamp, metrics and PTY suites plus new
   real `chromium_move_reliability_smoke.py` and
   `gecko_move_reliability_smoke.py`.

## 5. Cross-browser semantics matrix

| Behavior | Chromium 159 | Firefox 162 | Zen 1.28b | BloodyTabs handling |
| --- | --- | --- | --- | --- |
| `tabs.move` single-tab success result | single `Tab` object | array of Tab objects | array of Tab objects | Adapter accepts a single object with numeric `id` or a non-empty array |
| Invalid pinned ordering move result | clamps unpinned index to after pinned block and returns object at clamped index | returns `[]`, no movement/events | returns `[]` for unpinned-before-pinned; mirror/offset interaction with window sync | Adapter validates returned window/index; impossible placement is `command_failed` |
| Pinned/unpinned pin event order | `onUpdated pinned` then `onMoved` (when reorder) | `onMoved` then `onUpdated pinned` | `onMoved` then `onUpdated pinned` | Adapter forwards both; core reconciles authoritative state/order |
| Cross-window pinned move | succeeds, **unpins** moved tab; emits `onUpdated pinned:false` then detach/attach/activate | preserves pin only at valid destination pinned index; invalid index is silent no-op | follows Gecko plus window-sync mirror semantics (BUG-056) | Core targets destination pinned count for pinned sources; adapter reports actual result/events; browser-native pin differences preserved |
| `windows.create({tabId})` for pinned tab | succeeds and unpins; onUpdated pinned false + detach/attach/activate observed | succeeds, silently unpins without pinned/update event | succeeds, silently unpins without pinned/update event; mirror/index differs | Gecko adapter re-reads tab and posts refreshed `tab_updated` (BUG-073); Chromium events already report unpin |
| Transient `index: -1` during detach/group update | observed in `onUpdated` for grouped cross-window move with old windowId | not observed in tested grouped move (detach/attach then updated at final index) | not observed in tested grouped move | Both adapters normalize negative/non-safe indices to `index: null` (BUG-074) |
| `tabs.update({pinned})` | supported; moves pinned tab to front, emits reorder event | supported; moves pinned tab to front | supported (with Zen index offset/mirror behavior) | Adapter uses portable `tabs.update`; core handles pinned/moved events |
| Discard / wake | `tabs.discard`; replacement ID via `tab_replaced`; wake activates/loads | `tabs.discard`; verifies `discarded`; wake activates/focuses/reloads if still discarded | same Gecko path; verified discard/wake | Existing v1 events/pending confirmations preserved |
| Closed tab restore | `sessions` tab/window shape; ID replacement handled | response with `restored.kind/tab_ids`; response precedes `tab_created` (verified) | same shared Gecko path; workspace caveats BUG-065 | Core accepts response + event/snapshot reconciliation; no M16 change |
| Native group metadata/membership | `tabGroups` API; 10 flags; event ordering membership before create; group remove ungroups | shared Gecko API; create before membership, intermediate updates | same plus window-sync duplicate raw IDs across windows (BUG-056) | Existing M12–M15 handling preserved; no M16 change |
| Connections/reconnect/background identity | `storage.session` browser ID; native port reconnect | `storage.session` browser ID | `storage.session` browser ID + tracked tab IDs (M15) | M16 fixes stale-connection event capture; host/TUI source attribution unchanged |
| Capabilities/permissions | runtime `permissions.contains` + API shape | same; optional `tabGroups`; Gecko `background.scripts` | same shared manifest family detection | Existing capability gating preserved; no new capability/protocol field |

## 6. Adapter lifecycle and event-ordering audit

**[Verified experimentally + deterministic mock]**

- **Connection replacement ordering:** `withConnection` previously captured
  `activeConnection` only inside the queued closure. A slow command held the
  global output queue while an event was queued; after forced native-port
  disconnect and reconnect, the old event task ran with the new
  `activeConnection` and posted `tab_updated` to port 2 before port 2's
  `browser_connected` and before the host-driven fresh snapshot. Fixed by
  capturing `const conn = activeConnection` at listener time and dropping the
  task if `activeConnection !== conn` at execution time. `handleNativeMessage`
  already had an equivalent stale-connection guard; post paths also verify the
  target connection.
- **Same-connection ordering:** tasks on one live connection still execute
  sequentially through the adapter output queue; `browser_connected` is queued
  before any listener event on that connection, and `sendSnapshot` remains the
  authoritative replacement state after reconnect.
- **Rapid replacement / service-worker suspend:** existing connect/reconnect
  alarm/timer paths are unchanged; stale queued events are now inert instead of
  leaking to a replacement port. M15 Zen tracking/browser-ID behavior remains
  intact (`zen_adapter_mock_smoke.py` and `zen_workspace_smoke.py` pass).
- **Lifecycle audit outcome:** no additional confirmed defect found in adapter
  reconnect/suspend or transport/native-host source attribution beyond
  BUG-072; existing M13/M14 bugs remain covered by existing tests.

## 7. Move command validation audit

**[Verified experimentally on all three browsers + deterministic mock]**

Observed return shapes (single-tab move):

- Chromium 159: single `Tab` object (`{id, windowId, index, pinned, ...}`).
- Firefox 162 and Zen 1.28b: array (`[{id, windowId, index, pinned, ...}]`);
  invalid pinned ordering returns `[]` with no movement/events.
- Chromium clamped pinned boundary: request index 0 for an unpinned tab with a
  pinned tab at index 0 returned an object at index 1 (no false placement at 0).
- Firefox/Zen raw move with pinned cross-window invalid ordering returned `[]`
  and preserved source state; valid pinned destination index 0 returned array
  with `windowId/index` at destination.

Implemented validation in both adapters (`movedTabsFromResult`,
`validateMoveResult`, called from `move_tab` handleCommand):

- Accepts a single object only when it has a numeric `id`, or a non-empty array
  (elements with numeric `windowId`/`index` are checked).
- Rejects empty/null results with `command_failed` ("browser did not move tab").
- Rejects returned `windowId` different from the parsed destination window.
- Rejects returned `index` different from the adapter's clamped requested index
  with a message showing actual vs expected index.
- Out-of-range payload indices clamped to the adapter's legal destination
  maximum are accepted when the browser returns that clamped index (covered by
  real Chromium test); impossible pinned-boundary requests fail honestly.

Adapter request validation and clamped-index calculation remain protocol-v1
compatible; no new fields/error codes were added (`command_failed` is existing).

## 8. Pinned cross-window destination index audit (core)

**[Inferred from implementation + deterministic core tests + real Gecko check]**

Before M16, cross-window moves used `dest_count = count_tabs_in_window_for(...)`
in three paths:

1. `dispatch_move_tabs_existing_for_browser` single-tab path (and `dispatch_move`)
2. `advance_move_sequence` follow-up tabs into the destination window, including
   subsequent tabs of a New Window sequence
3. `confirm_move_overlay` source-fallback path when selected IDs disappeared

For a pinned source tab entering a window with unpinned tabs, appending at
`dest_count` places it after unpinned tabs. Firefox/Zen require the pinned block
to stay contiguous at the front and silently return `[]` for invalid pinned
order (BUG-070 would now catch that as failure, but the operation would still
fail); core had no way to successfully move a pinned tab into such a window.

Fix: `move_append_index_for(state, browser_id, tab_id, window_id)`:

- If the source tab is pinned (`pinned == .Some(true)`), target
  `count_pinned_tabs_in_window_for(...)` (insert after existing destination
  pinned tabs, before destination unpinned tabs).
- Otherwise target `count_tabs_in_window_for(...)` (append after all destination
  tabs).

Used in all three paths above. Core tests verify:

- pinned `tab-1` (window-1) to window-2 with no pinned tabs -> index 0 and
  pinned state preserved after mock confirmation;
- with one pinned destination tab added, pinned source goes to index 1; unpinned
  source still appends at destination full count;
- mixed pinned/unpinned bulk New Window: first unpinned creates the new window,
  subsequent pinned tab targets index 0 before already-moved unpinned tab;
- move-overlay source fallback for pinned source uses the pinned destination
  block.

Existing move failure/partial failure tests remain green: failed tabs keep marks
and selection, total failure preserves selection, and successful tabs are
removed from selection.

## 9. New-window move and silent-unpin audit

**[Verified experimentally on Chromium 159, Firefox 162, Zen 1.28b]**

- **Chromium:** `windows.create({tabId})` on a pinned tab moves it to the new
  window, emits `onUpdated pinned:false` for the old window/index `-1`, then
  `onDetached`/`onAttached`/`onActivated`; snapshot shows unpinned at index 0.
  The adapter forwards the pinned update/attach events, so core reconciles the
  new state without a special adapter hook.
- **Firefox 162:** raw/new-window adapter probe: before move pinned `true`
  at index 0; after `move_tab_to_new_window`, response `ok:true`, events
  included `tab_moved`/focus/activation but **no pinned/update event**, while
  `tabs.get`/snapshot showed `pinned:false` at the new window/index 0. Without a
  fix core would keep stale `pinned:true` (wrong pinned counts/order/destination
  calculations) until a later snapshot.
- **Zen 1.28b:** same silent unpin was observed; Zen reported moved tab at
  window-sync-dependent index (e.g. index 2 in a synced new window) while the
  browser record was unpinned. The shared Gecko fix publishes actual refreshed
  state (`tab_updated` from `tabs.get`), not an invented index/pin.

Fix: after successful `browserApi.windows.create({tabId})` in the Gecko
adapter, read `browserApi.tabs.get(resolved.localId)`, post the command
response, then post a full `tab_updated` when the refreshed tab has a valid
id/windowId. The update flows through normal core structural reconciliation and
can confirm the pending New Window operation from authoritative browser state;
it also reconciles pin/group/window/index together. If `tabs.get` fails, the
response still succeeds and existing snapshots/events remain authoritative.

## 10. Transient negative-index / protocol frame integrity audit

**[Verified experimentally on Chromium 159; deterministic mock on both adapters]**

Raw Chromium grouped cross-window move events showed:

1. `onUpdated change:{groupId:-1}` with old `windowId` and `tab.index == -1`
2. `onDetached`, then `onActivated`, then `onAttached` at destination index 0
3. no later groupId update; snapshot eventually shows ungrouped destination tab.

Adapter pre-fix forwarded the first update as `tab_updated` with `"index":-1`.
The host decoded protocol `Tab.index` as optional `u64`, rejected the frame
with `invalid_message: field index: expected u64`, logged
`bloodytabs-host: rejected browser protocol message`, and sent an error to TUI
and browser; the group membership update was dropped until a later snapshot.
This is distinct from ignored invalid tab IDs (`tabId:-1`) already documented
in Zen.

Fix: `toProtocolTab` in both adapters maps numeric `index` only when it is a
safe non-negative integer, otherwise emits `null`. Protocol v1 already treats
`index` as optional (null = unknown), and core's `TabUpdated` structural path
handles old-index -> null by compacting old-window peers until the final
`tab_moved`/snapshot. Real Chromium regression confirms no protocol error
frames and correct destination/group reconciliation after the fix.

## 11. Core snapshot/event/operation reconciliation audit

Audited `core/events.blood`, `core/operations.blood`, `core/move.blood`,
`core/state.blood`, `core/selection.blood`, `core/native_groups*.blood`,
`core/lifecycle.blood` and relevant tests.

- **Snapshots/source attribution:** targeted snapshots still replace only their
  owning browser, reject wrong-owner tabs/groups, preserve unchanged snapshot
  alignment fast path, infer discarded-ID replacements, and reconcile pending
  new-window/restore operations. No M16 change required beyond core pinned
  destination index.
- **Event ordering:** `TabUpdated` structural updates, `TabMoved` peer shifting,
  `TabPinned`/`TabDiscarded`, deferred events and discarded-ID aliases already
  handle response-before-event and event-before-response flows. `index: null`
  is explicitly reconciled and tested (no new schema).
- **Move pending confirmation:** move pending requires matching destination
  window AND index; an adapter `command_failed` for clamped/no-op placement now
  fails the pending operation honestly instead of waiting for a 5 s timeout or
  reporting a false move. Failed moves preserve marks/selection as covered by
  existing tests.
- **New Window confirmations:** Gecko refreshed `tab_updated` and normal
  `tab_moved`/touch snapshot events can confirm new-window placement through
  authoritative state; Windows other than the created window still do not
  falsely match (`New Window concurrent unrelated-new-window correlation`
  legacy limitation remains documented).
- **Native groups/Zen:** M15 trace-based inactive workspace guards, snapshot
  union and group removal rules remain intact; M16 negative-index normalization
  prevents invalid protocol frames during Chromium group cross-window moves but
  does not alter group identity/ambiguity/tombstone behavior.
- **Lifecycle:** disconnect grace, retirement, reconnect recovery and duplicate
  source handling unchanged; M16 stale-connection event drop composes with
  existing source-aware host/TUI lifecycle tests.

## 12. Transport, native-host and capability audit

Audited `docs/PROTOCOL.md`, `transport/chromium_client.blood`,
`transport/native_host.blood`, native host smoke tests, protocol compatibility
smoke, bridge lifecycle/limits tests and adapter capability detection.

- **Host/protocol validation:** strict decoder correctly rejected the pre-fix
  Chromium `index:-1` frame; host sent error to both browser and TUI without
  crashing, and continued bridging. Post-fix adapter emits valid frames; no
  protocol validation weakening was applied.
- **Native-host caching/ordering:** host caches `browser_connected` and
  capability frames and forwards validated wire bodies; stale adapter
  connection events are now dropped before reaching host/TUI, and fresh
  connection `browser_connected`/snapshot order is preserved.
- **Connection limits/queued bytes:** existing M13/M14 resource bounds,
  slow-peer isolation and replaced-socket protections unchanged; integration
  smokes pass.
- **Capability/permission detection:** both adapters continue runtime detection
  (`permissions.contains` + API shape) for native groups and report all 10
  flags true in verified permissioned browsers; no M16 capability changes.
  Verified Firefox/Zen/Chromium native group permission/no-permission smokes
  pass.
- **Transport/core source attribution:** multi-browser worker and lifecycle
  smokes pass; no additional transport lifecycle defect confirmed in M16.

## 13. Restore, discard, group and related lifecycle findings

**[Verified experimentally unless noted]**

- **Closed-tab restore (Firefox 162 / shared Zen path):** real adapter probe
  captured `command_response ok:true` with `restored.kind:"tab"` and a new scoped
  tab ID, followed by `tab_created`, `window_focused`, `tab_activated`,
  intermediate `tab_updated` (initially `about:blank`, then final URL/title);
  later snapshot contained the same restored ID. This is documented legitimate
  ordering handled by core restore confirmation, not an M16 defect.
- **Restore metadata shape:** Chromium tab/window shapes and Gecko tab/window
  metadata remain supported per existing docs; no schema change.
- **Discard/wake (Firefox/Zen):** real probes verified `tab_discarded:true`
  followed by wake `tab_discarded:false`, activation/focus and several
  `tab_updated` frames with final snapshot matching; Chromium replacement-ID
  discard/wake path remains covered by stabilization/external-discard tests.
- **Native groups cross-window move (Chromium 159 / Firefox 162 / Zen 1.28b):**
  raw probes show Chromium ungroups moved tab (`groupId:-1` + transitional
  update), Firefox detach/attach then updated, Zen follows its window-sync
  behavior; adapter/core now produces valid frames and reconciles membership
  for Chromium (BUG-074). Zen duplicate raw group identity across synced
  windows remains BUG-056.
- **Zen session/workspace path:** M15 snapshot retention, inactive guards,
  restart browser-ID rotation and inactive group handling verified again by
  `zen_workspace_smoke.py`; BUG-065 remains open because active-workspace query
  still cannot enumerate never-observed inactive tabs.

## 14. Confirmed defects

1. **BUG-070 (P1, fixed):** Adapters accepted browser `tabs.move` no-op/clamped
   placements as success. Real Chromium clamped pinned-boundary object and real
   Firefox/Zen empty-array silent no-op reproduced; deterministic mock covers
   both result shapes, empty/null, wrong window/index and valid object/array.
2. **BUG-071 (P1, fixed):** Core cross-window pinned moves appended at full
   destination tab count, after unpinned tabs. Real Firefox pinned move into
   destination pinned block and core unit tests verify corrected indices across
   single/bulk/fallback/New Window paths.
3. **BUG-072 (P1, fixed):** Stale queued events from replaced adapter
   connections were posted to the replacement connection before
   `browser_connected`/fresh snapshot. Deterministic Node VM probe reproduced on
   both adapters pre-fix; mock test verifies drop and ordering post-fix.
4. **BUG-073 (P2, fixed):** Gecko `windows.create({tabId})` silently unpinned a
   pinned tab without event; core retained stale pinned state. Real Firefox 162
   and Zen 1.28b harnesses reproduce pre-fix silent state change; mock/real tests
   verify refreshed `tab_updated`.
5. **BUG-074 (P2, fixed):** Chromium adapter emitted protocol-invalid
   `tab_updated` with `index:-1` during grouped cross-window move; host rejected
   frame and emitted protocol error. Real Chromium 159 reproduction; mock and
   real Chromium tests verify normalization to `null` and valid final state.

No other defect was confirmed in M16. Existing BUG-056, BUG-057, BUG-065 and
other legacy limitations remain as previously classified.

## 15. Fixes implemented

Files changed:

- `adapters/chromium/background.js`:
  - `withConnection` captures observing connection and drops stale tasks.
  - `toProtocolTab` normalizes non-negative safe integer `index` else `null`.
  - `movedTabsFromResult` / `validateMoveResult` validate single-object or
    array move results, destination window and expected/clamped index; `move_tab`
    returns `command_failed` on no-op/mismatched result.
- `adapters/firefox/background.js`:
  - Same connection capture/drop and index normalization.
  - Same move-result validation for Gecko arrays/empty results.
  - `move_tab_to_new_window` reads `tabs.get` after success and posts refreshed
    full `tab_updated` so silent Gecko unpin/group/window changes reconcile.
- `core/move.blood`:
  - Added `count_pinned_tabs_in_window_for` and `move_append_index_for`.
  - Used pinned-aware destination index in existing-window single/bulk/fallback
    and New Window follow-up sequence moves.
- Baseline failure confirmation: running
  `tests/integration/adapter_reliability_mock_smoke.js` against the baseline
  `HEAD` copies of both adapters fails at the stale-event assertion
  (`tab_updated` before `browser_connected`), confirming the deterministic
  regression catches BUG-072.
- Tests added/updated:
  - `tests/unit/move_operations_tests.blood` (3 new M16 tests + updated pinned
    overlay expectation in `operations_tests.blood`).
  - `tests/integration/adapter_reliability_mock_smoke.js` + `.py` (both
    adapters deterministic).
  - `tests/integration/chromium_move_reliability_smoke.py` (real Chromium).
  - `tests/integration/gecko_move_reliability_smoke.py` (real Firefox and Zen).
  - Existing test helper docs/README entries updated.
- Documentation:
  - `BUGS.md` BUG-070..074; `docs/CHROMIUM.md`, `docs/FIREFOX.md`,
    `docs/ZEN.md`, `docs/PROTOCOL.md`, `docs/BROWSERS.md`, `docs/TESTING.md`,
    `tests/integration/README.md`, and this report.

Protocol v1 schema and capability set are unchanged. No browser-specific
behavior was moved into Blood core; pinned destination index is a
browser-neutral policy matching protocol/browser ordering invariants.

## 16. Deterministic and real-browser regression coverage

### Deterministic tests

- `tests/unit/move_operations_tests.blood`:
  - `cross-window pinned moves target the destination pinned block` — single
    pinned move to empty-pin destination index 0, pinned source with one
    existing pinned destination index 1, unpinned source still full-count.
  - `mixed pinned and unpinned bulk new-window moves keep valid pinned indices` —
    unpinned tab creates new window; pinned follow-up targets index 0 before
    moved unpinned tab; final state/pin/index/status verified.
  - `move overlay source fallback uses pinned-aware destination index` —
    fallback path targets pinned block index 0.
- `tests/unit/operations_tests.blood`: updated existing move-overlay test to
  expect pinned source index 0 (behavior change from BUG-071).
- `tests/integration/adapter_reliability_mock_smoke.js` / `.py` (both adapters):
  - stale queued event across port replacement dropped; replacement first frame
    `browser_connected`; new events still delivered after reconnect;
  - move result modes `empty`, `wrong-index`, `wrong-window`, `object`, `array`;
  - Gecko silent-unpin new-window `tab_updated`;
  - transient `index:-1` normalized to `null`.
- Existing `zen_adapter_mock_smoke.py` regression rerun (M15 retained behavior).

### Real-browser tests

- `tests/integration/chromium_move_reliability_smoke.py` (Chromium 159):
  clamped pinned-boundary move returns `command_failed` with mismatch message
  and no protocol error; grouped cross-window move emits valid frames (no
  `index:-1` error), moves/ungroups membership correctly; out-of-range
  destination index clamps and succeeds at max.
- `tests/integration/gecko_move_reliability_smoke.py` (Firefox 162 and Zen
  1.28b): invalid pinned order silent `[]` rejected `command_failed` without
  state/event; pinned new-window silent unpin reconciled via `tab_updated`;
  Firefox valid pinned cross-window move into destination pinned block succeeds
  and emits `tab_moved`.
- Existing real Chromium/Firefox/Zen adapter, native-group, stabilization,
  timestamp, metrics, workspace and TUI PTY integrations rerun (see §17).

## 17. Test matrix and verification results

### Blood core checks

- `blood check` — passed.
- `blood lint` — 0 findings.
- `BLOOD_NO_VERDICT_CACHE=1 blood test` — passed: **390 passed, 0 failed, 0
  skipped/refused** (all executed uncached; baseline 387 + 3 new M16 unit tests).
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host` —
  passed.

### Transport / CI-safe integration checks

All passed:

- `protocol_compat_smoke.py`
- `native_host_pipe_smoke.py`
- `transport_resilience_smoke.py`
- `multi_browser_worker_smoke.py`
- `browser_lifecycle_smoke.py`
- `bridge_limits_smoke.py`
- `startup_reconnect_smoke.py`
- `adapter_reliability_mock_smoke.py` (Chromium + Gecko)
- `zen_adapter_mock_smoke.py`

### Mock PTY suites

All passed: `tui_mock_pty_smoke.py`, `tui_domain_tree_mock_pty_smoke.py`,
`tui_native_groups_mock_pty_smoke.py`,
`tui_native_groups_bridge_pty_smoke.py`, `tui_navigation_mock_pty_smoke.py`,
`tui_window_sections_mock_pty_smoke.py`, `tui_move_picker_mock_pty_smoke.py`.

### Real Firefox / Zen integrations

All passed:

- `gecko_adapter_smoke.py firefox`
- `gecko_adapter_smoke.py zen`
- `gecko_move_reliability_smoke.py firefox`
- `gecko_move_reliability_smoke.py zen`
- `native_group_gecko_smoke.py firefox`
- `native_group_gecko_smoke.py zen`
- `zen_workspace_smoke.py`
- `tui_native_groups_gecko_pty_smoke.py firefox`
- `tui_native_groups_gecko_pty_smoke.py zen`

### Real Chromium integrations

All passed:

- `chromium_adapter_smoke.py`
- `chromium_move_reliability_smoke.py` (new M16 real-browser regression)
- `native_group_chromium_smoke.py`
- `stabilization_chromium_smoke.py`
- `external_discard_wake_chromium_smoke.py`
- `sort_timestamps_chromium_smoke.py`
- `multi_chromium_profiles_smoke.py`
- `chromium_metrics_smoke.py`
- `native_group_performance_smoke.py`
- `tui_chromium_pty_smoke.py`
- `tui_search_sort_chromium_pty_smoke.py`
- `tui_operations_chromium_pty_smoke.py`
- `tui_stabilization_chromium_pty_smoke.py`
- `tui_multitab_chromium_pty_smoke.py`
- `tui_domain_tree_chromium_pty_smoke.py`
- `tui_metrics_chromium_pty_smoke.py`
- `tui_native_groups_chromium_pty_smoke.py`

All claims above distinguish newly executed tests from prior M15 baseline
results; no performance/browser result in this report is inferred from a mock
where a real-browser run was available.

## 18. Performance impact

- Core change adds one `O(n)` scan (`count_pinned_tabs_in_window_for`) only when
  a cross-window move is dispatched, replacing the previous `O(n)` full-window
  count for pinned sources; unpinned path is unchanged. It is not on render,
  snapshot apply, event, search/sort or selection hot paths, and no data
  structure/field was added to `AppState`/rows.
- Adapter validation runs only on `move_tab` commands (constant size object/
  array check) and `toProtocolTab` adds an integer safety check per mapped tab;
  no extra browser API calls except one `tabs.get` after successful Gecko
  new-window move (already used to obtain authoritative state; required for
  correctness).
- No measurable regression expected; existing move picker/release benchmarks
  and real integration timings were rechecked per final verification (see
  §17/commit report). No dependency or memory growth was added.
- Actual measured result (release `blood test --release -k "move picker opening"
  --show-output` on M16 tree): 5000 tabs / 20 windows move-picker open 4 µs /
  switch+render 297 µs; 5000 tabs / 100 windows open 13 µs; single-tab
  bulk initiation 2.5–47 µs range by case as reported by the benchmark.
  Comparable to prior M13 recorded 4 / 337 µs (shared-host variance applies);
  no hot-path regression observed.

## 19. Remaining limitations and preserved open bugs

- **BUG-065 remains open:** Zen still cannot enumerate never-observed
  inactive-workspace tabs and exposes no public workspace identity. M15 tracking
  retention and M16 fixes do not invent workspace IDs or scrape internals.
- **BUG-056 remains open/experimental:** Zen default window-sync mirroring can
  duplicate tabs/groups across windows and return mirror tab IDs on moves;
  M16 does not dedupe or claim full Zen window-sync parity. Recommendation
  remains `zen.window-sync.enabled=false` for deterministic per-window behavior.
- **BUG-057 remains documented limitation:** cross-browser move/reorder skips
  tabs owned by other browser instances explicitly; no transfer/copy added.
- **Legitimate browser differences preserved:**
  - Chromium unpins pinned tabs moved cross-window; Gecko preserves pin only at
    a valid pinned-block destination index. Core targets valid indices; browser
    events/snapshots remain authoritative.
  - Gecko `windows.create({tabId})` silently unpins; corrected by refreshed
    update rather than forcing pin preservation.
  - Chromium returns a single Tab object from `tabs.move`; Gecko returns arrays.
  - Zen active-workspace-only queries (BUG-065) and mirror/window-sync behavior
    (BUG-056) remain.
- **Legacy limitations from `BUGS.md` retained:** new-window concurrent
  unrelated-new-window correlation, unknown pre-replacement `tab_updated`,
  legacy restore metadata fallback, Chromium `sessions` tab-group vs window
  shape, platform-specific focus/metrics/permissions limitations.
- **No speculative fixes:** areas audited without a confirmed defect were left
  unchanged.

## 20. Explicit non-goals, docs, and recommendations

- **Non-goals:** no cross-browser transfer/copy, no Zen workspace navigation or
  IDs, no undocumented Zen APIs, no speculative compatibility layer, no new
  dependencies, no protocol v1 schema changes, no UI changes, no finalization/
  closure of BUG-056/057/065 without evidence.
- **Docs updated:** `BUGS.md` (BUG-070..074; preserved all prior entries and
  statuses), `docs/CHROMIUM.md`, `docs/FIREFOX.md`, `docs/ZEN.md`,
  `docs/PROTOCOL.md`, `docs/BROWSERS.md`, `docs/TESTING.md`,
  `tests/integration/README.md`, and this report.
- **Recommendations:**
  1. Keep the M16 deterministic mock and real move reliability smokes in
     regression runs; extend them if browser move return shapes/event ordering
     change.
  2. Treat move result validation and pinned destination indexing as protocol/
     core invariants; future browser adapters must return honest
     `command_failed` for no-op/clamped mismatches rather than `ok:true`.
  3. Preserve connection-scoped adapter event tasks when changing queue/
     reconnect logic; stale tasks must not post to replacement connections.
  4. Continue tracking upstream Zen workspace/window-sync support; revisit
     BUG-065/BUG-056 only with supported APIs and real tests.
  5. Do not force cross-browser pin behavior identical; document and test the
     actual browser event/snapshot contract.

## Appendix — Key raw evidence references

Temporary (uncommitted) M16 evidence under `/tmp/opencode/m16/` included:
`exp_gecko_reliability.py`, `exp_gecko_ops.py`, `js_move_probe.js`,
`exp_pinned_new_window.py`, `exp_pinned_new_window2.py`,
`exp_chromium_clamped.py`, `exp_chromium_group_move.py`, `stale_event_probe.js`
and JSON result captures (`pin_*`, `order_*`, `move_*`, `nw_*`, `grpmove_*`,
`ff_reliability.json`, `gecko_ops_*`, `chromium_clamped.json`). The committed
reproducible equivalents are the integration harnesses listed in §16–17.
