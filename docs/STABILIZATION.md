# Post-M20 Stabilization — Correctness and Interaction Consistency

This document records the post-M20 stabilization work starting from commit
`f1043a1475f97b1c494c9a17db2674ab70f07738`. It preserves protocol v1, the
Blood-first architecture, M18 release blockers and the deferred MI/M21+
features. No configuration system, themes, mouse layer, media controls,
clipboard features, packaging changes or M21 work were started.

## 1. Root causes confirmed before the fix

1. **Undo was single-entry and foreground-only.** `u` always dispatched one
   `RestoreClosedTab` command; core had no close history, so closing five tabs
   and pressing `u` restored only one, and a closed group could not be restored
   as a group. `sessions.restore` internally activates the restored tab (and
   focuses a restored window); adapters returned immediately without restoring
   the previous active tab/focused window. The mock also activated the restored
   tab whenever the window had no active tab and did not preserve focus.
2. **Search Enter conflated focus with browser activation.** Enter in Search
   and Search `ACTIONS` called browser activation (or Tree/Native group
   activation), so inspecting a search result could unexpectedly switch
   browser tabs/focus.
3. **Selection markers used two circular glyphs.** `●`/`◉` differed mainly by
   a small inner dot and were easy to confuse, especially without color; parent
   summaries showed only counts without distinguishing partial from full
   selection.
4. **Browser instance identity was text/badge-only.** Multiple profiles of the
   same browser had distinct badges but no restrained visual distinction at
   browser boundaries.
5. **`is:idle` did not exist as an operator.** Search only supported
   `is:pinned/active/discarded/sleeping/audible/loading/grouped/ungrouped`.
6. **Recent-window cycling was absent.** There was no `Ctrl+Tab`/`Ctrl+Shift+Tab`
   handling or fallback.
7. **Zen restore limitation (root cause of observed side effects).** On real
   Zen 1.28b, `sessions.restore` interacts with Zen's workspace/window-sync
   mirroring: restored entries are mirrored across synced windows and
   placeholder/extra tabs can be created. This is the same family of sync
   behavior as BUG-056/BUG-065 and cannot be made deterministic from supported
   WebExtension APIs (no workspace/mirror identity API).

## 2. Undo and restoration

### Core undo history

- Bounded core history (`undo_history`, 32 batches) records closes issued
  through BloodyTabs before the authoritative `tab_closed`/response completes.
  Only successfully closed tabs are added; pending snapshots capture browser
  ownership, tab identity/title, original window/index, pinned state and native
  group metadata (`title`, `color`, `collapsed`).
- One `dispatch_close_tabs` call is one undo operation: a single close, a bulk
  close, a Native/Tree group close, window-scope close or browser-scope close.
  Failed closes are not recorded. External/unexpected `tab_closed` events
  invalidate stale tracked history so `u` falls back to the browser's own
  authoritative recently-closed stack instead of restoring the wrong entry.
- Restore history is bounded and session-only (no persistence). Partial failure
  retains all not-yet-restored entries as a retryable undo batch and reports how
  many entries already completed; restored entries are not duplicated on retry.
  A disconnected/unsupported browser preserves remaining history and reports
  the error honestly.
- Restoring a batch issues one `RestoreClosedTab` at a time to the owning
  browser and waits for the existing response+authoritative-event confirmation
  before advancing. Restore order is newest-closed first so repeated browser
  session restores reproduce the original relative order/positions.
- Group restoration: captured group metadata is re-applied after tabs return
  if the browser lost the group/membership. Existing groups use
  `add_tabs_to_group`; missing groups use `create_tab_group` with title/color/
  collapsed metadata filtered by reported capabilities. If the browser does not
  support group restoration, tabs still restore and status explicitly says
  `group membership not restored` (warning, never silent success).
- Status wording distinguishes single tab, bulk tabs, closed group, partial
  retry and group-repair failure. Independent Space marks are preserved;
  visual mode exits only after successful completion; failures preserve the
  visual range for retry.

### Browser restore behavior and focus

- Chromium (`adapters/chromium/background.js`) and Firefox
  (`adapters/firefox/background.js`) capture the active tab per window and the
  last-focused normal window before `sessions.restore`, then re-activate those
  previous active tabs where still present and refocus the prior window before
  returning the command response. `sessions.restore` continues to restore the
  original window/index, pinned state and browser-supported group membership.
- The mock restore now always restores in the background when the target
  window still has an active tab, preserves `focused_window`, preserves
  pinned/original index/window and allows core group repair to recreate a
  removed group.
- **Zen:** `restore_closed` is advertised false on Zen and direct
  `restore_closed_tab` commands fail with `unsupported_capability` and an
  explicit message explaining the workspace/window-sync duplication risk and
  directing users to browser-side undo. This is deliberate: silently restoring
  and mutating unrelated workspace windows would be unsafe. Zen remains
  compatible for other supported operations.
- Real-browser checks:
  - Chromium 159.0.8154.112: single-tab restore preserves active tab, focused
    window, pinned state, original window/index and restored metadata. Closed
    window restore preserves pre-existing active tabs and reports metadata;
    headless Chromium does not honor refocusing the previous window after
    creating a restored window — the adapter still requests refocus and the
    limitation is noted by the test rather than hidden.
  - Firefox 162.0.2: single-tab restore keeps the restored tab inactive and
    preserves the previous active tab/focus; group-close undo restores tabs and
    membership where supported.
  - Zen 1.28b: undo is refused honestly (capability false/unsupported error);
    other operations remain experimental/documented (BUG-056/065).
- Missing windows/stale IDs: the browser's session restore remains
  authoritative; failures leave untracked remaining history retryable and never
  claim success.

## 3. Search Enter: focus first, activate explicitly

- First `Enter` in the Search editor (or Search `ACTIONS` mode) commits the
  filter and focuses the matching TUI result in Flat, Domain Tree and Native
  Groups. It **does not** dispatch `.ActivateTab` or toggle a Tree/Native
  group, and keeps the persistent `FILTER` query. Status confirms
  `Search result focused · Enter again to activate/open`.
- Explicit browser activation remains a separate `Enter` in the normal
  list/tree/native view after search has closed. This is the documented
  double-Enter workflow: type query → Enter focus → Enter activate/open.
- Backspace, Escape priority, query preservation, search `ACTIONS` mode
  (`Tab`/Esc edit) and nested modal behavior are unchanged. Empty results still
  report `No tab selected` without mutating tabs.
- Search footer/help copy now reads `Enter focus`; normal footer `Enter open`
  remains explicit activation wording.

## 4. Marker semantics (single marked/unmarked state, NO_COLOR-safe)

Per user feedback the two marker languages (`✓` mark vs `»` visual range and
partial ratios) were reverted to one simple marked/unmarked state:

| Marker | Meaning |
| --- | --- |
| `●` | Marked tab (Space mark or visual range) or parent row with any marked descendant. |
| blank | Unmarked tab/parent row. |
| `●N` | No longer used for selection; selection totals stay in the summary (`SEL N`). |
| `▸` | Current cursor (distinct from fold controls). |
| `★` | Pinned tab. |
| `-` / `+` | Expanded / collapsed TUI branch (indentation-only hierarchy, no connector lines). |
| `G` / `U` / `?` | Native group membership: grouped / ungrouped / unknown. |
| `●` / `○` | Browser roster connection status (connected / offline) — separate from selection marks. |
| `▌` / `◆` | Active window/section bar; `BLOODYTABS` brand diamond (not selection). |

- Leaf rows show `●` when marked and blank when unmarked; Space marks/unmarks a
  leaf, a visual pass marks the range, and another visual pass over an
  already-marked range unmarks it. Parent rows show `●` when any descendant is
  marked. Colored/bold emphasis is secondary only; the marker remains readable
  under `NO_COLOR=1` and monochrome rendering.
- Whole group/window/browser marking: Space on Native Browser/Window/Group rows
  or Domain Tree group rows marks all descendant tabs; pressing Space again
  unmarks only those descendants (unrelated marks remain). Whole-window marking
  covers grouped and ungrouped tabs in that window.
- Consistent across Flat, Domain Tree and Native Groups; Help legends updated
  to document the single marker.

## 5. Hierarchical selection

- Native Groups parent rows (Browser/Window/Group) and Domain Tree domain groups
  toggle all descendant tab IDs through the existing stable selection refs:
  - all-descendants-marked → unmarks all descendants only (unrelated marks
    remain);
  - partial/none → marks all descendants without duplicates.
- Parent rows show one `●` marker when any descendant is marked (blank when
  none); the summary carries the exact selection count. Selection remains keyed
  by stable composite tab IDs across title/status events, sorting, filtering
  and refresh. Whole-window marking includes grouped and ungrouped tabs.
- Actions still use effective selection union; close confirmations and bulk
  safety (`x` confirmation/scope, partial-failure selection retention) are
  unchanged.

## 6. Browser-instance distinction and colors

- Each browser instance receives a stable palette slot (6 restrained hues)
  assigned without collisions among current instances and preserved across
  metadata/model refreshes and disconnect/retire of another browser.
- Multi-browser boundary labels (Flat window headers, Native browser/window
  rows, Domain Tree domain groups) use the instance color; single-browser views
  keep the ordinary accent to avoid clutter. Badges (`[chr1]`, `[ffx2]`),
  names and window qualification remain the primary identity — never
  color-only.
- Monochrome/NO_COLOR rendering returns theme/default foreground and emits no
  color SGR; color slots still remain harmless internal metadata.

## 7. `is:idle` definition

`is:idle` matches a tab only when **reliable browser-reported state** says it
is inactive and not otherwise classified:

- `Tab.active == Some(false)` (missing/unknown active is **not** idle);
- not discarded/sleeping (`discarded != Some(true)`);
- not audible (`audible != Some(true)`);
- not loading (`loading != Some(true)`).

It intentionally does **not** invent an inactivity duration or use
`last_accessed_ms` as an idle threshold: a tab used seconds ago and currently
inactive is idle; missing timestamps do not block idle, and timestamps are never
fabricated. Discarded/sleeping, audible, loading, active and unknown-state tabs
do not match. Browser disconnect/lifecycle is a connection concept: cached tab
flags retain their last authoritative values; disconnection itself does not
turn tabs into idle or clear them. `is:idle` composes with plain text, domain,
window, group, `is:pinned` and all other operators using existing AND/OR search
scoring, and works identically in Flat, Domain Tree and Native Groups. Event
updates that change active/discarded/audible/loading rebuild active searches
immediately.

## 8. `Ctrl+Tab` recent-window cycling

- Recency is recorded from authoritative focus/window events:
  `window_focused` (and active-window info from `tab_activated`), keyed by
  browser ownership + window id, bounded to 32 entries; snapshot active windows
  seed missing entries without overriding event recency.
- In normal/visual Flat, Domain Tree and Native Groups views:
  - `Ctrl+Tab` / `]` focuses the next older recent window;
  - `Ctrl+Shift+Tab` / `[` focuses the previous newer recent window;
  - focus uses the existing `FocusWindow` protocol command and waits for
    authoritative focus confirmation (`window_focused`) before success.
- Closed windows, retired/disconnected browser instances, stale refs and
  unsupported `focus_window` capabilities are pruned/skipped; if no other valid
  window exists status reports `Only one recent window` or
  `No valid recent window to focus` without dispatching.
- Terminal limitation: reliable `Ctrl+Tab` detection requires a terminal that
  reports modified Tab (Kitty keyboard protocol or xterm `modifyOtherKeys`, both
  parsed by the bundled TUI host). Legacy terminals send plain Tab for
  Ctrl+Tab, which is indistinguishable from normal Tab and remains used by
  Search/overlay keys. The `]`/`[` bracket alternatives always work in all
  supported views. Help documents both.

## 9. Group/window workflow capability matrix (investigation)

Investigation only; no new broad group/window commands were added. Existing
verified behavior matrix:

| Workflow | Chromium 159 | Firefox 162 | Zen 1.28b |
| --- | --- | --- | --- |
| Create native group from selected same-window tabs | Supported (`tabs.group`; metadata via `tabGroups`) | Supported | Supported same-window active workspace; default window-sync experimental/ambiguous |
| Create group from Flat move picker (`+ New Group`) | Supported same browser/window | Supported | Same-window only; Zen multi-window/sync caveat |
| Existing Native `c` create / `a` add / `d` ungroup tabs | Supported; metadata/membership gated | Supported | Supported same-window active workspace; inactive-workspace mutations rejected; mirror caveat |
| Move same-window tabs into existing group (Flat/Native) | Supported | Supported | Supported active workspace; ambiguous duplicate IDs blocked |
| Rename / color / native collapse (group metadata) | Supported with `tabGroups` metadata/update flags | Supported (intermediate Gecko updates) | Supported same-window active workspace; ambiguous IDs blocked; metadata removal lag handled |
| Remove group / ungroup all (tabs stay open) | Supported by ungroup members; no `tabGroups.remove` | Supported same | Supported via tracked members; delay/mirror caveats |
| Ungroup selected tabs vs close group | Ungroup keeps tabs (`d`/`X`); close `x` closes tabs with confirmation; undo restores group where supported | Same | Same; undo restore disabled on Zen due workspace/window sync |
| Close whole window / close group as one undo batch | Close-node closes tabs (no native `windows.remove` command); one undo batch restores tabs and recreates group where supported | Same | Close tabs works; group undo disabled (restore unsupported) |
| Move tabs to new window | Supported (`windows.create({tabId})`) | Supported (Gecko unpin side effect reconciled via `tab_updated`) | Experimental with active-workspace guard; Zen sync mirroring warning (BUG-056/068) |
| Whole-group move across windows (`tabGroups.move`) | Probe succeeds but feature intentionally **not exposed** | Probe succeeds but not exposed | Probe fails/mirrors inconsistently — not exposed (BUG-056) |
| Cross-browser group/window move | Not supported by architecture; skipped explicitly | Same | Same |
| `focus_window` / recent-window cycling | Supported (adapter `windows.update focused`); refocus after restored window creation attempted (headless caveat) | Supported (verified real restore/focus) | Supported for focus; restore disabled |
| Undo restore (`sessions.restore`) | Supported: background focus correction, original window/index/pin, group repair where supported | Supported: same | Capability false; direct command fails explicitly with explanation (workspace sync) |

No cross-window/cross-browser move or whole-window close command was added.
Whole-group `tabGroups.move` remains deferred to M21 behind a verified
capability/ambiguity design.

## 10. Key test coverage added/updated

- `tests/unit/stabilization_correctness_tests.blood`: single/bulk/group undo,
  background active/focus preservation, partial failure history/retry,
  disconnected browser, external-close invalidation, Search Enter focus across
  Flat/Tree/Native and ACTIONS, `is:idle` definitions/composition/views/events,
  hierarchical single-marker parent toggles/dedupe/whole-window marking, browser color slots/stability/mono,
  Ctrl+Tab/Shift+Tab/bracket recency and stale/disconnected refs.
- Existing unit suites updated for the single `●`/blank marker, visual
  unmark toggle, whole group/window toggles, help legends, Search Enter focus
  copy/semantics and help scroll positions.
- Deterministic PTY: updated marker/Search Enter expectations across
  accessibility, responsive, hierarchy, M20 Phase 1/2, search and stabilization
  fixtures; new `tests/integration/tui_stabilization_controls_pty_smoke.py`
  covers `is:idle`, filter composition, focus-then-activate Enter, `●`/blank
  markers with visual unmark toggle, bulk undo background restore and
  Ctrl+Tab/Shift+Tab/bracket cycling.
- Adapter mocked Node tests (`adapter_reliability_mock_smoke.py`,
  `zen_adapter_mock_smoke.py`) cover Chromium/Firefox background restore
  active/focus correction and Zen capability/refusal.
- Real-browser: `stabilization_chromium_smoke.py` extends undo with background
  active/focus/pin/window/index checks; `gecko_adapter_smoke.py` covers Firefox
  restore active/focus preservation and Zen refusal; real Chromium/Firefox/Zen
  TUI/PTY suites rerun.
- Benchmarks: no new per-frame scan/allocation path; full release benchmark and
  performance checks rerun with results recorded in the roadmap/validation
  report.

## 11. Deferred / remaining items

- Action-history popup (`Shift+u`) and general reverse actions remain deferred
  M13/M21+ features (see `ROADMAP.md`).
- Whole-group move (`tabGroups.move`), whole-window close command, cross-window
  group moves, and Firefox containers/Zen logical workspaces remain
  deferred/blocked as documented.
- Zen native-group/workspace window-sync mirroring (BUG-056/BUG-065) remains
  open; restore is disabled there rather than claimed.
- Headless Chromium window-restore focus reassignment is not honored by the
  browser in smoke environments; adapter refocus is implemented and verified in
  Firefox real tests and mocked adapter tests.

## 12. Validation performed

- `blood check`: passed; `blood lint`: 0 findings; `blood build` and
  `blood build bloodytabs.host.main -o bloodytabs-host`: passed.
- `blood test`: 492 picked, 428 executed, 64 cached, 0 failed; `blood test
  --skip-tag bench`: 459 picked, 395 executed, 64 cached, 0 failed.
- Deterministic TUI mock/bridge PTY suites (17 files) passed, including the
  new `tui_stabilization_controls_pty_smoke.py` plus updated accessibility,
  help/search, hierarchy, responsive, window-sections, M20 Phase 1–3 and
  stabilization fixtures.
- CI-safe harnesses passed: `release_tooling_smoke.py`,
  `protocol_compat_smoke.py`, `native_host_pipe_smoke.py`,
  `transport_resilience_smoke.py`, `multi_browser_worker_smoke.py`,
  `browser_lifecycle_smoke.py`, `bridge_limits_smoke.py`,
  `startup_reconnect_smoke.py`, `adapter_reliability_mock_smoke.py`,
  `zen_adapter_mock_smoke.py`, `reliability_transport_stress.py`.
- Real-browser checks on available Linux binaries passed:
  - Chromium 159.0.8154.112: `stabilization_chromium_smoke.py` (including
    background single-tab undo active/focus/pin/window/index checks and
    window-restore active metadata; headless focus retention noted),
    `tui_stabilization_chromium_pty_smoke.py`,
    `tui_search_sort_chromium_pty_smoke.py`.
  - Firefox 162.0.2: `gecko_adapter_smoke.py firefox` (background wake and
    background restore preserving active tab/focus), mock adapter tests.
  - Zen 1.28b: `gecko_adapter_smoke.py zen` (restore capability false and
    explicit unsupported refusal), mock Zen adapter tests.
- Release benchmarks/spot checks:
  - `search and sorting latency`: 100/500/1000/5000 tabs fuzzy 32/113/252/915
    µs, filter 5/12/22/75 µs, sort 42/176/380/1371 µs.
  - `M20 Phase 3 large selection`: 5000 tabs/10 windows/100 groups/500
    selected window-only 33 µs, group-enabled targets 191 µs, open 191 µs,
    refresh 155 µs; 5000/1 window/500 groups/1000 selected target build 653 µs,
    open 749 µs, add-group initiation 1.05 ms, new-group initiation 0.89 ms.
  - `selection visual lifecycle and membership rendering` and `native groups
    view construction navigation search updates and rendering` release
    benchmarks passed (e.g. 5000-tab selection draw 196–224 µs; 5000-tab native
    view render 218–419 µs across layouts).
  - `performance_baseline.py`: startup 11.6 ms, idle CPU 0.00%, idle RSS
    5.11 MB, input-to-render avg 1.77 ms / p95 2.17 ms / max 2.19 ms.
  - No new per-frame tab scanning or polling path was introduced; marker
    formatting is limited to displayed marker rows/parent rows and recent-window
    recency is bounded (32 entries) on focus events only.
