# M20 — Product Direction, UX Investigation and Roadmap Reconciliation

**Date:** 2026-12-31
**Status:** **M20 PHASES 1–3 IMPLEMENTED AND VERIFIED (interaction/selection correctness; calm layout, hierarchy and collapse; operation consistency, background wake and group workflows); M21/M22+ NOT STARTED.** Sections 1–8 preserve the original investigation/planning findings and recommendations as the baseline; §9 records the Phase 1 result, §10 records the Phase 2 result and §11 records the Phase 3 result.
**Investigation baseline:** commit `d163775` (`feat(tui): improve accessibility consistency and terminal support`), after M19 Phases 1–7; investigation/roadmap documentation committed as `75d7c86`.
**Scope:** inspect the actual repository, current code, tests, documentation, Git history and backlog; turn deferred product ideas, usability observations, known defects and architectural questions into a coherent, technically grounded M20/M21/M22+ roadmap; implement M20 Phases 1–3 only.
**Non-scope:** no protocol v1 change, configuration, benchmark-directory, media/copy/create/duplicate, packaging, mouse, native frontend or M21/M22 implementation was added. No new dependency or persistence was added. Adapters changed only the existing `set_discarded {discarded:false}` wake path to the probed background `tabs.reload` behavior (no new command/capability). `BUGS.md` was not modified; all existing M18 release blockers remain unchanged.

Evidence labels used below:

- **CONFIRMED (PTY/unit/source):** reproduced in the current built binary and/or asserted by deterministic tests/source.
- **CONFIRMED (source):** directly established from inspected code/documentation; no new browser experiment claimed.
- **PREVIOUSLY VERIFIED:** established by M14–M19 real-browser or deterministic investigations, cited as historical evidence rather than re-run in this milestone.
- **UNVERIFIED / NEEDS BROWSER PROBE:** plausible or documented capability that must be checked on the verified browser versions before implementation.
- **DEFERRED / REJECTED:** intentionally not implemented now; reason and trigger recorded.

The M18 release blockers remain **unchanged and intact**: no approved release tag/artifact/publication, unresolved Firefox/Zen signed-XPI distribution path, third-party notice provenance limitations, and macOS/Windows unsupported/unverified. M19 is complete for Phases 1–7; this investigation does not change `BUGS.md`.

---

## 1. Executive Summary

BloodyTabs is a mature, correctness-focused keyboard TUI with a browser-neutral Blood core, thin browser adapters, protocol v1, multi-browser identity/ownership, search/sorting, selection/visual semantics, Domain Tree, Native Groups, Resource Monitor, bounded transport/lifecycle behavior, and strong deterministic tests. M19 finished responsive layout, Help/footer consistency, hierarchy clarity, accessibility shape markers/legends, CJK/combining cell widths and mouse-capture cleanup.

The next milestone should **not** become a giant dashboard or a collection of unrelated browser operations. The normal view should show only the identity, hierarchy, state and actions needed to manage tabs; advanced metrics, property editing and secondary organization features should appear on request (Help/overlays/Resource/optional views). The highest-value work is:

1. **Interaction correctness and predictability:** settle Backspace/Escape priority explicitly, remove the current Domain Tree mark/action inconsistency, fix search-result action flows without sacrificing Enter-to-activate, and decide wake-versus-activate from actual browser API behavior.
2. **A calmer normal layout:** remove the permanently visible idle-search row, move active Search to the bottom line replacing/footer-sharing space, stop repeating browser tags on every child row, hide placeholder per-tab Memory/CPU columns when no meaningful per-tab metric exists, fix the confirmed fullwidth-plus New Window glyph issue, and refine hierarchy using indentation/parent styling rather than dense connector lines.
3. **Hierarchy/organization direction:** adopt a new explicit default-collapse policy for Domain Tree and Native Groups, define window/group/tab visual hierarchy and group operations, support moving tabs into existing/new groups from Flat, and distinguish native tab groups, windows, Firefox containers and Zen workspaces honestly rather than forcing one abstraction.
4. **Capability-gated management features later:** mute/audio state and an Audible/Media view are feasible with standard tab APIs; media play/pause and independent title renaming are not reliably available without content scripts or unsupported assumptions; copy/duplicate/create-tab and close-window need additive, reviewed protocol capabilities.
5. **M21 daily-use/config and M22+ frontend:** a minimal JSON configuration/keymap/theme/ASCII foundation belongs in M21; a native centered desktop frontend is a separate M22+ architecture using a UI-independent Blood controller/view-model boundary—not a fork of core logic.

### 1.1 Confirmed current-state findings (with reproduction)

- **Search dismiss/action behavior (CONFIRMED PTY):**
  - Backspace on an already-empty query leaves Search active with the placeholder (`SEARCH ▌ Type to filter...`) rather than exiting search.
  - While Search is active, pressing an action key such as `s` types into the query (`SEARCH githubs▌`); no result action is possible until Enter/Esc.
  - Pressing Enter on `github` activates the result and leaves a persistent `FILTER github` bar: `✓ Activated GitHub · anomalyco/blood`. Pressing `s` then produces `! Cannot discard GitHub · anomalyco/blood: active tab`; the user cannot act on the result without changing context/re-searching.
- **Wake semantics (CONFIRMED source/unit):** `w`/`dispatch_activate_tab(..., wake=true)` sends `.ActivateTab`; unit test `operations_tests.blood::discard safety ... wake uses activation` asserts `ActivateTab` and active state. Both real adapters call `activateAndWakeTab()` (activate/focus, plus reload if still discarded). Wake currently equals wake-and-activate.
- **Escape priority is inconsistent across modes (CONFIRMED source):** Flat clears query → clears marks → quits; Domain Tree clears query → exits to Flat (marks remain); Native Groups cancels visual → clears query → exits to Flat (marks remain); visual mode cancels visual before marks; modals close first. There is no single documented priority and no transition table.
- **Domain Tree marks do not drive actions (CONFIRMED source):** `domain_tree_action_ids()` returns all tabs in the selected group or the single selected leaf; it ignores `state.marked`. `v`/visual mode is not implemented in Domain Tree and `set_view_mode()` refuses entering Tree while visual is active. Flat and Native Groups do use effective marks/visual selection for actions. A user can mark leaves in Tree, select a different node, and act on the selected node instead of the marks.
- **New-window symbol/rendering glitch (CONFIRMED PTY, visual):** `core/move.blood` uses the fullwidth plus `＋` (`U+FF0B`) in `"＋ New Window"`. Raw PTY at 100×24 emits `\xef\xbc\x8b` and advances the terminal cursor two cells; the row has different cell alignment than `WINDOW` rows and can render as a wide/odd/missing glyph depending on font. Navigation/confirmation tests still pass; this is a presentation defect, not a move-target logic bug.
- **Browser/window identifier difference (CONFIRMED source + PREVIOUSLY VERIFIED):** both adapters construct `<browser_id>:win:<localWindowId>`; `short_window_id()` displays the numeric local tail. Chromium and Firefox/Zen local window IDs are browser-session-specific opaque integers; Firefox/Zen fresh profiles commonly start at `1` (M14 verified), while Chromium's values vary. `WINDOW 1` vs `WINDOW <larger id>` is expected browser-specific identity, **not an actual identity bug**; it can look like an ordinal/count, so clarify display wording/Help rather than treating it as fixed/cosmetic without context.
- **Repeated browser labels (CONFIRMED source/unit):** when multiple instances exist, `TabRow.display_title` is prefixed with `[chr1]`/`[ffx2]` (`core/state.blood`, `browser_prefixed_label()`), including leaf rows inside Domain Tree/Native Groups. Browser/window hierarchy already identifies ownership; repeating `[...]` on every tab is noisy.
- **Placeholder metrics in Flat (CONFIRMED source/docs):** `Columns.show_memory/show_cpu` render `Memory`/`CPU` at width ≥62/54; real Chromium/Firefox/Zen expose no per-tab metrics (`resource_metrics: false`; `Tab.metrics` absent; rows show `—`). Resource Monitor provides real process-tree/browser metrics. The columns consume width without useful per-tab data in normal real-browser use.
- **Permanent idle search row (CONFIRMED source/screenshot model):** `list_layout()` always allocates `show_search` at ≥4 rows; `draw_search()` always draws an idle search row at the top, plus summary/table/footer/status rows. Search is most useful when active; idle chrome consumes vertical space needed for tabs.
- **Window sections under every sort (CONFIRMED source):** `rebuild_window_view()` always produces header rows for every contiguous run and `continued` on repeats, so global Name/Domain/Recent etc. sorts fragment the list with repeated window headers. Manual order naturally benefits from them.
- **Default collapse remains expanded (CONFIRMED source/PREVIOUSLY VERIFIED):** M19 Phase 6 retained empty collapse sets after evaluation. The current user preference now favors collapsed-by-default trees; this investigation re-evaluates that decision without silently overwriting M19 history.
- **Resource/benchmark tooling exists but is fragmented (CONFIRMED source):** `tests/bench/*.blood` release benchmarks plus Python audits under `tests/integration/` cover many paths, but there is no unified `benchmarks/` layout, standardized metadata/result schema, or single reproducibility runner.
- **No P0 data-loss/wrong-tab defect found in this investigation.** Existing `BUGS.md` entries and M19 PI follow-ups remain; no existing bug is silently dropped.

---

## 2. Current Implemented Behavior Inventory

### 2.1 What is already supported

- **Search/filter/sort:** fuzzy search on title/URL/domain/browser/window/status, operators `is:pinned|active|discarded|sleeping|audible|loading|grouped|ungrouped`, `domain:`, `window:`, `group:`; `n` cycles manual/name A-Z/name Z-A/domain/recent/oldest/pinned/active. Search updates live; Enter activates selected result and keeps the filter; Esc clears query/exits search; filter cursor return memory exists. `is:audible` already filters audible tabs.
- **Selection:** `Space` independent stable-ID marks, `v` visual range in Flat and Native Groups (member tabs), `●`/`◉` shapes, selection counts including hidden descendants, bulk close/pin/discard/move/reorder/undo. Mark/visual state survives sorting/filtering/replacement and operation outcomes.
- **Tab operations:** activate/focus window, close (single/bulk/confirmation), pin/unpin, discard/sleep with active/audible/loading/already-discarded guards, wake (currently activate/focus/reload), move to existing window/new window, physical reorder `J`/`K`, undo closed tab/window `u`, visual/marked bulk actions.
- **Domain Tree (`t`):** derived browser-scoped registrable-domain hierarchy, group/leaf navigation, collapse/expand, group/leaf marks, domain actions close/pin/discard/move/wake, tree search/filter counts, collapsed descendant mark counts. No visual mode, no Domain Tree operation from marks alone.
- **Native Groups (`T`):** Browser → Window → native group → member tabs + ungrouped tabs, TUI folding separate from native group collapsed state, marks/visual ranges on member tabs, group create/add selected tabs/remove tabs/rename/color/native collapse/remove-group, node-level close/pin/discard/move/wake for browser/window/group/tab, capability/ambiguity guards (`G/U/?`), search `group:`/`is:grouped`.
- **Move picker (`m`):** existing windows (same browser) and `New Window`; navigation, refresh, active/count/pinned metadata, sequential bulk move with partial failure reporting; capability-gated `New Window`; no group destination in Flat.
- **Multi-browser:** composite browser-scoped IDs/ownership, `b` filter all→each instance (global across views), hidden other-browser counts, browser roster/identity badges, qualified window/move labels, per-instance lifecycle/grace/retirement, bridge limits.
- **Resource Monitor (`r`):** Linux `/proc` browser process-tree CPU/RSS/process count, process rows, `m`/`c`/`t` process sort, freshness/estimated/shared labels, sampling only while active; per-tab CPU/RAM explicitly unavailable for current browser APIs.
- **Accessibility/terminal:** shape-distinct marks/visuals, Help legends/scroll, mark/visual/cursor/fold legends, wide Native membership legend, CJK/combining cell widths, `NO_COLOR`/monochrome, responsive 20×5 minimum, production mouse capture disabled.
- **Reliability:** protocol v1 strict validation, pending/response+event confirmation, source ownership, duplicate raw ID handling, Zen ambiguity blocking, graceful disconnect/reconnect, safe installers/diagnostics, deterministic unit/PTY/real-browser harnesses (historical real-browser runs; Phase 7 did not rerun them).

### 2.2 What is absent, incomplete or inconsistent

*(Investigation baseline; Phase 1 resolved Search/Escape/Domain Tree actions in §9, Phase 2 resolved the layout/hierarchy/collapse items listed below in §10, and Phase 3 resolved operation consistency/background wake/Flat group workflows in §11.)*

- Backspace-empty exit, explicit Escape priority, action-on-search-result without activation, Domain Tree visual/multi-selection action parity.
- Background wake separated from activation (currently wake activates).
- Copy/yank, paste/create tab, duplicate tab, OS clipboard integration; URL editing/navigation; independent title edit unsupported by standard APIs.
- Mute/unmute, muted/audible metadata richness, dedicated Audible/Media view; media play/pause without content-script architecture.
- Tree default collapse (currently expanded), expand-all/collapse-all, hierarchy connector redesign/removal, group appearance/indentation-only treatment, browser boundary labels without per-tab repetition, group visibility in Flat.
- Move target groups from Flat, whole-window explicit operations in Flat, group move APIs/capabilities, cross-window group move policy.
- Multi-browser visibility beyond single active filter; browser indicators/search line redesign; explicit disconnect-vs-hidden documentation.
- Per-view context-aware sorting; noise reduction for unrelated global sort window fragments and placeholder columns.
- Config file/keymaps/themes/ASCII/collapse/sort/browser-filter persistence; current configuration is CLI/env only.
- Unified benchmark suite/metadata/results; reproducible baseline runner; dedicated memory/CPU profiling layout.
- Installation simplification/first-run diagnostics/package formats; signed XPI/macOS/Windows blocked/unverified.
- Native desktop frontend and UI-independent controller/API contract.
- M19 PI-01..PI-04/PI-08/PI-11 follow-ups remain open; see §4.4.

---

## 3. Detailed Product Request Investigations

### 3.1 Search dismissal and navigation

**Classification:** Existing behavior needing documentation + small UX improvement (Backspace-empty + Search/footer layout). Not a defect by itself; Backspace-empty is a maintainer choice.

**Current behavior/evidence:** `ui/input.blood` handles `state.searching`; printable keys go to `state.input.handle_key()`, `Esc` calls `clear_search()`, `Enter` closes search, for Flat commits filter selection and dispatches activation; Domain Tree/Native Groups commit filter selection and activate/toggle. TextInputState Backspace at empty returns `.None` (PTY confirmed placeholder remains). `list_layout()` always sets `show_search = total_rows >= 4`, and `draw_search()` always paints an idle row at the top. `draw_footer()` paints key hints at the bottom; `draw_search()` active/filter rows are top rows.

**User problem:** Backspace to empty does not leave search, requiring an extra Esc; the permanent idle search row takes vertical space and makes the normal view busier than necessary; search/footer/browser indicators are split across different lines.

**Proposed solution (M20 design):**
- Define an explicit search-state contract: while `searching`, Backspace on an empty query exits search/clears the query only if focus is in the search field and no modal is above it; never closes overlays or triggers unrelated actions. Preserve filter cursor/selection restoration from existing filter-return memory. Verify with a transition matrix for Flat/Tree/Native, active search vs persistent filter, with/without marks/visual.
- Move Search to the bottom line only when `searching` (active) or a persistent query filter is present; otherwise do not consume a row for idle search. When active/filter, replace the footer temporarily (or share one line) and show browser/filter indicators at its right. Keep `Esc`/Enter footer semantics visible in the search line; restore normal footer hints immediately when search/filter ends.
- Keep Help (`?`) as the full, deliberate keymap discoverability surface; normal footer remains concise priority hints only, avoiding a permanent dashboard of badges.

**Dependencies:** Search input handling, `list_layout()`/page math, footer/search rendering tests, Escape-priority decision (§3.4), browser indicator layout (§3.10/§3.12).

**Risks:** Row-height/body math and page navigation must change together; narrow-terminal fallback must stay legible; Backspace-empty could be surprising if changed without documentation. Keep active search editing keys isolated from list actions. Layout changes need PTY/lint regression tests at 20/44/60/80/100/150 columns.

**Performance implications:** Removing an idle row reduces a fixed layout row and one render node; search line only appears when needed. No new per-frame scans; use cached labels as today.

**Browser compatibility:** Core-only; no browser API impact.

**Priority/milestone:** **P1/M20** (small interaction/layout improvement; Backspace policy needs maintainer confirmation).

### 3.2 Search followed by operations

**Classification:** Small UX improvement / new interaction feature (not a bug); current behavior is documented but creates a workflow dead-end.

**Current behavior/evidence:** PTY reproduction above: while search input is active, `s` edits the query; Enter activates result and leaves `FILTER` with the tab active; pressing `s` then refuses discard because active. `dispatch_activate` sends activate immediately; no separate “result action focus” state exists. `Enter` activating tabs is long-standing documented behavior; do not silently change it.

**User problem:** A user finds a tab to sleep/pin/close/move, presses Enter expecting the result to be actionable, and loses the ability to apply the action to that search result without re-searching or leaving context.

**Proposed solution (preferred M20 design):**
- Preserve **Enter = activate/open result**.
- Add an explicit **result-action mode** while Search is active: `Tab`/`Ctrl+...`? Recommended minimal design: make `Tab` (or a dedicated `Ctrl-A`? decide in UX task) move focus from the search input to the result list while keeping the query/search line active; show a visible `RESULT`/`ACTIONS` indicator and allow normal result actions (`Space`, `v`, `x`, `p`, `s`, `m`, `w`, `Enter`) to apply to selected result(s). `Esc`/`/` returns to editing query; query remains live. Alternative/complement: modified action shortcuts while editing (`Ctrl-S` sleep, `Ctrl-X` close, etc.) but modifier discovery/terminal conflicts make a visible focus toggle safer.
- Alternatively, add an explicit `Ctrl-Enter` “apply filter only, keep selection” if users need to leave Search without activation; test whether this is necessary once result-action mode exists. Do not make `Enter` stop activating.
- Search results must preserve stable IDs; actions use existing `dispatch_*` batch/confirmation/pending semantics; result search remains visible while actions occur; failure/retry selection rules unchanged.

**Dependencies:** §3.1 search layout/state, §3.4 Escape model, existing operation dispatch; keymap conflict review (`Tab` currently cycles focus in tui/key?). Terminal focus handling for `Tab` in input widgets may need explicit app-level capture; validate in PTY.

**Risks:** Key isolation between search input and list actions; accidental activation/closing; discoverability of mode; existing tests asserting keys typed while searching. Mitigate with explicit mode indicator, transition table, and PTY/unit tests.

**Performance implications:** No new scan; mode is a boolean/state flag; actions reuse existing dispatch path. Search filtering already cached.

**Browser compatibility:** Core/UI only; operations retain existing capability gates.

**Priority/milestone:** **P1/M20** (Phase 1 interaction contract; high everyday value).

### 3.3 Sleep and wake semantics

> **Resolved in M20 Phase 3 (§11):** real-browser probes found `tabs.reload(discardedTabId)` clears discarded state in the background without activating/focusing on Chromium 159.0.8154.112, Firefox 162.0.2 and Zen 1.28b. Existing `set_discarded {discarded:false}` now uses that path; wake no longer activates, while Enter/explicit activation still does. Bulk wake remains rejected. The baseline below is preserved as investigation history.

**Classification:** Existing behavior needing intentional product change/architecture decision; browser capability investigation.

**Current behavior/evidence:** `w` calls `dispatch_activate_tab(..., true)` → `.ActivateTab`; `dispatch_activate` for non-wake also `.ActivateTab`. Both adapters’ `activateAndWakeTab()` activates, focuses window, reloads if still discarded; `set_discarded {discarded:false}` also calls `activateAndWakeTab()` in both adapters. Unit test `operations_tests.blood:532-582` asserts wake uses activation and produces active tab. Docs (Chromium/FIREFOX/ZEN/NATIVE) describe wake via activation. Tab `discarded` is Optional; Chromium `tabs.update` has `active/pinned/muted/autoDiscardable/url/...` but no `discarded` update property; `tabs.reload(tabId)` exists and may reload a discarded tab, but whether it restores without activation/focus differs by browser and is **UNVERIFIED** here. `tabs.create` on Firefox supports `discarded:true` + title, not a wake mechanism.

**User problem:** Waking a sleeping tab unexpectedly switches focus/activates it; user wants restore-in-background by default, with activation as a separate explicit action.

**Proposed solution:**
- **Preferred product direction:** separate `wake` (restore discarded content only) from `Enter`/explicit activate (make active/focus window). Test a capability-gated wake implementation: if tab is discarded and browser supports background reload/restore without activation, call that path; if only activation can restore (or reload does not clear discarded state), explicitly report `wake available only by activating` or use a documented fallback. Do not claim background wake until verified on Chromium/Firefox/Zen real sessions.
- Add a clear status distinction (`Woke` vs `Woke and activated`) and document browser-specific behavior; M21 optional config `wake_activate`/`wake_mode` if background wake is not uniform.
- `w` on an already-awake tab remains a no-op status. Bulk wake should use same semantics; if a browser lacks background restore, batch either reports unsupported fallback or activates only with explicit caller intent—maintainer decision.

**Dependencies:** Protocol v1 additive capability/command only if a new command is needed (e.g., `wake_tab`/`set_discarded` semantic clarification); adapter real-browser probes; existing activation/discard lifecycle/id replacement handling (Chromium discard can replace IDs).

**Risks:** Browser differences (Chromium replace/reload; Firefox `tabs.discard`/reload; Zen workspace inactive tabs); treating non-activating reload as success without verifying `discarded:false`; breaking existing `w` expectations/tests. Correctness priority: keep activation fallback honest if unavailable.

**Performance implications:** Single command/event; no polling. Avoid repeated `tabs.get` loops beyond existing verification pattern.

**Browser compatibility:** Chromium/Firefox/Zen standard `tabs.reload`/`tabs.discard` documented; **background restore behavior needs a real-browser probe** (M20 implementation phase gate). Zen inactive-workspace wake is already supported per M15; active-workspace background behavior must be checked separately.

**Priority/milestone:** **P1/M20 investigation + implementation gate; M21 config if a wake-and-activate preference remains.**

### 3.4 Selection and Escape behavior

**Classification:** Correctness-sensitive UX consistency fix/decision. Transition table required before implementation.

**Current behavior (source/PTY verified):**

| Context | Current Esc priority |
| --- | --- |
| Help overlay | close Help |
| Move/Confirm/Native Group overlay/form | cancel overlay/form; clipped forms consume/ignore as designed |
| Resource view | exit Resource to tab list |
| Active Search | `clear_search()`: clears query, exits search, rebuilds/restores cursor; no separate “leave editor only” state |
| Persistent Filter (`query > 0`, not searching) | depends on view: Flat clears query; Domain Tree clears query; Native clears query (unless visual active) |
| Visual range | cancels visual range, preserves independent Space marks (Flat/Native) |
| Independent marks | Flat: only after query cleared (`Esc` clears marks when query empty); Tree/Native: not directly; must return to Flat |
| View/mode | Domain Tree: after query, exits to Flat; Native: after visual/query, exits to Flat |
| Application | Flat with no query/marks/visual: quit |

**Transition table (proposed contract, to test before implementation):**

Priority tiers: **1 modal/dialog** → **1b active text-input/search editing cancel** (preserve existing search-entry Esc) → **2 visual range** → **3 independent marks** → **4 persistent search/filter query** → **5 view/mode** → **6 application quit**. Proposed behavior by context:

| Context | 1st Esc | 2nd Esc | 3rd Esc | 4th Esc |
| --- | --- | --- | --- | --- |
| Modal/overlay | cancel/close modal | underlying context rule | — | — |
| Active Search input | exit search editor / clear query (preserve existing search behavior; do not clear marks) | underlying context (visual/marks/filter/view) | — | — |
| Flat visual + marks | cancel visual, keep marks | clear independent marks | clear persistent query (if any) | quit (if no query/other state) |
| Flat marks + query | clear marks | clear query | quit | — |
| Flat marks/no query | clear marks | quit | — | — |
| Flat query/no marks | clear query | quit | — | — |
| Flat clean | quit | — | — | — |
| Domain Tree visual (new M20) | cancel visual, keep marks | clear marks | clear query | clear Tree→Flat or quit? see decision |
| Domain Tree marks + query | clear marks | clear query | leave Tree→Flat | quit in Flat (next Esc) |
| Domain Tree clean | leave Tree→Flat | quit | — | — |
| Native visual + marks | cancel visual, keep marks | clear marks | clear query | leave Native→Flat; next quit |
| Native marks + query | clear marks | clear query | leave Native→Flat | quit |
| Native clean | leave Native→Flat | quit | — | — |
| Resource view | exit Resource | underlying Flat cascade | — | — |

Open design point for maintainer: user-listed order puts independent marks before Search; active search editor cancel should remain first to avoid accidental mark destruction while typing. If the persistent filter query is considered “search,” the table above follows the requested marks→search→view→exit ordering, with active editor as a modal input exception. Alternatively keep query-before-marks in Flat; do **not** decide implicitly. Visual cancel must never destroy independent marks; operation result selection lifecycle must remain unchanged.

**Dependencies:** §3.1/3.2 (search state/result mode), Domain Tree visual mode (§3.5), input key isolation, tests for every state pair and mode switch.

**Risks:** High test churn and muscle-memory change; destructive mark clearing if priority is wrong; modal/search isolation; `g` prefix and overlay rules. Require transition table tests, PTY tests at all modes, and explicit docs/Help updates before changing.

**Performance implications:** O(1) input state checks; no new scans. Ensure clearing marks uses existing selection cleanup (selection-size bound).

**Browser compatibility:** Core/UI only.

**Priority/milestone:** **P1/M20 Phase 1** (correctness-sensitive contract + tests).

### 3.5 Multi-tab operations and Domain Tree consistency

**Classification:** Existing behavior needs documentation + confirmed inconsistency; some features are new UX improvements.

**Current behavior/evidence:**
- Flat: `Space` marks + `v` visual range; actions use effective selection (`selected_ids_for_action`/`trigger_close`, pin, discard, move, reorder, undo); bulk confirmation for >1 close.
- Native Groups: `Space` on Browser/Window/Group toggles marks for all node tabs; `v` only starts on a Tab node and selects contiguous visible tab nodes (skipping parent nodes, anchored to tab ID); actions `native_groups_action_selection_ids` prefer effective marks/visual selection, otherwise selected node action IDs. Browser/Window/Group rows map all their tabs; collapsed descendants retain counts.
- Domain Tree: `Space` marks group/leaf; `x/p/s/m/w` call `domain_tree_action_ids()`, which returns all tabs of selected group or selected leaf only; **marks are ignored**; no `v` handling in Tree branch, no visual range; `set_view_mode(.DomainTree)` rejects when visual active; group actions cover all tabs in group even when filtered (docs confirm).
- Collapsed-parent selection: Domain Tree/Native counts/mark visuals are shown on parent headers; Hidden selection summary shows `SEL N (H hidden)`; operation selection consumed only on success, failed/skipped retained as marks.

**User problem:** Multi-tab behavior is inconsistent across views; Domain Tree cannot select arbitrary multiple tabs or use visual range and Space marks can mislead users into thinking `x/s/p/m` will act on marked tabs; users may act on a different node than intended.

**Proposed solution (M20):**
1. Make operation target rules explicit and consistent: in Domain Tree, either make effective marks/visual selection drive `x/p/s/m/w`/actions (preferred consistent model), or clearly separate node-action vs marked-action key handling and document. Preferred: Domain Tree visual mode over visible leaves/groups, effective marks/visual selection plus node/group fallback; preserve group-row action covering all group tabs when no marks/visual; show target count/confirmation as today.
2. Add Domain Tree `v` visual selection over visible leaf rows/groups as appropriate (define group-row inclusion; recommended contiguous visible tab leaves for action parity with Flat/Native, with group marks via `Space`).
3. Keep collapsed/hidden counts; actions on collapsed selected nodes must state scope (all group tabs) and confirmation; do not silently act on hidden filtered tabs when user selected visible marks—preserve existing documented group-action scope unless explicitly changed.
4. Add transition/selection tests across Flat/Tree/Native: marks only, visual only, both, collapsed group, filtered hidden, replacement/closure, pending/failed operation retry, bulk confirmation, mode switch.
5. Bulk sleep/discard/pin/close/move/wake already exist; add wake semantics from §3.3 and ensure all views offer same available action set/capability errors.

**Dependencies:** `core/domain_tree.blood`, `core/selection.blood`, `ui/input.blood`, `core/move.blood`; Escape priority (§3.4); operation batch/pending lifecycle.

**Risks:** Wrong-target actions if target precedence is ambiguous; group-row actions covering hidden tabs (existing behavior) vs marked selection; user confusion. Add explicit status/confirmation target counts; never dispatch optimistic/unvalidated actions.

**Performance implications:** Effective selection is already selection-size bounded; Domain Tree node map/caches exist. Avoid scanning all tabs on each render; derive visual range from visible nodes and IDs; refresh cached counts on selection changes only.

**Browser compatibility:** Existing operations remain capability-gated; no per-view protocol changes; bulk close/move/order semantics unchanged.

**Priority/milestone:** **P1/M20 Phase 3** (consistency/correctness; Domain Tree visual/multi-select explicitly requested).

### 3.6 Copy and paste tabs

**Classification:** New feature + architecture decision; split internal buffer vs OS clipboard.

**Current behavior/evidence:** No copy/paste command in protocol, core or UI; `Tab` has title/url/group_id etc.; `p` is already **pin** in Flat/Tree/Native, so Vim-style `p` paste conflicts. Terminal capability `osc52` exists in `terminal.Caps`/host clipboard helpers, but app does not expose clipboard read/write; no OS clipboard read API is standard/safe in terminal (OSC 52 is write-oriented and terminal-dependent). Browser adapters do not implement `tabs.create` or `tabs.duplicate` commands. M14 Design C already recommends explicit Copy-to-browser as separate capability-gated feature retaining source, never calling it Move; cross-instance URL recreation loses history/session/opener/container/group properties.

**Proposed solution (M21 unless M20 prioritizes quick internal yank):**
- Introduce a UI-independent **internal yank register** in core/frontend session for `y` (yank selected/marked tab references, optionally URL/title); decide scope (one tab vs marked/visual selection), show copied count/status, never persist across process unless explicitly requested later.
- OS clipboard write (URL text) via OSC 52 or platform clipboard helper behind capability flag; never assume terminal clipboard works everywhere; document terminal support and fallback to internal buffer/status. Reading arbitrary OS clipboard is not portable in terminal; if OS paste needed, provide explicit paste prompt/CLI/platform adapter rather than shelling out silently.
- Copying a tab reference internally can support paste/duplicate within BloodyTabs when destination supports `create_tab`/`duplicate_tab`; **tabs.create** (URL + destination window/index/active/pinned, optional Firefox `discarded`/`title`/container) and **tabs.duplicate** (browser-native duplicate; behavior verified per browser) require additive protocol v1 capabilities/commands and adapter real-browser verification.
- Resolve key conflicts: `p` remains pin unless maintainer explicitly remaps; propose `y` yank and a non-conflicting paste/duplicate command (e.g., `P`/`Y` or explicit action menu) in keymap design; preserve Vim expectations where possible and document exceptions.
- Cross-browser "copy to browser/window" (M14 Design C) remains a separate explicit capability-gated feature (new destination browser/window choice; source untouched; property-loss/partial-failure reporting); never overload `m`/BUG-057 move semantics.

**Dependencies:** protocol/additive capability design; adapter create/duplicate APIs + browser probes; clipboard/OSC52 host/terminal support; keymap decision; selected/marked range semantics; M21 config/keymaps.

**Risks:** Duplicate tabs/tab storms without explicit confirmation/caps; wrong destination/window/browser; loss of session state/group/container properties; terminal clipboard limitations; key conflict with pin; security/privacy of clipboard contents. Preflight URL validity/capability; bounded template/batch size; clear copy vs move wording; no automatic destructive source close.

**Performance implications:** Copy/duplicate dispatch only on explicit user action; no polling; batch confirmation/caps; clipboard serialization bounded; avoid per-row copies/buffers.

**Browser compatibility:** `tabs.create`/`tabs.duplicate` documented standard Chrome/Firefox; verify real Chromium/Firefox/Zen behavior (Firefox extra create properties require permissions; Zen workspace/active constraints; Chromium `tabs.duplicate` active/index/opener behavior). OSC 52 availability varies; no browser API for OS clipboard.

**Priority/milestone:** **P2/M21** (M14 copy design preserved; internal yank may be a small M20/M21 UX add if approved, but cross-browser copy remains capability-gated).

### 3.7 Editing tabs (rename/title/URL)

**Classification:** Browser capability investigation; mostly rejected/deferred new features.

**Current behavior/evidence:** `Tab.title` and `Tab.url` are display/protocol fields; no edit command/overlay in protocol/core/adapters. Chromium/Firefox `tabs.update` supports URL navigation, active/pinned/muted/autoDiscardable etc.; neither exposes a standard general rename-title API for existing tabs. Firefox `tabs.create({discarded:true,title})` can set a title only at creation of a discarded tab (M14 verified), not rename a live tab. URL update navigates the page (destructive navigation, loses page state/history semantics if `loadReplace` not set; restricted URLs differ by browser); title is derived from page, so an app-side “renamed title” would be display-only and conflict with authoritative browser title events. No content scripts or host permissions exist; adding them would violate the project's thin-adapter/minimal-permission architecture without strong justification.

**User problem:** Users may want to rename a tab for clarity or change URL/navigate; current UI only displays browser title and searches URL.

**Proposed solution:**
- **Reject/defer independent tab title rename** (unless a future browser standard API appears): document honestly that browser page title is authoritative; do not fake persistent names in config without a clear separate bookmark/alias feature (not requested).
- **URL navigation** may be offered later as an explicit capability-gated `navigate_tab`/`update_tab_url` command with confirmation (warn page state/history; validate http(s)/allowed URL; handle privileged URL rejection; pending confirmation via `tab_updated`/snapshot). This is **not** metadata editing; keep separate from copy/paste and never expose as “rename URL” misleadingly.
- If URL editing is prioritized, use an input overlay with pre-filled current URL, validation, explicit `Navigate` confirmation, Esc cancel; no mutation before confirmation; show browser restriction errors clearly. Initial M20/M21 scope decision required; likely M21 if prioritized.

**Dependencies:** protocol additive command/capability + adapters real verification; modal/form safety patterns from M19; no content scripts; maybe config keymap later.

**Risks:** Wrong-tab navigation/data loss of page state; privileged URL rejection differences; title drift after navigation; user confusion between display alias and browser title; security (javascript:/data:/file: restrictions). Do not implement speculative editing.

**Performance implications:** Only explicit command/one snapshot/event; no polling. Input overlay constant cost.

**Browser compatibility:** `tabs.update({url})` standard Chrome/Firefox; URL scheme restrictions differ (Firefox blocks chrome/javascript/data/file/privileged; verify Chromium); title rename unsupported standard for existing tabs.

**Priority/milestone:** Title rename **rejected/deferred**; URL navigate **P3/M21 optional** only after capability/UX approval.

### 3.8 Media and audio management

#### 3.8.1 Mute and audio state

**Classification:** New capability-gated feature; browser capability investigation; protocol additive.

**Current behavior/evidence:** `Tab.audible: Option<bool>` exists in `domain/tab.blood`, protocol decode, mock/adapters; adapters map `tab.audible`; `ui` status displays `Audible`, search supports `is:audible`, discard safety blocks audible tabs, and `tab_updated` detects audible changes. No `muted`/`mutedInfo` fields, no mute command, no mute UI/filter/sort/view. Both adapters have `tabs` permission and standard WebExtension `tabs.update({muted})` / `Tab.mutedInfo` are documented by MDN/Chromium; **current verified browser versions need a real capability probe** before claiming uniform support. Audible is not the same as muted: a muted tab can still be audible-producing; unknown/missing differs from false. “Recently audible” is not exposed by standard APIs without local observation/history and would need bounded in-memory tracking.

**User problem:** Users cannot mute noisy tabs or isolate muted/audible tabs; `Audible` status is only a row label/filter, not a management surface.

**Proposed solution (M21 Phase 2 after capability probe):**
- Extend additive protocol v1 with optional `muted: Option<bool>` and optionally `muted_reason`/`muted_info` (or a compact `MutedInfo` struct with `muted` + reason) capability-gated flags (`tab_mute`, `tab_muted_state`); adapters map `tab.mutedInfo.muted`/`reason` and emit updates on changes; old adapters omit/flags false.
- Add `set_muted` command capability-gated (`tab_mute`) with pending/authoritative `tab_updated` confirmation, active/bulk/visual support, safe disconnect/timeout cleanup; preserve selection/retry semantics. Keep `muted` and `audible` distinct in model/UI (`Audible`, `Muted`, `Audible · muted`), never infer muted from audible or vice versa; avoid fabricating recently-audible timestamps.
- Add search operators (`is:muted`, maybe `is:audible` existing; `is:silent` only if explicitly defined) and optional sort/filter/view.
- Keep default ordering unchanged; offer `is:audible`/`is:muted` filter or dedicated Audible/Media view rather than silently moving tabs; do not make audio highlight/order default without maintainer decision.

**Dependencies:** real Chromium/Firefox/Zen probes for `mutedInfo`/`tabs.update({muted})`/events; additive protocol/mock/adapters/tests; M21 view/keymap config if user defaults.

**Risks:** Browser differences/unknown states; update events may not carry full muted state (adapters currently map full tab on change; add change keys); replacement IDs; bulk mute on disconnected/unsupported tabs; UI clutter/highlight overload. No content scripts required for mute.

**Performance implications:** Only event-driven updates needed (no polling); store optional bool in TabRow/protocol; pending dispatch existing model; benchmark snapshot size/event path.

**Browser compatibility:** Chrome/Firefox standard WebExtension tabs mute APIs likely; **verify verified versions**; Zen workspace inactive-tab behavior needs probe; muted tabs still may count as audible.

**Priority/milestone:** **P2/M21** (capability probe M20 late/M21 Phase 1; mute is feasible, media controls not).

#### 3.8.2 Media controls (play/pause)

**Classification:** Browser capability investigation; likely rejected/deferred due architecture.

**Current behavior/evidence:** No media control fields/commands/UI; adapters only map `audible`/`discarded`/`loading`; no content scripts/host permissions; no page scripting permission. Standard WebExtension tab APIs have no documented `media.play/pause` method; control requires content script/page injection (`scripting.executeScript`/`tabs.executeScript`) or privileged/media-session integration, which conflicts with the thin-adapter, no-content-script/minimal-permissions principle and would need broad host permissions. Muted control via `tabs.update({muted})` does not pause playback.

**User problem:** User wants play/pause controls and a media view; current browser-API boundary cannot reliably provide them.

**Proposed solution:**
- Do not add content scripts/host permissions or speculative page injection in M20/M21 core. Document media play/pause as **unavailable/unreliable with current architecture/browser APIs**; offer mute/unmute (standard tab API) and activation to the tab instead.
- If future product priority explicitly approves a page-injection/media-controls capability, treat it as a separate security/permission architecture project with opt-in host permissions and real-browser tests; do not silently expand manifests.

**Dependencies:** explicit maintainer architecture decision, new permissions/content scripts, security review, browser experiments; not required for M20/M21 core.

**Risks/security:** Page injection, permission escalation, site incompatibility, CSP/media isolation, security review burden. **Performance:** no polling if ever considered; would be event-driven per active media only. **Browser compatibility:** not standard across browsers; likely unsupported without injection.

**Priority/milestone:** **Deferred/rejected for core roadmap; M22+ separate investigation only if explicitly prioritized.**

#### 3.8.3 Dedicated Audible/Media view

**Classification:** New feature/UX improvement; evaluate after mute/audio metadata capabilities.

**Current behavior/evidence:** `is:audible` search/filter exists; no dedicated view (`a` unused globally, but `a` is **Add tabs to group** inside Native Groups; `m` is move; `r` resource; `t/T` Tree/Native). `Tab.audible` state is refreshed by events; mock fixture has one audible tab. Empty/no-audible state can reuse existing filtered-empty patterns.

**User problem:** Users want a rapid view of currently playing/audible/muted tabs, ownership, and controls without building a search query.

**Proposed solution (M21 after mute capability):**
- Prefer first a saved/filter shortcut/view using `is:audible`/`is:muted` predicates over a separate data model; optionally add a lightweight view (working name **Audible/Media** or **Activity**) that lists audible/muted tabs with browser/window/group ownership, status, Mute/Unmute actions, activation, and maybe `Muted`/`Audible` sort/filter. Do not duplicate tab state; derive from existing visible/snapshot/event cache.
- Naming/key decision unresolved: `a` conflicts with Native Groups `a add`; consider `A` or route only from Flat/Tree with explicit mode context. Avoid a hidden context-dependent key collision; document/Help.
- If media play/pause remains unavailable, do not show fake play/pause controls; label view **Audible** (or **Media** only when media state exists) and show only honest state. Do not highlight/auto-sort audible tabs in default Flat view without explicit preference; default view remains calm.
- No extra polling; audible changes arrive through existing `tab_updated` events; if “recently audible” is desired, bounded in-memory observation (e.g., last N seconds) must be explicitly labeled, not fabricated as browser state.

**Dependencies:** §3.8.1 mute fields; optional config/view defaults; keymap conflict decision; view layout/search/footer design.

**Risks:** Key conflict `a`; UI clutter/duplicate view; false expectations for media control; inactive tabs/Zen audibility reporting; stale `audible` values if adapter fails to map updates. **Performance:** same cached rows; viewport-only draw; no polling; derived counts.

**Browser compatibility:** `audible` already mapped in Chromium/Firefox/Zen; muted requires probe; media paused/playing state not exposed reliably without injection.

**Priority/milestone:** **P2/M21** (after mute state; scope minimal Audible view, no fake media controls).

### 3.9 Domain Tree / Native Groups UX

#### 3.9.1 Hierarchy presentation

**Classification:** Small/medium UX improvement + design decision; preserve M19 Phase 6 work unless explicitly superseded.

**Current behavior/evidence:** Both views use cached branch bits and `hierarchy_prefix()` (`├`/`└`/`│`) plus ASCII `-`/`+` fold controls; parent rows bold/raised; Native has Browser→Window→Group→Tab indentation, tabs depth 3 vs ungrouped depth 2; M19 tests/PTY assert connectors and no double-arrow rows. `core/native_groups_view.blood` renders prefixes with `text_cells`; browser prefixes repeated on group labels/titles; `row_display_title` also prefixes `[chr1]` on tabs when multi-browser. Domain Tree groups use connectors for leaves and labels with `[browser]` when multi-browser.

**User problem:** Connector lines may add visual noise and consume cells; browser identity is repeated on every tab; window/group rows can look too similar; user leans toward indentation-only and wants clear window/group/tab distinctions and coherent grouped-tab blocks.

**Proposed solution (M20 design pass; do not remove connectors without evaluating):**
- Recommendation: **remove connector-line glyphs from the default hierarchy** and keep indentation-only hierarchy with stronger parent styling: Browser as top boundary/section row (quiet label + badge/colour accent plus text/shape cue), Window row slightly stronger/header-like, Group row same parent family indented one level with a distinct group marker/label (e.g., `GROUP`/`[group]` or a shape), grouped tabs indented one level inside Group, ungrouped tabs at Window child level (not inside Group); grouped tabs remain contiguous blocks (already built from `group.visible_indices` before free tabs). Keep optional connectors only if a later visual experiment/user setting justifies them (M21 config).
- Deepen only group/tab level relative to window, not accidentally entire browser/window hierarchy; preserve `text_cells`/CJK width, responsive column thresholds, fixed right-side counts/markers.
- Browser identity: show full/compact browser label once at Browser/domain/window boundary; **do not repeat `[chr]`/`[Zen]` on every leaf**; use qualified window/group headers and subtle boundary accent (never color-only; include text/badge) for multi-browser. In Flat Mode, qualified window headers (`WINDOW chr1:1`) and browser roster belong in header/footer; remove per-row prefixes after verifying no ambiguity in filtered subsets.
- Clarify window IDs as opaque browser IDs (not ordinal counts) in labels/Help; `WINDOW 1` from Zen vs Chromium larger id is expected.
- Evaluate readability with real 80/100/60/44/20-col PTY snapshots and lint; preserve no double-arrow, collapsed counts, accessible shapes.

**Dependencies:** M19 hierarchy tests/PTY/documentation, `hierarchy_prefix`/branch bits, responsive thresholds, multi-browser identity labels, default collapse policy (§3.9.3).

**Risks:** Removing connectors may reduce traceability on deep trees; tests/PTY expectations change; indentation depth may consume narrow width; could regress 20-col readability. Mitigate with indentation widths capped/compact mode, visual review at sizes, and tests. Do not silently remove M19 implementation; record explicit decision/phase.

**Performance implications:** Removing connector string rendering reduces per-row text/prefix work; indentation can use static spaces/cached counts; no per-frame scans; still viewport-only. Benchmark both variants if changing layout; keep `text_cells` ASCII fast path.

**Browser compatibility:** None browser-specific; grouping model unchanged.

**Priority/milestone:** **P1/M20 Phase 2** (visual hierarchy pass; maintainer approves indentation-only direction).

#### 3.9.2 Group appearance

**Classification:** Small UX/visual improvement + design decision.

**Current behavior/evidence:** Native Groups already renders group rows bold/raised with `title`/`Untitled group`/`Unknown group`, counts (`visible of total tabs`), meta `color <name> · browser expanded/collapsed`, pending/offline/ambiguity markers; group ID/membership from authoritative `Tab.group_id`, tabs contiguous by build order (`groups` then free ungrouped tabs per window). Flat view only shows native-group membership through search/filter and cached metadata (`group_search_text`), no visible group row/column; Domain Tree is independent virtual domain grouping and never mixes native groups.

**User problem:** Groups should look like window headers at one deeper hierarchy level, have consistent BloodyTabs identity rather than relying on browser colors, and make grouped tabs coherent; users may want group visibility in Flat.

**Proposed solution:**
- Keep group rows visually in the same parent-header family as Window rows with clear indentation/height difference (e.g., Window header + Group subheader; bold label, secondary metadata). Show group title/label and counts; don’t use native group color as the primary identity/background; display color only as secondary metadata (or omit by default if clutter; M21 config preference). Do not map native color to BloodyTabs accent themes; remain readable in `NO_COLOR`.
- Keep grouped tabs contiguous under group in source/visible sort order; ungrouped tabs remain a distinct sibling section; collapsed group shows counts/right-side mark counts. Add explicit state distinction: native browser collapsed vs TUI fold (already separate; keep).
- Flat Mode group visibility: propose a compact optional marker/label (e.g., `[Work]`/`G` next to title/status) only when group metadata is known and width permits, or a detail/filter view; do not add a wide always-on column, do not synthesize groups from domains, and keep `group:`/`is:grouped` search as fast path. Defer default presentation to maintainer/UX decision.

**Dependencies:** §3.9.1 hierarchy, §3.9.3 collapse, Native group capability/ambiguity states, responsive layout.

**Risks:** More visual noise/truncation at narrow widths; color accessibility; confusing “Unknown group” vs ungrouped; group row actions affecting hidden tabs. Keep explicit labels/status, no color-only cues.

**Performance implications:** Use cached group labels/metadata/counts; no per-row membership scans; Flat marker only reads cached `TabRow.group_membership`/group metadata.

**Browser compatibility:** Native groups only where capability flags true; metadata-unavailable/membership-only/ambiguous remain honest; Zen duplicate group IDs remain blocked; Firefox containers/Zen workspaces are distinct (see §3.9.7).

**Priority/milestone:** **P1/M20 Phase 2** (part of hierarchy pass; Flat group marker P2/M21 if approved).

#### 3.9.3 Default collapse behavior

**Classification:** Architecture/product decision; M19 PI-07 now has new user preference. Re-evaluate explicitly; do not silently overwrite old retained-expanded decision.

**Current behavior/evidence:** `DomainTreeCache.collapsed` and `NativeGroupsCache.collapsed` initialize empty sets; all groups/windows/browsers expanded; user can fold with `h/l/Enter`; collapsed keys valid-pruned on rebuild; filtering rebuilds visible nodes but collapsed set still hides children if parent in collapsed; tests/PTY assume expanded defaults. M19 Phase 6 evaluated preserve-expanded vs default-collapse vs adaptive vs preference and retained expanded; no persistence. New user preference states trees collapsed by default everywhere.

**User problem:** Large hierarchy views show too many rows initially; user wants overview-first collapse; needs explicit predictable expansion/filter behavior.

**Proposed policy options (recommended):**
- **Domain Tree:** default all domain groups collapsed; domain row is a useful summary (counts, marks/meta). Expanding shows leaves. Filter/search auto-reveals matching leaves/domains regardless of user collapse state during active query, then returns to saved collapse state on clear (without mutating saved state). Selection of collapsed/marked items retains right-side counts; operations on group still cover all tabs with count/confirmation.
- **Native Groups:** default Browser rows visible/expanded one level to Window rows; **Windows collapsed** so initial screen shows browser → window overview (counts/groups/metadata), not every tab/group. Expanding a Window reveals its Group rows; **Groups collapsed by default** and expand to member tabs. Ungrouped tabs are children of Window (depth 2) and appear when Window expanded; grouped tabs are children of Group (depth 3) and appear when both expanded. This satisfies “collapsed by default” for content while retaining useful first screen. Alternative (if maintainer prefers true all-levels collapsed) Browser rows collapsed shows only browser names; this is less useful and hides windows/groups entirely—reject unless user insists.
- Provide session-level Expand All / Collapse All controls (key choice to be decided without colliding `z` native collapse, `c/a/d/R/C/X`; avoid hidden context key; candidates reserved for M20 keymap review) and remember expansion state for the session; persisted defaults in M21 config.
- Filtering/search must not silently lose matches: active query overrides collapse for matching paths (or auto-expands matches), with clear visible filtered counts; clearing restores prior expansion. Selecting a hidden descendant/search result should reveal its path if needed without destroying marks; preserve existing stable group/window keys.
- Marks/visual hidden under collapsed ancestors remain counted and visible via `SEL N (H hidden)`/parent counts; operations confirm hidden target scope.

**Dependencies:** M19 tests/Phase 6 decision record, `set_view_mode`, filter rebuild, node key stability, `core/state`/`domain_tree`/`native_groups_view`, persistence M21.

**Risks:** Discovery cost/extra keystrokes; users with few tabs may prefer expanded; collapse state changes on filter/selection can surprise; hidden marks/operations risk wrong assumptions; test churn. Document clearly in Help/footer; maybe M21 config `collapse_default` per view to preserve choice.

**Performance implications:** Fewer rendered nodes on first paint and navigation; expanding splices nodes using cached indices; no full scans per frame. Fix filter auto-reveal via explicit filtered node expansion; benchmarks for collapsed vs expanded and filter.

**Browser compatibility:** TUI-only collapse; no native browser calls; `z` in Native remains separate native collapse/expand.

**Priority/milestone:** **P1/M20 Phase 2** (recommended default policy + tests; maintainer sign-off before flipping defaults; M21 persistence/config).

#### 3.9.4 Group operations

**Classification:** Existing functionality + missing workflow features; capability-gated.

**Current behavior/evidence:** Native Groups supports `c` create group from marks/selected tabs, `a` add selected/marked tabs to existing group (picker in same browser/window, metadata/ambiguity guards), `d` remove selected tabs from group (`remove_tabs_from_group`), `R` rename, `C` color, `z` native collapse, `X` remove group/ungroup all (confirmation; tabs stay), plus `x/p/s/m/w` node actions for browser/window/group/tab. Domain Tree group actions are virtual domain groups only (`x/p/s/m/w`) and do not modify native groups. There is no explicit “close group contents” separate from closing all node tabs (works via x), no group-level “sleep/pin” beyond generic node actions (works), no move group to another window/group via `tabGroups.move` protocol (not implemented; `tabGroups.move` documented in current MDN but real-version support must be probed), no create group + move from Flat, no move tabs to new group within move picker.

**User problem:** Group management is only available inside Native Groups view; user wants rename/close/pin/sleep/move/collapse/remove/add/create workflows from main view and predictable whole-group scope.

**Proposed solution:**
- Preserve existing capability-gated group commands; improve labels/visibility/confirmations and make group action scope explicit (especially filtered/hidden members) in both Native Groups and future Flat.
- Add an explicit group-action menu/overlay or context actions rather than overloading arbitrary keys; ensure `R`/`C`/`z`/`X`/`c`/`a`/`d` remain discoverable in Help and only shown when capabilities/same-window/ambiguity allow.
- For “move group”/“move group tabs”: evaluate `tabGroups.move` (new capability `tab_group_move`, capability detection `typeof tabGroups.move === 'function'`) on Chromium/Firefox/Zen real builds; preserve same-window/cross-window rules, Zen duplicate/mirror ambiguity blocking, destination normal-window only; fallback to explicit tab move sequence only if approved (not falsely atomic).
- “Create new group and move tabs into it”: implement as existing `create_tab_group` on selected same-window tabs (already supported) surfaced through Flat move/group action; optional group picker after create.
- Group close/pin/sleep/move remain existing batch operations with confirmation and skip/failure reporting; no new browser API needed beyond capability flags.

**Dependencies:** native group capabilities/overlay, move picker redesign (§3.9.5), Flat group marker/action exposure, possible additive `tab_group_move` protocol capability/command, real-browser probes, M20/M21 priority.

**Risks:** Cross-window/cross-browser group operations (browser `tabs.group` can move tabs; current adapters reject cross-window to avoid surprise); Zen mirroring; partial failures leaving tabs/groups; discovering group move support varies; UI key clutter. Keep explicit errors and no cross-window guess.

**Performance implications:** Commands event-driven/pending; no polling; group metadata/counts cached; move group pending tracking similar existing group operations; cap batch.

**Browser compatibility:** Existing five group commands verified Chromium/Firefox/Zen same-window (Chromium/Firefox full; Zen experimental mirror caveat); group move needs verification; Firefox containers remain separate; Zen workspace unaffected.

**Priority/milestone:** **P1/P2 M20** for surfacing existing group ops/consistency and explicit confirmation; **M21** for new group move capability/Flat integration after probes.

#### 3.9.5 Group movement from Flat Mode

> **Resolved in M20 Phase 3 (§11):** Flat move picker now offers same-browser/same-window existing native groups and `+ New Group` using existing `add_tabs_to_group`/`create_tab_group`, with `+ New Window` kept last and mixed-window/cross-browser/ambiguous/pending/metadata-invalid targets omitted. Whole-group `tabGroups.move` was probed but is not exposed (Zen fails/mirrors per BUG-056). The baseline below is preserved as investigation history.

**Classification:** New feature/workflow improvement + architecture extension of move picker; preserves BUG-057/no cross-browser native move.

**Current behavior/evidence:** `build_move_targets_for()` emits only destination windows in source browser plus `New Window`; `MoveSequence` has `destination_window` and only `MoveTab`/`MoveTabToNewWindow`; `open_move_overlay_for_ids` captures selected/marked IDs and source browser/window. No group target/list; `m` from Flat cannot move/add to native group; Native Groups `a` adds selected tabs only in same window to group. Cross-browser move/reorder skips other-instance tabs (BUG-057).

**User problem:** User wants `m` in Flat to move to window, existing group, new group; create group as part of move; preserve browser ownership and clear unsupported cross-browser actions.

**Proposed solution (M20 design/prototype; implementation staged):**
- Extend move destination model to a typed target set: `Window` (existing/new), `Group` (same browser + same source window, with group title/count/metadata/ambiguity/capability state), and `New Group` (create group from selected tabs in source window, optional title/color over existing capability-gated create flow). If tabs from multiple windows are selected, group targets must be disabled/clearly marked “move to window first” (do not silently move tabs across windows for grouping); window targets remain current behavior. Cross-browser selections remain explicit skip/ownership rules.
- For group target, use existing `add_tabs_to_group` after preflight (all source tabs same window as group; metadata/pending/ambiguity checks); show sequential/pending semantics and partial results; `New Group` reuses `create_tab_group`; no new protocol needed for same-window group destinations. If later group move/cross-window desired, add separately verified `tab_group_move` or explicit move-then-group sequence with honest non-atomic status; never pretend atomic.
- Keep `New Window` ordering; fix `＋` glyph and add clear target type/group metadata columns; capability-gate unavailable targets; preserve stable selection and refresh when groups/windows change.
- Flat UI discoverability: `m` picker group targets can expose group support without adding a group column; optional group marker in rows (§3.9.2).

**Dependencies:** §3.9.2/3.9.4 group metadata/picker helpers, `core/move.blood` overlay/layout/refresh/pending, `core/operations.blood` add/create group confirmation, protocol existing group capabilities, tests/benchmarks, keymap/Help.

**Risks:** Move picker complexity/overlay height/scroll/layout at small terminals; wrong-target if group/window identity stale; mixing window and group moves across selection; cross-window/ambiguous group behavior; potential confusion with existing `a` action; performance scanning groups/windows per confirm (use cached NativeGroupsCache/window counts only for source window). Provide explicit target labels/counts and refresh on events.

**Performance implications:** Build group targets only from cached view/window/groups for captured source browser/window; no per-frame scans; pending move sequence event-driven; preserve current open/switch benchmarks; validate observer updates.

**Browser compatibility:** Existing group add/create same-window capabilities; Zen ambiguity remains disabled; group move action separately gated; Firefox containers not groups.

**Priority/milestone:** **P2/M20 late or M21 Phase 1** (valuable but depends on move picker/layout/group UX; do not cram into M20 Phase 1).

#### 3.9.6 Whole-window operations

**Classification:** Mix of existing partial operations + new feature/capability investigation.

**Current behavior/evidence:** Flat has per-window section headers but no focusable window rows; Native Groups Window nodes support `x/p/s/m/w` via `native_groups_action_ids()` (all tabs in window), with close confirmation for >1; Domain Tree has no window dimension. There is no direct `close_window` protocol command/capability; `windows.remove` is standard WebExtension API (MDN), but not currently invoked; existing `window_focused` command exists. Moving/pinning/discarding/sleeping all tabs sequentially already works with batch semantics/confirmation but is not atomic; moving window tabs uses existing sequential MoveSequence; TUI fold of window is Native Groups TUI-only.

**User problem:** User wants explicit whole-window close/move/sleep/pin/collapse/operations from main view with clear semantics and safety.

**Proposed solution:**
- Expose window actions explicitly in Native Groups window rows (already generic `x/p/s/m/w`; add clear action hints/confirmation and docs), and consider a Flat window-select/action surface (e.g., selecting a window header or `W`? key decision) rather than making headers accidentally selectable during tab navigation.
- Add capability-gated `close_window` command using `windows.remove` only if approved: capability `close_window`, only normal windows (avoid devtools/popup edge cases), explicit confirmation showing window ID/tab count/browser, authoritative confirmation by window disappearance/tabs closed/snapshot, timeout/disconnect cleanup; never claim success from command response alone. No API for closing window atomically with custom behavior; browser can prompt/block.
- Whole-window move: no standard `windows.move` across windows; moves must be sequential tab moves (existing MoveSequence) and honest about partial failures; whole-window sleep/pin use existing batch operations; collapse is TUI-only; focus uses existing `focus_window` protocol command (currently unused because activation also focuses; could expose explicit focus without activate if useful).
- Cross-browser/window ownership every operation source-browser scoped; skip/reject unsupported/disconnected; preserve selection on failure.

**Dependencies:** capability/protocol additive `close_window`, real browser verification of `windows.remove`/events; Native/Flat header navigation UX decision; existing batch/MoveSequence; confirmation overlay.

**Risks:** Closing wrong/entire window (data loss/prompt); browser close confirmations/interstitials; window removal events/multiple tab closures ordering; async window IDs/stale target; no atomic multi-window operations. Require explicit confirmation and identity revalidation.

**Performance implications:** Window close is one command + event reconciliation; no polling; batch tab ops existing bounded pending cap; window section caches already exist.

**Browser compatibility:** `windows.remove` documented Chrome/Firefox; actual events/behavior (including `onRemoved` and tab closure events, headless prompts) need real Chromium/Firefox/Zen tests; Windows only normal? verify. Zen window-sync/workspace interactions make whole-window operations especially risky for mirrored tabs; consider disabled/experimental for Zen until verified.

**Priority/milestone:** **P1/P2 M20** for exposing existing window batch operations/consistent scope; **P2/M21** for additive close-window capability if approved.

#### 3.9.7 Native hierarchy and browser differences

**Classification:** Browser capability investigation / architecture decision; preserve honest distinctions.

**Current verified facts/evidence:**
- **Chromium 159:** standard `tabs`, `windows`, `tabGroups`, `sessions`, `storage`, `alarms`, `nativeMessaging`; profile-scoped extensions; native tab groups with same-window membership; window IDs opaque session integers; real tests cover all five group commands, cross-window reject, etc. (`docs/CHROMIUM.md`, `docs/BROWSERS.md`, M14).
- **Firefox 162:** same shared Gecko adapter; standard windows/containers (`cookieStoreId` with `cookies`/`contextualIdentities` permissions if requested), tab groups via `tabGroups`; verified same-window group commands; `tabs.duplicate`/create documented standard (not yet implemented); no global cross-profile API; profiles isolated. Containers are tab-level identity (`cookieStoreId`) not tab groups/windows; current manifest does not request container permissions and model does not map `cookieStoreId`.
- **Zen 1.28b:** shared Gecko adapter plus `runtime.getBrowserInfo().zen`; **no public workspace API/workspace ID**; `tabs.query({})` returns only active workspace; known inactive tabs resolvable by `tabs.get`; `tabGroups` metadata lacks workspace ID; `zen.window-sync.enabled=true` mirrors tabs/groups across windows with duplicate raw group IDs and different WebExtension tab IDs; BUG-056/BUG-065 open; supported inactive-workspace operations limited (activation/close/discard/wake/group metadata/remove known tabs; pin/move/new window/create/add rejected outside active workspace per BUG-068); internal `gZenWorkspaces`/DOM APIs forbidden/unstable. Zen “folders”/workspaces are not exposed as public WebExtension objects; do not treat them as tabs groups or synthesize logical mirrors.
- **Firefox/Zen differences:** Gecko group events create-before-membership/intermediate updates; Chromium membership-before-create; both shared adapter code handles and core converges. Cross-window pinned move semantics differ legitimately (Chromium unpins; Gecko preserves pin at valid pinned index). Containers are separate from tab groups/windows; no common abstraction until explicit capability fields are designed.

**Proposed capability model (architecture):**
- Keep existing concepts distinct: Browser instance/window/native tab group/tab; optional `browser_organization` capability information can describe browser-specific features (e.g., `tab_groups` existing flags, future `containers` with `container_id`/label, future `workspaces` only if public API). Do not force containers/workspaces/groups into one `group_id` or NativeGroup record; UI views/filters should label “containers” or “workspaces” only when capability is truly reported.
- Add `cookieStoreId`/container metadata only as an additive protocol capability/tab optional field if Firefox container support is prioritized (requires manifest permission `cookies`/`contextualIdentities`, security/UX review, tab creation/move/duplicate semantics, no cross-container assumption). Show containers as a distinct property/filter, not as native tab groups.
- Zen workspaces/folders remain **unsupported via public API**; retain experimental label, ambiguity blocking, `zen.window-sync.enabled=false` guidance, and upstream tracking (BUG-056/BUG-065). No workspace ID/protocol field until upstream stable API + canonical/mirror semantics exist (M14).
- If tab groups / containers / workspaces later coexist, model separate capability flags and view/filter labels; never imply all browsers expose equivalent organization or that native move crosses browsers.

**Dependencies:** adheres to protocol v1/additive capability rules; real browser probes/manifests for any new permission; adapter thinness; docs/Help.

**Risks:** False equivalence/wrong-target mirror operations if abstracted too aggressively; permission creep for containers; upstream API changes. **Performance:** capability flags/optional fields only; no extra browser queries unless capability/view requested; no polling.

**Priority/milestone:** Capability clarification/documentation **P1/M20**; container support/optional workspace integration **later M21+** only with explicit scope/probes; Zen workspace remains deferred/blocked.

### 3.10 Browser visibility and view organization

**Classification:** Existing behavior needs documentation + small UX improvement; multi-hide/persistence is new feature/decision.

**Current behavior/evidence:** `state.browser_filter_id` single active filter (all or one instance) cycled by `b`; applies to Flat/Domain Tree/Native Groups via shared visible rebuild; Resource uses active browser's metrics (`sync_legacy_browser_mirror`, `rebuild_process_order`); hidden other-browser count shown in persistent indicator; disconnected browsers remain in roster with `○`/`(off)` and cached state during grace; retirement removes them and clears filter (`events.blood`). Filter is session-only, global across views, not per-view. No multi-hide/show list; no separate “hidden vs disconnected” UI state beyond offline marker and hidden count.

**User problem:** Users want browser visibility toggle/minimize and clear difference between hidden in BloodyTabs and disconnected/closed; browser selector should be visible and understandable; preserving view/filter state when returning.

**Proposed solution (M20 small + M21):**
- Keep `b` quick cycle as primary M20 behavior; clarify copy/Help: `b` filters the presentation; an offline browser is still connected-state cached until grace retirement; hiding never disconnects extension or closes tabs. Show/filter state in footer/search line and roster; make active filter clear at narrow widths.
- Do not add multi-browser hide toggles in M20 without evidence; evaluate M21 optional `browser_visibility` session state (hidden IDs distinct from disconnected/retired, preserved across views, with `Show hidden` status and config defaults). If introduced, never persist hidden state as “disconnected”; provide clear “hidden by you” vs “offline” wording.
- Browser selector visible in proposed search/footer line right side with text markers (`[chr1]●`, `[ffx2]○`) and active filter indicator; clickable only if optional selective mouse layer approved later (currently mouse capture disabled).
- Per-view state restoration: existing selection/filter/query shared state is preserved; explicit per-view browser filter restoration is not implemented and should be configurable later only if user evidence justifies; keep global filter by default to avoid “tabs missing” confusion.

**Dependencies:** §3.1 layout/footer, §3.12 wireframes, `core/browsers` filter/lifecycle, M21 config.

**Risks:** Hidden-vs-disconnected confusion/wrong target operations; filter state lost/reset on retirement; multi-hide complexity; accidental hiding browser leading to “missing tabs” (require visible `SEL`/hidden count/filter indicator). **Performance:** filter already O(tabs) at rebuild only; hidden set small; no per-frame work; no extra browser I/O.

**Browser compatibility:** Core/UI only; no adapter changes.

**Priority/milestone:** **P1/M20 documentation/clarity + visible selector wireframe; P3/M21 multi-hide/persistence if approved.**

### 3.11 Sorting and information density

**Classification:** UX feature + design/architecture decision; current shared sort works but does not reflect view hierarchy aggregates.

**Current behavior/evidence:** One global `SortMode` (`Manual`, `NameAsc`, `NameDesc`, `Domain`, `Recent`, `Oldest`, `Pinned`, `Active`) cycles with `n`; applies to Flat and tab ordering inside Domain Tree/Native Groups; parent groups/windows/browsers use deterministic key/category order, not aggregate sort. Resource has independent `ProcessSort` (`m`/`c`/`t`, PID/memory/CPU) and no tab search/sort. No group/window tab-count/activity aggregate sort keys; no per-view/default sort persistence. Physical browser order preserved; selection stable IDs. `TabRow` memory/CPU labels from optional metrics; mock fixture has no per-tab metrics; real browsers always None; columns still shown. `draw_header` shows sort label; Flat window headers always present/continued. Multi-browser row titles prefixed `[chr]`.

**User problem:** Users want Domain Tree domains sorted by count/name/activity, Native Groups by group count/name/browser/activity, window-level aggregate sorts, while keeping Flat sort; current global sort ignores hierarchy aggregates. Normal view also carries low-value columns/repeated labels/window fragments.

**Proposed solution (M20/M21 staged):**
- **M20 density/quick clarity:** hide Memory/CPU columns automatically when no visible tab has actual metrics (or remove from default Flat; keep Resource as evidence surface + optional M21 `show_per_tab_metrics`), remove per-tab browser prefixes when boundary headers identify browser, reduce/opt-out window separators in non-manual global sorts (e.g., show a compact `Win` column/marker or only group headers under Manual; keep continued/active metadata where retained). Preserve useful resource info in Resource view; do not fabricate/zero metrics.
- **M21 per-view sorts:** define separate view sort state/defaults; Domain Tree parent sort modes (name, tab count, active/recent activity, pinned/discard counts; deterministic ties by kind/key/browser); Native Groups group/window/browser aggregate sorts (name/count/browser/activity; tied by stable key); keep Flat shared tab sort and Resource independent process sort. Physical browser order remains untouched; sorting is presentation-only; filters apply before/within sort consistently; expose via a small sort label/menu rather than overloading `n` undocumented; preserve current `n` behavior/config until approved. Aggregate activity needs an explicit definition (e.g., max `last_accessed_ms`/active/pinned/discarded counts) and missing-data ordering; browser-safe, no extra queries. Persist defaults M21 config.
- Avoid giant dashboard: default view remains calm; sort selection shown compactly in header/footer, no extra always-on table columns.

**Dependencies:** M20 layout/density + hierarchy/default collapse; M21 config per-view defaults; state caches/rank precomputation; sort tests/benchmarks; aggregate definitions/maintainer approval.

**Risks:** Confusing multiple sort models/persistence defaults; performance if recomputing group aggregates per frame (must compute cached on rebuild/updates); product semantics of activity; window separators removed may hide window ownership (keep explicit window column/header/help); do not change physical order.

**Performance implications:** Per-view aggregate keys must be cached during rebuild/incremental events, no frame scans; sorting at rebuild only; benchmark 1000–10k tabs; reduced columns/sections can improve render; optional metrics visibility computed from cached capability/row presence, not per-row new scans.

**Browser compatibility:** Presentation-only; metrics availability remains capability/API-scoped; no new browser calls.

**Priority/milestone:** **P1/M20 Phase 2 density/layout cleanup; P2/M21 per-view sort system.**

### 3.12 Search, footer and general visual presentation

**Classification:** UX/visual design; implement in M20 Phase 2 after decisions; wireframes below are design artifacts, not implemented/committed.

**Current behavior/evidence:** Current fixed top chrome: header (brand/mode/filter/link badges), always-on search row (`/` hint or multi-browser roster), summary line ≥11 rows, table/view header, body, status when message, footer hints. Footer hints are priority-ordered smartly; Help is mode-specific/scrollable; status shows pending/status. Resource has separate header/body/status/footer. Search active/filter line currently at top; browser roster in idle search row only multi-browser; all multi-browser tab titles prefixed `[chr]`.

**User problem:** Interface feels busy/less calm than intended; search is visible when not needed; key hints are always shown even when Help could cover full keymap; repeated badges/browser labels/metadata add noise; user wants normal view to show only information needed to identify/manage tabs, advanced info/actions on request.

**Proposed direction:** Search appears only on `/` (or persistent filter active) and occupies the bottom line, temporarily replacing the normal footer; show browser indicators at right of that line or footer; normal footer has a few high-priority hints (`/ search`, `? help`, `?`/visual) and Help is deliberate keymap reference; no idle search row. Keep header compact (brand/mode counts/connected/sort/filter), body first; status line only when active/transient; advanced metrics in Resource; optional detail pane/actions later; never hide essential controls/state or rely on color.

**Wireframes (proposed target; not implemented):**

1. **Flat Mode (100×24, single/multiple windows):**
```text
◆ BLOODYTABS  Flat · 12 tabs · LINK connected              SORT manual
──────────────────────────────────────────────────────────────────────────
▌ WINDOW 1  ACTIVE  8 tabs  2 pinned
▸ ● 01  Blood Language Guide          docs.blood-lang.org   Active
  ● 02  GitHub · anomalyco/blood      github.com            Idle
     03  Hacker News                  news.ycombinator.com  Idle
  ...
▌ WINDOW 2  4 tabs
  ...
──────────────────────────────────────────────────────────────────────────
j/k move  / search  Enter open  ? help  Space mark  n sort
```
(Current rows have Memory/CPU columns and always-on search row above summary; proposed hides empty metric columns until metrics exist/showed via Resource or preference, and moves search to bottom on activation.)

2. **Domain Tree (collapsed default candidate):**
```text
DOMAIN TREE  5 domains · 2 browsers
──────────────────────────────────────────────────────────────────────────
▸ + [chr1] example.test        2 tabs · 1 active · 1 pinned
  + [ffx2] bravo.test          1 tab
▸ + [chr1] shared.test         2 tabs · 1 active
  + [ffx2] shared.test         1 tab
  + [chr1] github.com          1 tab
```
Expanded group shows indented leaf tabs beneath group; no repeated `[chr1]` per leaf; group rows carry counts/meta; browser tag appears at boundary (multi-browser).

3. **Native Groups (browser expanded, windows collapsed candidate; indentation-only evaluation):**
```text
NATIVE GROUPS  2 browsers · 5 tabs
──────────────────────────────────────────────────────────────────────────
▾ [chr1] Chromium Alpha                    3 groups · 5 tabs
  ▸ WINDOW chr1:10  ACTIVE  3 tabs
  ▸ WINDOW chr1:20          2 tabs
▸ [ffx2] Firefox Bravo                     1 group · 2 tabs
```
Expanded window (illustrative):
```text
  ▾ WINDOW chr1:10  ACTIVE  3 tabs
    ▸ Work                   2 tabs
    ▸ Empty group            0 tabs
      Loose tab under window
```
Expanded group shows grouped tabs indented one more level and contiguous:
```text
    ▾ Work                   2 tabs
        Alpha Shared Group Tab One
        Alpha Shared Group Tab Two
```
Group rows use same parent-header family as windows with clear depth/style difference; native color secondary metadata only; browser prefix not repeated on tabs.

4. **Resource view (on request; advanced metrics stay here):**
```text
RESOURCE MONITOR  chr1 · Chromium Alpha                    LIVE
BROWSER CPU 2.1%   BROWSER MEMORY 412 MB   PROCESSES 11   SORT memory
──────────────────────────────────────────────────────────────────────────
PID    TYPE       MEM      CPU
1000   browser    ...      ...
...
Per-tab CPU/memory: N/A (Chromium has no reliable tab↔process attribution)
```
No change to evidence/estimated/shared labels; compact narrow fallback remains.

5. **Search-active state (bottom line replaces footer):**
```text
◆ BLOODYTABS  Flat · 12 tabs
──────────────────────────────────────────────────────────────────────────
▸ 01  GitHub · anomalyco/blood      github.com            Idle
...
──────────────────────────────────────────────────────────────────────────
SEARCH github▌                    [chr1]● [ffx2]●    Esc cancel
Enter open · Esc clear
```
Active Search occupies the bottom line and shows browser indicators at right; normal footer returns when search/filter ends. Persistent filter:
```text
FILTER github · 1 of 12 tabs       [chr1]● [ffx2]●      / edit · Esc clear
```

6. **Multi-browser state (100 cols):**
```text
◆ BLOODYTABS  Flat · 2/2 connected · BROWSER chr1 3 hidden   SORT manual
──────────────────────────────────────────────────────────────────────────
▌ WINDOW chr1:1  ACTIVE  8 tabs  2 pinned
  ● 01  Alpha ...                     ...
▌ WINDOW ffx2:1          4 tabs
     01  Bravo ...                     ...
──────────────────────────────────────────────────────────────────────────
j/k move  / search  b filter  ? help  Space mark  n sort
```
Browser identity is at section/window/header boundaries and roster/footer; no per-tab `[chr1]` noise. `b` remains quick filter; hidden vs offline distinction shown when offline (`○`/`off`) and hidden count (`3 hidden`).

7. **Narrow terminal state (44×12 illustrative):**
```text
◆ BLOODYTABS  Flat · 2/2
▌ WINDOW chr1:1 ACTIVE
▸ 01  Alpha Shared...
  02  GitHub · anomaly...
...
❯ / search  ? help  Space mark
```
(20×5 remains best-effort supported contract; footer hidden below 6 rows/status retained when present; whole hints drop rather than clip; search line uses compact labels.)

**Evaluation:** Each wireframe must be tested as text/PTY fixtures at wide/standard/compact/tiny + short heights, `NO_COLOR`/monochrome, CJK/combining labels, long browser names, and selection/marks/visual states. Do not implement wireframes until M20 Phase 2 design review approves; preserve compact contract and accessibility.

**Dependencies/risks:** Layout renderer, responsive thresholds/page math, Help/footer metadata, search state, browser labels, all view tests. Risk of over-cleaning: do not hide sort/filter/selection/status/actions; keep Resource evidence and window identity discoverable. Performance improves by removing rows/columns; verify no extra layout passes.

**Priority/milestone:** **P1/M20 Phase 2** (core calm layout decisions); optional detail panes/keymap UI M21+.

### 3.13 Performance, benchmarking and resource usage

**Classification:** Existing measurement scripts need reproducibility consolidation; proposed benchmark architecture (no directory created now).

**Current behavior/evidence:**
- Blood release benchmarks under `tests/bench/` (domain tree, event/reconciliation, move picker, multi-browser, native groups, navigation, performance audit/stress, protocol lifecycle, selection index, sort, search, window sections) print `BENCH ...` lines via `blood test --release -k ... --show-output`; they use deterministic synthetic data and no hard thresholds.
- Python measurement-only scripts under `tests/integration/`: `performance_baseline.py` (mock startup/idle RSS/input-to-render; 3s idle, 22 moves), `performance_audit.py` (mock PTY lifecycle/soak/input/resource), `performance_ipc_audit.py` (fake Chromium bridge snapshot/events/reconnect/idle), `performance_memory_audit.py` (fresh scales/transition/reconnect RSS/HWM), `performance_host_audit.py` (host frame forwarding), `startup_latency_audit.py` (`--suite all|real|synthetic --json-out --label`, real Chromium startup/snapshot), `native_group_performance_smoke.py` (real Chromium groups), plus `performance_stress_tests.blood` and `reliability_stress_tests.blood`.
- Gaps: no unified machine/environment metadata/commit capture/result schema across scripts; inconsistent repeated-run statistics (some mean/last, some median/p95/max); no canonical memory-over-time/peak/after-churn table; real-browser vs synthetic labels not uniformly encoded in output; no dedicated `benchmarks/` convention; no standard runner comparison/baseline gate; historical results are manually summarized in `docs/PERFORMANCE.md`.

**Proposed solution (design only; create in later implementation if approved):**
- Propose directory:
```text
benchmarks/
  README.md                  # reproducibility protocol, environment capture, how to run/compare
  micro/                     # references/adapters for tests/bench Blood release benchmarks (or keep tests/bench canonical, runner indexes)
  e2e/                       # mock TUI, bridge IPC, startup, host pipe, real-browser workloads
  memory/                    # RSS/HWM/anon/file over time, churn/disconnect/reconnect
  browser/                   # Chromium/Firefox/Zen real integration workloads (isolated temporary profiles only)
  fixtures/                  # deterministic dataset/event/scenario definitions (seeded)
  results/                   # ignored/generated JSON/CSV output; historical summaries committed only as reviewed docs/metadata
```
- Keep `tests/bench/*.blood` as Blood-native microbench source; add a stdlib-only Python `benchmarks/run.py` (or similar) orchestrator that runs selected workloads, captures metadata (git commit/dirty, app/extension/protocol/toolchain versions, date/time, OS/kernel/arch, CPU model/cores, memory, load average, compiler/build profile, terminal/screen size, synthetic vs real-browser, browser versions, seed/dataset, warmup/repeats), records raw samples + median/p95/p99/min/max/MAD/variance, RSS/HWM/anon/file, and writes JSON/CSV + human summary. No Python runtime dependency in core; scripts only. Do not invent performance thresholds; compare same environment/commit and report noise.
- Standard resource coverage: idle CPU, active CPU, RSS over time, startup memory, peak RSS/HWM, long session, disconnect/reconnect, tab churn, large snapshots, search/filter, sorting, visual selection, hierarchy rendering, high event rates; separate native-host and browser-extension overhead where feasible (process tree/extension CPU via browser-specific tools); distinguish measurement scope (TUI vs host vs browser extension; RSS shared pages).
- Deterministic fixtures: fixed LCG/seeds, dataset sizes/windows/browsers/groups/shapes, event streams, fixed terminal sizes, fixed warmup/repeats; avoid time/network except controlled real-browser; isolate profiles/HOME/socket; cleanup sockets/browsers; record if browser unavailable instead of claiming coverage.
- Historical results: metadata header with commit/date/environment; store summarized results in docs/PERFORMANCE.md or reviewed result records; never compare materially different environments without qualification; keep existing scripts until migration, document mapping.

**Dependencies:** M20 layout changes/benchmarks; M21 config; optional real browser environment; maintainer approval for CI runtime/time; no production dependency.

**Risks:** Benchmark harness scope creep/duplicating Blood bench output; noisy shared-host measurements misleading; over-reliance on synthetic results; privacy if accidentally touching personal profiles. **Performance implications:** benchmarks themselves must not run in normal app; runner overhead excluded; fixed workloads bounded.

**Priority/milestone:** **P2/M20/M21 infrastructure proposal** (start with documentation/metadata wrapper around existing scripts; full `benchmarks/` runner in M21 or separate maintenance task; do not block M20 interaction fixes).

### 3.14 Configuration and custom keymaps

**Classification:** Architecture decision/feature; likely **M21 foundation** (explicitly deferred from M20 core unless a feature depends on it). Do not implement config now.

**Current behavior/evidence:** Configuration is CLI/env only: `--mock/--multi/--chromium/--socket`, `BLOODYTABS_ADAPTER`, `BLOODYTABS_SOCKET`, `BLOODYTABS_DISCONNECT_GRACE_MS`, `BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, `BLOODYTABS_STARTUP_TRACE`, metrics-related host env; `core/config.blood` only has bounded unsigned parser helpers; no config file, theme/ASCII selection, keymap mapping, persistence. Keys live in `ui/input.blood` + static `ui/key_reference.blood`; Help generated from static arrays; `p`/`a`/`z` collisions to preserve.

**Proposed minimal M21 config (recommended):**
- Format: **JSON** (`config.json`) using Blood `std.json`/strict schema; no comments/includes/env expansion; versioned top-level `"version": 1`. JSON is already supported and avoids adding a parser; TOML/INI can be evaluated later if user editing friction is demonstrated.
- Location/precedence: Linux `${XDG_CONFIG_HOME:-$HOME/.config}/bloodytabs/config.json`; macOS `~/Library/Application Support/BloodyTabs/config.json`; Windows `%APPDATA%\BloodyTabs\config.json`; CLI flags > env > config > defaults. Adapters remain configuration-free; browser profiles/extension storage remain separate. No config file is mandatory; all defaults preserve existing behavior.
- Minimal first schema (only settings implemented in M21 first phase; avoid dead keys):
```json
{
  "version": 1,
  "ui": {
    "theme": "dark",
    "glyphs": "unicode",
    "mouse": false,
    "show_per_tab_metrics": "auto"
  },
  "views": {
    "default": "flat",
    "collapse": {
      "domain_tree": true,
      "native_browsers": false,
      "native_windows": true,
      "native_groups": true
    },
    "sort": {
      "flat": "manual",
      "domain_tree": "name",
      "native_groups": "name"
    }
  }
}
```
  (`theme`: dark/light/high-contrast/auto; glyphs unicode/ascii; `show_per_tab_metrics`: auto/never/always; values/defaults finalized in M21 phases. Browser visibility defaults/expanded-all can be added only when their features exist.)
- Keymaps in a later M21 phase (not first minimal schema): central **action registry** (action IDs -> labels/contexts/default keys), config `"keymaps": {"flat": {"quit": ["q"], ...}}`, conflict detection, canonical fallback, Help generated from effective bindings; never allow keymap to bypass operation safety/validation. `Tab`/modifier key capture tested on terminals; reserved keys (`Ctrl-C` quit) remain hard safety.
- Validation/fallback: startup-only loading; parse/validate all fields; malformed/unknown/unsupported version prints actionable diagnostic to stderr (and/or status/`--check-config` when added) and falls back to defaults rather than partial unsafe config; reject duplicate keys/out-of-range values/conflicts; bounded file size; no symlink-following/secret inclusion? Read user file as normal; no shell execution/env expansion; user-owned permissions best practice. Hot reload initially **not supported** (restart to apply; avoids filesystem watchers/cross-platform complexity); consider explicit reload command later.
- Security: no arbitrary command/keymap actions, no network, no secrets/passwords; config values only validated enums/bools/numbers/key chords; adapters stay thin and don't read config.
- M21 phased: Phase 1 config core + precedence/validation + theme/glyphs/metrics/collapse/view defaults; Phase 2 keymaps/help generation; Phase 3 per-view sorts/browser visibility/resource settings; persist only explicit preferences, never browser data/selections/history unless separately approved.

**Dependencies:** M20 final key/action model, default collapse/theme/ASCII decisions, startup config path helpers, docs/tests; no business logic in adapters.

**Risks:** Framework overgrowth, config causing surprising defaults/help drift, keymap conflicts, malformed file/startup latency; keep schema small and validate. **Performance:** parse once at startup; bound file size/keys; benchmark startup with/without config; no hot-reload polling.

**Priority/milestone:** **P3/M21 Phase 1** (design now; don't implement in M20); keymaps Phase 2.

### 3.15 Packaging and installation

**Classification:** Existing M18 engineering partial; product/installation improvement; M18 blockers preserved.

**Current behavior/evidence:** M18 provides Linux user-level manifest installers (`install-chromium-host.sh`, `install-firefox-host.sh`, `install-zen-host.sh`), safe atomic writes/refusals/idempotent upgrade/uninstall, `check-installation.sh`, deterministic unsigned extension ZIPs (`package-extensions.sh`), deterministic Linux release bundle + `SHA256SUMS` (`package-release.sh`) with refusal gates, real temporary-profile verification (Chromium/Firefox/Zen) and `docs/TROUBLESHOOTING.md`; M18 overall remains incomplete/blocked by no release tag/artifact approval, signed-XPI distribution, notice scope limits, no macOS/Windows. Users must build binaries, install extension manually/developer load (Firefox/Zen signed XPI issue), run host installer, start `--multi`; no `.deb`/`.rpm`/Flatpak/AUR/desktop entry/auto-start; no in-TUI first-run diagnostic beyond offline/empty state and status.

**User problem:** Installation remains developer-oriented; several manual steps; stale extension/extension permissions/native host path failures need troubleshooting; users may not know why no browser connects.

**Proposed solution (post-M18/release gating, M21 or dedicated packaging task):**
- Keep M18 blockers visible; do not call release-ready from smoke tests. First improve **user-local Linux ergonomics**: a clear install script/wrapper that installs binary/host to a chosen user dir (e.g., `~/.local/bin`), registers manifests (existing installers), optionally installs desktop entry/launcher, prints exact extension installation steps; no root required; preserve safe symlink/atomic rules. Do not auto-modify personal browser profiles/extensions unless explicitly requested.
- Browser extension distribution remains the hard gate: Chromium unpacked/store package decision; Firefox/Zen signed XPI channel unresolved. Provide packaged unsigned dev ZIPs only with clear labels; do not disable signature checks automatically.
- Add first-run diagnostic experience: CLI `--doctor`/diagnostics summary and/or TUI offline/empty panel showing socket path, native-host registration state, extension connected state, detected adapter/version, capability gaps, next action; reuse read-only checks, avoid shelling out arbitrary commands; no claims without real checks. TUI already shows offline/empty state and Help; an actionable checklist in Help/status can be M21 polish.
- Linux distribution formats: evaluate after user-local path; tarball is current; distro packages (Arch AUR/PKGBUILD, Debian/RPM, Flatpak) require browser native-messaging path/permissions/signing decisions; no implementation without maintainers; don't assume containerized sandbox works for native messaging.
- macOS/Windows packaging is future M22+/cross-platform work (host manifest paths, launchers, platform metrics, not implemented).
- Upgrade/uninstall: preserve existing installer behavior; add version/health checks and clear extension reload guidance; avoid writing outside user-owned paths.

**Dependencies:** M18 sign-off/blockers, extension distribution decisions, OS/platform support, security/permissions review; M21+ timeline.

**Risks:** Security/permissions/user data; broken browser profiles; signed XPI external dependency; Linux distro packaging complexity/sandboxing; overstating installation support. **Performance:** installation only; first-run diagnostic bounded read-only checks, no background daemon.

**Priority/milestone:** **P2/P3 M21/post-M18**; preserve M18 blockers and existing tooling now; no packaging implementation in M20 investigation.

### 3.16 Future native desktop UI

**Classification:** Long-term architecture/product direction (M22+/separate project); no implementation.

**Current behavior/evidence:** Blood core/protocol/state/operations live in `core/`, `domain/`, `protocol/`, `transport/`; TUI rendering/input in `ui/` + `main.blood`. State is heavily coupled to TUI in `AppState` (view mode, Help/search/overlay state, text inputs, terminal rows, selection/mark/visual state, layout caches); input dispatch mutates `AppState` directly (`ui/input.blood`); runtime is retained TUI (`tui.Runtime`), protocol v1 is browser-adapter wire contract (not a generic app frontend API). Search/sort/filter/operation semantics are reusable core functions, but there is no frontend-neutral command/controller/view-model interface; transport worker and native host are separate.

**User problem:** User wants polished centered desktop window (Raycast-like) with same organization, hierarchy, keybindings, operations and search/sort/filter/selection semantics, consistent across distros/macOS, optional mouse, while TUI remains available and core logic not forked.

**Proposed architecture (M22+):**
- Keep Blood as authoritative controller: extract/formalize a UI-independent **application controller/view-model boundary** from `ui/input`/`ui/app` (command intents, immutable/read-only snapshots or query APIs, operation dispatch results, selection/filter/view state, capability/pending/error updates). TUI becomes one client; native frontend another. Do not move browser logic into frontend; do not fork search/sort/filter/selection/operations. Protocol v1 remains adapter transport; introduce separate local frontend IPC/API (not overload protocol v1) if native frontend runs in another process/language/runtime; or native frontend built in same Blood process using UI library later. Avoid committing to Quickshell/Electron/any framework; desktop compositor/OS window-manager integration belongs platform adapter layer (BUG-008).
- Cross-platform layers: browser native messaging/host registration per OS; platform window focus/workspace integration; resource metrics collectors; frontend rendering/input/accessibility/IME/high-DPI; packaging/updating. Shared core must remain platform-neutral; frontend-specific rendering/input stays frontend.
- Reuse semantics: same search query/ranking operators, sort/filter definitions, hierarchy/grouping semantics, selection/visual/mark lifecycle, operation confirmations/errors/capabilities, browser identity model. Native UI may add mouse/detail panes/richer layout only as optional frontend affordances; keyboard-first remains.
- Architecture work required before implementation: decouple `AppState` frontend fields into UI state vs core state; define command/event API; define snapshot/mutation lifecycle and threading; keep TUI performance and tests; possibly run core in a background Blood process/service and expose IPC; decide whether frontend is Blood-native I/O or separate runtime (future project). No implementation now; timeline **M22+** after M18–M21 and explicit decision. M14 Design C copy feature remains prerequisite/independent for cross-browser operations regardless of frontend.

**Dependencies:** M20/M21 interaction/config foundations, platform adapters, frontend technology decision, packaging/cross-platform verification, performance/security review.

**Risks:** Core rewrite/fork/duplicate business logic; scope explosion; cross-platform integration complexity; packaging/mouse/accessibility differences; shared-state synchronization; resource usage. **Performance:** frontend renderer independent; core event-driven + bounded; avoid polling snapshots; benchmark IPC/low-latency input.

**Priority/milestone:** **P4/M22+ or separate long-term project**; no production work now.

### 3.17 Preserved candidate — Action history and undo extension

**Classification:** Existing functionality + deferred product feature from the original M20 planning scope; not part of this investigation's first implementation recommendation.

**Current behavior/evidence:** `u` restores the most recently closed tab/window through the existing bounded recovery path and authoritative browser confirmation; there is no inspectable session action-history popup (`Shift+u`) or general reverse for pin/discard/move/group edits. No action-history state exists in `core/` or `ui/`; no protocol capability is required for a core-only bounded history over existing authoritative operations, but reversal semantics would need careful per-operation support classification and stale-ID handling. The original `ROADMAP.md` M20 scope (preserved in §7.2) listed action history as a candidate.

**User problem:** Users can undo a close but cannot inspect recent actions or selectively reverse supported operations; an extended history could also create false expectations for non-reversible browser actions.

**Proposed solution:** Preserve the existing `u` close restore unchanged. If prioritized later (M21+ candidate, maintainer decision), add a bounded, session-only action log containing only operations with verified reversal paths and authoritative confirmation, show an inspectable overlay with support classification (reversible/not reversible/expired), require explicit reverse confirmation, and never persist history or claim atomic reversal when multiple browser commands are required. Do not let it expand formal M20 Phase 1–3 scope.

**Dependencies:** M20 Phase 1–3 operation/selection semantics; existing pending/confirmation lifecycle; keymap decision for `Shift+u`; optional M21 config. **Risks:** stale IDs/windows after external browser changes, misleading reversibility, scope creep; **Performance:** bounded in-memory ring/list, no polling, event-driven only. **Browser compatibility:** core-only orchestration using existing capabilities; unsupported actions stay non-reversible and labelled. **Priority/milestone:** **Deferred candidate / M21+ pending maintainer priority.**

---

## 4. Specific Existing Issues (all 21 preserved)

| # | Issue | Investigation finding / evidence | Classification | Priority / milestone |
| ---: | --- | --- | --- | --- |
| 1 | New-window symbol/rendering glitch | **CONFIRMED PTY:** `＋` U+FF0B fullwidth plus in `core/move.blood` label; raw bytes `\xef\xbc\x8b` / cursor jump; alignment/width glitch, fonts may tofu; navigation logic unaffected. | Confirmed presentation defect | P2 / M20 Phase 2 (replace with single-cell ASCII `+` or plain `New Window`) |
| 2 | Chromium window identifier vs Zen `1` | Both adapters use `<browser_id>:win:<localWindowId>`; `short_window_id()` shows local tail; Firefox/Zen fresh windows commonly start at 1 (M14 verified); Chromium values vary. Expected browser-specific opaque ID, not identity bug. `WINDOW 1` wording can look ordinal. | Existing behavior/documentation/clarity | P2 / M20 wording/Help; no identity change |
| 3 | Memory/RSS column unnecessary in some views | Flat columns shown at width≥62/54 even though real Chromium/Firefox/Zen per-tab metrics always unavailable (dashes); Resource has real process/browser metrics. | Small UX improvement | P1 / M20 Phase 2 density cleanup (`auto/never/always` preference M21) |
| 4 | Window separators need not appear every sort | `rebuild_window_view` always emits headers/`continued`; global sorts fragment list. Manual benefits; global sorts still preserve identity via window labels. | UX/design decision | P2 / M20 Phase 2 (hide/reduce non-manual sections with explicit window marker) |
| 5 | Group indentation/connector design pass | M19 Phase 6 connectors/indentation implemented; user prefers indentation-only and cleaner window/group/tab distinction; repeated `[browser]` on tabs noisy; grouped blocks contiguous already. | UX/design decision | P1 / M20 Phase 2 hierarchy pass (remove connectors only after design approval) |
| 6 | Zen organization capabilities | No public workspace/folder/workspace-ID API; active-workspace query only; `window-sync` mirrors duplicate group IDs; internal APIs forbidden. Firefox containers separate (`cookieStoreId`), not groups/workspaces. | Browser capability limitation/architecture | P1/M20 documentation/capability matrix; no Zen workspace feature until upstream API |
| 7 | Search dismissal with Backspace | PTY confirmed empty Backspace leaves Search active placeholder; Esc clears/exits. **M20 Phase 1 implemented:** Backspace edits non-empty query; Backspace on empty active search exits/clears query, restores cursor and preserves browser filter/marks/modals; transition test + PTY coverage added. | Small UX decision/improvement | **COMPLETE / M20 Phase 1** (see §9) |
| 8 | Search-result operations without forced activation | PTY confirmed `s` types into query; Enter activates + leaves filter; `s` after Enter refuses active tab. **M20 Phase 1 implemented:** Enter=activate preserved; `Tab` toggles distinct `ACTIONS` mode where Space/v/x/p/s/m/w/u/J/K dispatch on results without editing query or auto-activating; Esc returns to search editor, modal nesting preserved, active/discarded guards and failure/retry lifecycle retained. | New interaction/UX improvement | **COMPLETE / M20 Phase 1** (see §9) |
| 9 | Wake should not necessarily activate | Wake currently sends `.ActivateTab`; adapters activate/focus/reload; unit test asserts activation. Background restore API not yet verified; separate wake/activate direction preferred. | Behavior decision/change + capability probe | P1 / M20 Phase 3 with real-browser gate; M21 preference if needed |
| 10 | Tree multi-selection and bulk actions | Flat/Native support marks/visual actions; Domain Tree had Space marks ignored by actions and no visual mode. **M20 Phase 1 implemented:** Domain Tree `v` visual range over visible tab leaves, `◉N`/`●N` group counts, effective marks/visual selection drive shared x/p/s/m/w/undo dispatch with explicit composite identities; selected group/leaf remains fallback; filtered/collapsed scope and partial failure/retry/selection cleanup tested. | Confirm inconsistency/UX gap; new visual feature | **COMPLETE / M20 Phase 1** (see §9) |
| 11 | Whole-window operations | Native Window nodes already support x/p/s/m/w via tab-ID expansion; Flat has no explicit window action; `windows.remove` not exposed; sequential batch ops exist. | Existing partial + new feature/capability | P1/P2 M20 for existing scope; P2/M21 close-window command |
| 12 | Group operations and rename | Native Groups has create/add/remove-tabs/rename/color/native collapse/remove-group/ungroup/tab actions; Flat missing; group-level generic actions work; group move (`tabGroups.move`) not implemented/probed. | Existing + new features | P1/P2 M20 surfacing/consistency; M21 group move/Flat integration |
| 13 | Move-to-group support from Flat | `build_move_targets_for` lists windows + New Window only; `MoveSequence` window-only; existing add/create group commands are same-window capability-gated. Extend typed picker targets/sequence; cross-window/group ambiguity must stay explicit. | New feature/architecture | P2 / M20 late or M21 Phase 1 |
| 14 | Default tree collapse | Current collapse sets empty/expanded; M19 Phase 6 retained; user now prefers collapsed by default. Recommend Domain Tree domains collapsed; Native browser expanded→window rows, windows/groups collapsed; search auto-reveals matches; session expand/collapse + M21 defaults. | Product/architecture decision | P1 / M20 Phase 2 (maintainer confirm defaults), M21 persistence |
| 15 | Browser visibility controls | Existing single-filter `b` all/each applies across Flat/Tree/Native/Resource; hidden count/roster exists; no multi-hide/per-view restore; disconnected/offline separate state; no mouse capture. | Existing behavior + new feature/decision | P1/M20 clarity; P3/M21 multi-hide/persistence if needed |
| 16 | Mouse interaction decision | Runtime supports mouse hit-testing; production capture explicitly disabled M19 Phase 7 for keyboard-first/native text selection; Flat `TestApp.click` harness remains. Broad mouse layer unprioritized; selector clicks deferred. | Decision/deferred optional feature | P3 / M20/M21 only with explicit priority; currently documented disabled |
| 17 | Better keymap/help access | Mode-specific scrollable Help and central metadata exist; footer uses concise priorities; no configurable keymaps/action registry; user asks Help/keymap not to overwhelm normal UI. | Existing good foundation + usability polish | P1/M20 layout/help clarity; M21 custom keymaps |
| 18 | Media/audio management | `audible` state/search/discard guard exists; no mute/mutedInfo/command/view; standard mute APIs likely (probe); media play/pause requires content scripts/permissions (not present; reject/defer); `a` conflicts Native add; no polling. | Existing audio discovery + new capability-gated features | P2 / M21 (mute/Audible view after probes); media controls deferred/rejected |
| 19 | Custom configuration and keymaps | CLI/env only; `core/config.blood` bounded parsers only; no file/theme/ASCII/keymaps/persistence; M21 scope. Proposed JSON v1 schema, startup-only, strict validation, precedence, action registry/keymap phase later. | Architecture/feature M21 | P3 / M21 Phase 1/2; not M20 implementation |
| 20 | Reproducible resource/performance benchmarks | Many `tests/bench/*.blood` + Python audits exist, but no unified metadata/schema/runner/directory; historical results manual in `docs/PERFORMANCE.md`; no fabricated thresholds. | Infrastructure/process improvement | P2 / M20/M21 benchmark infrastructure proposal (create directory later) |
| 21 | Packaging and smoother installation | M18 installers/diagnostics/packaging exist and passed smoke/real temp-profile verification; release blockers remain signed XPI/tag approval/notices/platforms; extension install manual, no first-run guide/package formats, macOS/Windows unsupported. | Existing M18 partial + release-gated roadmap | P2/P3 M21/post-M18; M18 blockers unchanged |

---

## 5. Browser Capability Matrix

Status legend: **Verified** (real-browser tests recorded in repository/M14–M18), **Documented/standard** (MDN/Chrome docs verified during this investigation; current adapter may not expose it), **Probe required** (must verify on Chromium 159.0.8154.112 / Firefox 162.0.2 / Zen 1.28b before implementation), **Unsupported/avoid** (no reliable public API or conflicts with architecture).

| Capability | Chromium 159 | Firefox 162 | Zen 1.28b | Current BloodyTabs status |
| --- | --- | --- | --- | --- |
| Tabs/windows query/events, activate/focus/close/move/new-window/pin/discard/restore | Verified | Verified | Verified with active-workspace/sync caveats | Implemented core/protocol/adapters; capability flags |
| Native tab groups (`tabGroups`) | Verified with `tabGroups` | Verified with `tabGroups` | Verified same-window; window-sync mirror duplicate IDs ambiguous (BUG-056) | Implemented all 10 flags/five commands; capability-gated; Zen ambiguity blocked |
| Window focus | Verified (browser window; OS workspace switch BUG-008) | Protocol implemented; headless focus flags unreliable | Same as Firefox; workspace switching not public | `focus_window` command exists; TUI activation also focuses |
| `windows.remove` close entire window | Documented/standard; **probe required** for events/close behavior | Documented/standard; **probe required** | **Probe required**; window-sync/mirror risk | Not implemented; needs `close_window` capability/confirmation |
| `tabs.update({muted})`, `Tab.mutedInfo` | Documented/standard; **probe required** on 159 | Documented/standard; **probe required** on 162 | **Probe required** incl. inactive workspace/audible distinction | Not modeled; `Tab.audible` only |
| `tabs.duplicate()` | Documented/standard; **probe required** | Documented/standard; **probe required** | **Probe required** | Not implemented/protocol |
| `tabs.create()` (URL/window/index/active/pinned; Firefox discarded/title; container cookieStoreId) | Documented; standard props vary; **probe required** | Documented; **probe required**; cookieStoreId needs `cookies`/`contextualIdentities` | **Probe required**; active workspace constraints | Not implemented/protocol; M14 Design C deferred |
| `tabs.update({url})` navigation | Documented/standard; **probe required** restrictions | Documented/standard; blocks privileged/data/file/javascript URLs | **Probe required** | Not exposed; URL edit/navigate deferred |
| Rename existing tab title | **Unsupported** by standard tabs.update | **Unsupported** for existing tabs (only create discarded+title) | Same as Firefox | **Rejected/deferred**; document honestly |
| Media play/pause | No standard tab API; requires content script/page injection/privileged | No standard tab API; requires injection | Same | **Rejected for thin-adapter core**; no content scripts/host permissions |
| `tabGroups.move` | Documented in current MDN; **probe required** on 159 | Documented in current MDN; **probe required** on 162 | **Probe required**; mirror ambiguity must block | Not implemented; new capability/command if approved |
| Background wake (`tabs.reload`/restore without activate) | `tabs.reload` documented; **background wake probe required** | `tabs.reload` documented; **probe required** | **Probe required** active/inactive workspace | Current wake activates; separate wake preferred pending probe |
| Firefox containers (`cookieStoreId`, `contextualIdentities`) | N/A | Documented with extra permissions; **probe required** if pursued | Zen Gecko containers exist as standard Firefox APIs? **probe required**; not workspaces | Not mapped; separate from tab groups; deferred |
| Zen workspaces/folders public API | N/A | N/A | **No public WebExtension workspace/folder/workspace-ID API** (M14/M15 verified); active-workspace query only; internal DOM APIs unstable/prohibited (BUG-056/065) | Unsupported/experimental; retain guidance no internal APIs |
| OS clipboard read/write | Terminal OSC 52 write capability exists; read not portable; platform-specific tools not core | Same | Same | Internal buffer absent; OSC 52 write capability exists in terminal library; no app integration |
| System resource metrics | Per-tab unavailable; Linux host process-tree via host `/proc` | Same | Same | Resource Monitor implements honest Linux process/browser metrics (not cross-platform yet) |
| Browser extension installation/distribution | Unpacked/dev; store policy not decided; no signed release committed | Signed XPI unresolved (M18 blocker) | Signed XPI default; unsigned requires pref; M18 blocker | M18 unsigned dev ZIPs/install tooling; no release artifact/tag; macOS/Windows unsupported |

**Architecture rule:** browser-specific organization features must remain capability-gated and separately named. Firefox containers are tab attributes/contextual identities, not native tab groups or windows; Zen workspaces/folders are not exposed through supported APIs; Chromium/Firefox/Zen native tab groups share the existing `tabGroups` contract only where reported. Never use undocumented internal Zen APIs or synthesize equivalent semantics.

---

## 6. Prioritization and Staged Roadmap

### 6.1 Priority matrix

P0 = correctness/data loss/wrong-tab/crash; P1 = important everyday usability/core tab operations; P2 = significant new capability/workflow; P3 = config/customization/polish; P4 = long-term frontend/cross-platform. Ratings are qualitative estimates from repository evidence, not commitments; complexity/risk/testing/performance reflect current architecture.

| ID | Proposal | Priority | User value | Complexity | Risk | Browser coverage | Dependencies | Testing burden | Performance impact | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | Escape priority model + transition table implementation; Backspace-empty; preserve marks on visual cancel | P1 | High (predictable safety) | Medium | High (muscle memory/selection loss) | Core/UI | Modal/search/view state, visual/marks | High: all modes/states PTY/unit | O(1), no scan | **M20 Phase 1** |
| R2 | Search result-action mode (Enter stays activate), search bottom line/footer slot, optional filter-only behavior | P1 | High everyday | Medium | Medium (key isolation/muscle memory) | Core/UI | R1, layout/tests | High: search PTY/unit | Low: state flag, one row removed | **M20 Phase 1/2** |
| R3 | Domain Tree visual/multiselect action parity; marks drive actions consistently | P1 | High correctness/consistency | Medium | High wrong-target if ambiguous | Core/UI | R1, selection/action tests | High: action target matrix | Low: selection-size caches | **M20 Phase 1/3** |
| R4 | Wake vs activate separation + browser background-wake probe; honest fallback | P1 | High (no surprise focus) | Medium | Medium/High browser behavior | Chromium/Firefox/Zen probe; capability/additive protocol if needed | Adapter probes, discard/ID replacement | High: real+unit events | Low event-driven | **M20 Phase 3 / M21 preference** |
| R5 | Remove idle search row, calmer flat layout, hide empty metrics, compact labels/window sections cleanup | P1 | High visual calm | Medium | Low/medium layout churn | Core/UI | Responsive/list_layout tests, Help docs | Medium: render/lint/PTY | Positive (fewer rows/cols) | **M20 Phase 2** |
| R6 | Hierarchy redesign: indentation-only candidate, window/group/tab styling, boundary browser identity, no per-tab `[chr]` | P1 | High clarity | Medium | Medium visual/test churn | Core/UI | M19 hierarchy tests, §3.9.1 | High: all sizes/NO_COLOR/PTY | Neutral/positive (no connectors) | **M20 Phase 2** |
| R7 | Default collapse policy (Domain collapsed; Native browser→window, windows/groups collapsed), auto-reveal filters, expand/collapse all | P1 | High overview/less noise | Medium | Medium (discovery/filter interactions) | Core/UI | M19 PI-07 re-eval, keys, tests | High: collapse/filter/selection matrix | Positive first paint; rebuild bounded | **M20 Phase 2** (M21 persistence) |
| R8 | Fix New Window `＋` glyph/alignment (ASCII `+` or plain label) | P2 | Medium polish | Low | Low | Core/UI | Move picker tests | Low: PTY/glyph snapshot | Negligible | **M20 Phase 2** |
| R9 | Clarify window namespace labels/Help; verify/document Chromium vs Zen IDs | P2 | Medium clarity | Low | Low | Core/UI/docs | Docs/Help | Low | None | **M20 Phase 2** |
| R10 | Group/window action consistency; expose Native window/group existing ops, explicit scope/confirmations | P1/P2 | High management | Medium | Medium (hidden scope) | Core/UI | Batch/move/group validation | High: operation matrices | Low | **M20 Phase 3** |
| R11 | Move-to-group / New Group from Flat move picker (same-window existing commands) | P2 | High net workflow | Medium/high | Medium/high wrong target/stale | Existing group capabilities | §3.9.5, move overlay | High: overlay/event/group tests | Low cached targets | **M20 late or M21 Phase 1** |
| R12 | Whole-window close command (`windows.remove`, capability, confirmation, real probes) | P2 | Medium | Medium | High data-loss/window prompts | Chromium/Firefox/Zen probe | Protocol additive; confirmation | High real-browser+unit | Low | **M21 Phase 2** |
| R13 | Per-view context-aware sorts (Domain/Native/window aggregates), cached keys, labels/defaults | P2 | High organization | Medium/high | Medium product semantics | Core/UI | R6/R7, caches/config | High: semantics/caches/bench | Needs cached aggregate work | **M21 Phase 2/3** |
| R14 | Browser visibility clarity (`b` semantics/roster stacking), optional multi-hide/persistence | P1/P3 | Medium/high | Low/medium | Medium hidden-vs-disconnected | Core/UI | R5, M21 config | Medium PTY/state tests | Low | **M20 Phase 2 clarity; M21 multi-hide** |
| R15 | Mute/audible metadata + `set_muted`, `is:muted`, Audible view (no fake media play/pause) | P2 | High media mgmt | Medium/high | Medium browser event differences | Chromium/Firefox/Zen probes | Additive protocol/mock/adapters, §3.8, keymap | High real+unit+PTY | Low event-driven | **M21 Phase 1/2** |
| R16 | Copy/yank internal buffer + URL copy/OSC52; create/duplicate tab + paste + explicit Copy-to-browser | P2 | High convenience | High | High property loss/duplicates/clipboard | Chromium/Firefox/Zen probes; terminal OSC52 | Additive protocol `create_tab`/`duplicate`, keymap, M14 Design C | Very high real/unit/PTY/security | Batch/caps; no polling | **M21 Phase 2 (Copy-to-browser separate)** |
| R17 | URL navigation edit (explicit confirmation); independent title rename rejected | P3 / rejected | Medium/low | Medium | Medium navigation/privileged URL | Chromium/Firefox/Zen probe | Additive command/overlay; security | High edge cases | Low | **M21 optional; title rename rejected** |
| R18 | Minimal JSON config v1 + validation/precedence + theme/glyph/metrics/view/collapse defaults; keymaps phase 2 | P3 | High customization | Medium/high | Medium config/help drift/security | Core/UI | R5/R6/R7 decisions, action registry | High config/precedence/theme/keymap tests | Parse once startup; no hot reload | **M21 Phase 1 (keymaps Phase 2)** |
| R19 | Benchmark harness/directory/metadata/result schema wrapping existing Blood/Python benchmarks | P2/P3 | High reproducibility | Medium | Medium environment noise/duplication | Synthetic + real optional | Existing scripts/docs; no thresholds | Harness self-tests | Outside app; bounded runtime | **M21 infrastructure (proposal now)** |
| R20 | Packaging/user-local install/first-run diagnostic/Linux package investigation | P2/P3 | High installability | Medium/high | High permissions/distribution/security | Linux verified; mac/Win future | M18 blockers/signed XPI decisions | High tooling/isolated temp tests | None at runtime | **M21/post-M18; M18 blockers preserved** |
| R21 | Native desktop frontend + UI-independent controller/API + cross-platform layers | P4 | Long-term UX | Very high | High fork/scope/cross-platform | Future runtime/OS | M20/M21 + platform/frontend decisions | Very high future | Separate frontend; event-driven core | **M22+ / separate project** |
| R22 | Mouse support broad layer/selector clicks | P3 | Optional | Medium | Medium text-selection tradeoff | Core/UI | Explicit priority; current disabled | PTY/TestApp | Low | **Deferred until explicit decision (M20/M21)** |
| R23 | Firefox containers capability/filter/creation | P3 | Medium Firefox users | High | Medium permissions/UX complexity | Firefox/Zen probe | Additive protocol/capability/manifest permissions | High real-browser | Low capability-gated | **M21+ if prioritized** |
| R24 | Zen workspaces/folders/mirror logical identity | P4/deferred | Medium Zen users | Impossible via public API | High wrong-target | Upstream API needed | No internal APIs; BUG-056/065 | Blocked | — | **Deferred upstream (M21+/future)** |

### 6.2 Proposed roadmap

#### M20 — Core interaction, hierarchy and tab-operation correctness (next milestone)

**Goal:** make everyday use predictable, consistent and calm; no new browser permissions or giant dashboard. Keep protocol v1 unchanged unless a narrow approved fix requires additive capability (wake/close not required for M20 Phase 1/2; group move deferred).

- **M20 Phase 1 — Selection, Escape, Backspace and search-result interaction contract — COMPLETE** (see §9)
  - Implemented Backspace-empty exit, deterministic Escape priority with mark/visual/filter preservation, distinct search result `ACTIONS` mode via `Tab` preserving Enter=activate, and Domain Tree visual/marks action parity (R1–R3); Help/docs and deterministic unit/PTY tests updated.
  - Deliverable delivered: transition/action-target matrix tests + mock/bridge PTY coverage across Flat/Tree/Native/modals/search; no protocol/adapter changes; performance compared against pre-change baseline.
- **M20 Phase 2 — Calm layout, hierarchy and collapse design pass — COMPLETE** (see §10)
  - Implemented: active Search/filter only at bottom footer slot (no idle search row); footer/browser roster simplification; metric columns hidden when visible rows have no real per-tab metrics; repeated per-tab browser prefixes removed; repeated window headers omitted under non-manual global sorts with `Win` ownership column; one-cell ASCII `+ New Window`; opaque browser-local `WINDOW <id> (local)`/badge-scoped labels; indentation-only hierarchy without connector lines; boundary browser identity; all Tree/Native branches collapsed by default with manual `h/l/Enter` + `H/L` all controls, filter auto-reveal without overwriting manual preferences and clear restoring them; Help/key reference updated. R5–R9/R14 clarity complete; M21 persistence remains.
  - Delivered: deterministic Phase 2 unit tests and mock/bridge PTY fixture at responsive sizes/NO_COLOR/CJK via existing accessibility/hierarchy suites; selection/marks/hidden counts preserved; benchmark/performance comparison recorded in §10.4; no protocol/adapter/config changes.
- **M20 Phase 3 — Consistent multi-selection and existing group/window operations**
  - Domain Tree visual/multi-select + action parity; group/window action scope/confirmations; survey/probe wake background restore and implement capability-gated separation if probes support it (otherwise document fallback); clarify browser filter vs disconnect; optionally expose existing Native window/group batch actions in Flat only if UX remains calm (R3/R4/R10).
- **M20 explicit non-goals:** no config/keymaps/themes implementation (M21), no content scripts/media play-pause, no copy-to-browser/duplicate/edit protocol expansions, no new packaging release, no native UI. New Window glyph fix may be a quick standalone commit during Phase 2.

#### M21 — Configuration, richer organization and advanced interaction

**Goal:** add capability-gated richer management and user tailoring without making defaults/config mandatory; split into phases and preserve all M18 gates.

- **M21 Phase 1 — Minimal config foundation** (after M20 defaults/keys stable): JSON v1, validation/precedence/startup-only; theme/glyphs/ASCII/theme auto, metrics visibility, view default/collapse defaults, browser-filter default, mouse opt-in? (keep keyboard-first; explicit opt-in only if approved), resource settings; documented paths Linux/macOS/Windows; startup benchmark/config tests; adapters remain config-free.
- **M21 Phase 2 — Media/audio and organization capabilities:** probe/implement `muted`/`mutedInfo`/`set_muted`/`is:muted` + lightweight Audible view (no play/pause unless separate content-script project approved); optional Firefox container metadata/filter if prioritized; group move/Flat group picker late/continued from M20 findings; whole-window close capability after probes; URL navigation edit only if approved; title rename rejected; per-view context-aware sorts with cached aggregate keys and config defaults.
- **M21 Phase 3 — Copy/duplicate/create + keymaps + packaging polish:** action registry and custom keymaps/generated Help; internal yank/OSC52 copy, additive create/duplicate protocols and explicit cross-instance Copy-to-browser per M14 Design C (source retained, property loss, partial failure); benchmark infrastructure adoption; first-run diagnostics/user-local installer investigation/Linux package formats; preserve M18 release blockers and do not claim release approval.

#### M22+ — Native frontend and cross-platform expansion

- UI-independent Blood controller/view-model/command boundary; native centered desktop frontend (no framework assumed) with shared state/search/sort/filter/selection/operation semantics; optional mouse/accessibility/IME; platform adapters (Linux compositor/window-manager BUG-008, macOS/Windows host/installers/resource collectors); packaging/distribution decisions after M18 release gates; separate long-term project scope, not a M20/M21 side feature.

### 6.3 Dependencies/blocking decisions

- M20 Phase 1 should land before layout/default changes to lock interaction semantics.
- M20 Phase 2 default-collapse/hierarchy direction was implemented after approval (see §10); M18 release blockers remain independent.
- M21 config depends on M20 default/key decisions; media/copy/window/group-move capabilities depend on real-browser probes and additive protocol/capability review; protocol v1 preserved unless a reviewed breaking change is explicitly approved (additive flags/fields/commands preferred).
- M22+ requires M20/M21 completion, cross-platform feasibility and explicit product/framework decision.

---

## 7. Deferred, Rejected and Unresolved Decisions

### 7.1 Deferred/rejected proposals

- **Independent tab title rename:** rejected/deferred; no standard existing-tab rename API; page title remains authoritative. Firefox create-discarded-title is not rename.
- **Media play/pause controls:** rejected/deferred for thin-adapter core; requires content scripts/host permissions/page injection with security/compatibility cost; mute + activation/Audible view remain the honest scope.
- **Zen workspace/folder identity/mirroring:** deferred/blocked (BUG-056/BUG-065); no public workspace API or canonical mirror identity; no internal APIs.
- **Cross-instance native move:** rejected by design (BUG-057); copy/recreate is a separate explicit capability-gated feature (M14 Design C), never called move.
- **Broad mouse layer/clickable browser indicators:** deferred; production mouse capture remains disabled after M19 Phase 7; only revisit with explicit priority and text-selection tradeoff analysis.
- **Hot-reload config/persistent action database/persistent selection:** deferred; M21 startup-only config first; no persistence of browser data or selections unless separately approved.
- **Action-history popup/`Shift+u` extension:** preserved original M20 candidate; deferred to M21+ pending explicit maintainer priority (existing `u` close restore stays unchanged).
- **Distro packaging/macOS/Windows/native frontend:** deferred to M21+/M22+ and M18 blockers; no unverified platform claims.

### 7.2 Maintainer/user decisions required

1. **Implemented in Phases 1–2 and verified:** Escape priority modal/active search editor → visual → marks → query/filter → view → quit; Backspace-empty editor exits restores cursor; search result-action mode uses `Tab` and `ACTIONS` row/footer with Esc/Tab returning to edit; Domain Tree marks/visual drive shared actions; bottom-only Search/filter with no idle row; footer roster/indicators; metric-column visibility; non-manual `Win` ownership; ASCII `+ New Window`; clear local-window labels.
2. **Implemented in Phase 2 and verified:** indentation-only/no-connector default hierarchy, boundary browser badges, restrained parent/leaf styling; default-collapse policy with Domain Tree domains collapsed and Native browser/window/group branches all collapsed; manual `h/l/Enter` local folds and `H/L` all-branch controls; filter auto-reveal without overwriting manual expansion; clearing restores manual state. M21 persistence/config remains open.
3. Decide wake behavior when background restore is verified vs browser fallback; approve M21 wake-and-activate preference if needed.
4. Approve M20/M21 scope of group move/Flat group picker, whole-window close capability, URL navigation edit; decide whether Firefox containers are in scope; never force Zen parity.
5. Approve M21 JSON config schema/paths/keymap action registry, theme/ASCII defaults and violation fallback; decide whether search/filter/sort defaults persist.
6. Approve copy/duplicate/create protocol additive capability design and Copy-to-browser priority; resolve `p` pin vs paste / `a` add vs Audible key conflicts.
7. Approve benchmark directory/runner ownership/metadata and whether CI runs full workloads or smoke subset.
8. Keep M18 distribution decisions (release tag/artifact approval, signed-XPI path, notice scope) separate; no release action implied.
9. Approve or defer M22+ native frontend architecture/technology/cross-platform scope.

---

## 8. Validation and Repository Safety for This Investigation

- No Blood production code, browser adapter, protocol file, manifest, script, package lock or test behavior was modified.
- No benchmark directory was created; no release artifact/tag/publish was created.
- Existing `BUGS.md` and all M18/M19 historical records/statuses were preserved; M18 release blockers remain intact.
- Pre-existing untracked `.gitattributes` and lowercase `bugs.md` remain untouched and unstaged.
- Documentation link/license/release-tooling checks, `blood check`, `blood lint` and relevant existing tests are run as documentation-only validation (see completion report for exact results); no real-browser PTY suite is claimed rerun in this milestone beyond cited historical evidence.

---

## 9. M20 Phase 1 Implementation Result (IMPLEMENTED AND VERIFIED)

**Status:** Phase 1 implementation, tests, documentation and validation complete. At Phase 1 completion Phases 2–3 were not started; Phase 2 is complete in §10 and Phase 3 is complete in §11. Protocol v1, browser adapters (unchanged in Phase 1), composite ownership validation, selection/pending/retry lifecycle, existing M19 visual/hierarchy behavior and all M18 release blockers were preserved.

### 9.1 Implemented interaction contract

**Backspace/search editor:** non-empty query Backspace edits one character through the existing text input; Backspace on an empty active Search editor calls `clear_search` (exits search, clears query/action mode, rebuilds visible rows, restores remembered filter cursor when no persistent browser filter exists). It does not clear browser-instance filter, marks, visual state or unrelated view state, and does not close Help/Move/confirmation/group modals. Persistent filter semantics remain unchanged; `clear_search`/`enter_search` reset only search state.

**Final Escape priority and implemented transition table:** modal/help/overlay/active search editor → active visual range → independent Space marks → persistent query/filter → return from current view/mode → quit. Active search editor is tier 1 (Esc clears query/exits search and preserves marks/visual/browser filter); persistent query is below marks. Search result-action mode sits under modals and its Esc returns to ordinary search editing (unless visual is active, in which case visual cancels first, preserving marks).

| Context | 1st Esc | 2nd Esc | 3rd Esc | 4th Esc |
| --- | --- | --- | --- | --- |
| Help/Move/Close confirmation/Native group overlay | Close/cancel modal only; marks/query/visual preserved | Underlying context rule | — | — |
| Active Search editing (query non-empty or empty) | Clear query, exit Search, restore full list/cursor; preserve marks/browser filter | Underlying context rule | — | — |
| Search action mode (`ACTIONS`), no visual | Return to ordinary Search editing; query/marks preserved | Clear query/exit Search | Underlying context rule | — |
| Search action mode + visual | Cancel visual; keep independent marks/action mode/query | Return to Search editing | Clear query/exit Search | — |
| Flat visual + marks (+ optional query) | Cancel visual; keep marks/query | Clear marks; keep query | Clear query | Quit |
| Flat marks + query | Clear marks; keep query | Clear query | Quit | — |
| Domain Tree visual (+ marks/query) | Cancel visual; keep marks/query/view | Clear marks; keep query/view | Clear query; keep Tree | Leave Tree → Flat; next Esc quits in Flat |
| Domain Tree marks/query | Clear marks; keep query/view | Clear query; keep view | Leave Tree → Flat | Quit in Flat |
| Domain Tree clean | Leave Tree → Flat | Quit | — | — |
| Native Groups visual (+ marks/query) | Cancel visual; keep marks/query/view | Clear marks; keep query/view | Clear query; keep view | Leave Native → Flat; next Esc quits |
| Native Groups marks/query | Clear marks; keep query/view | Clear query; keep view | Leave Native → Flat | Quit |
| Native Groups clean | Leave Native → Flat | Quit | — | — |
| Resource view | Return to tab list | Underlying Flat cascade | — | — |

Visual cancel always uses `cancel_visual_selection` (preserves independent marks); all clear/leave steps preserve browser filter. Modals return to the underlying state (including search action mode) with unrelated selection untouched. Short-terminal Escape uses the same branches (search Esc verified at 80×5).

**Search result action mode (`Tab`):** distinct `state.search_action_mode` while `searching` remains true; `Tab` enters only when results exist (Flat visible rows, Tree/Native nodes), showing an `ACTIONS <query>` row and a dedicated action footer (`Enter open · Tab edit · Esc edit · j/k select · Space mark · v visual · x p s m act · ? help`). Navigation/selection reuse `move_selection`/Domain Tree/Native navigation and existing stable-ID marks/visual state; actions reuse existing dispatch (`x/p/s/m/w/u/J/K` Flat; `x/p/s/m/w/u` Tree; `x p s m w` plus native group actions and modal overlays Native) and operate on effective marks/visual selection, falling back to the current search result/node only when no explicit selection exists. Operation keys never edit the query; query text and search mode remain active through pending/completion. Enter retains documented `search_submit_result` activation/open behavior and filter retention; Esc/Tab returns to search editing with query preserved; Help/Move/confirm/group overlays have priority and return to action mode when closed. Active/discarded discard guards still reject explicitly without activation; non-activation actions do not dispatch `.ActivateTab`. Bulk wake (>1 target) is rejected explicitly; Phase 1 preserved activation-wake semantics, and Phase 3 later implemented verified background wake while keeping bulk wake guarded (§11).

**Domain Tree selection/multi-action parity:** added Tree visual mode start/exit/cursor range over visible tab leaf nodes, stable-ID visual set, `Esc` cancel preserving marks, `v` keep-as-marks using shared selection helpers; DomainGroup now caches `visual_tabs` alongside `marked_tabs` and renders `●N`/`◉M` (visual precedence leaf shapes) without shifting columns. `domain_tree_action_selection_ids` prefers explicit effective marks/visual selection and falls back to selected group/leaf `domain_tree_action_ids`; all `x/p/s/m/w/u` use shared dispatch (close confirmation, pin, discard guards, move picker/sequence, restore) with no Tree-specific operation engine. Bulk close/move include composite `browser|tab` refs for duplicate raw IDs and pending per-browser ownership; partial failure consumes successes and retains failures/skips; total failure preserves visual retry range; hidden filtered/collapsed descendant counts remain explicit via selection summary/caches. Group fallback still covers all group tabs when no explicit marks/visual exist. `u` restore is now bound in Tree visual/normal; Native behavior otherwise preserved.

### 9.2 Files changed and validation

Implementation files: `core/state.blood` (`search_action_mode` state/lifecycle), `core/events.blood` (clear-tabs reset), `core/domain_tree.blood` (visual ranges/counts/action selection), `core/selection.blood` unchanged, `ui/input.blood` (modality ordering, Backspace, action dispatch, Escape cascade, Tree visual/actions/wake/undo), `ui/app.blood` (ACTIONS row/footer, Tree visual footer), `ui/domain_tree_view.blood` (visual counts/leaf/group markers), `ui/key_reference.blood` (Help/key hints/footer metadata), `ui/responsive.blood` (tree marker width for combined counts). Documentation: `README.md`, `docs/SEARCH.md`, `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`, `docs/TESTING.md`, `ROADMAP.md`, this report. Tests: `tests/unit/m20_phase1_interaction_tests.blood` (13 deterministic tests: search Backspace/filter/cursor/modal, action mode non-activation/query isolation/multiple/failure-retry/guards/modal nesting/Enter activation, Flat/Tree/Native Escape matrix, Tree visual/marks/composite duplicate IDs/scope/partial failure/undo/wake rejection), `tests/integration/tui_m20_phase1_interaction_pty_smoke.py` (mock Backspace/action/Enter/Escape/short-terminal + bridge persistent-filter/Tree visual/cross-browser pin no-activation), updated intentionally affected existing unit expectations (new Escape order/Help copy/tree help), `tui_native_groups_bridge_pty_smoke.py` Escape priority, and `tui_multi_browser_identity_pty_smoke.py` deterministic A-before-B snapshot order (removes pre-existing PTY ordering flake; no browser behavior changed).

Validation: `blood check` passed; `blood lint` 0 findings; `blood build` passed; `blood test --skip-tag bench` passed (431 picked, 368 executed, 63 cached, 0 failed); full `blood test` passed (463 picked, 399 executed, 64 cached, 0 failed); deterministic mock/bridge PTY suites including the new M20 fixture passed; `release_tooling_smoke.py` passed; `git diff --check` clean. Real-browser spot checks on the available Linux environment: Chromium search/sort, Domain Tree and operations PTY suites passed; Chromium native-groups full-permission and permission-less scenarios passed (the multi-profile scenario hit an existing test-helper expectation of single-browser idle search copy `"Search tabs by title"` while the two-browser screen correctly shows `"Search tabs · title/domain/browser/window"`; adapter/UI behavior under test was unaffected and this helper was not changed in Phase 1); Firefox and Zen native-groups full/permission-less/combined PTY suites passed. Other real-browser suites not related to Phase 1 were not rerun; browser adapters/protocol were not modified.

Performance (release benchmarks, pre-change baseline vs post-change, same host/noisy shared environment): Domain Tree 10k cold build 13.38→12.88 ms, rebuild 8.45→8.69 ms, filter 9.28→9.42 ms, render 173→180 µs (100→153 µs at 100 tabs; 5000 139→141 µs); search 5k fuzzy 744→886 µs (run variance; 1000 269→189 µs), navigation 5k search 2308→1566 µs, visual navigation 1064→1259 ns; selection visual 5k extend 210→153 µs, cancel 11.5→10.7 µs; `performance_baseline.py` startup 11.6→11.5–12.4 ms, idle CPU 0.00%, RSS 5.06→5.06–5.08 MB, input-to-render avg 2.03→2.10–2.13 ms (pre M19 range 2.01–2.18 ms; p95/max noise overlaps). No repeated full-scan or per-frame allocation was added; action-mode state is a boolean, selection/action paths reuse cached/selection-bounded structures, Domain Tree visual count refresh is linear in selection size only when visual changes and hidden until visual active. No performance improvement is claimed from noisy single-run deltas; no consistent regression was measured.

**Result (Phase 1 milestone):** M20 Phase 1 complete; PI-08 resolved. PI-01 copy issue, then-pending Phase 2 layout/hierarchy/collapse work (now §10) and Phase 3 wake/group/window capabilities remained open; `BUGS.md` unchanged.


---

## 10. M20 Phase 2 Implementation Result (IMPLEMENTED AND VERIFIED)

**Status:** Phase 2 implementation, deterministic tests, documentation, PTY coverage and benchmark comparison are complete. At Phase 2 completion Phase 3 was not started; Phase 3 is complete in §11. Protocol v1, browser adapters (unchanged in Phase 2), composite ownership, browser-native group state, existing operation/pending/retry semantics, M20 Phase 1 Escape/Backspace/ACTIONS contract and all M18 release blockers were preserved unchanged.

### 10.1 Implemented layout, identity and hierarchy changes

- **Search/footer layout:** removed the permanent idle search row; idle list layout allocates only header/summary/table/body/status/footer. Active Search (`SEARCH`), persistent query (`FILTER`) and search `ACTIONS` use the bottom slot and replace normal footer hints without overlapping status/modals; clearing search/filter restores the normal footer immediately. Full/compact/minimal/tiny height contracts and shared page/viewport math were updated together (`core/state.blood` `list_layout`/`tab_list_layout` helpers and `ui/app.blood`).
- **Browser identity and roster:** multi-browser tab rows use raw cached titles (`row_display_title` no longer repeats `[chrN]`); browser badges live at boundary rows/headers/domain groups and a restrained full/compact/badge roster moved from the removed idle row to the normal footer right side (badges when space is tight; header/all-filter indicators persist at every supported width). Single-browser labels stay unbadged; multi-browser window labels are `WINDOW <badge>:<short>` and single-browser labels are `WINDOW <short> (local)`, explicitly marking browser-session-local opaque IDs rather than ordinals. Move targets/source context follow the same labels. Help/key reference updated with local-window-ID wording.
- **Metric visibility:** `TabRow` caches per-row real bytes/permille availability; `AppState` caches whether any visible row has real memory/CPU metrics. Flat `Memory`/`CPU` columns render only when available and above existing width thresholds; filtering/sorting/event metric updates refresh availability without full-tab scans or new collection. Resource Monitor remains the shared process/browser metrics surface; absent/placeholder metrics stay hidden rather than fabricated.
- **Window sections:** manual order keeps compact one-line window headers/counts/ACTIVE markers. Non-manual global sorts omit repeated header/separator rows; at standard widths multi-window lists show a `Win` column (browser-scoped in multi-browser sessions) for ownership. Global sort/physical-order semantics and tab-only navigation are unchanged.
- **New Window glyph:** move picker label is one-cell ASCII `+ New Window` (no U+FF0B), with label width adjusted for aligned active/count/pinned columns and stable cursor/selection across Unicode/NO_COLOR terminals; unit/PTY regressions assert no fullwidth plus and selected alignment.
- **Indentation-only hierarchy:** `hierarchy_prefix()` emits capped indentation spaces only (no `├`/`└`/`│` connector glyphs); fold `-`/`+`, cursor `▸`, marks `●`/`◉` and right-aligned descendant counts remain distinct text/shape cues (NO_COLOR-safe). Domain Tree groups retain browser badges at the domain boundary; Native browser rows retain badges, window rows keep scoped labels, and group/leaf rows no longer repeat browser prefixes. Domain Tree leaf indentation width was fixed to its full cell width.
- **Expansion architecture and policy:** existing keyed expansion cache sets were reused and renamed from `collapsed` to `expanded` (opt-in session expansion, default empty). Domain Tree domains and Native browser/window/native-group branches all start collapsed; Native ungrouped tabs appear when their Window branch is expanded. `h/l/Enter` perform local fold/parent/child actions; `H`/`L` collapse/expand all branches in Tree/Native normal and search-`ACTIONS` mode without dispatching operations or changing marks/query. Filter/search auto-reveal is computed from `filters_active()` while building visible nodes without mutating the manual expanded set; clearing the filter restores the prior manual state and remembered selection. Selection stays on the existing node key where visible, collapses to parent/group intentionally when hidden, and collapsed/ filtered hidden selection counts remain reported. No persistence/keymap/config was added (M21).

### 10.2 Files changed

Implementation: `core/state.blood`, `core/domain_tree.blood`, `core/native_groups_view.blood`, `core/move.blood`, `ui/app.blood`, `ui/input.blood`, `ui/domain_tree_view.blood`, `ui/native_groups_view.blood`, `ui/responsive.blood`, `ui/key_reference.blood`. Tests/benchmarks: new `tests/unit/m20_phase2_layout_hierarchy_tests.blood`, new `tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py`, updated affected unit tests/PTY fixtures, and benchmark baselines (`tests/bench/domain_tree_bench_tests.blood`, `tests/bench/native_groups_view_bench_tests.blood`) that report default-collapsed cold entry and explicit expanded baseline separately. Docs: `README.md`, `ROADMAP.md`, `docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md`, `docs/TESTING.md`, `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md` plus Help/key reference. Pre-existing untracked `.gitattributes`/lowercase `bugs.md` untouched; `BUGS.md` unchanged.

### 10.3 Tests and validation

- New deterministic Blood tests (7 tests) cover no-idle search/bottom slot layout at wide/compact/tiny + status, multi-browser boundary identity without per-tab prefixes and footer roster, metric-column hide/show/filter/selection stability with real tab metrics, `(local)`/scoped window labels + Manual vs non-manual `Win` column + ASCII `+ New Window` picker alignment, Domain Tree default-collapse/manual/filter-reveal/restore/H-L/no-dispatch, Native Groups default-collapse/window/group/filter/H-L/no-dispatch, and expansion preserving selection/marks plus `ACTIONS` query isolation.
- New deterministic mock+bridge PTY fixture `tui_m20_phase2_layout_hierarchy_pty_smoke.py` exercises removed idle search, bottom Search/filter at wide/short/narrow sizes, hidden metric columns, ASCII New Window selection, Tree/Native default collapse + filter restore + ACTIONS H/L isolation, footer roster/boundaries, real per-tab metric update/filter hide/restore, local/scoped window labels and bridge command isolation.
- Existing deterministic unit + mock/bridge PTY suites were updated intentionally for Phase 2 presentation/default-collapse semantics (legacy expanded flows explicitly expand with `L` where they are not testing collapse policy) and all pass. Existing `tui_accessibility_consistency_pty_smoke.py` NO_COLOR/Unicode/CJK and `tui_hierarchy_clarity_pty_smoke.py` responsive sweeps pass with indentation-only hierarchy.
- Validation on the final tree: `blood check` passed; `blood lint` 0 findings; `blood build` passed; `blood test --skip-tag bench` passed (438 picked, 374 executed, 64 cached, 0 failed); full `blood test` passed (470 picked, 406 executed, 64 cached, 0 failed); all 15 deterministic TUI mock/bridge PTY suites including the new M20 Phase 2 fixture passed; `multi_browser_worker_smoke.py` and `release_tooling_smoke.py` passed; `git diff --check` clean. Real-browser spot checks on available Linux binaries: Chromium Domain Tree, search/sort, operations and native-groups (full permission, permission-less and multi-profile isolation) PTY suites passed; Firefox and Zen native-groups (full permission and permission-less) PTY suites passed. Adapters/protocol configs were not modified; unrelated real-browser suites were not claimed beyond those runs.

### 10.4 Performance comparison (same host, noisy shared environment)

Phase 1 baseline values are from §9.2; Phase 2 values are final-tree release runs. Benchmarks were updated because default cold entry now builds collapsed branches; explicit `expand_us` records the additional work only when all branches are opened, so cold-build comparisons are not like-for-like.

- Domain Tree 10k: default collapsed cold build `12.997 ms` vs Phase 1 fully-expanded `13.382 ms` (fewer initial nodes; group construction dominates); explicit `expand_all` `8.463 ms` when all 10k leaves are opened; rebuild `8.930 ms` vs `8.448 ms`; filter `9.790 ms` vs `9.276 ms`; render `169 µs` vs `173 µs`; 5k render `144 µs` vs `139 µs`. Heavy 10k/10-domain build `11.668 ms`, filter `7.132 ms`, render `293 µs`.
- Native Groups view (Phase 2-only baseline measurements from `native_groups_view_bench_tests.blood`; prior docs values in parentheses from `docs/PERFORMANCE.md`): 1k/50g/1b cold `535 µs` (`522`), explicit expand `36 µs`, rebuild `532 µs` (`409`), membership update `507 µs` (`410`), search `441 µs` (`353`), filter `458 µs` (`400`), render `171 µs` (`164`); 5k/500g/1b cold `2174 µs` (`2063`), explicit expand `175 µs`, rebuild `2281 µs` (`1894`), render `192 µs` (`215`); 5k/500g/2b cold `3343 µs` (`2459`), explicit expand `50 µs`, rebuild `2644 µs` (`2352`), render `190 µs` (`222`). Differences overlap shared-host variance; no speedup is claimed, and explicit expansion is opt-in user work.
- Window/section layout benchmark: 100/1k/5k render `195/164/176 µs`, nav-render `171/166/180 µs`, filter `14/118/738 µs`; non-manual Name sort omits repeated headers (`sort_name` `9/62/407 µs`). Search 5k fuzzy `871 µs` vs `744 µs` (1k `160 µs` vs `269 µs`); navigation 5k search `2200 µs` vs `2308 µs`, visual nav `1092 ns` vs `1064 ns`; selection 5k visual extend `169 µs` vs `210 µs`, cancel `10.4 µs` vs `11.5 µs`.
- `performance_baseline.py`: startup `11.6 ms` (same), idle CPU `0.00%`, RSS `5.08 MB` vs `5.06 MB`, input-to-render avg `1.85 ms` (p95 `2.41`, max `2.47`, 22 samples) vs avg `2.03 ms` (within previously observed noise range). No per-frame full-tab scan, new collection or unnecessary hierarchy rebuild was added: visible metric flags are refreshed on rebuild/row-metric updates only, window sections/display rows are cached, expansion toggles operate on cached nodes, and render walks only the viewport.

**Result:** M20 Phase 2 complete at this milestone; Phase 3 operation/wake consistency was still pending then and is now complete in §11. `BUGS.md` unchanged; M18 release blockers remain unchanged.


---

## 11. M20 Phase 3 Implementation Result (IMPLEMENTED AND VERIFIED)

**Status:** M20 Phase 3 operation consistency, background wake and Flat group workflows are implemented, tested and documented. M21 and M22+ are **not started**. Protocol v1 was not changed; adapters were modified only to use verified background `tabs.reload` for the existing `set_discarded {discarded:false}` command. M18 release blockers, M19 records, all prior M20 Phase 1/2 contracts and `BUGS.md` are preserved unchanged (untracked `.gitattributes`/lowercase `bugs.md` untouched).

### 11.1 Implemented changes

- **Background wake (non-activating):** core wake now sends existing `SetDiscarded { tab_id, discarded: false }` instead of `.ActivateTab`; `OperationKind.Wake` is capability-gated by `discard_tab` (unsupported label `waking tabs`). Both Chromium and Gecko adapters use `tabs.reload(resolved.localId)` for `discarded:false` only (no `tabs.update(active)` or `windows.update(focused)`), and the deterministic mock wakes in place without activation/focus/`WindowFocused`/`TabActivated`. Wake still requires a discarded tab, uses authoritative `tab_discarded {discarded:false}` + response confirmation (including response-before-event), preserves existing Chromium discard replacement-ID aliasing, reports failures without optimistic state/selection loss, and keeps bulk wake explicitly rejected (`Bulk wake is not supported; wake one tab at a time`). Explicit `Enter`/activation still uses `.ActivateTab` plus focus/reload behavior unchanged.
- **Operation consistency and scope wording:** close confirmations now carry explicit scope context for Native Groups group/window/browser nodes and Domain Tree domain nodes: `Close <n> tabs in group <label>?`, `Close <n> tabs in WINDOW <label>?`, `Close <n> tabs in browser <identity>?`, `Close <n> tabs in domain <label>?` (multi-browser labels include `[badge]`); explicit Space marks/visual selection keep `Close <n> selected tabs?`. Overlay body states `Only these tabs close; others stay open.`; status shows `Confirm close in <scope>`; cancel/confirm/tab-close/disconnect/browser removal clear the scope, and pending/skipped/unsupported/partial-failure reporting remains the shared batch lifecycle. Existing Native `x/p/s/m/w` node and whole-window actions, group create/add/remove-tabs/rename/color/fold/remove-group, capability guards, ambiguity guards and retryable selection are preserved and covered by the support matrix below.
- **Native footer context gating (PI-04 resolved):** `c`/`a`/`d` hints are shown only when the selected row is a member tab or an explicit mark/visual selection exists; `d` additionally appears only for a grouped tab (or explicit selection). Browser/window/group rows no longer advertise create/add/ungroup-tab hints that validation would reject; `R`/`C`/`z`/`X` remain gated by selected group metadata/capability.
- **Flat move picker native-group destinations:** `MoveTarget` now distinguishes group/new-group targets alongside windows/new-window. For a uniform same-browser/same-window selection in Flat, targets include existing same-window native groups (`GROUP <title>`, `GROUP [badge] <title>` in multi-browser sessions) with count/pinned metadata and `+ New Group` when `tab_group_membership` + `tab_group_add_tabs`/`tab_group_create` permit; `+ New Window` remains last. Mixed-window/cross-browser selections offer only window/`+ New Window`; Tree/Native callers keep window/`+ New Window` only. Groups with ambiguous IDs across windows/metadata, pending group operations, required-but-missing metadata (metadata-capable orphan membership), or all selected tabs already in that group are not offered; membership-only adapters without metadata can offer tab-derived groups. Targets refresh on group metadata/membership events: renames keep child identity by `(window_id, group_id)`, removed groups explicitly warn and fall back to nearest surviving real target or `+ New Window`/`+ New Group` (never silent misrouting). Confirmation dispatches existing `add_tabs_to_group`/`create_tab_group` pending operations; cancellation preserves marks/query, total batch failure preserves retryable selection and authoritative membership, and successful retries consume selection once.
- **Performance/scans:** group-target building queries capabilities once, uses O(T + G + S) scanning/maps (no per-candidate `native_group_is_ambiguous` scans or nested selection scans), skips the tab scan when metadata-capable browsers have no native groups, and is event-driven on open/refresh (no per-frame scan). Group preflight dedupe uses `Set` instead of quadratic list scans; default target selection preserves prior behavior (first real destination, otherwise `+ New Window` when no other real destination exists) while `+ New Group` stays reachable by navigation. No new protocol command, adapter capability or capability fabrication was added.

### 11.2 Operation support matrix

| Operation | Flat | Domain Tree | Native Groups | Search `ACTIONS` |
| --- | --- | --- | --- | --- |
| Activate/open (`Enter`) | Selected tab via `.ActivateTab` + focus | Selected leaf / toggle group | Selected member tab / toggle TUI fold | Open/activate selected result (filter retained) |
| Close (`x`) | Effective marks/visual/current tab; generic selected-tabs confirmation for >1 | Effective marks/visual else all tabs in selected domain group (`domain` scope confirmation) | Effective marks/visual else selected node tabs (`group`/`WINDOW`/`browser` scope confirmation) | Same view-specific target rules without editing query |
| Pin/unpin (`p`) | Effective selection/current tab; bulk target rule | Effective selection else domain tabs | Effective selection else node tabs | Same view-specific target rules |
| Discard/sleep (`s`) | Effective selection/current tab; active/audible/loading/already-discarded guards/skips | Effective selection else domain tabs | Effective selection else node tabs | Same guards/target rules |
| Wake (`w`) | One discarded tab via background `SetDiscarded false`; >1 rejected | Same, mark/visual/node fallback; >1 rejected | Same, mark/visual/node fallback; >1 rejected | Same view-specific target rules; >1 rejected |
| Move (`m`) | Existing windows + same-window native groups + `+ New Group` + `+ New Window`; mixed-window/cross-browser group targets omitted | Existing windows + `+ New Window` (group targets disabled) | Existing windows + `+ New Window` (full group actions via `a`/`c` overlays) | Opens current view's move picker; Flat uses group targets, Tree/Native window-only |
| Reorder (`J`/`K`) | Physical selection reorder; skips incompatible/pinned boundaries | Not bound | Not bound | Flat only; same physical reorder semantics |
| Undo closed (`u`) | Restore closed tab/window | Restore; marks/visual preserved | Restore; marks/visual preserved | Restore in Flat/Tree/Native per view |
| Group create/add/remove tabs | Via move picker group targets / `+ New Group` (add/create only) | Not available | `c`/`a`/`d` contextual; capability/ambiguity/same-window guards; footer `c/a/d` only with actionable tab/selection | Same Native actions available; footer/overlay rules preserved |
| Group rename/color/fold/remove group | Not available | Not available | `R`/`C`/`z`/`X`; metadata/ambiguity/capability guards; remove-group ungroups only and confirms | Same Native actions available |
| Whole-group move (`tabGroups.move`) | Not exposed (probe-only; Zen fails/mirrors) | Not exposed | Not exposed | Not exposed |

Shared invariants across all views: skipped/unsupported/failed targets are reported honestly; successful IDs are consumed only on authoritative completion; failed/skipped selections remain retryable; no optimistic success; composite browser ownership is never mixed; conflicting browser/cross-window operations reject rather than silently moving unrelated tabs; pending op cap remains guarded.

### 11.3 Real-browser background wake probe results

Reproducible script: `tests/integration/operation_capability_probe.py <chromium|firefox|zen>` (also embedded in `docs/TESTING.md`). Real browser versions: Chromium `159.0.8154.112`, Firefox `162.0.2`, Zen `1.28b`. Chromium discard can replace the tab ID; the probe reloads the post-discard ID.

| Browser | `tabs.reload(discarded id)` | Discarded → awake | Active tab / window focus / window / index / ID | `tab_activated` | Invalid/missing tab reload |
| --- | --- | --- | --- | --- | --- |
| Chromium 159 | succeeds | `true` → `false`, status `complete` | original active tab/focus preserved; same post-discard ID/window/index; tab remains inactive | none | rejects (`No tab with id`) |
| Firefox 162 | succeeds | `true` → `false`, status `complete` | original active tab/focus preserved; same ID/window/index; tab remains inactive | none | rejects (`Invalid tab ID`) |
| Zen 1.28b | succeeds | `true` → `false`, status `complete` | original active tab/focus preserved; same ID/window/index; tab remains inactive | none | rejects (`Invalid tab ID`) |

Observed reload events include `discarded:false` plus status/loading/complete updates; no activation/focus events. Real regression coverage was added to `external_discard_wake_chromium_smoke.py` (active/focused discarded reload case plus background `set_discarded false` preserving active tab/focus and emitting no `tab_activated`) and `gecko_adapter_smoke.py` (Firefox and Zen background `set_discarded false` preserving active tab). **Implementation choice:** reuse existing `set_discarded {discarded:false}` instead of adding a protocol command; activation remains separate. Bulk wake remains guarded because the product asks for explicit single-tab wake and avoids surprising multi-tab focus/reload semantics.

### 11.4 Native group move and membership probe results

Same probe script, real browsers/windows/groups in isolated temporary profiles (no personal browser data). "Reject" means the browser API rejected and the probe confirmed state remained authoritative.

| Probe | Chromium 159 | Firefox 162 | Zen 1.28b |
| --- | --- | --- | --- |
| `tabGroups.move` exists | yes | yes | yes |
| Whole group to second window | succeeds; group ID/members/order and active tab/focus preserved | succeeds; group ID/members/order and active tab/focus preserved | returns `An unexpected error occurred`; mirrored entries appear across windows and group/member sets diverge (BUG-056) |
| Member moved out cross-window via `tabs.move` | succeeds; becomes ungrouped (`groupId:-1`) | succeeds; becomes ungrouped | API succeeds but mirror behavior makes window/group observations inconsistent (BUG-056 caveat) |
| Ungrouped tab into existing same-window group | succeeds | succeeds | succeeds in this isolated same-window probe |
| New group from ungrouped tabs | succeeds | succeeds | fails with `An unexpected error occurred` in the multi-window/window-sync probe (BUG-056 caveat) |
| Cross-window tab into existing group (`tabs.group`) | succeeds and moves tab into group window | succeeds and moves tab into group window (application adapters still reject cross-window by design) | API returns success but tab remains in its original window/mirror state — unreliable under window sync |
| Missing destination window | rejects (`No window with id`) | rejects (`Invalid window ID`) | rejects (`Invalid window ID`) |
| Partial batch with missing/invalid tab ID | rejects atomically (`No tab with id`); valid tab unchanged | rejects atomically (`Invalid tab ID`); valid tab unchanged | rejects atomically (`Invalid tab ID`); valid tab unchanged |
| Stale group ID | rejects (`No group with id`) for add/move | rejects (`No group with id`) for add/move | rejects/fails with unexpected error in multi-window sync state |
| Cross-browser native move | not supported by architecture (no API; explicit skip/no cross-browser mixing) | same | same |

**Disposition:** whole-group `tabGroups.move` is **not exposed** in M20: Chromium/Firefox work, but Zen is not reliable and no protocol capability was approved. It remains an M21 candidate behind a verified additive `tab_group_move` capability with explicit Zen ambiguity blocking. Existing adapter/core same-window group validation remains unchanged; Flat picker group targets rely on those guards and omit ambiguous/cross-window/broken destinations. No new reproducible defect was discovered, so `BUGS.md` was not changed; BUG-056 remains open/experimental.

### 11.5 Files changed

- **Implementation:** `core/operations.blood` (wake payload/capability/close confirmation context helpers), `core/browsers.blood` (`Wake` capability/label), `core/move.blood` (`MoveTarget` group/new-group targets, selection scope/ownership/pending/ambiguity guards, refresh/default target/confirm dispatch, O(T+G+S) candidate scan, set-based preflight dedupe), `core/state.blood` (`confirm_context`), `core/events.blood` (context clearing and group-event target refresh), `adapters/chromium/background.js` and `adapters/firefox/background.js` (`set_discarded false` background `tabs.reload`), `adapters/mock/adapter.blood` (non-activating wake), `ui/input.blood` (scope context for Tree/Native close, bulk-wake copy, group action context), `ui/app.blood` (scoped confirmation title/body, Native footer context gating), `ui/key_reference.blood` (Help copy for background wake/move groups/close scope/context hints).
- **Tests/benchmarks:** new `tests/unit/m20_phase3_operations_tests.blood` (9 tests), new `tests/integration/tui_m20_phase3_operations_pty_smoke.py`, new `tests/bench/m20_phase3_operations_bench_tests.blood`, new `tests/integration/operation_capability_probe.py`; updated `tests/mock/mock_adapter_tests.blood`, `tests/unit/operations_tests.blood`, `tests/unit/reconciliation_tests.blood`, `tests/unit/m20_phase1_interaction_tests.blood`, `tests/unit/m20_phase2_layout_hierarchy_tests.blood`, `tests/unit/move_picker_tests.blood`, `tests/unit/move_operations_tests.blood`, `tests/unit/stabilization_tests.blood`, `tests/unit/navigation_tests.blood`, `tests/unit/help_content_tests.blood`; updated `tests/integration/external_discard_wake_chromium_smoke.py`, `tests/integration/gecko_adapter_smoke.py`, `tests/integration/tui_help_search_consistency_pty_smoke.py`, `tests/integration/tui_move_picker_mock_pty_smoke.py`, `tests/integration/tui_short_terminal_modal_pty_smoke.py`, `tests/integration/tui_stabilization_chromium_pty_smoke.py`, `tests/integration/tui_domain_tree_chromium_pty_smoke.py`.
- **Documentation:** `README.md`, `ROADMAP.md`, this report, `docs/TESTING.md`, `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`, `docs/SEARCH.md` plus Help/key reference. `BUGS.md` unchanged; untracked `.gitattributes`/lowercase `bugs.md` untouched.

### 11.6 Tests and validation

- `blood check` passed; `blood lint` 0 findings; `blood build` passed; `blood test --skip-tag bench` passed (446 picked, 382 executed, 64 cached, 0 failed); full `blood test` passed (479 picked, 415 executed, 64 cached, 0 failed); `git diff --check` clean.
- New Phase 3 deterministic unit tests (9) cover: non-activating background wake protocol/state/status/event ordering/no `TabActivated`/failure preservation/capability/bulk rejection; Native footer `c/a/d` context gating (PI-04); explicit close scope wording for Native group/window/browser and Domain Tree domain + cancel/clear/selection preservation; Flat group targets same-window/ownership/capability/pending/ambiguous/orphan/membership-only/mixed selection guards; authoritative `AddTabsToGroup`/`CreateTabGroup` dispatch, partial batch failure retention and retry, cancellation/selection/query preservation; target rename/removal refresh and explicit fallback.
- New deterministic mock/bridge PTY fixture `tui_m20_phase3_operations_pty_smoke.py` covers background search-ACTIONS wake, bulk wake rejection, Flat `+ New Group`/existing-group destinations, Native group close scope, multi-browser group destination ownership/no cross-browser mixing, authoritative pending/completion, Native footer node/member gating, and group/window/domain confirmation scopes; all 16 deterministic TUI mock/bridge PTY suites passed (including updated navigation/help fixtures).
- Real-browser suites on available Linux binaries passed: Chromium adapter smoke, Chromium move reliability, Chromium external discard/wake smoke (including new background preserving active/focus), Chromium native-groups full/permission-less/multi-profile, Chromium operations/stabilization/multitab/Domain Tree/search-sort/native-groups PTY suites; Firefox and Zen adapter smoke (including new background wake) and move reliability; Firefox/Zen native-groups smoke (permission-less/full, Zen mirroring documented) and native-groups PTY suites; `operation_capability_probe.py` completed Chromium/Firefox/Zen wake + group-move probes; `release_tooling_smoke.py` and `multi_browser_worker_smoke.py` passed. Protocol configs/schema unchanged; unrelated real suites are not claimed beyond runs listed here.

### 11.7 Performance comparison (same host, noisy shared environment)

- New Phase 3 benchmark (`tests/bench/m20_phase3_operations_bench_tests.blood`): 5,000 tabs / 10 windows / 100 groups / 500 selected — window-only target build `121 µs`, group-enabled target build `587 µs`, Flat picker open (with group targets) `874 µs`, refresh `721 µs`; 5,000 tabs / 1 window / 500 groups / 1,000 selected — target build `3.10 ms`, picker open `3.70 ms`, synchronous `add_tabs_to_group` initiation `4.69 ms`, synchronous `create_tab_group` initiation `4.10 ms` (includes 1,000-tab validation/dedupe, one pending command only; no per-frame work). Exact numbers vary with host load; no thresholds are invented.
- Existing move-picker release benchmark after the scan-skip optimization matches Phase 2 baseline behavior: 5,000-tab states open `0–14 µs` vs baseline `0–14 µs`; switch/render `178–267 µs` vs `219–326 µs`; navigation nanoseconds and bulk initiation remain in the same noisy range. Metadata-capable no-group states skip the group tab scan; group-enabled states scan once on explicit open/refresh (event-driven, not per frame) and use O(T+G+S) maps/Set dedupe. No new protocol/capability query duplication or per-frame scan was added.

**Result:** M20 Phase 3 complete; M20 Phases 1–3 complete and verified. PI-04 resolved; PI-01, PI-02, PI-03 and PI-11 remain open follow-up items. M21/M22+ not started. `BUGS.md` unchanged; M18 release blockers remain unchanged.
