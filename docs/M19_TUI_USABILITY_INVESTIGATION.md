# M19 — TUI Usability and Visual Consistency Investigation (Phases 1–7 Results)

**Date:** 2026-12-31
**Status:** **PHASE 1 INVESTIGATION COMPLETE; PHASES 2 (BUG-082), 3
(HELP/FOOTER/KEY/SEARCH CONSISTENCY), 4 (RESPONSIVE LAYOUT/STATUS/SELECTION
VISIBILITY), 5 (MULTI-BROWSER IDENTITY/FILTER/NAVIGATION CLARITY), 6 (DOMAIN
TREE/NATIVE GROUPS HIERARCHY CLARITY) AND 7 (ACCESSIBILITY, TERMINAL
COMPATIBILITY, MOUSE AND SORT EVALUATION) IMPLEMENTED AND VERIFIED. M19
OVERALL COMPLETE — all planned phases 1–7 are complete and M19-F11 is
addressed for the defined accessibility scope; theme/ASCII preference settings,
an optional broad mouse layer and per-view context-aware sorts remain
explicitly deferred to M20/M21 maintainer decisions, and PI-07 remains
maintainer-decision-gated.** Phase 1 was documentation-only. Phase 2
is the narrow short-terminal modal-safety fix; Phase 3 is the help/footer/key
consistency and search-guidance/copy fix; Phase 4 is the responsive width/
height tier, footer-priority, status-retention and selection-visibility fix;
Phase 5 adds persistent multi-browser filter/roster/window identity and
discoverability without changing multi-browser semantics, stable IDs, protocol
or adapters; Phase 6 adds connector/indent hierarchy clarity, distinct fold vs
cursor markers, parent/child header treatment and descendant-marker stability
while preserving fold/filter/selection semantics and the existing expanded
default; Phase 7 distinguishes mark/visual shapes without color, adds Help and
Native header legends, fixes Unicode/CJK/combining cell-width budgeting and a
tests matrix for monochrome/NO_COLOR/CJK, disables unused terminal mouse
capture while keeping keyboard-first behavior, and documents the deferred
theme/ASCII/mouse/sort decisions. Changes are UI/core presentation helper
state, tests and documentation only. No protocol, adapter, keybinding
semantics, operation dispatch, selection lifecycle or view separation changed.
**Repository baseline:** Phase 1 audit baseline `2b2549c` (`docs(licensing):
finalize MIT license and third-party notices`), report commit `f06d99d`
(`docs(m19): add TUI usability investigation`); Phase 2 `04821ef` (`fix(tui):
prevent invisible modal target confirmation`); Phase 3 `798b765` (`feat(tui):
unify mode help, footers and search guidance`); Phase 4 `95a697d` (`feat(tui):
improve responsive layout and selection visibility`); Phase 5 `da536a0`
(`feat(tui): improve multi-browser identity and filter clarity`); Phase 6
`919de4e` (`feat(tui): improve hierarchy clarity and visual polish`, also the
Phase 7 baseline).
**Scope:** evidence-backed audit of the current Blood TUI: architecture,
mode-by-mode interaction, keybinding consistency, visual layout, terminal
responsiveness, discoverability, accessibility/compatibility, performance
constraints, confirmed defects/findings, investigation follow-ups, prioritized
recommendations, proposed implementation phases, regression/test strategy,
non-goals, unresolved questions and final M19 recommendation; plus the Phase 2
implementation/verification result for BUG-082, Phase 3 implementation/
verification result for M19-F02/F03/F04/F10, Phase 4 implementation/
verification result for M19-F05/F06/F08, Phase 5 implementation/
verification result for M19-F07/PI-09, Phase 6 implementation/verification
result for M19-F09 plus PI-07 default-collapse evaluation, and Phase 7
implementation/evaluation result for M19-F11/PI-05/PI-06/PI-10.
**Phase 7 implementation note:** Phase 7 is recorded in §10.6; deferred
theme/ASCII preferences, optional broad mouse interaction and context-aware
per-view sorts remain explicit M20/M21/maintainer decisions and do not reopen
M19 or block M18 release work.
**Related records:** `ROADMAP.md` §6 (M19 status and implementation phases),
`BUGS.md` BUG-082 (new confirmed P1 defect from Phase 1; fixed in Phase 2),
`docs/M18_RELEASE_READINESS_AUDIT.md` (unchanged M18 blockers),
`docs/SEARCH.md`, `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`,
`docs/ARCHITECTURE.md`, `docs/TESTING.md`, `docs/PERFORMANCE.md`.

Evidence labels used below:

- **CONFIRMED (PTY/unit):** reproduced against the built `bloodytabs --mock`
  binary in a PTY and/or asserted by a deterministic existing test.
- **CONFIRMED (source):** deterministic from inspected source lines (including
  conditions and thresholds), even where no dedicated PTY fixture exists.
- **UNVERIFIED / NEEDS INVESTIGATION:** plausible issue or design question not
  reproduced in this audit; explicitly not counted as a confirmed defect.

The M18 release blockers are unchanged: no release tag/artifact/publication
approval; Firefox/Zen signed-XPI distribution path unresolved; third-party
notice scope limitations remain; macOS/Windows unsupported/unverified.
M19 Phase 2 fixed BUG-082 only; Phase 3 addressed M19-F02/F03/F04/F10 only;
Phase 4 addressed M19-F05/F06/F08 only; Phase 5 addressed M19-F07/PI-09 only;
Phase 6 addressed M19-F09 visual hierarchy clarity and evaluated PI-07 without
changing the expanded default; Phase 7 addressed the M19-F11 accessibility/
compatibility scope and evaluated PI-05/PI-06/PI-10 without adding config,
mouse interaction or unapproved view-sort features. All planned M19 phases
1–7 are complete, so M19 is complete for its scoped objective; this does not
claim M18 completion (release blockers remain independent). PI-07 remains
maintainer-decision-gated for any future default/persistence policy, and the
M21 configuration/deferred-feature decisions remain recorded rather than
implicitly implemented. `BUGS.md` was not changed in Phases 3–7 because no
new tracked correctness defect was confirmed; BUG-082 remains fixed from
Phase 2.

---

## 1. Executive Summary

Phase 1 audited the TUI as implemented at `2b2549c`. The application is a
single retained-frame Blood TUI with four primary views (Flat, Domain Tree,
Native Groups, Resource Monitor), modal editing (search, help, move picker,
close confirmation, Native Group create/rename/color/add/remove overlays),
shared derived state caches and viewport-only rendering. Existing behavior is
broadly coherent: modes and selection semantics are separated, overlays isolate
their keys once open, terminal sanitization is applied to browser-derived
text, `Ctrl-C` quits from every mode, and actual PTY resize preserves selection
and redraws cleanly.

The audit also reproduced one **confirmed functional defect** and a set of
confirmed **usability/visual/discoverability gaps**:

- **Highest priority (P1):** **M19-F01 / BUG-082** — on very short terminals,
  modal overlays are hidden, missing target rows, or missing their selected
  target while modal keys remain active. Pressing `m`, then `Enter` at 5 rows
  moved the selected tab to `WINDOW 2` although the picker showed only its
  heading/source/divider; at 4 rows no picker was drawn at all and the same
  sequence still moved the tab. At 6 rows a Native Groups add picker showed no
  target group yet `Enter` added the tab to that group. At 4 rows `?` put input
  into help mode while no help overlay or footer was visible, swallowing
  navigation keys. This was recorded as BUG-082 in `BUGS.md` and **fixed and
  verified in M19 Phase 2** (original reproduction, root cause, correction,
  tests and limitations in §10.1).
- **Help/discoverability (P2):** at a standard 100×24 terminal the help overlay
  stops at the `Search filters` heading; filter syntax, resource/tree/native
  key sections and close hints are unreachable. Help does not scroll, clips
  descriptions, and is partly covered by an overlay that hides its own footer
  hints. Resource view opens the Flat help instead of resource-specific help
  and advertises keys that do nothing there; Domain Tree help omits `T`;
  Native Groups footer omits several supported keys. **Addressed and verified in
  M19 Phase 3 (§10.2).**
- **Search wording (P2):** while searching, the footer says `Enter apply`, but
  `Enter` activates the selected tab/group and closes search editing (keeping
  the filter). PTY reproduction showed `✓ Activated GitHub · anomalyco/blood`.
  **Copy corrected and verified in M19 Phase 3 (§10.2).**
- **Responsive layout/footer (P2):** at 80 columns every footer hint was
  clipped mid-label (`j/k m…/ sea…Enter o…x cl…`); at 44/40 columns labels were
  barely readable. Summary/column/status thresholds hid context; status was
  entirely absent below 8 rows. Existing tiny-terminal tests mostly asserted
  layout lint, not content legibility. **Addressed and verified in M19 Phase 4
  (§10.3).**
- **Selection visibility (P2):** at 80×24, marking a Domain Tree group,
  collapsing it, and receiving an unrelated status message left no visible
  mark indicator anywhere; the `SEL 1` summary only appeared at width ≥100.
  **Addressed and verified in M19 Phase 4 (§10.3).**
- **Multi-browser identity (P2, source-confirmed):** `b` works in all relevant
  modes but is absent from every footer, and the persistent `BROWSER` filter
  label appears only at width ≥110; window headers are not browser-qualified.
  **Addressed and verified in M19 Phase 5 (§10.4).**
- **Search/hierarchy/accessibility polish (P2/P3):** search syntax was
  under-exposed in placeholders/empty states (**addressed in Phase 3**);
  Domain Tree/Native Groups hierarchy was visually flat (double-arrow rows,
  non-visible Native indentation/depth, no connectors, conditional marker
  layout shifts, redundant `0 groups` metadata) and is **addressed and verified
  in M19 Phase 6 (§10.5)** while retaining the expanded default (PI-07 remains
  maintainer-decision-gated). Leaf color-only mark-vs-visual differentiation,
  missing `G/U/?`/mark legends, terminal width assumptions, unused mouse
  capture and deferred theme/ASCII/sort decisions were evaluated/addressed in
  **M19 Phase 7 (§10.6)**: distinct `●`/`◉` shapes, Help/Native legends,
  monochrome/NO_COLOR/CJK/combining tests and cell-width budgeting, mouse
  capture disabled for keyboard-first native text selection, and explicit
  M21/M20 deferrals for theme/ASCII preferences and per-view sorts.

No P0/crash/data-loss/security defect was found. No production or test code was
modified in Phase 1. Phase 2 implemented and verified the P1 short-terminal
modality fix only; Phase 3 implemented and verified the help/footer/key/search
consistency fix (F02/F03/F04/F10) only; Phase 4 implemented and verified the
responsive layout/footer/status and selection-visibility fix (F05/F06/F08)
only; Phase 5 implemented and verified the multi-browser identity/filter/
window/navigation clarity fix (F07/PI-09) only; Phase 6 implemented and
verified the Domain Tree/Native Groups hierarchy clarity fix (F09) and
evaluated PI-07 (expanded default retained); Phase 7 implemented the accessible
shape/legend/width/mouse-capture fixes and evaluated PI-05/PI-06/PI-10. All
planned phases are complete: **M19 overall is complete** (with the recorded
M21/deferred decisions and open PI follow-ups preserved rather than marked
resolved without evidence). M18 remains independent/incomplete until its own
release blockers are resolved.

### 1.1 Evidence and checks performed

Source inspection covered `main.blood`, `ui/*.blood`, relevant `core/*.blood`
functions, existing unit tests and all TUI PTY suites, plus documentation
(`docs/SEARCH.md`, `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`,
`docs/ARCHITECTURE.md`, `docs/PERFORMANCE.md`, `docs/TESTING.md`, `README.md`).

Controlled ad-hoc PTY probes used the existing repository `TerminalScreen`
model and built `bloodytabs --mock` binary at sizes 140×30, 100×24, 80×24,
60×24, 44×8/12, 40×24, 40×12, 30×8/6, 24×5, 20×4, plus targeted 80×5, 80×4,
80×6, 90×6 and live resizes 100×24 → 60×15 → 100×24. They exercised Flat,
Domain Tree, Native Groups, Resource Monitor, search, help, move picker,
confirm/overlay behavior, mark/collapse, status visibility, and a Native Groups
create/add flow. Existing CI-safe mock PTY suites were run and passed:

```sh
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_navigation_mock_pty_smoke.py
python3 tests/integration/tui_window_sections_mock_pty_smoke.py
python3 tests/integration/tui_move_picker_mock_pty_smoke.py
python3 tests/integration/tui_domain_tree_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_bridge_pty_smoke.py
```

Results: all seven passed, including terminal restoration, navigation/overlay
isolation, narrow move-picker and Native Groups layouts, mock operation flow,
domain tree flow, Native Group overlay/create/add/remove flow, and the
deterministic bridge PTY smoke. `blood check` passed, `blood lint` reported 0
findings, and `blood test` passed all 415 tests (355 executed + 60 cached, 0
failed/skipped/refused). A fresh `python3
tests/integration/performance_baseline.py` sanity run reported startup 11.6 ms,
idle CPU 0.00%, idle RSS 5.04 MB, input-to-render avg 2.08 ms/p95 2.25 ms
(22 samples), consistent with the recorded baseline range. No real browser or
multi-browser bridge PTY (beyond the deterministic bridge smoke) was re-run for
this Phase 1 report; source and existing unit/PTY test references are cited
where applicable, and those limits are recorded in §16.

**Phase 2 verification (BUG-082 implementation):** added 9 deterministic Blood
tests (`blood test --skip-tag bench`: 392 passed, 332 executed + 60 cached, 0
failed/skipped/refused; full `blood test`: 424 passed, 364 executed + 60 cached,
0 failed/skipped/refused), `blood check` passed and `blood lint` reported 0
findings. All seven existing mock/bridge PTY suites plus the new
`tests/integration/tui_short_terminal_modal_pty_smoke.py` passed. Fresh
post-fix `performance_baseline.py` runs reported startup 11.4–12.5 ms, idle
CPU 0.00%, idle RSS 5.01–5.04 MB, input-to-render avg 2.12–2.17 ms/p95
2.78–3.18 ms (22 samples), within normal shared-host variance of the pre-fix
Phase 1 run above; release `move picker opening` benchmark reported 5000-tab
open 0–14 µs and switch+render 243–312 µs, consistent with documented baseline
ranges. Details, tests and limitations are in §10.1.

**Phase 3 verification (help/footer/key/search consistency):** added 5
deterministic Blood tests in `tests/unit/help_content_tests.blood`
(`blood test --skip-tag bench`: 397 passed, 335 executed + 62 cached, 0
failed/skipped/refused; full `blood test`: 429 passed, 367 executed + 62 cached,
0 failed/skipped/refused), `blood check` passed and `blood lint` reported 0
findings. All nine mock/bridge PTY suites (including new
`tests/integration/tui_help_search_consistency_pty_smoke.py`) passed.
Pre-Phase-3 `performance_baseline.py` runs: startup 12.6–12.9 ms, avg 2.20–2.19
ms/p95 2.90–3.29 ms. Post-Phase-3 runs (5 samples): startup 11.2–13.1 ms,
input-to-render avg 2.09–2.87 ms (median ~2.20 ms), p95 2.62–3.18 ms, idle CPU
0.00%, RSS 5.00–5.05 MB — shared-host variance overlapping pre-Phase-3 ranges,
no consistent regression observed. Details, tests and limitations are in
§10.2.

**Phase 4 verification (responsive layout/footer/status/selection visibility):**
added 8 deterministic Blood tests in
`tests/unit/responsive_layout_selection_tests.blood` (fast
`blood test --skip-tag bench`: 405 passed, 342 executed + 63 cached, 0
failed/skipped/refused; full `blood test`: 437 passed, 374 executed + 63 cached,
0 failed/skipped/refused), `blood check` passed and `blood lint` reported 0
findings. All ten mock/bridge PTY suites (nine existing + new
`tests/integration/tui_responsive_layout_selection_pty_smoke.py`) passed.
Pre-Phase-4 `performance_baseline.py` runs: startup 11.3–12.8 ms,
input-to-render avg 2.04–2.18 ms/p95 2.61–3.14 ms. Post-Phase-4 baseline runs
were 12.3–19.9 ms startup, input-to-render avg 2.01–2.16 ms/p95 2.21–2.88 ms,
idle CPU 0.00%, RSS 5.03–5.09 MB; startup spread overlapped a host load average
of ~1.6–2.0 and release benchmark results also overlapped interleaved pre/post
ranges, with no consistent input/render regression. All 5k/10k render/nav/search
benchmarks and selection/filter/sort benchmarks were rerun and recorded in
§10.3. Details, tests and limitations are in §10.3.

**Phase 5 verification (multi-browser identity/filter/window clarity):** added
5 deterministic Blood tests in `tests/unit/multi_browser_identity_tests.blood`
and updated deterministic footer/help assertions (full `blood test`: 443
passed, 380 executed + 63 cached, 0 failed/skipped/refused; fast
`blood test --skip-tag bench`: 411 passed, 348 executed + 63 cached),
`blood check` passed, `blood lint` reported 0 findings, `blood build` succeeded
and `release_tooling_smoke.py` passed. All existing mock/bridge PTY suites plus
the new dedicated `tests/integration/tui_multi_browser_identity_pty_smoke.py`
passed. Post-Phase-5 `performance_baseline.py` runs reported startup 11.3–12.6
ms, idle CPU 0.00%, idle RSS 5.05–5.10 MB, input-to-render avg 2.62–2.94
ms/p95 3.03–3.70 ms under host load average ~2.8–3.2 (overlapping loaded-host
ranges); release multi-browser/move-picker/native-groups/domain-tree/navigation
benchmarks were rerun and stayed within noisy shared-host ranges (see §10.4).
Details, tests and limitations are in §10.4.

**Phase 6 verification (hierarchy clarity / F09 evaluation):** added 4
deterministic tests in `tests/unit/hierarchy_clarity_tests.blood` and a
dedicated `tests/integration/tui_hierarchy_clarity_pty_smoke.py` bridge PTY
fixture (two browsers, colliding raw window/group IDs, long browser/window/
group/domain labels, all target responsive sizes). Final validation: `blood
check` passed, `blood lint` 0 findings, `blood build` succeeded, fast
`blood test --skip-tag bench`: 415 passed (351 executed +64 cached), full
`blood test`: 447 passed (383 executed +64 cached; cached count varies by run),
all existing PTY suites plus the new hierarchy PTY passed, and
`release_tooling_smoke.py`/`git diff --check` passed. Interleaved baseline/
current release benchmarks on the same loaded host showed Domain Tree/Native
Groups render and navigation timings overlapping shared-host ranges with no
consistent material regression (see §10.5). PI-07 was evaluated over four
default-collapse options and the existing fully-expanded default is retained;
no persistent setting/config was added. Details, tests and limitations are in
§10.5.

---

## 2. Actual UI Architecture

### 2.1 Runtime and module boundaries

- **Entry point:** `main.blood::run_app()` constructs the TUI runtime at
  `main.blood:126` with `tui.Runtime.new<Msg>(80u16, 24u16,
  ui.tokens.Theme.Dark, caps, config)`; `tui.run` is called at `main.blood:146`
  for mock mode and `main.blood:261` for multi-browser bridge mode. Both submit
  `set_terminal_rows(mut s, v.height())` in the draw callback
  (`main.blood:153`, `main.blood:268`) and route events through
  `handle_key(mut s, ev)` (`main.blood:202`, `main.blood:337`) and messages
  through `handle_msg`/`apply_envelope*`.
- **Render composition:** `ui/app.blood::draw()` (`ui/app.blood:1010-1169`) is
  the screen composer. It dispatches in order: Resource view
  (`state.resource_view`, lines 1014-1040), Native Groups (`state.view_mode is
  .NativeGroups`, lines 1041-1085), Domain Tree (`state.view_mode is
  .DomainTree`, lines 1086-1127), then Flat (lines 1128-1169). Each branch
  composes header, search, summary, view header, body, status and footer, then
  draws active overlays after the root content.
- **Input dispatch:** `ui/input.blood::handle_key_inner()`
  (`ui/input.blood:222-757`) has one explicit precedence chain:
  `Ctrl-C` → `Event.Resize` → `suppress_enter_until_event` →
  active `g_prefix` → help → search → move picker → close confirm → Native
  Group overlay → resource view → global `?`/`/` → Domain Tree → Native Groups
  → visual → Flat. `handle_msg_inner()` (`ui/input.blood:36-70`) handles
  adapter frames/messages/tick; `handle_key` and `handle_msg` finish by calling
  `sync_native_groups_view_after_state_change` (`ui/input.blood:759-768`).
  Key releases return `.None` before any dispatch (`ui/input.blood:223-227`).
  `Ctrl-C` is matched in `is_ctrl_c()` (`ui/input.blood:3-20`).
- **View renderers:** `ui/domain_tree_view.blood` (header/body/empty states),
  `ui/native_groups_view.blood` (header/body/empty states, input overlays and all
  Native Group overlay variants), `ui/resource_view.blood` (dashboard rows and
  formatting). Shared base pieces (header/search/summary/table/row/window
  header/footer/status/help/move/confirm) live in `ui/app.blood`.
- **Core state and caches:** `core/state.blood::AppState` owns tabs, rows,
  visible indices, selection/marks/visual state, window sections/display rows,
  domain tree cache, native-groups view cache, move/confirm/group overlays,
  search input/query, status, browsers, pending/outbound/batch/move sequence
  state and resource metrics/process order. Derived caches are rebuilt
  incrementally by core modules (`core/state.blood`,
  `core/domain_tree.blood`, `core/native_groups_view.blood`,
  `core/move.blood`, `core/selection.blood`).
- **Retained terminal model:** the TUI renders through the locked Blood `tui`
  retained view/widget library; browser-derived strings are sanitized with
  `safe_text()` (`ui/app.blood:3-8`) or rendered with `text_untrusted` with
  `cut: .Right` where appropriate. The UI uses the fixed `ui.tokens.Theme.Dark`
  theme; no theme/`NO_COLOR`/ASCII selection is implemented in the app.
- **Input surface:** only keyboard and `Event.Resize` are handled in
  `handle_key_inner`. `on_click(.SelectRow(tab_index))` is attached only to
  Flat tab rows (`ui/app.blood:303`). There is no mouse capture or click
  handling for Domain Tree, Native Groups, Resource view, headers or overlays.

### 2.2 Shared layout contract

- `columns_for(width)` (`ui/app.blood:21-31`) controls Flat columns with fixed
  width thresholds: pin `≥48`, CPU `≥54`, memory `≥62`, domain `≥74`, window
  `≥108`; domain width 22, window width 6.
- `tab_list_body_rows(total_rows, has_status)` (`core/state.blood:1582-1596`)
  is the shared body-height calculation used by Flat, Domain Tree and Native
  Groups draw and page navigation (`core/state.blood:1598-1607`). It accounts
  for header (`rows ≥3`), search (`≥4`), summary (`≥11`), table header (`≥5`),
  status (`has_status && rows ≥8`) and footer (`≥6`).
- Resource view computes its own fixed rows (`ui/app.blood:1014-1021`):
  header `≥3`, status `≥6` (when a message exists), footer `≥4`.
- Overlays are drawn only when `total_rows ≥5` in Native Groups/Domain Tree/
  Flat (`ui/app.blood:1072-1083`, `1117-1125`, `1160-1168`) and resource help
  (`1036-1038`), **but** input modal branches are not height-gated. This split
  is the root of BUG-082 / M19-F01.
- Help panel geometry (`ui/app.blood:664-686`) caps panel height at 40 rows
  (Flat/resource), 30 (Domain Tree) or 38 (Native Groups) and height to
  `total_rows`; content rows are only drawn at fixed thresholds inside
  `draw_help` (`ui/app.blood:697-864`).
- `draw_footer()` (`ui/app.blood:489-635`) is a single `height: .fixed(1)` row
  with `clip: true`; each `key_hint()` (`ui/app.blood:481-487`) is a rich span
  sequence, so narrow widths clip each hint segment rather than dropping whole
  lower-priority hints.
- `draw_status()` (`ui/app.blood:637-655`) is a single line with `cut: .Right`
  on the message and a `pending N` label only when `width ≥76`.

---

## 3. Mode-by-Mode Interaction Inventory

This inventory is based on the dispatch chain in `ui/input.blood` and the
render branches in `ui/app.blood` + view files. “Opens” and “consumes” refer to
keyboard handling; modal branches consume keys before underlying mode actions.

### 3.1 Flat list (default)

- **Enter/exit:** default view; `t` switches to Domain Tree; `T` switches to
  Native Groups; `r` switches to Resource Monitor (`ui/input.blood:702-713`).
  Search input (`/`) and help (`?`) are global overlay/mode entries.
- **Navigation:** `j`/`k`/Down/Up, `gg`/`G`, Home/End, PageUp/PageDown through
  `list_navigation_action` (`ui/input.blood:153-181`); selection is stable by
  tab ID; page step derives from `tab_list_body_rows`.
- **Actions:** `Enter` activate/commit filter and activate; `x` close
  (confirmation when effective selection >1); `p` pin/unpin; `s` discard;
  `w` wake; `m` move picker; `u` restore closed; `J`/`K` reorder; `Space`
  toggle independent mark; `b` cycle browser filter; `n` cycle sort; `v`
  visual mode; `Esc` clear query → clear marks → quit (`ui/input.blood:687-756`,
  `ui/input.blood:698-754`).
- **Marks/visual:** `v` starts visual selection; `Space` toggles stable marks.
  Footer shows `VISUAL` branch when visual active; summary `SEL` count only
  at width ≥100 (`ui/app.blood:192-198`).
- **Empty states:** `draw_empty_state()` (`ui/app.blood:361-408`) distinguishes
  invalid filter, no open tabs (connected), browser not connected, and
  filtered-empty results. Filtered-empty guidance mentions title/domain/status
  and `is:`/`domain:`/`window:` examples but not `group:`/`is:grouped`/
  `is:ungrouped`.

### 3.2 Domain Tree (`t`)

- **Enter/exit:** `t` from Flat → Domain Tree; `t` in Domain Tree returns Flat
  (`ui/input.blood:471-472`); `T` from Domain Tree → Native Groups
  (`ui/input.blood:474-476`); `Esc` clears active query first, otherwise
  returns Flat (`ui/input.blood:477-484`). `set_view_mode()` refuses entry
  while visual selection is active (`core/domain_tree.blood:937-943`).
- **Navigation:** `j/k`/arrows move tree nodes, `h/Left` collapse/parent,
  `l/Right` expand/first child, `gg/G`/Home/End first/last, PageUp/PageDown
  move one tree viewport with overlap (`ui/input.blood:487-507`).
- **Actions:** `Enter` toggles selected group or activates selected leaf;
  `x/p/s/m` operate on all tabs in the selected domain group (leaf scopes to
  the leaf); `Space` marks all domain tabs or toggles leaf mark; `w` wakes
  selected leaf; `n` cycle sort for tabs inside domains; `b` browser filter;
  `/` search; `?` tree help; `q` quit (`ui/input.blood:508-539`).
- **Rendering:** `ui/domain_tree_view.blood::draw_domain_tree_body`
  (`72-136`) shows group rows with selection marker + fold arrow + label,
  optional counts (`width ≥44`) and metadata (`≥96`); leaf rows show
  indent space + mark dot + pin + title, optional domain (`≥80`) and status
  (`≥60`). Header explanatory hint only at `width ≥70`
  (`draw_domain_tree_header`, lines 36-47). No visual connector lines; group
  rows do not show marked-descendant counts.
- **Empty states:** `draw_tree_empty()` (lines 49-70) handles invalid filter,
  no tabs (“No tabs to group”), filtered empty, and no domains; it does not
  distinguish a disconnected browser from a connected empty browser.

### 3.3 Native Groups (`T`)

- **Enter/exit:** `T` from Flat/Domain Tree → Native Groups; `t` from Native
  Groups → Domain Tree; `T` → Flat; `Esc` cancels visual → clears query →
  returns Flat (`ui/input.blood:541-563`). Entry is blocked while visual active
  by `set_view_mode` (`core/domain_tree.blood:937-943`).
- **Navigation/folding:** `j/k`/arrows move hierarchy nodes; `h/l`/Left/Right
  collapse/parent or expand/first child (TUI-only); `Enter` toggles TUI fold on
  non-tab rows or activates member tab; `gg/G`/Home/End/PageUp/PageDown;
  `Space` marks node tabs/toggles member mark; `v` starts visual selection
  over visible member tabs (`ui/input.blood:564-613`).
- **Group/native actions:** `c` create group, `a` add-to-group picker, `d`
  remove selected/marked tabs from group (tabs stay open), `R` rename, `C`
  color, `z` toggle browser-native collapsed state (capability gated), `X`
  remove group/ungroup all with confirmation; `x/p/s/m` effective selection
  actions with node-tab fallback; `w` wake discarded member tab; `n` sort;
  `b` browser filter; `/` search (`ui/input.blood:585-638`).
  Capability-gated overlays and validation live in
  `core/native_groups_overlay.blood` and dispatch checks; unsupported actions
  surface errors rather than silently no-op.
- **Rendering:** `draw_native_groups_header` (`53-64`) shows group count label
  and hierarchy legend only at `width ≥74`; body (`112-229`) renders Browser →
  Window → Group → member tabs / ungrouped tabs with fixed `ng_indent`
  (`25-32`), `G/U/?` membership markers; responsive counts/meta/status appear
  at widths 48/52/62/68/76/88/92. TUI expansion uses `▸`/`▾`; pending/ambiguous
  status appears in metadata text when wide enough.
- **Overlays:** `draw_native_group_overlay` (`ui/native_groups_view.blood:283-490`)
  renders AddPicker dynamically and Create/Rename/Color/RemoveConfirm at fixed
  desired heights capped by terminal height; footer hints are capability-aware
  in `ui/app.blood:562-598`.
- **Empty states:** `draw_native_groups_empty()` (`66-109`) has honest branches
  for disconnected, unsupported membership, no tabs, and browser-filter empty
  states; it includes “Press b to change the browser filter” in one branch.

### 3.4 Resource Monitor (`r`)

- **Enter/exit:** `r` from Flat opens resource view
  (`ui/input.blood:705-707`); `r` or `Esc` closes it back to the underlying tab
  view (`ui/input.blood:440-442`); `b` cycles browser filter and rebuilds
  process order (`ui/input.blood:437-439`,
  `core/browsers.blood:324-370`); `?` opens help (but see F03/F09);
  `j/k`/arrows select process rows; `m/c/t` sort by memory/CPU/PID (`m` memory,
  `c` CPU, `t` PID); `q` quit (`ui/input.blood:443-459`). `/` is not handled
  (no resource search/filter).
- **Rendering:** `draw_resource_dashboard` (`ui/resource_view.blood:136-242`)
  shows title/status/source, browser CPU/memory, process count/updated/sort,
  shared-process disclaimer, process rows, and 1 or 2 footnotes depending on
  available body rows; missing/stale/estimated/shared data is labeled, never
  fabricated. Status labels: `DISCONNECTED`, `UNSUPPORTED`, `LIVE`, `STALE`,
  `WAITING` (`10-21`). Footer and generic help mismatch details are F03.
- **Layout:** header if `rows ≥3`; status if message && `rows ≥6`; footer if
  `rows ≥4`; `body_rows` includes dashboard content; note rows require body
  rows ≥9/≥12, process list takes remaining rows (`187-240`).

### 3.5 Search editing (`/`)

- Enter with `/` (`ui/input.blood:464-466`), prefilled from `state.query`
  (`core/state.blood:2023-2028`); typing updates query and filtering live via
  `sync_query_from_input` (`core/state.blood:2037-2040`, `ui/input.blood:287-294`).
  Arrow navigation is forwarded to view-specific search navigation
  (`ui/input.blood:182-220`) while `j/k` remain query text. `Enter` commits
  selection and activates/toggles the selected tab/tree result/native node
  (`ui/input.blood:295-309`); filter text remains applied and search mode ends.
  `Esc` or `.Cancel` clears query entirely and exits search mode
  (`ui/input.blood:279-283`, `311-314`); `clear_search` restores full list
  (`core/state.blood:2030-2035`). Backspace edits text; deleting to empty keeps
  search mode active with placeholder (probe at 100×24). Footer while searching
  shows `type filter`, `↑/↓ move`, `Enter apply`, `Esc clear`, `^C quit`
  (`ui/app.blood:492-497`). Search row idle/active/filtered states are
  `draw_search` (`113-173`); multi-browser idle row shows `BROWSERS ...`.
  Search supports fuzzy title/URL/domain/browser/window/status and operators
  `is:*`, `domain:`, `window:`, `group:` (`docs/SEARCH.md`), while visible
  placeholder text says only title/domain/status.

### 3.6 Help (`?`)

- `?` opens help in normal modes or resource view (`ui/input.blood:443-445`,
  `461-463`); while help is visible only `?`/`Esc` (close) and `q` (quit) are
  accepted; all other keys return `.None` (`ui/input.blood:266-277`). Help
  variant selection depends on `view_mode` and `!resource_view`
  (`ui/app.blood:677-686`, `697-864`); resource view falls into the generic
  Flat help branch. Panel height/width and row gating are F02.

### 3.7 Move picker (`m`)

- Opens for effective selection or current tab (`core/move.blood:1030-1050`);
  requires no active move sequence. Modal input: `j/k`/arrows, PageUp/Down,
  Home/End, `gg`/`G`, Enter confirm, Esc cancel, `q` quit
  (`ui/input.blood:320-351`). Overlay renders title/source/context/list; layout
  comes from `move_overlay_layout` (`core/move.blood:1011-1028`) and
  `draw_move_overlay` (`ui/app.blood:868-965`). Visible target rows =
  `content_rows - 3` when >3; no target rows at content ≤3. Confirm dispatches
  move immediately even when no target rows are visible (BUG-082). Existing
  unit/PTY tests cover normal/narrow (44-wide, 28×12) layouts and move
  lifecycle; see §14.

### 3.8 Close confirmation

- Multi-tab close opens `confirm_open` (`core/operations.blood` dispatch path);
  modal input accepts `Esc` cancel, `Enter` confirm, `q` quit
  (`ui/input.blood:352-363`). `draw_confirm_overlay` (`ui/app.blood:968-1008`)
  draws title/count/description/key hint depending on height; overlay draw is
  gated on `total_rows ≥5` (Flat/DomainTree/NativeGroups) while modal input
  still works below that height (F01).

### 3.9 Native Groups overlays

- **Create:** opens for selected/marked tabs; edits title when metadata
  available, `Tab`/Up/Down cycles color, Enter confirms, Esc cancels; modal
  input `ui/input.blood:364-398`; overlay lines 401-429.
- **Rename:** title-only edit; Enter confirm/Esc cancel (`364-398`, 430-444).
- **Color:** `h/l`/arrows/`Tab` cycle, Enter apply, Esc cancel (`399-409`,
  445-464).
- **Add picker:** `j/k`/arrows/Home/End choose target, Enter add, Esc cancel
  (`410-425`, 291-369). At 6-row terminal after resize it can render no target
  while Enter adds to selected target (BUG-082; probe at 90×6).
- **RemoveConfirm:** Enter ungroup all, Esc cancel (`426-435`, 465-486).

### 3.10 Visual selection

- Flat `v` toggles visual mode and `v` exits keeping selection as marks; visual
  actions `x p s m u J/K` and `Esc` cancel; `b`/`n`/`Space`/`q` handled
  (`ui/input.blood:642-686`). Native Groups starts visual over visible member
  tabs via `native_groups_start_visual` (`ui/input.blood:587-589`,
  `core/native_groups_view.blood:1503-1524`) and handles actions in its mode
  branch. Domain Tree/Resource do not enter visual mode; `set_view_mode`
  blocks leaving visual selection active. Visual markers use danger red dots;
  independent marks use warning amber dots, same glyph `●`
  (`ui/app.blood:260-304`, `ui/native_groups_view.blood:197-205`).

---

## 4. Keybinding Consistency Matrix

Legend: `✓` handled; `—` not handled in that context; `ctx` handled but
context-specific; `(footer)` mode footer advertises it; `(help)` mode help
documents it; `(hidden)` works but not advertised in that mode's footer/help.

| Key | Flat | Domain Tree | Native Groups | Resource | Search editing | Overlays / help |
| --- | --- | --- | --- | --- | --- | --- |
| `j/k`, `↑/↓` | move selection | move tree node | move hierarchy | select process | `↑/↓` move result; `j/k` type | move/AddPicker select; help ignores; confirm ignores; native Color cycles (`j/k`) |
| `gg/G`, Home/End | first/last | first/last node | first/last node | — (input only j/k/arrows) | arrows/Home/End move results; `g` types | move picker `g` prefix/`G`/Home/End; AddPicker Home/End; help ignores |
| PageUp/PageDown | page move | page tree | page tree | — | navigate results | move picker page; help ignores |
| `Enter` | open/activate (search commit) | toggle group/activate leaf | toggle fold/activate tab | — (ignored) | activates/toggles result & exits search | move confirm; confirm close; native create/rename/color/add/remove confirm |
| `x` | close (confirm bulk) | close domain/leaf | close selection/node tabs | — | types `x` | ignored except confirm? none in overlays; `q` quits move/confirm/help |
| `p` | pin/unpin | pin/unpin domain | pin/unpin selection/node | — | types `p` | ignored |
| `s` | discard | discard domain | discard selection/node | — | types `s` | ignored |
| `w` | wake | wake leaf | wake member tab | — | types `w` | ignored |
| `u` | restore closed | — | — | — | types `u` | ignored |
| `m` | move picker | move domain tabs | move selection/node tabs | sort memory | types `m` | move picker context; native Color/none ignored |
| `J/K` | reorder selection | — | — | — | types | ignored |
| `Space` | toggle mark | mark domain/leaf | mark node/member | — | types space | native Color? no; name input types |
| `v` | visual toggle | — (blocked) | visual start/end | — | types `v` | ignored |
| `/` | search | search | search | — (ignored) | types `/` (not special) | ignored except text inputs |
| `n` | cycle sort | cycle sort | cycle sort | — | types `n` | ignored |
| `b` | cycle browser filter (hidden footer) | cycle filter (hidden footer) | cycle filter (hidden footer) | cycle filter (hidden footer) | types `b` | ignored |
| `r` | resource view | — | — | close resource (or `Esc`) | types `r` | ignored |
| `t` | Domain Tree | Flat | Domain Tree | sort PID (ctx) | types `t` | ignored |
| `T` | Native Groups | Native Groups | Flat | — | types `T` | ignored |
| `?` | help | tree help | native help | help | types `?` | help open/close; overlay? no |
| `Esc` | clear query → marks → quit | clear query → Flat | cancel visual → clear query → Flat | close resource (or help first) | clear query & exit search | close help/move/confirm/group overlays; move `g` prefix cancel |
| `q` | quit | quit | quit | quit | types `q` | quit help/move/confirm; native `q` ignored except Create/Rename/text input types; Color/Add/Remove ignore |
| `Ctrl-C` | quit | quit | quit | quit | quit | quit everywhere before modal dispatch |
| `g` prefix | `gg` first | `gg` first node | `gg` first node | — | types `g` | move `gg` first; `g` canceled by non-`g`/Esc prefix logic; help ignores |

**Consistency observations (source + PTY verified):**

- **Good:** all modal branches isolate keys once entered; repeated Enter is
  guarded by `suppress_enter_until_event` (`ui/input.blood:235-242` and
  `ui/input.blood:344-358`); release events are ignored; `Ctrl-C` works before
  any mode check; `g` prefix is cleared on resize and canceled by Esc
  (`ui/input.blood:231-261`); capability-gated Native Group actions fail with
  explicit status rather than silently acting.
- **Confusing reuse:** `t` is Domain Tree toggle in Flat/DomainTree but PID sort
  in Resource; `m` is move in tab modes but memory sort in Resource; `b` works
  everywhere relevant but is absent from footers; `r` is view open/close in
  Flat/Resource but unhandled in Tree/Native Groups; `v` is not available in
  Tree; `J/K` only Flat visual/normal.
- **Esc cascade differs by mode** (and is documented in `docs/SEARCH.md`,
  `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`): Flat includes marks and
  quit; Domain Tree stops at Flat; Native Groups cancels visual first; Resource
  closes view; search always clears; help/overlay close themselves. This is a
  deliberate design but needs explicit documentation/help consistency (F02/F03).
- **Documentation mismatches:** `README.md:193` and footer say `Enter
  applies/activates`; actual search Enter also activates a tab/group (F04).
  Resource help advertises Flat keys (`Enter`, `x`, `p`, `/`) that do nothing;
  Domain Tree help omits `T`; Native Groups footer omits `x p s m w v n b`.
- **Typing vs command ambiguity:** while searching, `q`, `?`, `j`, `k`, `m`,
  `r`, `t`, `T`, `v`, `b`, `n` are query characters, not commands; footer
  correctly swaps to typing hints, but only `^C` is visible as a quit path.

---

## 5. Visual Audit

### 5.1 Header, search bar and summary

- **Header (`ui/app.blood:55-111`):** brand badge `◆ BLOODYTABS`, optional
  `tab manager` at `width ≥52`, mode badges `VISUAL`/`RESOURCES`/`TREE`/
  `GROUPS`, multi-browser `${connected}/${total} BROWSERS` badge, and adapter
  badge (e.g., mock `MOCK DATA`). At normal/wide sizes clear and branded; at
  very narrow widths (`20×4`, `24×5`) badge text crowds/truncates and can
  visually merge (`◆ BLOODYTABMOCK DATA` at 24×5) — see F06.
- **Search bar (`draw_search`, 113-173):** three visual states are clear:
  idle hint `/ Search tabs by title, domain, or status`, active `SEARCH` with
  caret/placeholder/query and `Esc clear` at width ≥64, and `FILTER` query bar
  with `Esc clear · / edit` at width ≥58. Multi-browser idle bar shows
  `BROWSERS name ● · ...` using `text_untrusted(... cut: .Right)`, which clips
  at narrow widths. Hint copy under-describes supported fields/operators (F10).
- **Summary (`draw_summary`, 175-225):** `TABS`, `SORT`, `SOURCE`, `LINK`
  always; `windows` and `SEL` only at width ≥100; `BROWSER <filter>` only at
  width ≥110; product tagline only ≥140. At 80 columns the summary loses
  windows and selection count; at 60/44 some labels collide/truncate due gaps
  being clipped (e.g., `TABS 12 tabsSORT manualSOURCE ...`). Status/pending
  context is below body (`draw_status`) and absent <8 rows.
- **Status/footer:** status uses distinct glyphs/colors (`• … ✓ ! ✗`) and
  labels; messages are single-line clipped right; footer is one clipped line
  (F05/F06). In help/move overlays the footer sits underneath the overlay and
  can be partly/completely covered.

### 5.2 Flat list and window sections

- Table header has selection/pin/Idx/Title/Domain/Win/Memory/CPU/Status with
  responsive columns (`21-31`, `227-257`). Row displays `▸` cursor, optional
  `●` mark/visual, `★` pin, right-aligned index, title (browser `[code]` prefix
  when >1 browser), domain, window short id, memory/CPU, status text with
  color. `—`/`N/A` are honest unavailable metrics. Window headers use left `▌`,
  `WINDOW <short>`, `ACTIVE`, count, `continued` at ≥52, pinned count at ≥68
  (`307-337`). In multi-browser mode headers lack a browser badge even though
  rows have `[code]` (F07).
- Selection marker is glyph + bold/background; status is text + color (not
  color-only). Independent mark vs visual dot is the same `●` glyph with
  red/amber color only; visual mode also adds `VISUAL` header badge/status and
  footer label (accessible text backup, but dot distinction itself is
  color-only; F11).
- Focused row hover/selection styling present; decorative window headers are
  not clickable/selectable; click handler on rows only (`app.blood:303`).

### 5.3 Domain Tree

- `draw_domain_tree_body` (`ui/domain_tree_view.blood:72-136`) shows group
  marker + fold arrow then label, with counts at ≥44 and meta at ≥96; leaves
  are indented two spaces with mark dot, pin, title, domain ≥80 and status ≥60.
  At 140×30 and 100×24 the hierarchy is readable through indentation and
  `▾`/`▸`; group counts/meta align right. However selection marker and fold
  arrow are both arrow-ish glyphs adjacent (`▸ ▾`), there are no connector
  lines or separate group-row background styling, and group rows expose no
  marked-descendant count/indicator. On collapse at 80 columns a marked group's
  selection becomes invisible after status overwrite (F08). Visual hierarchy
  polish (connectors, clearer group headers, summary) is F09; default collapse
  is a maintainer decision.

### 5.4 Native Groups

- `draw_native_groups_body` (`ui/native_groups_view.blood:112-229`) uses
  adaptive indentation (fixed 6-cell gutter via `ng_indent`), fold arrows,
  membership marker (`G`/`U`/`?`), pin and status; counts/meta appear at
  widths 48/52/62/68/76/88/92. Browser/Window/Group/Tab rows share similar
  typography/weight (selected row bold); browser/group metadata in weight/color
  differs at wide widths, but hierarchy relies heavily on indentation and
  collapse arrows; no connectors and no visible legend for `G/U/?` in the UI
  (docs/help explain some). At 60×24 counts are retained for browser/window,
  group counts hidden, tab status/domain hidden; at 44×10 only tree labels and
  markers remain. Narrow hierarchy is lint-clean; polish opportunities F09 and
  legends F11.
- Overlays use consistent rounded borders, centered anchor, backdrop alpha
  120, `padding: .x(2)`; widths 66/70/60 desired capped by terminal width.
  AddPicker has heading/context/divider/target list/footer rows but no target
  rows at content ≤4 (F01); narrow width hides meta at `<56`; internal footer
  duplicates global footer; long text truncates right. Create/Rename/Color/
  RemoveConfirm have fixed desired heights and show title/context/actions
  depending on content rows.

### 5.5 Resource Monitor

- Title row `RESOURCE MONITOR`, browser name, status (`LIVE`/`WAITING`/etc),
  optional `SOURCE` at ≥70; browser metrics row; process summary with sort;
  divider; shared-process disclaimer; process rows (selected `▸`) and notes.
  At 100×24/60×24 readable and honest; at 44×12 labels/values truncate
  (`BROWSER MEMORY 620.…`, process CPU `2…`, notes `n…`) and the footer clips.
  `BROWSER MEMORY` wraps? no, single row with rich fill; no fabricated
  per-tab metrics. Help/footer inaccuracies are F03/F09.

### 5.6 Overlays and modal presentation

- Help panel: centered 74-wide rounded panel at ≥78 columns (else `width - 4`
  or full width), caps 30/38/40 rows; overlays body and covers footer at normal
  heights; content rows are row-gated. At 100×24 the panel shows only through
  `Search filters` heading; at 100×30 includes resource sort keys but not
  tree/native group keys; at 100×40 shows full Flat help; 60×24/40×24 truncate
  descriptions with ellipsis/clip. No scroll indicator or paging key; F02.
- Move picker: panel `64` wide ≥72 (else width-4), rounded border, heading
  `MOVE N TAB(S) TO`, source context line, divider, target rows with optional
  active/count/pinned columns, no explicit scroll indicator. At 100×24 looks
  clean; at 44×24 labels truncate; at 6 rows only one target row and at 5 rows
  no target row while input remains active (F01). Underlying status line also
  says `Choose destination window · Enter move · Esc cancel`, duplicating footer
  and subject to truncation.
- Close confirm: centered rounded panel width 54/width-4, height min(8, rows);
  title + divider + description + `Enter confirm · Esc cancel`; footer behind
  duplicates and can clip; at <5 rows overlay hidden but modal keys active
  (F01).
- Native Group overlays: consistent styles; fixed desired heights 8/7/9/9 rows
  for Create/Rename/Color/RemoveConfirm; AddPicker dynamic min 4/total height;
  internal footer hints duplicate global footer and can be truncated. Color
  overlay displays palette names; disabled metadata reasons explicit.

---

## 6. Terminal Responsiveness

### 6.1 Resize behavior (verified working)

- `Event.Resize` updates `terminal_rows` (clamped to 65535) and clears
  `g_prefix`, returning `.Redraw` (`ui/input.blood:231-238`); every draw also
  calls `set_terminal_rows(mut s, v.height())` (`main.blood:153,268`). Width is
  read fresh from `v.width()` each draw; no cached width state.
- Live PTY probe at 100×24 → 60×15 → 100×24 redrew cleanly each time; the
  selected row (`Hacker News`) remained selected, columns updated
  (Domain/Memory/CPU hidden at 60, restored at 100), and layout remained
  stable. Existing unit resize test (`tests/unit/app_tests.blood:279-313`) and
  real-Chromium metrics resize test (`tests/integration/tui_metrics_chromium_pty_smoke.py:152-163`)
  cover similar transitions. Terminal restoration on `q` is covered by multiple
  PTY suites and passed.

### 6.2 Width thresholds and observed effects

| Area | Threshold / behavior (source) | Observed effect |
| --- | --- | --- |
| Flat columns | pin ≥48, CPU ≥54, memory ≥62, domain ≥74, window ≥108; domain 22, window 6 (`app.blood:21-31`) | 100×24 shows all except Win; 80 hides window only; 60 hides domain/memory (shows pin/Idx/Title/CPU/Status); 44 hides pin/domain/memory/CPU, keeps Idx/Title/Status |
| Header | `tab manager` ≥52 (`app.blood:64`); badges always added | 80/60 keep brand+badges; 24×5 clips/merges header |
| Search hints | active `Esc clear` ≥64, filtered `Esc clear · / edit` ≥58, idle `Press / to filter` ≥66 (`app.blood:137,149,169`) | At 60, active/filtered hints disappear from bar (footer still shows Esc); at 44 idle hint is truncated text; at 24×5 idle line collapses to `/Search tabs by title, do…` |
| Summary | windows/SEL ≥100, BROWSER filter ≥110, tagline ≥140 (`app.blood:187,193,208,221`) | 80×24 summary omits windows/SEL; 60/44 summary fields run together/truncate; 100×24 shows 2 windows but no SEL until ≥100 exactly (yes) |
| Domain Tree | counts ≥44, meta ≥96, leaf domain ≥80, status ≥60, legend ≥70 | 140/100 show counts/meta/leaf domain+status; 60×24 shows counts and leaf status (threshold ≥60) but hides leaf domain/meta/legend; 44×10 hides leaf status/domain and meta/legend |
| Native Groups | browser counts ≥48/meta ≥88; window counts ≥52/meta ≥88; group counts ≥62/meta ≥76; tab domain ≥92/status ≥68; header legend ≥74 | 100×24 shows browser/window/group counts, meta hidden; 60×24 hides group counts and tab status/domain; 44×10 shows only labels/markers |
| Resource | `SOURCE` ≥70; notes require body rows ≥9/≥12 (`resource_view.blood:150,192`); title/metrics single lines cut right | 100×24 shows full; 60×24 truncates notes; 44×12 truncates metrics/sort/process CPU/footer |
| Footer | one clipped line (`app.blood:491`) | At 80×24 hints clip mid-label: `j/k m…/ sea…Enter o…x cl…p p…m mo…s sl…w wa…Space m…n so…r/t/T vi…? he…q qu…`; at 44/40 nearly every key hint cut to 1–3 chars |
| Status | shown only if message && rows ≥8 (Flat/Tree/Native `app.blood:1047,1092,1133`); Resource ≥6; pending count width ≥76 (`637-654`) | At 80×7 pressing `b` displays nothing; at 80×8 displays `• Browser filter: Mock Chromium (connected)`. At 6–7 rows status feedback is unavailable |

### 6.3 Height thresholds, overlays and body rows

- Flat/Tree/Native: header ≥3, search ≥4, table header ≥5, footer ≥6,
  status ≥8, summary ≥11 (`app.blood` branch lines, `tab_list_body_rows`).
  Resource: header ≥3, footer ≥4, status ≥6 (`app.blood:1014-1021`).
- Overlays (move/confirm/native overlays/help) are **only painted** at
  `total_rows ≥5` (except help resource ≥5 too); body/help rows are gated even
  further. Input handlers do not consult height: **F01**.
- Help height caps: 40/30/38 rows; at 100×24 content rows 22, so help stops at
  `Search filters` heading; 100×30 content 28 shows resource keys through
  `m / c / t`; 100×40 content 38 shows all Flat lines; Tree at 100×24 content
  22 shows through `q` but omits Domain Tree notes; Native at 100×24 content
  22 stops before `q` line 24 (probe showed q missing at 100×24 Native help
  because content_rows 22; existing narrow help only asserts title).
- Terminal height changes reduce body rows and can hide summary/status before
  body; `tab_list_body_rows` keeps page navigation consistent with visible
  body. Existing tiny tests mostly assert `lint_layout(...) == 0` rather than
  target/status content (see §14 gaps).

---

## 7. Discoverability

### 7.1 What is discoverable well

- Mode footer changes by context and overlay (`draw_footer`, 489-635) gives
  immediate hints for search, help, move, confirm, Native Group overlays,
  resource, tree, native groups, visual, filtered flat and flat.
- Global search prompt and live results are visible; empty states explain
  invalid filters and zero-match states; docs/SEARCH.md and README key table
  cover detailed syntax and keys.
- Native Groups capability gating hides unsupported actions from footer and
  shows explicit error/state messages when actions fail; resource labels
  distinguish `—`/`N/A`/stale/estimated/shared honestly; empty states are
  generally explicit (with PI-02 exception).
- `?` help overlay exists in every mode and `?`/`Esc`/`q` behavior is active;
  header/mode badges and window `ACTIVE` text expose current view.

### 7.2 Discoverability gaps (confirmed)

1. **Help content unreachable at standard height (F02):** at 24 rows the user
   sees `Search filters` heading but none of the operator rows; resource/
   tree/native lines are below the cut; no scrolling/page keys; help open keys
   only close/quit; help footer close legend is underneath/partly hidden by
   panel.
2. **Mode help inaccuracies (F03):** Resource help shows Flat commands
   (`Enter`, `x`, `p`, `/`) that are not handled; `?` says `Toggle this help`
   and `r` resource line but omits `b` and uses Flat sort line; Domain Tree help
   omits `T` (Native Groups switch) even though footer shows `T groups`; Native
   Groups footer omits `x p s m w v n b` and many help lines only appear at
   tall heights.
3. **Search Enter label (F04):** `Enter apply` implies filter application only,
   while actual behavior activates/opens the result and keeps filter. Users can
   switch browser tabs/windows accidentally while trying to confirm a filter.
4. **Search syntax under-exposed (F10):** idle placeholder and active
   placeholder say “title, domain, or status”; empty-state hint mentions
   `is:pinned/active/discarded` and `domain:`/`window:` but not `group:` or
   `is:grouped/ungrouped`; browser/window/URL fields and multi-term AND are only
   in docs/tall help. `docs/SEARCH.md` documents full syntax; in-UI discovery is
   weak.
5. **Browser filter `b` and filter state (F07):** no footer advertises `b`;
   help mentions it only in the Flat/Tree sort line or Native `n / b` row
   (which may be below the height cut); persistent `BROWSER` summary appears
   only width ≥110; otherwise only transient status after cycling (and status
   is hidden <8 rows). Multi-browser row prefixes `[code]` and header
   `n/m BROWSERS` exist but do not tell how to cycle/which filter is active.
   Window headers lack browser qualification.
6. **Marks/selection visibility (F08):** `Space` marks are dots on visible leaf
   rows only; collapsed Tree/Native groups show no selected/marked count;
   summary `SEL` hidden below width 100; Native Group node rows don't show mark
   counts; help mentions `Space` but not amber vs red dot.
7. **Membership markers `G`/`U`/`?` (F11):** displayed on Native Groups rows
   with no in-UI legend; docs/NATIVE_GROUPS.md explains semantics, but users
   must leave the TUI to decode them.
8. **Overlay target visibility at short heights (F01/BUG-082):** move/add
   pickers can be shown without target list/selected target while Enter acts.
9. **Empty-state / action copy mismatch (PI-01):** code path suggests filtered
   empty state with no query may say `Esc clear search` while Esc quits; needs
   dedicated multi-browser reproduction before confirmation.

---

## 8. Accessibility and Terminal Compatibility

### 8.1 Positive findings

- **Keyboard-complete:** every implemented action is reachable by keyboard;
  no mouse is required (`ROADMAP.md` principle, `ui/input.blood` dispatch).
  Key releases are ignored; `Ctrl-C` quits regardless of mode; `q` quits from
  normal modes and most modal contexts where text input is not active; search
  caret rendering reflects `TextInputState` caret (`app_tests.blood:162-177`);
  sanitization strips terminal escape hazards from browser text, search query
  and status (`safe_text`, `text_untrusted`; tests `app_tests.blood:408-431`).
- **Text backed color:** tab statuses render text labels (`Active`, `Idle`,
  `Sleeping`, `Audible`, `Loading`, `Unknown`) as well as colors; window active
  state uses `ACTIVE` text; resource status uses explicit `LIVE`/`STALE`/
  `WAITING`/`DISCONNECTED`/`UNSUPPORTED`; selection uses `▸` + bold/background;
  visual mode has `VISUAL` badges/status/footer.
- **Sanitization:** `safe_text()` and `text_untrusted` handle untrusted
  browser strings; PTY/unit tests pass and report no escape leakage.

### 8.2 Limitations and findings

- **Fixed theme/no user choice (F11):** `main.blood:126` constructs runtime
  with `ui.tokens.Theme.Dark`; no `NO_COLOR`, light/high-contrast theme,
  color-depth fallback or ASCII mode is implemented/documented in app. Terminal
  capability detection (`terminal.caps_from_env()`) is passed to runtime but
  app glyph/symbol choices do not branch on it.
- **Unicode glyph dependency (F11):** UI relies on `◆`, `▸`, `▾`, `●`, `★`,
  `▌`, `‹`, `›`, `＋`, `↑/↓`, `→`, `—`, `…`, box-drawing and membership `G/U/?`.
  Terminals/fonts/locales lacking these glyphs or tofu rendering are not
  covered by tests; no ASCII fallback. Existing tests use `xterm-256color` +
  `COLORTERM=truecolor`; wide/CJK/emoji title cell widths are not PTY-tested.
- **Color-only distinction:** independent `Space` marks (amber `●`) vs visual
  selection dots (red `●`) share the same glyph; the header/status add
  `VISUAL`, but on a monochrome/limited-color terminal individual dot semantics
  are only distinguishable via context/status. Expected distinct glyph or
  shape/highlight; F11.
- **Legend gaps:** `G`/`U`/`?` membership markers and colored group metadata
  are not explained in the TUI help; `F08/F11`.
- **Mouse absent/limited:** `on_click(.SelectRow)` exists only on Flat tab rows
  (`ui/app.blood:303`); `handle_key_inner` handles only keys/resize; no click
  handling for Domain Tree/Native Groups/Resource/headers/overlays, no mouse
  capture in `main.blood`/runtime config. Existing `app_tests.blood:315-327`
  tests `TestApp.click` row selection only. Optional non-mandatory mouse layer
  remains an M19/M21 investigation (PI-06).
- **No screen reader/alt-text or window-manager-specific behavior:** TUI is
  terminal-text rendering; no accessibility layer beyond text labels exists.
  Platform/window-manager focus limitations remain BUG-008/PLATFORM.md and are
  not M19 TUI scope.
- **M19 Phase 7 update (§10.6):** independent marks and visual ranges now use
  distinct shapes (`●` vs `◉`) on leaves and parents; Help and the wide Native
  Groups header document marks, visuals, cursor/fold and `G/U/?`; `text_cells`
  uses Unicode cell widths (wide CJK = 2, combining = 0) with an ASCII fast
  path and a CJK/combining PTY matrix; `NO_COLOR` is honored through the
  terminal capability layer (`ColorDepth.Mono`, verified to emit no color SGR);
  unused runtime mouse capture (`?1003h`/`?1006h`) is disabled in
  `main.blood` because only Flat row clicks existed and keyboard is complete.
  Theme/ASCII preferences (light/high-contrast themes, full ASCII label mode)
  and any broad optional mouse layer remain explicitly deferred to M21/
  maintainer decisions; fixed Dark stays the default and UTF-8 font/basic
  Unicode symbol support is documented.

---

## 9. Performance Constraints

No production code changed in Phase 1, so no new regression was introduced.
The existing baseline and guardrails that M19 changes must preserve:

- **Viewport-only rendering:** `draw_body` (`ui/app.blood:410-479`) walks only
  display lines `start..end` calculated by `scroll_start_for_selection()`;
  large-selection set construction is bounded to visible IDs (`418-445`).
  Domain Tree (`ui/domain_tree_view.blood:80-135`), Native Groups
  (`ui/native_groups_view.blood:120-228`) and Resource process list
  (`ui/resource_view.blood:216-228`) iterate only visible slices. M19 visual
  additions (connectors, group counts, legends) must not add per-frame scans of
  all tabs/groups/processes or allocate large sets per row.
- **Cached derived state:** rows, window sections/display rows, domain tree
  nodes/counts/meta, Native Groups nodes/browser/window/group counts/meta,
  process order and search plans are cached and incrementally updated; M19
  selection/mark counts on collapsed groups should be maintained via existing
  selection/cache structures or bounded summaries, not per-row full scans.
- **Shared height/navigation math:** `tab_list_body_rows` and
  `navigation_page_step` keep page movement aligned with layout; layout changes
  must keep them shared and consistent to avoid page/selection regressions.
- **Search/filter paths:** prepared search plan, cached lower fields, rank
  caches and deterministic sorts; changing help/copy/layout does not affect
  math; adding filter hints only affects string rendering per frame (small
  constants). Avoid per-frame formatting of all tabs/browsers.
- **Recorded current/historical baseline** (`docs/PERFORMANCE.md`, latest
  recorded run on 2026-12-30): mock startup to 12 tabs 12.0 ms; idle CPU 0.00%;
  idle RSS 4.97 MB; input-to-render avg 2.00 ms/p95 2.16 ms; 5000-tab
  navigation keypress+render ~225 µs; window-section render ~202 µs; Domain
  Tree viewport render ~143 µs; Native Groups viewport render ~196–204 µs;
  move-picker switch+render ~219–326 µs at 5000 tabs. These are recorded
  benchmarks, not a fresh performance run in Phase 1; M19 implementation phases
  should re-check the relevant filters after UI changes.
- **Overlay cost:** move/window targets cached; AddPicker targets built on
  open; help/static text rendering only visible rows (no scrolling currently).
  Introducing help scrolling should slice content rather than render all rows;
  modal min-height guards should be O(1).
- **No new dependencies:** M19 must stay within existing Blood + locked `tui`
  package; no new library for layout/mouse/theme.

---

## 10. Confirmed Defects and Findings

All findings below are confirmed by source lines and/or PTY reproduction.
Only M19-F01 was added to `BUGS.md` (BUG-082) because it is a reproducible
functional/reliability defect. M19-F02–F11 are confirmed UX/visual/
discoverability findings tracked in this report and `ROADMAP.md`; they are not
inflated into existing BUGS entries.

### M19-F01 — Modal actions execute or capture keys without visible overlay/targets on short terminals (BUG-082)

- **ID / severity / category:** M19-F01 / **P1 — Functional** / responsive
  overlay correctness, modal safety.
- **Exact locations:** `ui/app.blood::draw()` overlay gates
  `ui/app.blood:1036-1038` (resource help ≥5), `1072-1083` (Native Groups
  overlays ≥5), `1117-1125` (Domain Tree overlays ≥5), `1160-1168` (Flat
  overlays ≥5); `ui/input.blood::handle_key_inner()` modal branches
  `266-277` (help), `320-351` (move), `352-363` (confirm), `364-435` (Native
  Group overlays); `core/move.blood::move_overlay_layout()` `1011-1028`
  (`list_rows = content_rows - 3` only when >3); `ui/native_groups_view.blood::draw_native_group_overlay()`
  `291-369` (AddPicker `list_rows` only when `content_rows > 4`, target list
  `326-351`, footer still rendered at `content_rows >=4`).
- **Reproduction / test evidence (CONFIRMED, PTY):**
  - 80×5: `m` draws only heading `MOVE 1 TAB TO`, source line, divider — no
    destination row; `Enter` moves selected `Blood Language Guide` from
    `WINDOW 1` to `WINDOW 2` (`WINDOW 2 ACTIVE 5 tabs` after screen refresh).
  - 80×4: `m` produces no visible overlay at all; `Enter` still moves the tab.
  - 80×6: `m` shows one target row (`WINDOW 2`); `j` updates displayed row to
    `＋ New Window`; `Enter` moves to new `WINDOW 3` (this case is visible, but
    demonstrates the no-scroll-indicator/one-row budget; 5 rows is blind).
  - 90×6 Native Groups: after creating group `Work`, opening AddPicker and
    resizing from 90×24 to 90×6, overlay shows heading/context/divider/footer
    `j/k move · Enter add · Esc cancel` with **no** target group row; `Enter`
    adds selected `Hacker News` to the invisible `Work` group (marker changes
    `U`→`G`).
  - 80×4: `?` sets help mode (no visible change); subsequent `j`/`Home` produce
    no redraw/selection movement and are swallowed; no footer/help visible.
- **Actual vs expected:** Actual: modal input remains active when overlay draw
  is suppressed or target list is empty, so Enter confirms an invisible/unknown
  destination or help silently captures keys. Expected: modal confirmation
  cannot execute unless the overlay and selected target are visibly rendered;
  either enforce a safe minimum size, block opening/confirmation with an
  explicit message, or provide a compact visible fallback; hidden overlays
  must not steal keys.
- **User impact:** unintended tab move/add-group or trapped keyboard state when
  using very short panes (tmux/split windows/zoomed terminals); user cannot see
  destination/group before confirming.
- **Correctness/performance risk:** incorrect modal behavior/modal displayed
  state can change live browser tab/window/group state without a visible
  target (not data loss, but unintended operation); rendering/perf risk is
  negligible (constant-time height/target checks).
- **Recommended change:** gate modal entry/confirmation on a shared
  `overlay_min_rows`/visible-target predicate; at minimum disable confirmation
  and show a visible “terminal too short”/compact target fallback whenever
  `list_rows == 0` or overlay cannot draw; make `draw()` overlay gating and
  `handle_key_inner()` modal gating share one predicate; ensure help either
  draws a visible compact fallback/footer or does not enter hidden modal state.
- **Dependencies:** none for the fix; must preserve existing overlay layout
  tests and key isolation.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 2 — see
  §10.1 / `BUGS.md` BUG-082 (fixed — M19 Phase 2).**

### M19-F02 — Help overlay content is height-truncated, non-scrollable, and hides its own close hints at normal sizes

- **ID / severity / category:** M19-F02 / **P2 — UX/discoverability** / help
  layout.
- **Exact locations:** `ui/app.blood::draw_help()` `664-686` (panel height
  caps and `content_rows`), `697-864` (row-threshold gating); `draw_help_line()`
  `657-662` (fixed 10-cell key column, `cut: .Right` description);
  `draw_footer()` `489-501` (help close hints in footer); `ui/input.blood::handle_key_inner()`
  `266-277` (help branch accepts only `?`/`Esc`/`q`; no scroll keys);
  `draw()` overlay after root means help panel covers center footer.
- **Reproduction / test evidence (CONFIRMED, PTY):** 100×24 help shows
  `Keyboard shortcuts` through `Search filters` heading only; no filter syntax
  or tree/resource/native sections; `j`, `G`, `PgDn` leave text byte-identical;
  `?` closes. 100×30 adds resource sort lines only; 100×40 shows full Flat
  help. At 100×24 the close hints are partly covered: screen row 23 shows
  `? close hel╰───...` because footer is under overlay; at 80×12/60×8 no close
  hint is visible at all. 60×24/40×24 truncate descriptions mid-word
  (`...`). Native help at 100×24 misses the final `q` row because content_rows
  22; Tree help at 100×24 omits tree notes. Existing tests only check selected
  lines at 100×30 (`app_tests.blood:252-278`), 100×34 tree help
  (`domain_tree_tests.blood:309-326`), and narrow help title only
  (`tui_native_groups_mock_pty_smoke.py:288-305`).
- **Actual vs expected:** Actual: discoverability content exists only at tall
  heights and cannot be scrolled; help has no visible close legend inside
  panel. Expected: help always exposes a visible close/scroll legend inside the
  modal and provides scrolling/paging or a compact, prioritised mode-specific
  layout that fits standard 24-row terminals; descriptions wrap/truncate
  legibly with a way to see full text.
- **User impact:** users on standard terminals cannot learn search operators,
  tree/native/resource keys or controls from in-app help; may not know how to
  close/scroll.
- **Correctness/performance risk:** no state/operation correctness risk, but
  documented guidance is unavailable when it is needed; performance risk is
  low if scrolling/compact help slices only visible content rows rather than
  rendering all rows.
- **Recommended change:** add internal help scroll state + `j/k/PgUp/PgDn`
  scrolling and always-visible footer/help close legend inside panel; reduce
  help line lengths/merge duplicated mode hints; add width/height content tests
  at 100×24, 80×24, 60×20, 44×12, 20×5.
- **Dependencies:** F03 content correctness should be handled together or
  immediately after.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 3 — see
  §10.2.**

### M19-F03 — Mode-specific help and footer content is inconsistent/inaccurate across Resource, Domain Tree and Native Groups

- **ID / severity / category:** M19-F03 / **P2 — UX/correctness of displayed
  guidance** / mode parity.
- **Exact locations:** `ui/app.blood::draw_help()` `677-686` selects native/
  tree only when `!resource_view`; resource falls into Flat `else` branch
  `758-864` with generic keys `765-821`, Flat resource lines `837-842`, tree
  lines `843-857`; `draw_footer()` `540-547` resource hints, `548-561` tree,
  `562-598` native, `619-633` flat; `ui/input.blood` resource branch `436-460`
  (no `Enter`, `x`, `p`, `/`, only `b`,`Esc`,`r`,`?`,`j/k`,`m/c/t`,`q`),
  tree branch `467-540` (`T` at `474`), native branch `541-641` (`x p s m w`
  at `620-635`, `v` at `587`, `n/b` at `555-557/636-638`).
- **Reproduction / test evidence (CONFIRMED, PTY/source):**
  - Resource 100×30 + `?`: help shows `Keyboard shortcuts` with
    `Enter Activate selected tab...`, `x Close selected tab...`, `p Pin...`,
    `m Move tab...`, `J/K`, `s`, `w`, `Space`, `v`, `/`, `n`, plus Flat
    `t Toggle Domain Tree view` and `m/c/t Resource view...`; `/` in resource
    view is ignored (screen unchanged), Enter/x/p do nothing. Footer lists
    `r/Esc tabs j/k select m memory c cpu t pid ? help q quit` and omits `b`
    though `b` works (`input.blood:437`).
  - Domain Tree help at 60×24/100×24 shows `t Return to the flat tab list` and
    `n ... · b browser filter`, but no `T` Native Groups line; footer shows
    `T groups`.
  - Native Groups footer at 100×24/140×30 shows
    `j/k ... h/l ... Space ... [c a d R C z X capability-gated] Esc/T tabs ? help q quit`
    and omits `x p s m w`, `v`, `n/b`; help includes them when tall enough.
  - Native help at 100×24 content ends at `Esc` (q omitted); tree help at
    100×24 omits explanatory footer lines; native help does not mark most
    actions as capability-gated (only `z` says capability gated).
- **Actual vs expected:** Actual: help/footer are hand-written per branch and
  drift; resource shows wrong-mode commands; key lists differ across footer,
  help and actual dispatch. Expected: one authoritative mode-key table (or
  generation/check test) feeds footer, help and docs; resource has a true
  resource help section; every supported mode key is discoverable or
  intentionally omitted consistently; unsupported keys never advertised.
- **User impact:** users try keys that do nothing in Resource; cannot discover
  `T` from tree help, `b` filter from footers, or Native Group actions from
  footer; capability gating seems inconsistent.
- **Correctness/performance risk:** displayed guidance is incorrect/incomplete
  (wrong-mode keys) but dispatch behavior itself remains correct; performance
  risk is low (static strings/table-driven metadata), provided metadata is not
  rebuilt per row/frame.
- **Recommended change:** define mode key metadata/central helpers used by
  footer/help and docs; add resource-specific help/footer including `b`; add
  tree `T` and native missing hints or explicit overflow hint; add table-driven
  tests asserting every handled key appears or is intentionally covered by
  overflow/help.
- **Dependencies:** F02 layout (help scrolling/compact) should consume same
  mode metadata.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 3 — see
  §10.2.**

### M19-F04 — Search footer says `Enter apply` but Enter activates/opens the selected result and leaves search

- **ID / severity / category:** M19-F04 / **P2 — UX/copy mismatch** /
  search interaction.
- **Exact locations:** `ui/app.blood::draw_footer()` `492-497`
  (`key_hint("Enter", "apply")`); `ui/input.blood::handle_key_inner()` search
  `.Submit` `295-310` (stops searching, commits filter selection, calls
  `tree_activate_selected`/`native_groups_activate_selected`/`dispatch_activate`);
  `README.md:193` (`Enter applies/activates`); `docs/SEARCH.md:11-14`
  documents activation behavior.
- **Reproduction / test evidence (CONFIRMED, PTY):** 100×24 `/` + `github`
  shows `SEARCH github▌`, footer `... Enter apply ...`; Enter changes screen
  to `FILTER github`, row becomes `Active`, status
  `✓ Activated GitHub · anomalyco/blood`. In Domain Tree/Native Groups Enter
  toggles group/branch or activates leaf/member per `docs`. Existing
  `app_tests.blood:179-197` only asserts filter persists and query stays, not
  activation side effect or footer label; real Chromium tests assert Enter
  activates.
- **Actual vs expected:** Actual label says apply while action activates/opens
  tab/group and exits search. Expected wording `Enter open/activate` (or a
  separate commit-only binding if ever decided); keep documented behavior
  unchanged unless maintainer decides otherwise.
- **User impact:** users trying to simply finish/apply a filter can switch
  browser tabs/windows (Enter triggers activate/focus); confusion about why
  filter mode exited.
- **Correctness/performance risk:** behavior matches existing docs and is not
  a state bug, but the label is incorrect and can trigger unintended browser
  focus/activation; performance risk none (copy-only).
- **Recommended change:** update footer label to `open`/`activate` (and README
  wording), ensure search-mode help explains activation; add regression test
  for copy+activation behavior in all three modes.
- **Dependencies:** none; behavior decision recorded in §16.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 3 — see
  §10.2.**

### M19-F05 — Footer hints clip mid-label into unreadable fragments at common widths

- **ID / severity / category:** M19-F05 / **P2 — UX/visual layout** / footer
  responsiveness.
- **Exact locations:** `ui/app.blood::draw_footer()` `489-635` (`row_keyed`
  `height: .fixed(1), clip: true`); `key_hint()` `481-487`; mode-specific hint
  lists lines 492-633.
- **Reproduction / test evidence (CONFIRMED, PTY):** 80×24 Flat footer renders
  `j/k m…/ sea…Enter o…x cl…p p…m mo…s sl…w wa…Space m…n so…r/t/T vi…? he…q qu…`;
  60×15/44×8/40×24 similar or worse (`j/k… / se…Enter…x c…p…`); resource
  44×12 renders `r/Esc t…j/k sel…m mem…c c…t p…? he…q qu…`; Native 60×24
  renders `j/k m…h/l f…Space se…c cre…a a…d ungroup…Esc/T… ? h…q q…`. Existing
  tests assert fragments like `contains("j/k")`/`contains("search")` at
  100×30 and titles at narrow sizes, not full hint labels.
- **Actual vs expected:** Actual every `key_hint` is independently shrunk to
  ellipsis fragments; no prioritisation, wrapping, or second line. Expected at
  least one readable set of primary hints at 80×24; lower-priority hints
  dropped intentionally, compact labels (`Enter open`) or wrapped/expandable
  help; no mid-word ellipsis fragments dominating.
- **User impact:** keyboard discoverability collapses exactly in common 80-col
  terminals and smaller panes; footer becomes visual noise.
- **Correctness/performance risk:** no state correctness risk; discoverability
  only. Performance risk low if width-tier hints remain constant-size strings
  and drop hints before layout rather than adding per-frame allocations.
- **Recommended change:** explicit width-tier hint sets (e.g., full → compact →
  primary-only) or compute available width and drop whole hints lowest
  priority first; optionally 2-line footer when height permits; add width
  assertions for exact readable labels at 100/80/60/44.
- **Dependencies:** coordinate with F06 responsive tiers and F03 key metadata.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 4 — see
  §10.3.**

### M19-F06 — Fixed width/height thresholds hide essential context; tiny layouts are lint-clean but not legible

- **ID / severity / category:** M19-F06 / **P2 — UX/responsiveness** /
  terminal layout.
- **Exact locations:** `ui/app.blood::columns_for()` `21-31`; `draw_header()`
  `64`; `draw_search()` `137,149,169`; `draw_summary()` `187,193,208,221`;
  `draw()` branch thresholds `1014-1021`, `1041-1047`, `1086-1092`,
  `1128-1133`; `draw_status()` `637-655`; `ui/domain_tree_view.blood:43,99-104,126-131`;
  `ui/native_groups_view.blood:60,136-141,154-159,181-186,217-222`;
  `ui/resource_view.blood:150,192,231-239`; `tab_list_body_rows()`
  `core/state.blood:1582-1596`.
- **Reproduction / test evidence (CONFIRMED, PTY):** snapshots at 100×24/80×24
  show Domain hidden only below 74 (80 shows Domain; 60 hides Domain/Memory),
  44×8 shows only Idx/Title/Status; summary windows/SEL vanish <100; browser
  filter label vanishes <110; status line disappears at rows <8 (`b` at 80×7
  no visible status; at 80×8 displays `• Browser filter...`); Resource status
  hidden <6; header at 20×4 becomes `◆ BLOODYTMOCK DA`; 24×5 has no footer,
  no status, clipped search/table/rows; 20×4 has no table header/footer/status
  and clipped row/window labels. Resize works and layout lint passes at
  20×5/44×12/26×10 etc, but tests mostly assert lint only (see §14).
- **Actual vs expected:** Actual no documented minimum size and no coherent
  compact fallback; essential identity (which browser/window, filter, marks,
  errors) disappears at modest widths/heights. Expected documented supported
  size guidance plus deliberate compact tiers preserving current mode, filter
  state, selection/marks, errors/status, and readable primary labels; tiny
  sizes either show a clear “terminal too small” fallback or stable compact
  rendering.
- **User impact:** users in split panes lose context and operation feedback
  (status/errors hidden), cannot tell marks/filter/window, and see clipped
  labels; no crash/corruption.
- **Correctness/performance risk:** display/feedback correctness risk is that
  errors/status/filter context can be invisible at supported-looking sizes; no
  data corruption. Performance risk low if compact tiers remain O(viewport)
  and reuse shared height/body math; must retest page navigation/resize.
- **Recommended change:** define explicit compact breakpoints and prioritize
  information (mode/filter/status/marks/window identity) instead of only
  dropping right-side columns; add a minimum-size contract and status feedback
  fallback (e.g., fold into header/search or modal message) for <8 rows; add
  content assertions at 80×24, 60×20, 44×12, 24×5, 20×4.
- **Dependencies:** coordinate with F05/F07/F08 and responsive tests; no new
  dependency needed.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 4 — see
  §10.3 (remaining persistent multi-browser identity is F07/Phase 5).**

### M19-F07 — Multi-browser filter and window identity are weakly surfaced and discoverable

- **ID / severity / category:** M19-F07 / **P2 — UX/discoverability** /
  multi-browser presentation (source-confirmed; dedicated multi-browser PTY not
  run in Phase 1).
- **Exact locations:** `ui/app.blood::draw_summary()` `208-219` (`BROWSER`
  filter label only `width >=110`); `draw_search()` `159-168` (`BROWSERS`
  idle list, `text_untrusted(... cut: .Right)`); `draw_header()` `96-104`
  (`n/m BROWSERS`); `draw_footer()` `489-633` (no `b` in any branch);
  `draw_help()` `811` (`... · b browser filter` under `n` sort line),
  `716` (native `n / b`), other branches lack `b`; `ui/app.blood::draw_window_header()`
  `307-337` renders only `section.label`; `core/state.blood::rebuild_window_view()`
  labels `WINDOW <short>` `1516-1524`; `core/browsers.blood::cycle_browser_filter()`
  `324-370` sets transient status `Browser filter: ...`; `ui/input.blood`
  `b` handlers `437-439,468-470,555-557,673-675,723-725`.
- **Reproduction / test evidence (CONFIRMED source; partially PTY):** source
  shows `BROWSER` filter summary only at ≥110 and window labels lack browser
  code/badge; `b` absent from every footer string; single-browser PTY at 80×7
  pressing `b` shows no status (hidden <8) and at 80×8 status appears
  `• Browser filter: Mock Chromium (connected)`; existing
  `tests/unit/multi_browser_tests.blood:194-257` exercises cycling and
  `BROWSERS` presence only at 120×34, plus narrow layout lint only; no
  dedicated multi-browser PTY fixture observed in `tests/integration/tui_*`.
- **Actual vs expected:** Actual: with 2+ browsers, the active browser filter
  can be invisible at widths <110 once the transient status is replaced; `b`
  is not advertised in footers; window headers can show identical
  `WINDOW <short>` labels for different browsers (rows underneath carry
  `[code]`, but headers themselves are ambiguous); long browser lists clip at
  right. Expected: persistent compact browser/filter indicator visible at
  narrow widths (e.g., `BROWSER: Chrome (on)` header/summary/row badge), `b`
  shown in footer/help wherever it works, browser-qualified window headings or
  obvious grouping when multiple browsers exist, and non-clipping/overflow
  browser list; preserve canonical filter cycling and per-instance identity.
- **User impact:** user can forget a browser filter is active and think tabs
  disappeared; cannot tell how to switch instances from normal screen; window
  headers ambiguous between profiles/browsers; move picker source/targets not
  browser-qualified.
- **Correctness/performance risk:** filter semantics are correct but display is
  incomplete/misleading (wrong displayed state), risking wrong-browser
  assumptions; performance risk low (browser list is small, labels derived, no
  per-tab scan).
- **Recommended change:** add compact persistent filter badge in header/summary
  at all widths (icon/code + connected state); add `b` to all applicable
  footers/help (generated from mode key metadata); prefix window headers with
  browser badge/short name in multi-browser mode; add multi-browser PTY/render
  tests at narrow/medium widths, filtering, and window collision IDs.
- **Dependencies:** F03/F05/F06; multi-browser test harness fixture needed for
  narrow PTY coverage.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 5 — see
  §10.4** (persistent filter/all indicator and hidden counts at all supported
  widths, `b` footer hints, browser-qualified windows/move/skip labels,
  non-clipping roster, and dedicated deterministic multi-browser PTY
  coverage).

### M19-F08 — Marked/selected state becomes invisible for collapsed or hidden groups at widths <100 / short heights

- **ID / severity / category:** M19-F08 / **P2 — UX/selection affordance** /
  cross-view selection visibility.
- **Exact locations:** `ui/app.blood::draw_summary()` `192-198` (`SEL` only
  `width >=100`; summary only `rows >=11` in all views); `ui/domain_tree_view.blood::draw_domain_tree_body()`
  group branch `86-106` (no mark/count indicator), leaf branch `113-118`
  (amber dot only on leaf); `ui/native_groups_view.blood::draw_native_groups_body()`
  browser/window/group branches `128-189` (no marked descendant count),
  tab branch `197-205` (dot only on visible member row);
  `core/selection.blood::effective_selection_count()` `230+` keeps hidden
  marks; `core/selection.blood::toggle_mark_selected()` `483+` status message.
- **Reproduction / test evidence (CONFIRMED, PTY):** Domain Tree 80×24:
  `t`, `Space` marks group (`status: Selected 1 tab in blood-lang.org`, leaf dot
  appears), `h` collapses group, `b` sets status
  `Browser filter: Mock Chromium (connected)`; screen shows collapsed
  `blood-lang.org` with no dot/count and summary has no `SEL` (summary line
  `TABS 12 tabs SORT manual SOURCE ... LINK ...`). Same sequence at 100×24
  shows `SEL 1` in summary. Native Groups/collapsed similarly lacks group mark
  count in source; existing tests assert marks on leaves/effective counts and
  visual lifecycle, not collapsed/hidden mark indication at narrow widths
  (`tests/unit/domain_tree_tests.blood:449` group marks API;
  `tests/unit/selection_lifecycle_tests.blood`).
- **Actual vs expected:** Actual: marks on hidden/collapsed tabs/groups have no
  visible summary at narrow widths/short heights; user must remember invisible
  selection while bulk actions/effective selection use it. Expected: compact
  selection count visible in summary/header/status at all sizes, per-node
  marked descendant/visible-total cue on group rows (e.g., `●2`), and hidden
  filter indicator; keep selection semantics unchanged.
- **User impact:** surprise bulk actions on hidden/collapsed marked tabs or
  missed deselect; cannot verify selection state before `x/p/s/m`; especially
  dangerous with confirmation showing only count (close) or move picker count.
- **Correctness/performance risk:** displayed selection state is incomplete
  while effective selection still includes hidden IDs (incorrect/misleading
  displayed state); performance risk if counts are recomputed by scanning all
  marks per row/frame — use cached/incremental counts bounded to viewport or
  existing selection structures.
- **Recommended change:** surface compact `SEL N` in summary/header at narrow
  widths and short heights (or status suffix); add marked-descendant count/icon
  on Tree/Native group/node rows and hidden-filter indicator; ensure active
  filter/browser filter state remains visible; add tests for collapsed/filtered
  marks at 80×24 and collapsed groups.
- **Dependencies:** F06/F07; preserve mark/visual selection lifecycles and
  effective-order semantics.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 4 — see
  §10.3 (persistent multi-browser filter/window qualification remains
  F07/Phase 5).**

### M19-F09 — Domain Tree and Native Groups hierarchy styling is flat (double arrows, indentation-only hierarchy, no group header distinction)

- **ID / severity / category:** M19-F09 / **P2 — visual polish/consistency** /
  hierarchy presentation (improvement, not a correctness defect).
- **Exact locations:** `ui/domain_tree_view.blood::draw_domain_tree_body()`
  `86-135` (group marker+fold arrow adjacent lines 91-92; leaf indent lines
  116-125; responsive count/meta/domain/status `99-104,126-131`);
  `draw_domain_tree_header()` `36-47`; `ui/native_groups_view.blood::ng_indent()`
  `25-32`, `draw_native_groups_body()` `128-226` (browser/window/group/tab rows
  mostly same styling, fixed 6-cell indent gutter, counts/meta thresholds
  `136-141,154-159,181-186,217-222`), `draw_native_groups_header()` `53-64`.
- **Reproduction / test evidence (CONFIRMED, PTY/source):** 140×30/100×24 tree
  screens show `▸ ▾` double-arrow group rows, indented leaves with dots/pins
  and right-aligned counts/meta; no connector lines, no distinct group
  background/weight convention beyond bold; no collapsed-group selection
  count (F08). 140×30/100×24/60×24 Native Groups screens show indentation
  levels via 0/2/4/6 spaces in a 6-wide gutter (browser/window/group/member
  labels start at different columns with large whitespace); no connector
  lines; at 60 columns group counts/meta and member status/domain drop. Both
  layouts stay lint-clean and legible at wide widths; this is polish rather
  than breakage.
- **Actual vs expected:** Actual hierarchy is understandable but visually flat
  compared with project vision (btop-like clarity/group headers/summary) and
  roadmap M19 scope; no default-collapse decision implemented (all groups
  expanded; `collapsed` sets empty). Expected after maintainer decisions:
  deliberate connectors/indent hierarchy, distinct group headers/badges,
  visible counts/state summaries at responsive widths, explicit collapse
  default (probably retain expanded default unless decided otherwise), TUI-only
  fold semantics preserved and never sent to browser.
- **User impact:** slower scanning of large domain/native hierarchies, less
  immediate distinction between browser/window/group/member rows, double
  arrows at group rows can read as two controls; selection counts hidden
  (F08).
- **Correctness/performance risk:** no state correctness risk (visual/
  presentation only); performance risk if connector drawing/layout allocations
  or group count computation become per-frame/per-row broad scans — must stay
  viewport-only and use cached counts/meta.
- **Recommended change:** design/spike connectors/indent styling within locked
  `tui` primitives; distinguish group rows with stronger header treatment
  (background/weight/separator or compact badge) while respecting no-color
  distinction; fix double-arrow visual by styling selection marker distinctly;
  preserve responsive column parity and lint; expose default collapse decision
  for approval; benchmark render after changes.
- **Dependencies:** maintainer/user decision on default collapse and visual
  direction; F08 selection counts; benchmark baseline §9.
- **Confidence / status:** **High; CONFIRMED as visual opportunity, not a
  correctness defect; FIXED (hierarchy clarity portions) in M19 Phase 6 —
  see §10.5.** Double-arrow ambiguity, invisible Native depth/no connectors,
  flat parent/child treatment, conditional marker layout shifts and redundant
  zero-group metadata were addressed with cached connector bits, static
  prefixes, ASCII `-`/`+` fold controls, parent header treatment and stable
  right-side descendant counts. PI-07 default-collapse remains separately
  maintainer-decision-gated; the expanded default is preserved.

### M19-F10 — Search fields/operators and filter guidance are under-exposed in the UI

- **ID / severity / category:** M19-F10 / **P2 — discoverability** / search
  syntax guidance.
- **Exact locations:** `ui/app.blood::draw_search()` `113-173` (idle text
  `Search tabs by title, domain, or status`; active placeholder `Type to filter
  by title, domain, or status`); `draw_empty_state()` `371,393` (supported /
  filter examples omit `group:` and `is:grouped/ungrouped` despite
  `docs/SEARCH.md` and Native Groups supporting them); `draw_help()` filter
  section `822-863` unreachable at 24 rows (F02); `ui/domain_tree_view.blood`
  / `native_groups_view.blood` empty states: native invalid filter line 76
  includes group/is:grouped, but flat line 371 does not; search parser in
  `core/search.blood` supports full documented fields/operators.
- **Reproduction / test evidence (CONFIRMED, PTY/source):** 100×24 `/` shows
  active placeholder only title/domain/status; typing `zzzz` empty state shows
  `Filters: is:pinned/active/discarded · domain:github.com · window:2`;
  Native Groups invalid filter text differs (includes `group:`/grouped);
  help at 100×24 stops before any operator row; `docs/SEARCH.md` has full
  syntax. Existing tests assert placeholder/empty-state strings
  (`app_tests.blood:77-117`) but don't test group/operator guide visibility.
- **Actual vs expected:** Actual in-UI guidance names only a subset of fields/
  operators and is hidden at common heights. Expected concise, always-visible
  syntax hints or rotating/scrollable filter guide mentioning plain fuzzy
  fields and key operators (`is:`, `domain:`, `window:`, `group:`), consistent
  across Flat/Tree/Native empty states and help.
- **User impact:** users miss browser/window/URL/group filtering and discover
  docs only externally; increases support burden and feature underuse.
- **Correctness/performance risk:** no query-parsing/state correctness risk
  (copy/examples only); performance risk low if hints are static strings and do
  not trigger per-frame parsing/allocations beyond existing render.
- **Recommended change:** add compact syntax hint line in search bar/empty
  state (e.g., `is: domain: window: group:`), share example text between views,
  align placeholder wording with docs; test copy across modes at 80×24/60×20.
- **Dependencies:** F02/F03 help consistency.
- **Confidence / status:** **High; CONFIRMED; FIXED in M19 Phase 3 — see
  §10.2.**

### M19-F11 — Accessibility/terminal-compatibility limitations: color-only mark differentiation, fixed dark theme/Unicode assumptions, missing marker legend, optional mouse absent

- **ID / severity / category:** M19-F11 / **P3 — accessibility/compatibility
  polish** / layout/input environment.
- **Exact locations:** `main.blood:126` fixed `ui.tokens.Theme.Dark`;
  hard-coded glyphs throughout `ui/app.blood` (`59,156,230-256,276-301,321,`
  `801-806`, etc.), `ui/native_groups_view.blood:25-40` (`ng_indent`,
  `G/U/?`), `ui/resource_view.blood:233-239` (`↔` etc.);
  `ui/app.blood:269-277` (`marker_color` danger vs warn, same `●`);
  `ui/native_groups_view.blood:197-205` same glyph for marked/visual;
  `ui/app.blood:303` only `on_click(.SelectRow)`; `ui/input.blood` only key/
  resize handling; `main.blood` no mouse capture/config; docs no ASCII/NO_COLOR
  statement.
- **Reproduction / test evidence (CONFIRMED source; compatibility matrix
  UNVERIFIED):** source confirms fixed theme/no `NO_COLOR`/ASCII branch; visual
  vs independent marker both use `●`; Native Groups uses `G/U/?` without a
  visible legend; help only says visual `(red dots)` and doesn't explain amber
  marks; unit tests cover sanitization and visual marks but not monochrome/
  non-Unicode/CJK-width/terminal emulator matrix; no PTY test for `NO_COLOR`,
  limited color, ASCII charset, or screen reader. `TestApp.click` tests row
  selection only; runtime has no mouse handling.
- **Actual vs expected:** Actual: keyboard-complete text UI with sanitization
  and text labels for statuses, but mark/visual distinction relies on color and
  repeated glyph; theme is fixed Dark; glyphs assume Unicode/font support;
  mouse is absent except dormant flat row handler. Expected: keep text/icon
  backup distinctions (e.g., `●` mark vs `◉` visual or `v` badge/highlight),
  document terminal/font/window-size assumptions, add in-UI legend for `G/U/?`
  and marks; consider `NO_COLOR`/ASCII/theme options in M21 configuration
  scope; optional mouse layer only behind non-mandatory investigation.
- **User impact:** colorblind/limited-color/limited-font users may misread
  marks/visual or see missing glyphs; users cannot tailor contrast/theme;
  mouse users have no support.
- **Correctness/performance risk:** no operation/state correctness risk;
  compatibility/accessibility risk when color/glyph support is limited.
  Performance risk low if optional token/theme/legend rendering stays
  constant-driven with no extra per-row work.
- **Recommended change:** distinct shape/highlight for visual vs mark; inline
  legend or help legend for membership/marks; document supported terminals/
  minimum size; evaluate theme/ASCII/NO_COLOR with M21 config foundation;
  investigate mouse event layer separately if prioritized, keeping keyboard
  complete and avoiding new dependency.
- **Dependencies:** M21 configuration foundation for persisted theme/ASCII;
  maintainer decision on mouse priority; help/layout phase for legend placement.
- **Confidence:** **High for source facts; terminal/accessibility matrix
  UNVERIFIED beyond standard `xterm-256color` PTY tests.**
- **Phase 7 status:** **ADDRESSED/IMPLEMENTED for the M19 accessibility
  scope in M19 Phase 7 — see §10.6** (distinct leaf `●`/`◉` shapes; Flat/Tree/
  Native Help and wide Native header legends for marks/visuals/`G/U/?`;
  monochrome/NO_COLOR and CJK/combining width tests; mouse capture disabled
  with keyboard-first behavior; terminal/font/minimum-size assumptions
  documented). Theme/ASCII preference settings remain deferred to the M21
  configuration foundation; full optional mouse interaction remains deferred.

### M19 Phase 2 implementation result — BUG-082 (FIXED)

**Status:** FIXED in M19 Phase 2 (implemented, tested and verified). M19 overall
remains incomplete; this records only BUG-082 / M19-F01. Unrelated M19 findings
F02–F11 and all follow-ups remain open.

- **Original reproduction (preserved from Phase 1):**
  - Mock PTY 80×5: `m` rendered only heading/source/divider (no target row);
    `Enter` moved selected `Blood Language Guide` from `WINDOW 1` to
    `WINDOW 2`.
  - Mock PTY 80×4: `m` + `Enter` moved the tab with no overlay drawn at all;
    `?` + `j`/Home left the screen unchanged and swallowed navigation keys with
    no visible help/footer.
  - Mock PTY 90×6 Native Groups: after creating `Work`, opening AddPicker for
    `Hacker News`, resizing from 90×24 to 90×6 showed no target group row;
    `Enter` added the tab to the hidden `Work` group.
- **Root cause (verified against code):**
  - `ui/app.blood::draw()` painted overlays only when `total_rows >=5`, while
    `ui/input.blood::handle_key_inner()` dispatched modal keys regardless of
    height or visible content.
  - `core/move.blood::move_overlay_layout()` allocated `list_rows` only when
    `content_rows > 3`; at 80×5 `content_rows=3` gave zero target rows. The
    Native Groups AddPicker inline layout allocated `list_rows` only when
    `content_rows > 4`; at 6 rows `content_rows=4` gave zero target rows while
    its footer and Enter handling remained active.
  - AddPicker/confirm/native-form/help input ownership was not tied to the
    visible overlay/target state; Help could own input while not rendered.
  - Duplicated scroll math/layout conditions between draw and input made
    viewport visibility and confirmation identity easy to diverge.
- **Correction (exact implementation):**
  - `core/state.blood`: added shared `effective_terminal_rows()`,
    `picker_scroll_start()` and `picker_index_visible()`; `tab_list_viewport_rows`
    uses the effective-rows helper.
  - `core/move.blood`: `move_overlay_layout()` now keeps one compact target row
    (`list_rows=1`) for `content_rows` 1–3 when targets exist, preserving the
    original layout for `content_rows >=4`; added
    `move_overlay_selection_visible()`; `move_overlay_move/to/page()` reject
    navigation when no list row is available; `confirm_move_overlay()` rejects
    an invisible selected target with an explicit error, keeping the overlay
    open and selected target unchanged, without dispatch/retargeting.
  - `ui/app.blood`: removed the `total_rows >=5` draw gate for active modals;
    `scroll_start()` delegates to `picker_scroll_start()`; MovePicker renders a
    compact heading/target/hint view at short heights (shared
    `draw_move_target_row()`); Help always renders while active and uses a
    compact title + `Esc / ? close` legend when `content_rows <6`, leaving
    normal help unchanged; confirm overlay uses shared content-row math and a
    visible too-short/Esc fallback.
  - `core/native_groups_overlay.blood`: added
    `NativeGroupAddPickerLayout`/`native_group_add_picker_layout()` with compact
    target rows (1–2 rows at short heights and normal `content_rows-4` at
    `>=5`), `native_group_add_picker_target_visible()`, form-kind/required-
    height/visibility helpers, navigation guards for zero visible rows,
    form confirmation rejection when clipped, AddPicker confirmation rejection
    when the selected target is invisible, and color-cycle guarding for clipped
    forms.
  - `core/operations.blood`: added `close_confirmation_content_rows()` and
    `close_confirmation_visible()`; confirmation is rejected when the full
    dialog/action hint is not visible.
  - `ui/input.blood`: clipped native form overlays consume non-Esc keys (Enter
    reaches the guarded rejection) so hidden typing/color changes and
    background shortcuts cannot execute; Esc remains reachable first.
  - `ui/native_groups_view.blood`: AddPicker uses shared compact layout and
    shared target/footer row drawing; Create/Rename/Color/RemoveConfirm render
    a visible title + `Terminal too short · resize or Esc cancel` fallback
    when below their full panel height; full-height behavior is unchanged.
  - No new mutable viewport state was introduced: viewport start/selection
    visibility is derived from the existing selected index/count/layout each
    time; resize uses the existing `Event.Resize`/`set_terminal_rows` path; no
    protocol, adapter, keybinding, optimistic operation or composite identity
    rule changed.
- **Regression tests added:**
  - `tests/unit/move_picker_tests.blood`: short-terminal target visibility/
    navigation/boundaries, invisible-confirm rejection without retargeting,
    exact confirmed destination identity, normal↔short resize while open, and
    empty/invalid target list rejection.
  - `tests/unit/native_groups_view_tests.blood`: AddPicker normal/short
    navigation and resize, invisible-confirm rejection and exact target group
    identity, empty/unavailable targets, and clipped Create/Rename/Color/
    RemoveConfirm input consumption/rejection with Esc recovery.
  - `tests/unit/app_tests.blood`: Help visible/recoverable/isolated at 4 rows,
    `?`/Esc exits, resize 4↔24 while open, background navigation restored;
    clipped close-confirmation rejection/cancel/dispatch and selection
    preservation; one-row Help/MovePicker layout-valid non-activating fallback.
  - `tests/integration/tui_short_terminal_modal_pty_smoke.py`: real built TUI
    in PTY at 100×24/80×5/80×2/80×4/90×6 with live resize; MovePicker target
    visibility/navigation/confirmation, invisible rejection at 2 rows, Help
    clipped close/input isolation and resize, AddPicker compact target
    visibility/resize/confirm to visible group, clipped Rename rejection/Esc
    recovery.
- **Verification results:** `blood check` passed; `blood lint` 0 findings;
  `blood test --skip-tag bench` 392 passed (332 executed +60 cached); full
  `blood test` 424 passed (364 executed +60 cached; 0 failed/skipped/refused);
  all existing 7 mock/bridge PTY suites and the new PTY suite passed;
  `performance_baseline.py` pre-fix (startup 11.6 ms, avg 2.08 ms/p95 2.25 ms)
  vs post-fix runs (startup 11.4–12.5 ms, avg 2.12–2.17 ms/p95 2.78–3.18 ms,
  idle RSS 5.01–5.04 MB, idle CPU 0.00%) showed no material regression;
  release `move picker opening` bench stayed within documented ranges
  (5000-tab open 0–14 µs, switch+render 243–312 µs).
- **Limitations:** at 0–2 terminal rows no modal text can fit; a 2-row Move
  picker/Help shows only its overlay border, navigation is a no-op, confirmation
  is rejected and Esc/Ctrl-C remain reachable; at 2 rows a clipped form shows
  border only but still consumes non-Esc keys and rejects confirmation. Help
  compact close text requires `content_rows >=2` (3+ terminal rows). Unit tests
  drawing `TestApp` at a non-default height must set `state.terminal_rows` via
  `Event.Resize`/`set_terminal_rows` as existing layout tests do; the real TUI
  sets it every draw/resize (verified in PTY). Real-browser PTY suites were not
  re-run in Phase 2 (mock + deterministic bridge PTY only); browser semantics
  were untouched. Phase 2 did not implement Help scrolling (subsequently
  implemented in Phase 3, §10.2), footer clipping improvements or any other M19
  finding.

### M19 Phase 3 implementation result — F02/F03/F04/F10 (IMPLEMENTED)

**Status:** Phase 3 implemented and verified for M19-F02, M19-F03, M19-F04 and
M19-F10 only. At Phase 3 completion M19 overall remained incomplete and
M19-F05/F06/F07/F08/F09/F11 plus Phases 4–7 remained open (F05/F06/F08 and
Phase 4 were subsequently completed in §10.3; F07/F09/F11 and Phases 5–7 remain
open). No protocol/adapter/keybinding semantics, operation dispatch, selection
lifecycle or view separation changed.

- **Original problems (Phase 1 evidence preserved above):**
  - **F02:** at 100×24 Help stopped at `Search filters`; filter/tree/native
    sections and final close/q rows were unreachable with no scrolling; the
    overlay covered its footer close hints; at 80×12/60×8 no close hint was
    visible and descriptions clipped.
  - **F03:** Resource view `?` showed Flat help and advertised inactive
    `Enter`/`x`/`p`/`/` etc.; Resource footer omitted working `b`; Domain Tree
    help omitted `T`; Native footer omitted `x p s m w`, `v`, `n/b`.
  - **F04:** search footer said `Enter apply`, while Enter opens/activates the
    selected tab/group and exits search keeping the filter (PTY reproduced
    `✓ Activated GitHub · anomalyco/blood`); README repeated `applies/activates`.
  - **F10:** search placeholder only mentioned title/domain/status; invalid/
    no-match hints differed per view and omitted group filters; help syntax was
    below the clipped 24-row cutoff.
- **Root causes:** `draw_help` was a set of hand-written, row-threshold-gated
  branches with no scroll state, no fixed internal close/scroll legend, and
  different per-mode strings from the separate hand-written footer; search
  placeholder/empty-state copy and README/footer Enter labels were not sourced
  from shared metadata; tests asserted scattered substrings at one size rather
  than mode key coverage and width/height content.
- **Correction (exact implementation):**
  - New `ui/key_reference.blood`: central `HelpEntry` tables for Flat (38 rows),
    Domain Tree (29), Native Groups (33) and Resource Monitor (20); `KeyHint`
    tables for Search/Flat/filtered/visual/Domain Tree/Native navigation+exit/
    Resource footers; `HelpLayout` geometry (`panel_w/h`, content width,
    viewport rows, key column width, compact fallback); `help_title`,
    `help_line_count`, `help_max_scroll`, `help_clamp_scroll`, `help_scroll_by`,
    `help_scroll_to`, `help_page_step`; width-tiered `search_active_hint_text`,
    `search_idle_hint_text`, `search_fields_hint`, `search_syntax_hint`
    (`Syntax: is: domain: window: group:`). Tables use static strings only.
  - `core/state.blood`: added `help_scroll: u64` (default 0); no other viewport
    state duplicated.
  - `ui/input.blood`: Help input owns `j`/Down, `k`/Up, PageUp/PageDown,
    Home/End/`G` scrolling via clamped helpers; reset scroll on open/close; clamp
    on `Event.Resize`; `?`/Esc close and `q` quit unchanged; background keys
    remain isolated.
  - `ui/app.blood`: `draw_search` uses width-aware active/idle hints containing
    fields + `is:domain:window:group:`; Flat invalid/no-match empty states show
    shared `search_syntax_hint`; `draw_footer` uses central `KeyHint` arrays,
    fixes Search Enter label to `open`, adds Resource `b filter`, adds Native
    `v visual`, `x p s m w act`, `n/b sort/filter`, and preserves existing
    capability-gated dynamic keys; `draw_help` rewritten around `HelpLayout`:
    fixed title/divider, scrollable viewport slice, always-visible internal
    legend (`j/k scroll · PgUp/PgDn page · ?/Esc close · q quit` at ≥50 content
    cols; shorter tiers at narrow widths), and Phase 2 compact fallback
    (`Shortcuts clipped`/`Esc / ? close`, or `Help`/`Esc/?` when too narrow)
    for tiny heights/widths. Only visible help rows draw; descriptions were
    made concise (<=39 chars except the preserved full sort/visual lines;
    Resource key column 12) so 60-column content fits without mid-word clipping.
  - `ui/domain_tree_view.blood` / `ui/native_groups_view.blood`: invalid-filter
    and no-match empty states share `search_syntax_hint()`; Native query hint is
    concise `Try group:title · is:grouped; Esc clears.` alongside shared syntax.
  - `README.md`: corrected `/` Enter wording, documented Resource `b`, Native
    active-selection/sort/filter keys and mode-specific scrollable Help.
  - `docs/TESTING.md`: listed `tui_help_search_consistency_pty_smoke.py`.
  - `BUGS.md`: unchanged — selected findings are UX/copy/discoverability, not
    tracked correctness defects; BUG-082 remains fixed.
- **Regression tests added/updated:**
  - New `tests/unit/help_content_tests.blood` (5 tests): mode help-row coverage
    and absence of wrong-mode Resource keys; centralized footer/search copy;
    Help scrolling, boundaries, page step, resize clamp and compact fallback;
    mode-specific Help rendering including Resource/Tree/Native and 44/20-width
    responsive fallbacks; search hints across Flat/Tree/Native empty states and
    Enter copy/activation behavior in all three tab modes.
  - Updated existing tests intentionally for scrollable Help and shared syntax
    hints: `tests/unit/app_tests.blood` (Help scrolling/legend),
    `tests/unit/navigation_tests.blood` and `tests/unit/search_tests.blood`
    (Help scroll consumes j/G/PageDown/Home without background selection;
    updated empty-state hint), while preserving existing behavior assertions.
  - New `tests/integration/tui_help_search_consistency_pty_smoke.py`: real built
    TUI at 100×24, 150×30, 60×20, 44×12, 80×4 and 20×5 covering page/Home/End
    scrolling, internal legend/close hints, Resource/Tree/Native mode help and
    footer keys, resize while Help is open, shared search hints/empty states,
    Search Enter `open` copy and activation/filter retention.
- **Verification results:** `blood check` passed; `blood lint` 0 findings;
  `blood build` succeeded; `blood test --skip-tag bench` 397 passed (335
  executed +62 cached); full `blood test` 429 passed (367 executed +62 cached;
  0 failed/skipped/refused); all 9 mock/bridge PTY suites passed (including the
  new Phase 3 suite and Phase 2 short-terminal modal suite).
  `performance_baseline.py` before Phase 3: startup 12.6–12.9 ms, input-to-render
  avg 2.20–2.19 ms/p95 2.90–3.29 ms; after Phase 3 across 5 runs: startup
  11.2–13.1 ms, avg 2.09–2.87 ms (median ~2.20), p95 2.62–3.18 ms, idle CPU
  0.00%, RSS 5.00–5.05 MB — overlapping shared-host ranges, no consistent
  regression observed. No new heap allocations or full-list scans were added;
  footer/help arrays are bounded static metadata and Help renders only its
  visible slice.
- **Limitations:** Help descriptions do not dynamically wrap; they are written
  to fit 60+ column content and truncate with ellipsis below that (keys, scroll
  and internal close legend remain visible; wider terminals show full text).
  Scroll position is transient/reset on close and not persisted. Help panel
  height caps remain 40/30/38 rows (Flat/Tree/Native; Resource 40). At 20×5
  content cannot fit mode titles, so compact Help shows `Help`/`Esc/?`; at 0–2
  rows behavior remains the Phase 2 border-only safe fallback. `b` remains
  absent from Flat/Tree/Visual footers and multi-browser persistent filter/
  window identity remains F07/Phase 5; footer width clipping remained F05/Phase 4
  (subsequently addressed in Phase 4, §10.3). Real-browser PTY suites were not
  re-run (mock + deterministic bridge PTY only); no browser semantics changed.

### M19 Phase 4 implementation result — F05/F06/F08 (IMPLEMENTED)

**Status:** Phase 4 implemented and verified for M19-F05, M19-F06 and M19-F08
only. At Phase 4 completion M19 was still in progress (M19-F07/F09/F11 and
Phases 5–7 remained open; subsequently completed in Phases 5–7). No protocol/
adapter/keybinding semantics, operation dispatch, selection
lifecycle or Flat/Domain Tree/Native Groups separation changed. `BUGS.md` is
unchanged (F05/F06/F08 are UX/layout/discoverability findings, not new tracked
correctness defects; BUG-082 remains fixed).

- **Original problems (Phase 1 evidence preserved above):**
  - **F05:** every `key_hint()` was independently compressed into mid-label
    ellipsis fragments at common widths (80×24 `j/k m…/ sea…Enter o…`, 44×12
    nearly every key cut to 1–3 characters; Resource/Native footers likewise).
  - **F06:** fixed thresholds hid summary/window/selection/filter context;
    60/44 summary fields ran together/truncated; columns dropped arbitrarily;
    status disappeared below 8 rows (7 rows on Flat/Tree/Native, 5 rows on
    Resource); header at 20×4 became `◆ BLOODYTMOCK DA`; 20×5/24×5 had no
    footer/status and clipped row/window labels; summary/browser-filter/SEL
    thresholds were scattered across files.
  - **F08:** Domain Tree collapsed marked group at 80×24 had no mark indicator
    after status overwrite and summary had no `SEL` below width 100; Native
    Groups browser/window/group rows lacked marked/visual descendant counts;
    filtered-out selections had no hidden-selection cue; browser-filter changes
    did not preserve/restore cursor memory; explicit navigation/filter commit
    still needed to remain predictable.
- **Root causes:** one-line footer rendered all hint widgets with `clip: true`
  and allowed per-child shrink instead of dropping whole low-priority hints;
  layout/height thresholds were duplicated between draw and
  `tab_list_body_rows()` with status gated behind height 8/6; summary/header
  composition was fixed-field and let flex columns squeeze; selection state was
  derived only for visible leaf rows and cached group rows had no descendant
  counts; `filter_return_id`/`return_key` memory was only enabled for text
  queries, not browser-instance filtering.
- **Correction (exact implementation):**
  - **New `ui/responsive.blood`:** shared `WidthTier` (`Wide` ≥100,
    `Standard` 60–99, `Compact` 40–59, `Tiny` <40); cell-width helper for the
    UI's static/single-cell strings; `FooterCursor` whole-hint packing (hints
    placed only when full key+label fits, 1-cell gaps, whole-hint drop) with
    `FooterCursor`/`footer_place_hint`/`footer_place_text`; tiered
    `link_badge_text` (full `LINK connected/disconnected/1/2 connected` at
    Wide/Standard; compact `LINK online/offline` or `LINK 1/2` at Compact;
    `LINK on/off` at Tiny); active multi-browser
    `browser_filter_badge_text`; `selection_summary_text` (`SEL N` plus
    `(H hidden)` when space/no compact fallback); `selection_marker_text`
    (`●M` independent marks, `◉V` visual range) and marker cell widths.
  - **`core/state.blood`:**
    - New `HeightTier` (`Full` ≥11, `Compact` 6–10, `Minimal` 3–5, `TooSmall`
      0–2), `ListLayout`/`list_layout()` and `ResourceLayout`/
      `resource_layout()`; `tab_list_body_rows()` delegates to the same
      `list_layout()` used by `draw()` so page navigation matches rendered
      body rows.
    - Tab list: Full shows header/search/summary/table/body/status/footer;
      Compact 6–10 folds summary into header and keeps
      header/search/table/body/status/footer; Minimal 3–5 keeps
      header/search(if ≥4)/table(if ≥5)/body/status and hides footer; TooSmall
      0–2 preserves the Phase 2 modal-safe body/status-only fallback. Status is
      preserved whenever feedback exists at every height ≥1 row (including
      pending/error feedback), rather than hidden below 8 rows.
    - Resource: header ≥3, footer ≥4, dashboard body, and status preserved at
      every height ≥1 row instead of only ≥6.
    - Added `filters_active()` (text query and/or browser filter);
      `filter_return_id` memory and restore now cover browser-instance filters
      as well as text queries, and `restore_filter_cursor()` waits until both
      are clear before consuming the remembered stable ID; explicit
      navigation/Enter commit behavior is unchanged.
    - Added `TabRow.visible` presentation flag (synced only when filters and
      selection are both active) plus `selection_hidden_count()` support;
      `columns_for()` now deliberately hides `Idx` below 28 cols and `Status`
      below 36 cols while keeping cursor/mark/title readable; window-header
      `ACTIVE` text is omitted below 24 cols (selected bar still indicates the
      active window).
  - **`core/selection.blood`, `core/domain_tree.blood`,
    `core/native_groups_view.blood`:**
    - Added `selection_hidden_count()` (union of hidden marked + visual IDs
      under active filters; O(selection), no per-tab scan).
    - Added cached `marked_tabs` on `DomainGroup` and cached
      `marked_tabs`/`visual_tabs` on Native Groups browser/window/group rows.
      Counts are refreshed from authoritative selection lists once per
      selection change/cache rebuild (via
      `refresh_selection_visibility_counts()` / cache-specific helpers), not
      recomputed per row/frame; skipped when caches are dirty or selection is
      unchanged. `sync_visible_row_flags_if_needed()` avoids touching row flags
      during ordinary no-selection traversal/rendering.
    - Domain Tree/Native Groups filter-return selection memory now uses
      `filters_active()` so browser filter changes preserve/restore selected
      node identity as text queries do.
  - **`ui/key_reference.blood`:** footer `KeyHint` arrays reordered by
    descending priority and whole-hint packed; added mode/overlay arrays
    (Search/Flat/filtered/Visual/Domain Tree clear+filtered/Native
    primary+secondary/Resource/Help/Move/Confirm/Native overlays); added
    wider search-hint tiers (`is:domain:window:group:` at 40–47 cols,
    `Type filter` below 40, `Search tabs` below 44; active/ idle hints no longer
    clip) and Search footer priority `Enter open`, `Esc clear`, `type filter`,
    `↑/↓ move`, `^C quit`.
  - **`ui/app.blood`:**
    - `draw_header()` priority-fitted badges: brand, mode/visual, compact
      connection/selection/filter state (connection+`SEL` when summary hidden
      or width <40), multi-browser badge, adapter badge, tagline; whole badges
      are dropped from lowest priority rather than clipped; `Tiny` (<32 cols)
      omits the brand to keep `LINK on/off` + selection state readable; at
      <24 cols `BLOODYTABS` brand form is used when room. Active multi-browser
      filter is shown in the header when width <110 or summary is hidden.
    - `draw_summary()` adaptive width-aware fields: Wide/Standard keep
      `TABS`, `SEL` (with hidden suffix), `LINK`, `SORT`, active/multi
      `BROWSER` (wide), `windows` and `SOURCE` in priority order; Compact
      (40–59) uses `12 tabs  LINK online/offline  SEL ...  SORT ...` whole
      fields; Tiny uses value-only `TABS` + `SEL` (link lives in header) with
      no field squeeze/overlap; tagline reserved at ≥140 cols.
    - `draw_footer()` packs whole `KeyHint`s with `FooterCursor`; if even the
      first hint does not fit, draws a mode-appropriate fallback (`? help`,
      `Esc clear`, `Esc cancel`, `Esc close`) rather than clipping; dynamic
      capability-gated Native hints are placed only when all higher-priority
      hints fit; visual prefix `VISUAL` is used at ≥40 cols.
    - `draw_search()` width-tiered placeholder/syntax hints; filtered bar shows
      `Esc restore(s)` / `Esc clear` / `/ edit` hints when hidden cursor memory
      exists; idle multi-browser list is gated to ≥84 cols (full non-clipping
      browser list remains F07/Phase 5).
    - `draw_status()` shows pending count from width 44; empty states append
      `SEL N (H hidden) kept · Esc clears filter` when filtered-out marked tabs
      exist; `draw()` uses shared `list_layout`/`resource_layout` and single
      render path for Flat/Domain Tree/Native/Resource.
  - **`ui/resource_view.blood`:** responsive title (`RESOURCE MONITOR` ≥60,
    `RESOURCE` 32–59, `RES` <32; browser name ≥40/code 28–39), compact
    `CPU/MEM` metrics, `PROC` summary, shorter process header/empty messages,
    compact process rows at <60 cols (selected marker/PID/type/memory/CPU
    without mid-column clipping), and compact notes (`Per-tab CPU/mem: N/A`,
    `Totals: process RSS/CPU · ~ estimated`) at <60; existing honest
    LIVE/STALE/WAITING/UNSUPPORTED/DISCONNECTED/N/A semantics unchanged.
  - **`ui/domain_tree_view.blood` / `ui/native_groups_view.blood`:** fixed
    header collapse to `TREE`/`GROUPS` at <40 with right-cut label; group/
    browser/window rows render a fixed marker cell when any selection exists
    (`●N` marks, `◉N` visual; combined `●M ◉V` when both fit) including
    collapsed groups and hidden descendants; Native compact indentation
    gutter (3 cells) below 40 cols; normal no-selection rendering takes the
    original widget path. Leaf cursor (`▸`) remains distinct from independent
    marks (`●`) and visual range (`◉` aggregate; leaf glyph distinction remains
    F11/Phase 7).
  - **`core/browsers.blood`:** browser-filter status copy is `Browser filter:
    <name>` when connected and ` (offline)` when disconnected (removed
    redundant `(connected)` text that clipped at 44 cols); cycling/filtering
    semantics unchanged.
- **Responsive tier contract (documented operational priorities):**
  - **Width tiers:** `Wide` ≥100 cols: full header/summary fields
    (`TABS`, `SEL`, `LINK`, `SORT`, active/multi `BROWSER`, `windows`,
    `SOURCE`; tagline reserved ≥140). `Standard` 60–99: same priority fields
    as fit, full `LINK connected/disconnected`, header carries active
    multi-browser filter when <110. `Compact` 40–59: value-only `TABS`,
    `LINK online/offline` (or `LINK connected` in header when 40–59 and
    summary hidden), `SEL` with hidden suffix when it fits, `SORT` when it
    fits; header carries link/selection state when summary hidden; table keeps
    `Idx`/`Title`/`Status` and available CPU/memory columns; footer shows only
    whole priority hints. `Tiny` <40: header prioritizes compact `LINK on/off`
    + `SEL`/mode, omits brand below 32; summary is value-only `TABS`+`SEL`
    (link in header); `Idx`/`Status` hidden; Domain/Native headers shorten to
    `TREE`/`GROUPS`; Native indent gutter shrinks to 3 cells; footer packs only
    whole hints and falls back to `? help`.
  - **Height tiers:** `Full` ≥11 rows: header/search/summary/table/body/
    status/footer. `Compact` 6–10: header/search/table/body/status/footer;
    summary state (`LINK`, `SEL`, mode/filter) folds into header. `Minimal`
    3–5: header/(search at ≥4)/(table header at ≥5)/body/status (if message),
    no footer; connection/selection stay in header; status/pending/error text
    remains visible. `TooSmall` 0–2: no text composition except status
    message (if present) and body/modal border fallback; Phase 2 modal target
    visibility/confirmation gating remains unchanged. Resource uses header ≥3,
    footer ≥4, status at any row ≥1, and compact title/metrics/body slices.
  - **Minimum-size contract:** target stable compact layout is **20×5** and
    larger; 20×24/20×5 show `LINK on`, `Title`/`WINDOW 1`, whole footer hints
    (`j/k move` at 20 cols; `? help` fallback at 10 cols) without overlapping
    columns; widths <20 and 0–2 rows are best-effort/tiny fallback (Help
    remains recoverable via Phase 2 compact legend and `?`/Esc; modal safety
    unchanged). Wide/normal layouts remain unchanged except intentional
    priority order/footer packing.
- **Selection identity/visibility behavior preserved/improved:**
  - Current cursor (`▸` + selected row), independent Space marks (`●` amber),
    visual range (`◉` aggregate/danger), and hidden filtered identities remain
    separate concepts; visual and mark state are never merged except existing
    explicit `v keep` behavior.
  - Stable composite browser-scoped refs (`browser|tab`) and all lifecycle
    reconciliation (sort/filter/replacement/closure/prune/retry) are
    unchanged; hidden selections remain effective and are now visibly counted
    and not silently discarded.
  - Text-query and browser-instance filters now share `filter_return_id`/
    `return_key` restoration; an explicit navigation/commit still clears the
    remembered cursor; filtered-out marked/visual IDs are reported by
    `SEL N (H hidden)` (summary/header/filtered empty-state note) and group
    markers; actions still use existing stable target selection rules.
- **Tests added/updated:** new `tests/unit/responsive_layout_selection_tests.blood`
  (8 tests): deterministic width/height tier + footer-cursor + marker helpers;
  footer whole-hint priority/fallback across 150/100/80/60/44/20/10 cols and
  Search/Visual/Move/Confirm states; mode-specific applicable-only footers
  (Resource/Tree/Native capability gating + compact widths); responsive
  header/summary/columns/status/disconnected/pending/short-height updates and
  bidirectional resize; Resource compact title/metrics/process/footer and
  disconnected/3-row/short tests; selection identity across sort/filter/hidden
  mark/empty-state/browser-filter/duplicate raw IDs/hidden cursor activation;
  Domain Tree collapsed/filtered markers and Native collapsed/visual+mark
  counts; replacement/closure reconciliation and resize while selection active.
  New `tests/integration/tui_responsive_layout_selection_pty_smoke.py` covers
  150×30, 100×24, 80×24, 60×20, 44×12, 20×24, 20×5 and very short
  80×7/5/4/3 plus live resize in both directions across Flat, Domain Tree,
  Native Groups, Resource Monitor, Search and Visual states (no arbitrary
  sleeps; uses wait_for/wait_until). `tests/unit/help_content_tests.blood`
  updated only for refactored centralized Native footer metadata names
  (`native_primary_footer_hints`/`native_secondary_footer_hints`);
  `tests/unit/native_groups_view_tests.blood` received two local-key binding
  fixes so the existing borrow check remains clean after the native view cache
  was recompiled (no behavioral change). `README.md` documents the terminal
  layout tiers/minimum and `docs/TESTING.md` lists the new unit/PTY suites.
- **Verification results:** `blood check` passed; `blood lint` 0 findings;
  `blood build` succeeded; `blood test --skip-tag bench` 405 passed (342
  executed +63 cached; 0 failed/skipped/refused); full `blood test` 437 passed
  (374 executed +63 cached; 0 failed/skipped/refused); all 10 mock/bridge PTY
  suites passed (including new Phase 4 suite); `release_tooling_smoke.py`
  passed; `git diff --check` passed.
  `performance_baseline.py` pre-Phase-4: startup 11.3–12.8 ms, idle CPU 0.00%,
  idle RSS 5.01–5.03 MB, input-to-render avg 2.04–2.18 ms/p95 2.61–3.14 ms.
  Post-Phase-4 runs: startup 12.3–19.9 ms (host load average ~1.6–2.0),
  idle CPU 0.00%, idle RSS 5.03–5.09 MB, input-to-render avg 2.01–2.16
  ms/p95 2.21–2.88 ms — input/render matched or improved; startup/rss host
  variance only. Release benchmarks were rerun (`navigation latency`,
  `window sections rendering`, `search and sorting latency`, `domain tree
  construction updates`, `native groups view construction navigation search
  updates and rendering`, `performance audit selection visual lifecycle and
  membership rendering`, 5k/10k shapes) and interleaved baseline/current runs
  on the same loaded host showed overlapping ranges with no consistent
  path-specific regression after skipping selection-flag loops/marker widgets
  when no selection/filter is active; benchmark noise was substantial (e.g.
  load average ~1.7–2.0, identical paths varied by >2× across runs). Selection
  counts are cached per selection change/cache build, not scanned per row; no
  new full-list scans or per-frame allocations were added to no-selection
  render/navigation paths. `move picker`/modal behavior remained Phase 2 safe.
- **Limitations:** widths below 20 cols and 0–2 rows remain best-effort/tiny
  fallback (10-col footer shows `? help`; body titles still truncate); Very
  short non-modal 3–5 row views intentionally omit footer/table columns but
  keep status/mode/connection/selection header state; body titles may
  ellipsize by design. Text `browser_filter` status only shows active filter;
  persistent multi-browser/filter/window header identity, non-clipping browser
  list, `b` footer advertisement in remaining modes and browser-qualified
  window headers remain F07/Phase 5. Domain/Native hierarchy connectors,
  group-header styling and default collapse remain F09/Phase 6. Leaf
  mark-vs-visual glyph/theme/mouse/legend work remains F11/Phase 7. PI-01..PI-11
  were not folded into Phase 4 unless covered by reproduced Phase 4 tests;
  `BUGS.md` unchanged. Real-browser PTY suites were not rerun (mock +
  deterministic bridge PTY only); no browser semantics changed.

### M19 Phase 5 implementation result — F07/PI-09 (IMPLEMENTED)

**Status:** Phase 5 implemented and verified for M19-F07 and PI-09 only. M19
overall remains incomplete; M19-F09/F11 and Phases 6–7 remain open/proposed.
No protocol, adapter, keybinding semantics, operation dispatch, selection
lifecycle, filter cycling order, physical tab ordering, stable tab IDs,
duplicate-ID scoping or view separation changed. `BUGS.md` is unchanged
(F07/PI-09 are presentation/discoverability/test-coverage findings, not a new
tracked correctness defect; BUG-082 remains fixed).

- **Original problems (Phase 1 evidence preserved above):**
  - **F07:** with 2+ browsers the active browser filter could disappear once
    the transient status was replaced: `BROWSER` summary shown only at width
    ≥110, no indicator at narrow widths/short heights/Resource view; no hidden
    other-browser tab count; `b` absent from Flat/filtered/Tree/Visual footers;
    idle browser list only at ≥84 columns with `cut: .Right` clipping long
    names and no badge/filter marker; window headers, move picker source/target
    labels and same-window skip status showed unqualified `WINDOW <short>` even
    when raw window IDs collided across browser instances; row/group/tab badge
    labels were rebuilt per frame.
  - **PI-09:** no dedicated deterministic multi-browser bridge PTY fixture
    existed for badges/filter/roster/window collision/move picker/narrow widths.
- **Root causes:** browser/filter/window identity display was computed ad hoc
  in draw paths from raw names/short IDs, with thresholds scattered between
  header/summary/search; browser roster rendering was a single clipped line;
  window/move labels were built once from short IDs without browser context;
  no cached presentation state tied to browser metadata/filter/tab counts.
- **Correction (exact implementation):**
  - **`core/browsers.blood`:** added cached `BrowserInstance` presentation
    fields `badge_code`, `badge_tag`, `safe_name`, `identity_label`, `tab_count`;
    `refresh_browser_identity()` computes tiered badge/identity labels and
    sanitizes browser metadata; `refresh_browser_filter_and_roster()` computes
    cached full/compact/tiny filter labels (`BROWSER Chromium Profile A (on) ·
    2 hidden`, `B:chr1 2 hidden`, `B:chr1+2`; offline `(off)`/`off`/`!`;
    all-state `BROWSER all`/`B:all`/`B:all`), cached roster variants
    (`BROWSERS Chromium Profile A [chr1] ● (filter) · Firefox B [ffx2] ●`,
    badge-only compact `BROWSERS [chr1]● (filter) · [ffx2]●`, tiny badge form
    `▸chr1● ffx2●`) and cached `browser_count_label` (`n/m BROWSERS`);
    `refresh_browser_presentation()` composes both; helpers
    `browser_prefixed_label()`, `browser_badge_tag()`, `browser_safe_name()`
    and `browser_filter_hidden_tab_count()` avoid per-frame formatting.
    `browser_ensure()` and `cycle_browser_filter()` refresh presentation;
    badge numbering/order, filter cycling and status text semantics unchanged.
  - **`core/state.blood` / `core/events.blood`:** added
    `TabRow.display_title` (cached multi-browser `[badge] title`) and
    `row_display_title()`; `TabRow`/window labels use cached browser identity;
    added `window_display_label()` (`WINDOW <badge>:<short>` when multiple
    browsers exist, unchanged `WINDOW <short>` for single browser) used by
    `rebuild_window_view()`; added `AppState.browser_filter_full/compact/tiny`,
    `browser_list_full/compact/badges`, `browser_count_label` and
    `move_source_context`; `refresh_rows()` maintains per-browser cached
    `tab_count`, refreshes identity before row build and filter/roster after
    counts; `refresh_row_only()`/`refresh_row_fields()` keep cached display
    titles and counts current; connect/disconnect/retire/reconnect refresh
    cached presentation from existing lifecycle events (same retirement/grace
    semantics as before).
  - **`core/move.blood`:** `build_move_targets_for()` labels destinations via
    `window_display_label()`; `open_move_overlay_for_ids()` and
    `refresh_move_targets()` cache qualified `FROM WINDOW ...` source context;
    same-window skip status becomes `Move skipped: tab is already in WINDOW
    chr1:1` in multi-browser mode; single-browser labels/status unchanged.
  - **`core/domain_tree.blood` / `core/native_groups_view.blood`:** added cached
    `DomainGroup.display_label` and `NativeGroupView.display_label`, cached
    Native browser identity via `browser_identity_label()`, Native window
    labels via `window_display_label()`; Domain Tree/Native UI consume cached
    group/tab/window labels instead of interpolating badges per frame.
  - **`ui/app.blood`:** `draw_header()` rewritten with badge-padding-aware
    priority packing and tier fallback; persistent multi-browser filter/all
    indicator at every supported width and height, including Resource view,
    preferring full name → compact badge → tiny `B:` form, reserving link space
    on short/compact heights and dropping decorative brand only if needed for
    the indicator; `draw_summary()` adaptively shows the cached filter label at
    wide widths with full/compact/tiny fallback and prioritizes it over sort/
    selection when space is tight; `draw_search()` renders the cached roster
    only when a complete full/compact/badge variant fits (never clipped),
    shares the row with shortened multi-browser idle hints and uses fixed-width
    roster text; `draw_tab_row()` and move overlay use cached row/source labels.
  - **`ui/key_reference.blood`:** added `b filter` hints to Flat, filtered,
    Visual and Domain Tree clear/filtered footers (Native already exposes
    `n/b sort/filter`, Resource `b filter`; Help rows already describe `b`);
    added shorter multi-browser idle-search hint tiers while preserving
    single-browser search copy; Native/Resource/help metadata otherwise intact.
  - **`ui/responsive.blood`:** `browser_filter_badge_text()` now returns cached
    full/compact/tiny labels by `WidthTier`; tiny multi-browser link badge
    uses `L:<n>/<m>` for tight header packing; existing width/height tiers and
    footer packing preserved.
  - **`ui/domain_tree_view.blood` / `ui/native_groups_view.blood` /
    `ui/resource_view.blood`:** consume cached group/row/browser labels
    (`display_label`, `row_display_title`, `browser_safe_name`).
- **Presentation contracts (display-only; no semantic changes):**
  - Browser badges stay family code + 1-based instance order in multi-browser
    mode (`chr1`, `chr2`, `ffx3`, …), refreshed from existing connection/
    retirement events; single-browser labels stay unchanged (`WINDOW 1`, plain
    browser name, no filter/roster indicator).
  - Filter labels expose active state and hidden tab count at all supported
    widths: wide/standard `BROWSER <name> (on|off) · <N> hidden`, compact
    `B:<code> [off] [<N> hidden]`, tiny `B:<code>[!][+<N>]`; all-state labels
    `BROWSER all`/`B:all`/`B:all`. Hidden count is other-browser tabs hidden
    by the active browser filter, derived from cached tab counts.
  - Browser roster entries show badge, connection status (`●`/`○`) and active
    filter marker (`(filter)`; tiny `▸` prefix); variants are selected only if
    the whole variant fits, otherwise the compact/badge fallback or omission
    prevents clipping.
  - Window/move/skip identity is `WINDOW <badge>:<short>` only when multiple
    browsers exist; single-browser labels/status remain legacy-compatible with
    existing assertions.
- **Tests added/updated:**
  - New `tests/unit/multi_browser_identity_tests.blood` (5 deterministic
    tests): same raw window IDs/duplicate raw tab IDs/same family/multiple
    families/long and hazard-sanitized labels; cached badge/identity/roster/
    window-label assertions; disconnect/retire/reconnect reindexing/single-
    browser legacy compatibility; filter cycling/order/hidden counts/offline
    labels and responsive rendering at 150/140/110/100/80/60/44/20 cols ×
    30/24/20/12/7/5 rows; roster long-name non-clipping/fallback/marker/omission;
    Domain Tree/Native Groups cached hierarchy + move targets/source/skip
    qualification + single-browser return; marks/selection restoration/visual/
    filtered/Tree/Native/Resource footers/overlays at narrow widths.
  - Updated existing `tests/unit/responsive_layout_selection_tests.blood`
    (Tree footer now asserts `b filter`) and `tests/unit/help_content_tests.blood`
    (central footer arrays assert `b filter`; short multi-browser search hint
    tiers covered).
  - New dedicated deterministic `tests/integration/tui_multi_browser_identity_pty_smoke.py`:
    built `--multi` TUI with two fake bridge clients and colliding raw tab/
    window IDs; verifies 150×30/110×24/100×24/80×24/60×20/44×12/20×5
    plus 80×7 resize transitions, full/compact/tiny filter+roster fallbacks,
    no roster/header clipping, `b` footer hints, marks/selection restore,
    offline/reconnect/retire/reconnect and qualified Tree/Native/Resource/
    move-picker/source context; uses wait loops (no arbitrary sleeps for sync).
  - Existing deterministic multi-browser, move-picker, native-groups, domain-
    tree, responsive-layout, navigation, help/search, window-sections,
    short-terminal, browser-lifecycle and worker smoke suites rerun.
- **Verification results:** `blood check` passed; `blood lint` 0 findings;
  `blood build` succeeded; `blood test --skip-tag bench` 411 passed (348
  executed +63 cached; 0 failed/skipped/refused); full `blood test` 443 passed
  (380 executed +63 cached; 0 failed/skipped/refused); `release_tooling_smoke.py`
  and `git diff --check` passed. All existing mock/bridge PTY suites (10 TUI
  mock/bridge + `multi_browser_worker_smoke.py` + `browser_lifecycle_smoke.py`)
  and the new Phase 5 PTY suite passed. `performance_baseline.py` post-Phase-5
  runs: startup 11.3–12.6 ms, idle CPU 0.00%, idle RSS 5.05–5.10 MB,
  input-to-render avg 2.62–2.94 ms/p95 3.03–3.70 ms (host load average
  ~2.8–3.2; shared-host variance, no consistent regression conclusion drawn
  from this window). Release benchmarks were rerun: multi-browser 5k snapshot
  3.54–4.56 ms, filter 0.76–1.37 ms, search 1.15–2.08 ms, tree 2.72–5.23 ms
  (host variance; interleaved pre/post range overlap), move-picker 5000-tab
  open 0–18 µs / switch+render 250–428 µs, native-groups-view render ~208–295
  µs, Domain Tree render ~168–388 µs, navigation keypress+render ~218–250 µs;
  no path showed a consistent material regression beyond shared-host noise.
- **Limitations:** button/badge one-cell padding constrains very narrow header
  packing: at 20 columns with an active hidden-count filter the tiny filter
  indicator is prioritized and the connection badge may be dropped (single-
  browser `LINK` stays unchanged; status/header offline markers remain clear
  when applicable). Tiny roster variants (`▸chr1● ffx2●`) have no inline
  legend; full/compact variants spell `(filter)`/`●`/`○`. At unsupported widths
  below 20 columns the roster may be omitted rather than clipped; wide/narrow
  visual hierarchy/connectors remain Phase 6 (F09/PI-07), accessibility/
  theme/legend/mouse/sort remain Phase 7 (F11/PI-05/06/10). Real-browser PTY
  suites were not rerun (deterministic mock/bridge PTY only); no protocol/
  adapter semantics changed.

### M19 Phase 6 implementation result — F09 visual hierarchy / PI-07 evaluation (IMPLEMENTED)

**Status:** Phase 6 implemented and verified for M19-F09 hierarchy clarity and
visual polish. PI-07 default-collapse behavior was evaluated and the existing
expanded default is deliberately preserved as maintainer-decision-gated (no
new default, setting or persistence introduced). At Phase 6 completion
M19-F11 and Phase 7 remained open (subsequently completed in Phase 7; M19
overall is complete), while M18 release blockers are unchanged. No protocol,
adapter, keybinding semantics, ownership, filtering,
selection/visual/mark lifecycle, fold semantics or operation behavior changed.
`BUGS.md` is unchanged (F09 is a visual polish/consistency finding, not a new
tracked correctness defect; BUG-082 remains fixed).

- **Investigation findings (reproduced in current source + PTY at 140×30,
  100×24, 60×20, 44×12, 20×5):**
  1. **Unambiguous double-arrow rows:** selected Tree group and Native
     browser/window/group rows showed `▸ ▾` (expanded) or `▸ ▸` (collapsed),
     because selection cursor and collapse triangle were adjacent identical
     arrow glyphs. This read as two controls and was ambiguous without color.
  2. **Native depth not actually visible:** `ng_indent()` spaces were rendered
     inside a fixed 6-cell gutter before the fold arrow; depth 1 Window and
     depth 2 Group rows therefore placed the fold arrow and labels at the same
     column, and ungrouped depth-2 vs grouped depth-3 tabs had no visual depth
     difference. The browser/window/group hierarchy was structural in state
     only, not clearly rendered.
  3. **No connectors or parent/child treatment:** Tree/Native parent rows used
     the same foreground/weight as children unless selected (only Browser was
     accent); Tree leaves had ad-hoc fixed spaces instead of branch guides;
     marking a group shifted its label right by the conditional marker cell.
  4. **Descendant markers caused layout shift:** parent mark/visual marker
     cells were rendered only when selection existed on the left of labels;
     entering marks/visual mode moved labels right and could erase visible
     indentation at narrow widths.
  5. **Redundant metadata:** Native browser/window counts printed
     `0 groups · N tabs` on every ancestor when no groups existed; at 60
     columns group counts (`>=62`) and member status (`>=68`) dropped despite
     sufficient room after actual compact indentation.
  6. **Other preserved behaviors were correct:** selection/fold keys moved
     cursor predictably (h collapses/moves parent, l expands/moves first child,
     Enter toggles fold), collapsed hidden marks/visual counts were preserved
     in cache, multi-browser badges/window labels were cached and qualified,
     filters restored stable selected keys, and narrow layouts stayed
     lint-clean. No changes were needed to navigation or filter semantics.
- **Default-collapse evaluation (PI-07):**
  - **Option A — preserve fully expanded default (selected):** keeps every
    tab visible immediately, matches existing tests/docs and filter/mark
    semantics, has zero navigation/discovery surprise and zero persistence or
    performance cost. Large hierarchies remain navigable via viewport scroll,
    page movement and explicit `h/l/Enter` folds.
  - **Option B — default-collapse selected levels (e.g. windows/groups):**
    reduces initial rows but hides tabs/marks at first paint, adds an expansion
    step to routine navigation, complicates hidden-descendant expectations
    and could make filtered results look empty; no user evidence establishes
    a clearly superior default.
  - **Option C — size/terminal-adaptive default collapse:** helps very large
    hierarchies on small terminals but makes initial state depend on transient
    terminal size, can move selection/visibility on resize, and interacts
    unpredictably with filtering and restored selection keys; rejected without
    maintainer/product decision.
  - **Option D — explicit user preference/persisted default collapse:** needs
    configuration/persistence (M21 scope); not implemented in Phase 6.
  - **Decision:** preserve current all-expanded default. PI-07 remains open and
    maintainer-decision-gated for any future default policy/persistence; no
    hidden heuristic or new setting was introduced.
- **Exact implementation:**
  - **`core/domain_tree.blood` / `core/native_groups_view.blood`:**
    - `DomainTreeNode.branch: u8` and `NativeGroupsNode.branch: u8` propagate
      primitive connector bits cached during node construction/expand:
      bit0 = current node is last child; Native bit1/bit2 mark continuing
      ancestor guides for depth 2/3 (Window/Group siblings). Collapse/expand
      and `rebuild_native_groups_nodes_only` preserve/recompute bits with no
      per-frame tree scans and no strings stored per node.
    - Native counts now omit `0 groups ·` when a browser/window has no groups
      (`counts_text` is just `N tabs`); nodes with groups still show
      visible/total group counts plus tabs.
  - **`ui/responsive.blood`:**
    - `hierarchy_fold_glyph()` returns ASCII `-` expanded / `+` collapsed.
    - `hierarchy_prefix()` returns static string-literal connector prefixes from
      cached branch bits for depth 1–3, using `├`, `└`, `│` and spacing (2-cell
      units wide, 1-cell units compact); no per-row heap formatting.
  - **`ui/domain_tree_view.blood`:** group rows use bold labels, subtle
    raised background when unselected (selected keeps theme selection), ASCII
    `-`/`+` fold markers (accent/warn), and right-side fixed marker cell so
    marks/visual counts no longer shift hierarchy columns; leaf rows use real
    `├`/`└` branch connectors aligned under the group fold with fixed
    mark/pin cells. Existing responsive counts/meta/domain/status thresholds
    and cached labels remain.
  - **`ui/native_groups_view.blood`:** Browser/Window/Group rows use cached
    connector prefixes, actual per-depth indentation (Window/Group no longer
    share the same column), ASCII `-`/`+` fold markers distinct from the `▸`
    cursor, bold parent labels, subtle raised parent-row background, and
    right-side fixed descendant mark/visual cells so labels do not jump when
    marking. Tab rows use depth-aware `├`/`└`/`│` connectors; grouped depth-3
    and ungrouped depth-2 tabs are visually distinct. Removed now-unused
    fixed-gutter helpers. Group counts show from 56 columns (so 60-col layouts
    include visible/total counts); tab status shows from 60 columns (matching
    Domain Tree); domain column stays 92+.
  - **`ui/key_reference.blood` / behavior:** unchanged keybindings/help rows
    remain accurate (`h/l` fold, `Enter` toggle). Documentation/help notes
    describe `-`/`+` markers and connector hierarchy; no new shortcut.
- **Tests added:**
  - New `tests/unit/hierarchy_clarity_tests.blood` (4 deterministic tests):
    static prefix/fold helper matrix wide/compact; Domain Tree multi-domain/
    multi-tab/single-child connectors, right-side marks, collapse/expand cursor
    stability, filter-hidden marks/selection restore, long labels and empty
    state; Native Groups multi-browser/window/group/empty/single-child
    hierarchy, cached branch bits, connector rendering, omitted `0 groups`
    metadata, parent/child fold/cursor/mark/visual counts, collapse/expand,
    duplicate raw group/window isolation, filter/selection restore; responsive
    all-mode layout-lint matrix at 150×30, 100×24, 80×24, 60×20, 44×12, 20×24,
    20×5, 80×7, 80×5, 80×4, 80×3 and multi-browser label caching.
  - New dedicated `tests/integration/tui_hierarchy_clarity_pty_smoke.py` using
    two fake bridge clients with long browser/window/group/domain labels and
    duplicate raw window/group IDs; verifies Native/Tree connector rendering,
    no `▸ ▾`/`▸ ▸` rows, fold/cursor/mark/visual/collapse interactions,
    filter/restore selection, multi-browser badges/empty groups, Flat/
    Resource safety, terminal restoration, and all target responsive sizes
    (150×30, 100×24, 80×24, 60×20, 44×12, 20×24, 20×5, 80×7, 80×5, 80×4,
    80×3).
  - Existing multi-browser/move-picker/domain-tree/native-groups/responsive/
    help/navigation/window-section/short-terminal/worker/lifecycle suites and
    Phase 5 identity PTY suite rerun unchanged (all passed).
- **Verification results:** `blood check` passed; `blood lint` 0 findings;
  `blood build` succeeded; `blood test --skip-tag bench` **415 passed**;
  full `blood test` **447 passed**; new + existing PTY suites passed;
  `release_tooling_smoke.py` and `git diff --check` passed. Interleaved
  baseline/current release benchmarks on the same host showed Domain Tree
  render ~129–140 µs final vs ~134–163 µs baseline (~245 µs heavy-10k vs
  ~239–252 µs baseline), Native Groups render ~155–202 µs vs ~159–194 µs
  baseline, navigation/keypress ~167–205 µs vs ~194–246 µs baseline, and
  build/navigation/search/filter paths overlapping shared-host variance.
  Native fold (`native_groups_view` 5000 tabs/500 groups) measured ~28 µs
  current vs ~19.5 µs baseline after removing the per-window visible-group
  recount (cached `window.visible_groups`); the remaining ~8 µs is the branch-
  bit/hierarchy metadata arithmetic during full node rebuild on toggle,
  absolute <0.03 ms and not material to frame/render but recorded as a known
  microbenchmark cost rather than claimed as noise-free. `performance_baseline.py`
  ranges: startup ~12.0–12.8 ms pre vs 11.7–12.7 ms post; input-to-render
  avg ~2.35–2.80 ms pre vs 1.92–2.80 ms post (p95 ~2.17–3.70 ms),
  idle CPU 0.00%, RSS ~5.05–5.11 MB across runs under host load ~0.8–3.2 —
  overlapping/normal shared-host variance with no consistent regression.
- **Limitations:** leaf-level mark vs visual distinction still uses the same
  glyph with color weight (F11/Phase 7); `G/U/?` membership legend, `NO_COLOR`/
  ASCII/theme options and mouse support remain F11/Phase 7 or deferred M21
  decisions. Very narrow 20-col rows necessarily truncate long labels with
  ellipsis, but hierarchy markers, badges where present, and cursor/fold state
  remain visible. Empty Domain Tree disconnected-browser distinction remains
  PI-02 follow-up; PI-01/PI-03/PI-04/PI-05/PI-06/PI-08/PI-10/PI-11 remain open.
  Default-collapse policy/persistence remains PI-07 maintainer-decision-gated;
  no persistent settings were added. Real-browser PTY suites were not rerun
  (deterministic mock/bridge PTY only); `BUGS.md` unchanged; M18 release
  blockers remain preserved.

---

### M19 Phase 7 implementation result — accessibility/terminal compatibility, mouse capture and sort evaluation (IMPLEMENTED/EVALUATED)

**Status:** Phase 7 implemented and verified for the M19-F11 accessibility/
terminal-compatibility scope and PI-05/PI-06/PI-10 evaluations. **All planned
M19 phases 1–7 are complete; M19 overall is complete for its scoped objective.**
M18 release blockers are unchanged and remain independent. No protocol,
adapter, keybinding semantics, selection/visual/mark lifecycle, view semantics,
operation dispatch or physical browser ordering changed; no new dependency,
configuration file, persisted preference or mandatory mouse layer was added.
`BUGS.md` is unchanged (these are accessibility/compatibility polish and
decision evaluations, not new correctness defects; BUG-082 remains fixed).

- **Investigation findings (reproduced in current source/unit/PTY):**
  1. **Color-only leaf distinction:** Flat and Native Groups leaf rows drew the
     same `●` glyph for independent Space marks and visual-range membership,
     differing only by warn/danger color and bold. Parent/aggregate rows
     already used `●N`/`◉M`. On monochrome/colorblind output a leaf mark and
     an active visual range were not shape-distinguishable.
  2. **Missing legend:** Help described visual mode as “red dots” and did not
     explain amber marks, `●`/`◉`, cursor/fold separation or `G/U/?` Native
     membership markers; Native Groups rows showed `G/U/?` with no in-TUI
     legend at common widths.
  3. **NO_COLOR already works at the capability layer:** live PTY with
     `NO_COLOR=1` emitted **zero** color SGR sequences because
     `terminal.caps_from_env()` selects `ColorDepth.Mono` and the runtime maps
     `ui.tokens.Theme.Dark` to monochrome. The app previously did not test or
     document this, and the same `●` glyph still blurred mark vs visual even
     in mono.
  4. **Unused mouse capture was actually enabled:** contrary to the Phase 1
     source note, the runtime default is `RunConfig.mouse: true`; live PTY raw
     output contained `?1003h` (all-motion tracking) and `?1006h` even though
     only Flat tab rows attached `on_click(.SelectRow)` and no Tree/Native/
     Resource/overlay or scroll-wheel interaction exists. Capturing the pointer
     globally for one partial click target interferes with native terminal
     text selection and is misleading.
  5. **Width budgeting counted scalars, not cells:** `text_cells()` counted
     every Unicode scalar as one cell, undercounting East Asian wide CJK/emoji
     (two cells) and overcounting combining marks (zero width) in header/
     summary/search/filter budgets; Resource process rows padded by UTF-8 byte
     length. Existing tests had no real CJK/emoji/combining browser data or
     PTY coverage.
  6. **Theme/ASCII preferences:** `main.blood` still selects the fixed Dark
     theme (correctly monochrome under `NO_COLOR`); no app-level light/
     high-contrast theme or full ASCII label mode exists. Full ASCII label
     mode would touch UI glyphs plus core-generated status/cache labels and
     needs a preference/config foundation; selectable themes likewise belong
     to the configured daily-use polish scope.
  7. **Context-aware sorting (PI-10):** Domain Tree keeps deterministic
     category/key/browser group order with tabs inside each group following
     the shared visible/sort order; Native Groups keeps deterministic browser/
     window/group key order with tab children following visible/sort order;
     Flat/`n` cycles view-only `manual/name/domain/recent/oldest/pinned/active`
     and Resource has its own `m/c/t` process sort. No confirmed defect exists;
     per-view domain/group sorts would be new product semantics/labels/defaults
     rather than a bug fix.
- **Exact implementation:**
  - **`ui/responsive.blood`:**
    - Added `LeafMarker` (`None`/`Mark`/`Visual`) and
      `selection_leaf_marker()` returning blank/`●`/`◉`; visual range takes
      precedence when a leaf is both marked and visually selected (aggregate
      `●N`/`◉M` parent counts remain distinct and unchanged).
    - Rewrote `text_cells()` to use `ui.tokens.str_width_with(..., Unicode)`
      for non-ASCII input with an all-ASCII fast path, so East Asian wide
      labels count 2 cells, combining marks count 0 and ASCII stays cheap.
  - **`ui/app.blood`:** `draw_tab_row()` renders the distinct leaf marker
    shape (`●` mark, `◉` visual) with shape (not color alone) as the primary
    cue; Help compact title width uses `text_cells`. Existing Flat row
    `on_click(.SelectRow)` remains available for headless tests/future opt-in.
  - **`ui/native_groups_view.blood`:** Native leaf rows render `●` vs `◉`
    using the same helper; the wide (≥100 columns) Native header displays
    `G grouped · U ungrouped · ? unknown · h/l folds TUI only` (the ≥74-column
    tagline remains the fallback below 100).
  - **`ui/key_reference.blood`:** Flat/Tree/Native Help rows now explain
    `●`/`◉` marks/visual ranges, leaf/aggregate marks, cursor/pin/fold
    symbols and Native `G/U/?` membership (`Grouped / ungrouped / membership
    unknown`) in dedicated “Marks and legend” sections; visual descriptions
    no longer rely on “red dots”. Help remains scrollable/viewport-sliced
    static metadata; existing key rows and behavior are unchanged.
  - **`ui/resource_view.blood`:** process-type padding measures terminal cells
    instead of UTF-8 byte count.
  - **`main.blood`:** explicit `tui.RunConfig { title: "BloodyTabs",
    mouse: false }` with a keyboard-first comment; runtime terminal mouse
    tracking is not enabled (KEY/RESIZE input unchanged). No mouse handler
    behavior, hit-testing API or dependency was added.
  - **Docs:** README/ARCHITECTURE/DOMAIN_TREE/NATIVE_GROUPS/SEARCH/CHROMIUM/
    TESTING updated for shape glyphs, legends, NO_COLOR/monochrome, cell-width/
    UTF-8 assumptions, minimum 20×5 contract, disabled mouse capture and
    deferred sort/theme/ASCII decisions.
- **Theme / ASCII / NO_COLOR evaluation decision:**
  - `NO_COLOR` and limited-color terminals are supported now through the
    terminal capability layer (`ColorDepth.Mono` → monochrome theme; no color
    SGR in PTY verification) and are tested directly; shape differences
    (`●`/`◉`) and text labels carry state without color.
  - Fixed Dark plus runtime color-depth adaptation remains the default.
    Selectable light/high-contrast themes, explicit theme selection and a full
    ASCII label/symbol preference are **deferred to M21 configuration
    foundation** (recorded as an M21/M19 follow-up decision, not silently
    implemented); no new env var/config file was added in Phase 7.
  - Terminal assumptions documented: UTF-8 terminal/font with basic box/
    symbol glyphs recommended for full visual hierarchy; `NO_COLOR`/
    monochrome is supported; supported compact floor remains 20×5 (below is
    best-effort; modal safety down to 0–2 rows); no screen-reader/alt-text
    layer exists; window-manager focus limitations remain BUG-008/PLATFORM.md.
- **Mouse architecture decision (PI-06):** runtime capability supports mouse
  hit-testing/`on_click` and Flat row selection is exercised by
  `TestApp.click`, but production TUI now intentionally leaves mouse tracking
  off. Optional broad mouse interaction (click across Tree/Native/Resource/
  overlays, scroll wheel, terminal text-selection tradeoff) is not approved/
  prioritized and remains documented as a deferred optional M20/M21 layer;
  keyboard remains complete without mouse and native terminal text selection
  is restored.
- **Context-aware sort evaluation decision (PI-10):** retain the shared view-
  only Flat/`n` sort model for now; Domain Tree/Native Groups hierarchy order
  remains deterministic and tabs inside groups/windows follow the visible sort
  order without mutating physical browser order. No per-view domain/group
  count/activity/name sort was implemented in M19 because it is a new product
  feature requiring clear labels/defaults and maintainer approval, not a
  correctness fix; prototype/implementation, if approved, belongs in M20/M21
  with sort-semantics tests and benchmarks. Deferred defaults/persistence
  remain M21 config scope.
- **Tests added/updated:**
  - New `tests/unit/accessibility_consistency_tests.blood` (3 deterministic
    tests): Flat/Native/mono leaf marker shapes (`●` mark, `◉` visual, both-
    precedence) and `NO_COLOR`-style monochrome rendering without color SGR;
    Help/Tree/Native legend rows and wide Native header membership legend;
    `text_cells` CJK/emoji/combining matrix plus multi-browser CJK/emoji/
    combining `Chromium` browser label across widths and Tree/Native views.
  - New `tests/integration/tui_accessibility_consistency_pty_smoke.py` (3
    real-PTY scenarios): (a) no mouse capture sequences, distinct mark/visual
    shapes/round-trip to marks, Flat and Native Help/header legends, terminal
    restoration; (b) `NO_COLOR=1` emits no color SGR while shapes remain
    distinct; (c) real `--multi` fake-bridge fixture with CJK/emoji/combining
    browser names/titles/domains, active wide filter label and responsive
    resize sweep 150×30/100×24/80×24/60×20/44×12/20×24/20×5.
  - Updated existing unit/PTY expectations for `◉` visual glyphs and the new
    Help rows (`help_content_tests`, `operations_tests`, `stabilization_tests`,
    `tui_help_search_consistency_pty_smoke`, `tui_move_picker_mock_pty_smoke`,
    real-browser stabilization/multitab marker helpers); all existing
    behavior/invariants preserved.
- **Verification results:** `blood check` passed; `blood lint` **0 findings**;
  `blood build` succeeded; fast `blood test --skip-tag bench` **418 passed**
  (Phase 6 fast 415 + 3 new unit tests); full `blood test` **450 passed**
  (Phase 6 447 + 3); all 13 existing/new deterministic TUI PTY suites passed
  (including the new accessibility suite's 3 scenarios and updated
  help/responsive/hierarchy/move-picker/domain/native/bridge/multi-browser
  suites); `release_tooling_smoke.py`, shell syntax, manifest/JS checks and
  `git diff --check` passed. Interleaved/nearby Phase 6 baseline `919de4e`
  benchmarks on the same host showed no consistent regression: Domain Tree
  render 150–178 µs current vs 152–188 µs baseline (heavy-10k 301 vs 368),
  Native Groups render 174–294 µs (one 2-browser outlier 294 vs baseline 232;
  earlier run 248) vs 214–232 µs baseline with overlapping host variance,
  navigation keypress+render 198–248 µs vs 197–242 µs baseline;
  `performance_baseline.py` startup 11.4 ms, idle CPU 0.00%/RSS 5.09 MB,
  input-to-render avg 2.14 ms/p95 3.14 ms (within shared-host variance and no
  material Phase-7 render cost).
- **Limitations/deferred:** theme/ASCII preferences and any broad optional
  mouse layer remain deferred to M21/maintainer decisions; per-view context
  sorts remain evaluated/deferred (PI-10); PI-01/PI-02/PI-03/PI-04/PI-07/PI-08/
  PI-11 remain separately documented follow-ups/decisions (PI-05, PI-06 and
  PI-10 were evaluated in Phase 7; PI-07 was evaluated in Phase 6; PI-09 was
  completed in Phase 5). Real-browser Chromium/Firefox/Zen PTY suites were not
  rerun in Phase 7 (mock/bridge deterministic PTY only); `BUGS.md` unchanged;
  M18 release blockers remain preserved.

---

## 11. Potential Issues Needing Investigation

These are **not** confirmed defects in this audit; they are follow-ups or
environment-specific gaps requiring reproduction/decision before scope is
added to BUGS or phases.

1. **PI-01 — Flat filtered-empty state with empty query may instruct `Esc
   clear search` while Esc quits.** Source flow: `draw_empty_state()`
   `ui/app.blood:380-406` chooses filtered-empty branch whenever tabs exist
   (`tabs.len() > 0`) or query nonempty; with `query.len() == 0` and
   `tabs.len() > 0` but `visible.len() == 0` (for example a browser-instance
   filter selecting an instance with no tabs or all its tabs elsewhere), it
   still prints `Esc clear search`. Flat Esc handling `ui/input.blood:687-697`
   with query empty and no effective selection returns `.Quit`. **Status:
   source-confirmed branch, runtime multi-browser reproduction not run in Phase
   1.** Needs deterministic unit/PTY test; if confirmed, fix empty-state label
   to describe/offer browser-filter reset or avoid misleading clear-search
   instruction.
2. **PI-02 — Domain Tree empty state does not distinguish disconnected browser
   from connected empty browser.** `ui/domain_tree_view.blood:60-62` says “No
   tabs to group” / “Open tabs or return to the flat list with Esc or t.”
   without the “Browser not connected/Waiting...” branch present in Flat
   (`ui/app.blood:372-379`) and Native Groups
   (`ui/native_groups_view.blood:80-90`). Source-confirmed; disconnected Domain
   Tree PTY not run. Align honest empty-state copy and add test.
3. **PI-03 — Single-line status truncation and generic adapter error context.**
   `draw_status()` `ui/app.blood:637-655` truncates messages with `cut: .Right`
   and only shows pending count at width ≥76; long Zen ambiguity messages
   (e.g., “Cannot update group: ambiguous group ID across windows; disable
   zen.window-sync.enabled to operate safely”) exceed narrow widths; adapter
   errors set/display `"Adapter error: ${detail}"` without browser identity in
   `ui/input.blood:44-61` (per-browser `last_error` is stored, but status copy
   is generic). Needs multi-browser/bridge PTY reproduction at 60/80/100
   columns to decide wrap/detail/context treatment; current `/tests` only
   assert short error substring at 100×30 (`app_tests.blood:377-386`).
4. **PI-04 — Native Groups footer advertises create/add actions from
   browser/window nodes where validation may reject cross-window operations.**
   `ui/app.blood:566-590` gates footer hints by capabilities/selected group
   metadata, not node suitability; `ui/input.blood:590-609` dispatches from
   any node; core validation returns explicit errors for cross-window/group
   violations. Probe at 140×30/100×24 shows `c create a add d ungroup tab` on
   selected `Mock Chromium` browser row (12 tabs, 2 windows), where create
   across windows cannot succeed. Needs UX decision whether to hide/disable
   hints per node or keep and rely on explicit error; not a wrong-target bug.
5. **PI-05 — Wide/CJK/combining-character terminal cell width and locale
   coverage.** Renderers use `tui` text layout and sanitize escape hazards, and
   the PTY screen model accounts for East Asian width in `TerminalScreen`, but
   no PTY tests use real browser tabs with CJK/emoji/combining titles/domains or
   non-UTF-8/limited-font terminals. **Addressed/evaluated in M19 Phase 7
   (§10.6):** `text_cells()` now uses terminal cell widths (CJK wide = 2,
   combining = 0) with an ASCII fast path; Resource process padding uses cell
   counts; a deterministic unit matrix plus real `--multi` fake-bridge PTY
   with CJK/emoji/combining browser names/titles/domains passed responsive
   width checks; UTF-8/font/minimum-size/no-screen-reader assumptions are
   documented. Non-UTF-8 locale/matrix and full ASCII label mode remain
   deferred to M21/terminal documentation scope, not silently claimed.
6. **PI-06 — Mouse support architecture decision.** Only Flat tab rows have
   `on_click(.SelectRow)` (`ui/app.blood`), and the runtime routes mouse
   events through hit-testing only when enabled. **Evaluated/decided in M19
   Phase 7 (§10.6):** the runtime default `mouse: true` actually enabled
   global all-motion capture (`?1003h`/`?1006h`) while only Flat rows had a
   target, interfering with terminal text selection; production `main.blood`
   now explicitly disables mouse capture (`RunConfig { mouse: false }`) for
   keyboard-first behavior. Optional broad mouse interaction (Tree/Native/
   Resource/overlays, scroll wheel, capture tradeoff) is not prioritized and
   remains deferred to a future explicit maintainer/M20/M21 decision;
   `TestApp.click` Flat harness coverage remains.
7. **PI-07 — Default collapse policy and persistence.** Domain Tree and Native
   Groups start fully expanded (`collapsed` sets empty; `core/domain_tree`,
   `native_groups_view`); no persistence until M21. **Evaluated in M19 Phase 6
   (§10.5):** four options (preserve expanded, default-collapse levels,
   size/terminal-adaptive defaults, explicit user preference) were assessed for
   usability/navigation/discovery/large-vs-small hierarchy/filter+selection/
   complexity/persistence/performance; no evidence established a clearly
   superior alternative, so the existing expanded default is preserved and no
   configuration/persistence was added. Any future default-collapse or
   persisted policy remains maintainer-decision-gated (M21 for persistence).
8. **PI-08 — Backspace-empty and Esc cascade policy.** Current behavior
   (verified PTY): search backspace to empty keeps search active with
   placeholder (`SEARCH ▌ Type to filter...`); Esc clears query and exits
   search; Flat Esc cascade clear query → clear marks → quit; Domain Tree Esc
   clear query → Flat; Native Groups Esc cancel visual → clear query → Flat.
   Docs describe Esc; Backspace-empty remains a maintainer decision per
   ROADMAP. Do not change bindings implicitly in visual phases.
9. **PI-09 — Multi-browser PTY coverage for badges/filter/window headers/move
   picker.** Source inspection identified F07; the existing mock PTY fixture
   was single-browser and multi-browser unit tests rendered 120×34/60×20 lint.
   **Addressed and verified in M19 Phase 5 (§10.4):** dedicated deterministic
   `tests/integration/tui_multi_browser_identity_pty_smoke.py` covers badges,
   persistent filter/all indicators and hidden counts at 150/110/100/80/60/44/
   20 columns plus 80×7, colliding window IDs, non-clipping roster, qualified
   move-picker source/targets, Tree/Native/Resource views, marks/selection
   restore, disconnect/offline/retire/reconnect.
10. **PI-10 — Context-aware sort proposals (Domain Tree domain/count/activity;
    Native Groups group name/count/browser/activity).** Not implemented; current
    `n` cycles shared Flat sort modes for tabs inside groups; flat sorts remain
    global/view-only. **Evaluated in M19 Phase 7 (§10.6):** Domain Tree/Native
    hierarchy parent order is deterministic and tabs inside follow the shared
    visible/sort order; per-view group/domain count/activity/name sorts are new
    product semantics/labels/defaults, not a demonstrated defect. Decision:
    retain the shared view-only sort model, preserve physical browser order,
    defer any approved context-aware sort implementation/defaults to M20/M21
    with maintainer product approval, clear labels, tests and benchmarks.
11. **PI-11 — Resource view narrow layout and long localization/copy.** At
    44×12 resource metrics/process rows/notes clip mid-value; no wrapping or
    compact layout. Since resource monitor is evidence-focused, consider
    minimum-width guidance or compact stacked summary; verify with real metric
    values/long localized text. Low risk; not a correctness bug.

---

## 12. P0–P3 Recommendations

P0 recommendations: **None.** No data-loss, crash, security, wrong-tab
identity or release-blocking TUI issue was found. M18 release blockers remain
separate and unresolved.

| Priority | Recommendation / scope | Findings | Why now / expected outcome | Dependencies |
| --- | --- | --- | --- | --- |
| **P1 (COMPLETE — Phase 2)** | **Fix short-terminal modal safety (BUG-082).** Shared modal draw/input predicate; never confirm when overlay/target list cannot be seen; explicit compact fallback or block; add 4/5/6-row tests for move/confirm/AddPicker/help. Implemented and verified in M19 Phase 2; see §10.1. | F01 | Prevents invisible destination moves/adds and trapped help input; small, independently testable, no UI redesign required. | None; preserve existing overlay key isolation/layout tests. |
| **P2-1 (COMPLETE — Phase 3)** | **Help + footer/key consistency foundation.** Central mode key metadata feeding footer/help/docs; resource-specific help + `b`; tree `T`; native missing hints; fix Search `Enter` label; internal help close/scroll legend; scrollable/compact help; width/height content tests. Implemented and verified in M19 Phase 3; see §10.2. | F02, F03, F04, F10 | Restores in-TUI discoverability at common sizes and removes misleading commands/copy; static text/low risk. | Can follow F01; coordinated tests/docs. |
| **P2-2 (COMPLETE — Phase 4 for F05/F06)** | **Responsive footer/layout contract.** Width-tiered hint prioritisation (drop whole low-priority hints instead of mid-word clip), explicit compact tiers preserving mode/filter/selection/status, status fallback for short terminals, documented minimum size; tests at 100/80/60/44/24/20 cols and 24/12/8/6/5/4 rows. Implemented and verified in M19 Phase 4; see §10.3. PI-01/PI-02/PI-03 remain open separately (not reproduced/resolved in Phase 4). | F05, F06 (PI-01/PI-02/PI-03 remain open) | Improves readability/usability in common 80-col/split panes and prevents hidden feedback; layout-only change needs visual/unit regression checks. | Coordinate with P2-1 metadata; benchmark render after. |
| **P2-3 (COMPLETE — Phase 4 for F08)** | **Selection/mark visibility across views.** Compact `SEL`/header or status indicator at narrow widths/short heights; group/node marked counts including collapsed/filtered groups; hidden-filter cue; keep selection semantics/lifecycle unchanged. Implemented and verified in M19 Phase 4; see §10.3. | F08 (persistent multi-browser identity remains F07) | Makes bulk actions predictable and verifiable; avoids surprise actions on hidden marks. | Needs incremental/cached counts care (performance); coordinate with F06/F09. |
| **P2-4 (COMPLETE — Phase 5)** | **Multi-browser identity/filter discoverability.** Persistent compact browser/filter/all indicator at all widths (incl. Resource/short heights), hidden-other-browser tab count, `b` in applicable footers/help, browser-qualified window/move headings, non-clipping full/compact/badge browser roster, cached labels, dedicated multi-browser PTY coverage. Implemented and verified in M19 Phase 5; see §10.4. | F07, PI-09 | Prevents “tabs missing” confusion and profile/window ambiguity; display-only semantics preserved. | Multi-browser test fixture/PTY; coordinate with P2-1/P2-2. |
| **P2-5 (COMPLETE — Phase 6 for F09; PI-07 evaluated)** | **Domain Tree/Native Groups visual hierarchy polish.** Cached branch bits + static connector prefixes, ASCII `-`/`+` fold controls distinct from `▸` cursor, bold/raised parent headers, actual Native per-depth indentation, Domain Tree leaf connectors, stable right-side descendant mark/visual counts, omitted redundant `0 groups` metadata, group counts at 60 cols/status parity; expanded default evaluated and retained. Implemented and verified in M19 Phase 6; see §10.5. | F09, PI-07 | Aligns with M19 visual objective/btop clarity without changing grouping concepts; moderate visual/layout risk handled with text/lint/PTY tests and benchmarks. | Maintainer decision remains for any future default-collapse/persistence policy (M21); coordinate F11. |
| **P3-1 (COMPLETE — Phase 7 accessibility scope; theme/ASCII deferred M21)** | **Accessibility/terminal compatibility polish.** Distinct `●`/`◉` mark/visual shapes, Help/Native legend for marks/visuals/`G/U/?`, documented UTF-8/font/min-size assumptions, NO_COLOR/monochrome + CJK/combining cell-width tests; selectable theme/ASCII preferences deferred to M21 config foundation. Implemented and verified in M19 Phase 7; see §10.6. | F11, PI-05 | Low-risk accessibility improvements; avoids new dependency; theme/ASCII config follows M21. | M21 config foundation for persisted preferences; maintainer UX decisions. |
| **P3-2 (COMPLETE — Phase 7 evaluation/decision)** | **Optional mouse investigation (only if prioritized).** Evaluated runtime mouse capture/hit-testing; found default all-motion capture active with only partial Flat click handler, disabled production capture for keyboard-first/native text selection; full optional mouse layer deferred. Implemented/decided in M19 Phase 7; see §10.6. | PI-06 | Speculative optional enhancement; must not block core M19 phases or add dependency casually. | Maintainer priority decision; runtime/event layer investigation. |
| **P3-3 (COMPLETE — Phase 7 evaluation/decision)** | **Context-aware sort investigation.** Evaluated Domain Tree/Native Groups view-specific sort proposals against existing deterministic parent order/shared `n` tab sort; retained global view-only sort and deferred per-view feature/defaults to M20/M21 maintainer decision. Evaluated in M19 Phase 7; see §10.6. | PI-10 | Feature/value research; requires clear product decision, not a bug fix. | Maintainer approval; M20/M21 boundary; tests/benchmarks. |

---

## 13. Proposed Phases

Phases 1–7 are complete. Phase 7 was intentionally small, independently
deliverable and aligned with the existing architecture (no new dependencies/
protocol/keybindings/config unless explicitly decided). M19 overall is
complete for the planned scope; deferred M20/M21 items remain recorded in
§10.6 and §16.

| Phase | Scope / findings | Deliverables | Regression risk | Performance risk | Test coverage | Independently deliverable |
| --- | --- | --- | --- | --- | --- | --- |
| **Phase 1 (COMPLETE)** | M19 investigation only | This report; `ROADMAP.md` update; `BUGS.md` BUG-082 | None (docs only) | None | Link/diff checks; existing mock PTY suites; no production changes | Yes — complete |
| **Phase 2 — Short-terminal modal safety (P1, BUG-082) — COMPLETE** | F01 | Implemented shared terminal-row/picker viewport guards, compact Move/AddPicker target visibility, Help compact visible close legend, close-confirm/form clipped rejection and input gating; added 9 deterministic unit tests + `tui_short_terminal_modal_pty_smoke.py`; BUG-082 fixed (see §10.1) | Low/medium as planned; verified normal overlay behavior/key isolation unchanged | Very low: constant-time checks, no new viewport state/allocations; performance baseline and move-picker bench within prior ranges | New deterministic unit + mock PTY tests at 2/4/5/6/12/14 rows and 100×24/80×5/80×2/80×4/90×6 PTY; existing move/native-group/app/Pty tests; `blood check/test/lint` | Yes — complete |
| **Phase 3 — Help/footer/key consistency (P2) — COMPLETE** | F02, F03, F04, F10 | Implemented `ui/key_reference.blood` central mode help/footer/search metadata; scrollable mode-specific Help with fixed internal close/scroll legend and compact fallback; Resource-specific help/footer with `b`; Tree `T`; Native active-selection/sort/filter hints; Search Enter `open` copy; width-aware shared search field/syntax hints across empty states/help; README/Testing updates; 5 new unit tests + `tui_help_search_consistency_pty_smoke.py`; see §10.2 | Medium string/layout test churn handled intentionally; behavior keys/dispatch unchanged except corrected copy; existing mode-specific tests updated for scroll isolation | Low: static metadata arrays, Help draws only visible slice, no heap/full-list scans; 5-run baseline median avg ~2.20 ms matches pre-Phase-3 median; no consistent regression | Central key-reference coverage; Help scroll/clamp/resize and compact fallback at 100/80/60/44/20 cols; mode-specific renders; search hints/Enter copy+activation across Flat/Tree/Native; PTY 100×24/150×30/60×20/44×12/80×4/20×5; existing suite | Yes — complete |
| **Phase 4 — Responsive layout & selection visibility (P2) — COMPLETE** | F05, F06, F08 | Implemented `ui/responsive.blood` width tiers/FooterCursor whole-hint packing/selection summaries; shared `list_layout`/`resource_layout` height tiers with status retained at every height; priority header/summary/columns/Search/Resource compact tiers and minimum contract (20×5; footer fallback); cached Tree/Native group/ancestor mark/visual counts (`●N`/`◉M`), `SEL N (H hidden)` summary/header/empty-state cues, browser-filter cursor restore memory; 8 deterministic unit tests + `tui_responsive_layout_selection_pty_smoke.py`; see §10.3. PI-01..PI-03 remain open separately. | Medium string/layout test churn handled intentionally; selection lifecycle/composite identity/flat-tree-native separation preserved; PageUp/PageDown body math shared with draw | Low/medium: bounded cached counts refreshed on selection/cache changes, no per-row scans, no-selection render/navigation skips flags/marker widgets; baseline/benchmarks rerun with overlapping loaded-host ranges; no consistent path-specific regression observed | Unit tests at 100/80/60/44/20/10 cols × 24/12/8/7/5/4/3/2 rows; core selection/lifecycle/marker tests; new mock PTY 150×30/100×24/80×24/60×20/44×12/20×24/20×5/80×7/5/4/3 resize; existing 9 PTY suites | Yes — complete (F05/F06/F08) |
| **Phase 5 — Multi-browser identity/filter (P2) — COMPLETE** | F07, PI-09 | Implemented cached browser identity/filter/roster labels, persistent full/compact/tiny filter/all indicator with hidden other-browser counts at all supported widths incl. Resource/short heights, `b` filter hints in Flat/filtered/Visual/Tree plus existing Native/Resource, browser-qualified window headers/Native hierarchy/move targets/source/skip status, non-clipping full/compact/badge roster with shortened multi idle hints, cached row/group/label rendering; 5 new unit tests + updated footer/help assertions + dedicated deterministic multi-browser bridge PTY suite; see §10.4 | Medium multi-browser presentation/label tests handled; filter order/IDs/selection/physical ordering unchanged; single-browser labels preserved | Low: cached labels refreshed only on metadata/filter/tab changes, no per-frame browser/window formatting, no extra per-tab scans; benchmarks rerun within noisy shared-host ranges | Unit tests at 150/140/110/100/80/60/44/20 cols × 30/24/20/12/7/5 rows; new bridge PTY at 150/110/100/80/60/44/20 cols plus 80×7 resize; existing multi-browser/move-picker/native/domain/responsive/help/navigation/worker/lifecycle suites | Yes — complete (F07/PI-09) |
| **Phase 6 — Hierarchy visual polish (P2) — COMPLETE (F09; PI-07 evaluated)** | F09, PI-07 | Implemented cached connector branch bits + static `hierarchy_prefix` (`├`/`└`/`│`) wide/compact, ASCII `-`/`+` fold markers distinct from `▸` cursor, bold/raised parent headers, actual Native depth indentation, Domain Tree leaf branches, stable right-side descendant mark/visual counts, omitted redundant `0 groups` metadata, lower group-count/status thresholds; evaluated four default-collapse options and retained expanded default with no config/persistence. 4 new unit tests + dedicated hierarchy PTY suite; see §10.5 | Medium visual/layout risk handled; preserves TUI vs native folds, filter/mark/selection lifecycle, composite identities, physical ordering and flat/resource views; existing tests updated/unchanged passed | Low/medium: branch bits are primitive cached fields; static literal prefixes no per-frame formatting; only viewport rows rendered; no full scans added; interleaved benchmarks overlapped baseline ranges | Unit tests for prefix helpers, connectors, empty/single-child groups, marks/visual/collapse/filter/duplicate identity, all target sizes 150×30/100×24/80×24/60×20/44×12/20×24/20×5/80×7/80×5/80×4/80×3 across Tree/Native/Flat/Resource; new multi-browser bridge PTY fixture; existing hierarchy/native/domain/responsive/help/navigation/worker/lifecycle suites | Yes — complete (F09; PI-07 decision-gated) |
| **Phase 7 — Accessibility/mouse/sort evaluation (P3) — COMPLETE** | F11, PI-05/06/10 | Implemented distinct leaf `●`/`◉` shapes, Help/Native header mark/visual/`G/U/?` legends, `text_cells` Unicode/CJK/combining cell widths + Resource padding fix, disabled unused global mouse capture, documented terminal/font/min-size/NO_COLOR assumptions, theme/ASCII + per-view sort evaluation/deferral decisions; 3 new unit tests + `tui_accessibility_consistency_pty_smoke.py` (3 PTY scenarios); see §10.6 | Low: keeps selection semantics/keymap/views; updates glyphs/help copy and mouse capture config only; monochrome/CJK compatibility handled via shape/cell width | Low: ASCII fast path preserves perf; interleaved Phase 6 919de4e benchmarks overlap/no material regression; Help rows stay static/viewport-sliced | New/updated unit + mock/bridge/NO_COLOR/Unicode PTY, full 450 test suite, all deterministic PTY suites, lint/layout checks and benchmarks | Yes — complete |

Phase sequencing rationale: Phase 2 removed the only confirmed functional
defect first with minimal change. Phase 3 fixed misleading/discoverable
guidance before layout work so copy/tests are stable. Phase 4 completed
responsive geometry/visibility and selection cues; Phase 5 completed the
multi-browser-specific identity/filter/roster/window/move presentation and PTY
coverage independently; Phase 6 completed hierarchy connectors, fold/cursor
clarity, parent/child treatment and marker stability while retaining the
expanded default and documenting PI-07; Phase 7 completed the scoped
accessibility/compatibility fixes and evaluated/documented mouse, theme/ASCII
and context-sort decisions without creeping into M20/M21 configuration or new
features.

---

## 14. Regression Risks and Test Strategy

### 14.1 Regression risks

- **String/help/footer test churn:** existing unit tests assert specific
  strings in help/footer/empty states (e.g., `app_tests.blood:77-117,179-197,252-278`;
  `native_groups_view_tests.blood:506-578,1127-1166`;
  `domain_tree_tests.blood:288-345`; `window_sections_tests.blood:486-532`).
  Text changes must update assertions intentionally and add content coverage at
  multiple sizes rather than weakening them.
- **Modal safety vs normal behavior:** Phase 2 changed overlay gating; risk of
  breaking normal move/confirm/native overlay flows, repeated-Enter confirmation
  guards or key isolation (`navigation_tests.blood:485-541`,
  `move_picker_tests.blood`, native overlay tests). Must test both success and
  blocked/compact cases.
- **Layout math:** changing footer/header/status/body height can desynchronize
  `tab_list_body_rows`, `navigation_page_step`, scroll placement, selection
  visibility, page movement and overlay layout. Keep shared math and increase
  window/domain/native page/render tests.
- **Selection semantics:** mark/visual visibility changes must not alter
  effective selection ordering, visual lifecycle, hidden/filtered restoration,
  bulk confirmation, or consumption rules (M13–M17 invariants; selection
  lifecycle and adversarial tests).
- **Multi-browser identity:** header/window labels and filter badges must not
  alter filter cycling order, duplicate raw-ID scoping, source ownership,
  pending routing, or physical order; update multi-browser tests and add
  narrow/browser-qualified assertions.
- **Visual hierarchy:** connectors/indent/group-header changes risk layout lint
  failures, width/wrapping regressions, and per-frame allocation regressions;
  benchmark and lint at narrow/wide sizes, test deep nesting/collapsed/filter.
- **Accessibility/theme/mouse:** theme/ASCII/mouse could pull in M21 scope or
  new dependency/terminal control impacts; keep optional, document, and avoid
  affecting keyboard behavior or sanitization.
- **Preserved scope:** no protocol/adapter/keybinding/operation changes in M19
  unless explicitly decided; must not conflate Domain Tree/Native Groups/
  windows/browser instances; no release/tag/publish.

### 14.2 Test strategy

1. **Deterministic Blood unit/render tests:** add assertions for exact content
   at multiple sizes (not just `lint_layout`): 100×24, 80×24, 60×20, 44×12,
   24×5, 20×4 plus overlay heights 4/5/6 rows; verify correct hints present and
   unsupported keys absent; modal height guard/refusal behavior; help row
   visibility/scrolling; search copy/activation; selection counts on
   collapsed/filtered groups; multi-browser filter/window labels.
2. **Mock PTY regression tests:** extend/add deterministic PTY scripts under
   `tests/integration/tui_*_mock_pty_smoke.py` for short-terminal safety
   (move/confirm/AddPicker/help at 4–6 rows), 80×24 footer readability, live
   resize 100×24→60×15→100×24, help scroll/escape, and multi-browser fixture
   (if separated bridge fixture) for filter/badges/window collision. Preserve
   existing terminal restoration assertions.
3. **Key reachability table test:** maintain a testable mode key registry (or
   parallel test list) asserting each documented/supported key appears in the
   applicable help/footer or documented overflow, and unsupported keys do not
   appear as active in that mode (resource/tree/native).
4. **Existing suites to run per phase:** `blood check`, `blood test` (or
   `--skip-tag bench` during iteration; full at completion per AGENTS), `blood
   lint`, `blood build`; existing relevant unit suites (`app_tests`,
   `navigation_tests`, `window_sections_tests`, `move_picker_tests`,
   `domain_tree_tests`, `native_groups_view_tests`, `metrics_tests`,
   `multi_browser_tests`, `selection_lifecycle_tests`) and PTY suites listed in
   `docs/TESTING.md` (including real-browser PTY where available for changed
   views/key copy; do not claim CI-as-real-browser).
5. **Performance gates:** after drawing/layout changes run
   `python3 tests/integration/performance_baseline.py` and relevant release
   benchmarks in `docs/PERFORMANCE.md` (`window sections rendering`, `native
   groups view construction navigation search updates and rendering`, `domain
   tree construction updates...`, `move picker opening`, `navigation latency`);
   compare structurally/no material regression rather than invented thresholds.
6. **Documentation/consistency checks:** update `docs/SEARCH.md`,
   `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`, `README.md` key tables when
   copy/keys change; validate Markdown links; `git diff --check`; keep BUGS
   authoritative for actual confirmed defects.
7. **Phase 1 verification actually run:** `blood check`, `blood lint`, full
   `blood test` (415 passed; 355 executed + 60 cached), all seven mock/bridge
   PTY suites named in §1.1, `performance_baseline.py` sanity run, Markdown
   link/release-tooling validation and `git diff --check`; report exact results
   in the final Phase 1 delivery/commit summary. (No production behavior
   changed here, so these validate documentation-only state and existing
   baseline.)

---

## 15. Non-Goals

M19 Phase 1 and the proposed phases explicitly do **not**:

- Modify production Blood UI/core/protocol/adapter behavior during Phase 1
  investigation; no test/script/CI edits except documentation and BUG-082 entry.
- Add new browser operations, protocol messages/capabilities, adapter changes,
  or change existing operation/selection/move/pending semantics.
- Introduce new keybindings or remove/rebind existing keys without explicit
  maintainer/user decision; no action-history popup, mute/media, close-window,
  clip/copy-to-browser, or URL/title editing (M20/backlog).
- Add configuration files, keymaps, themes, persistence, default-view/filter/
  collapse/sort defaults, detail pane or settings UI (M21) — only document
  optional follow-ups; default collapse/Backspace/Esc/mouse remain decisions.
- Add mouse support as mandatory or new dependencies; optional mouse work only
  if separately prioritized and low-risk.
- Conflate Domain Tree (derived registrable-domain grouping), Native Groups
  (browser-native tab groups), browser windows, browser instances or Zen
  workspaces; preserve honest metrics (no per-tab CPU/RSS fabrication) and
  Zen/API limitations.
- Change physical browser tab order for view sorting; change current window/
  mark/selection lifecycle rules; weaken sanitization/security or resource
  bounds.
- Create release tags/artifacts/uploads/publish or claim M18/M19 completion;
  macOS/Windows/Firefox-signed-XPI blockers remain unchanged and outside M19.

---

## 16. Unresolved Questions and Limitations

### 16.1 Maintainer/user decisions required

1. **Default collapse policy** for Domain Tree/Native Groups (including how
   collapsed state interacts with active filter/browser filter and hidden
   selections; persistence is M21). **Phase 6 evaluated preserve-expanded,
   default-collapse levels, adaptive size/terminal defaults and explicit user
   preference; no clearly superior default was established without user/
   maintainer evidence, so Phase 6 retained the fully-expanded default and
   added no configuration/persistence. Any future default policy remains
   maintainer-decision-gated (PI-07).**
2. **Backspace-empty behavior and Esc cascade wording** (keep current behavior
   or make Backspace on empty exit search/go to parent; confirm documentation).
3. **Mouse priority/scope** for M19/M21 optional layer (whether to investigate
   terminal mouse capture at all). **Phase 7 evaluation (§10.6): production
   mouse capture is disabled (`mouse: false`) to preserve native terminal text
   selection because only Flat row clicks existed; broad optional mouse
   interaction remains deferred to explicit maintainer/M20/M21 priority.**
4. **Minimum terminal size / compact contract:** exact supported minimum and
   whether below-minimum shows a compact message vs best-effort layout.
5. **Help interaction choice:** scroll/paging vs compact prioritised help vs
   both; whether help should be mode-specific always.
6. **Footer priority/layout:** width-tier hint sets vs wrapping/2-line footer;
   which keys are primary at each width.
7. **Multi-browser identity labels:** Phase 5 implemented family+index badges
   (`chr1`, `ffx2`), full-name/compact-badge/tiny-`B:` filter tiers, hidden
   counts and `WINDOW <badge>:<short>` qualification; future UX refinements
   remain possible without reopening protocol/adapter scope.
8. **Search Enter semantics/copy:** keep documented activate behavior and
   relabel copy (recommended) or introduce separate apply/filter-only action
   only by explicit decision.
9. **Accessibility scope:** whether theme/NO_COLOR/ASCII/color-shape changes
   belong in M19 or M21 config foundation. **Phase 7 decision (§10.6): shape/
   legend/NO_COLOR/monochrome/CJK-width fixes and mouse-capture disable were
   implemented in M19; selectable light/high-contrast themes and full ASCII
   label mode are deferred to the M21 configuration foundation with no new
   config in M19.**
10. **Context-aware sort features:** whether to pursue in M19/M20 and exact
    sort semantics; no physical reordering. **Phase 7 evaluation (§10.6):
    existing deterministic parent order + shared view-only `n` tab sort
    retained; per-view domain/group/count/activity sorts deferred to an
    approved M20/M21 product decision, not implemented in M19.**

### 16.2 Audit limitations / unverified areas

- **No production/real-browser PTY re-run in Phase 1:** only built `--mock`
  binary PTY probes and existing mock PTY tests were run. Real Chromium/Firefox/
  Zen PTY/install suites were not re-executed; their historical M14–M18 results
  remain cited evidence, not fresh Phase 1 runs. Mock fixture has one browser;
  F07 multi-browser narrow layout/window-prefix impact is source/unit-confirmed
  but not reproduced in a dedicated multi-browser PTY here (PI-09).
- **No visual color/screenshot/contrast measurement:** this audit inspected
  terminal text output via the repository screen model; actual theme colors
  (`ui.tokens.Theme.Dark`), contrast ratios, font rendering, bold/dim support
  and terminal emulator differences (tmux, screen, kitty, alacritty, foot,
  limited-color/TERM) were not measured. Unicode width/locale behavior for wide
  CJK/emoji/combining browser text was not tested in PTY (PI-05).
- **Performance scope:** Phase 1 changed no production code and cited recorded
  `docs/PERFORMANCE.md` baselines; Phases 2–5 ran `performance_baseline.py`
  comparisons recorded in §10.1–§10.4; Phases 4–5 also reran the release
  render/navigation/search/selection/multi-browser/native/domain/move-picker
  benchmarks under a loaded shared host with overlapping baseline/current
  ranges. Remaining phases must benchmark after layout/view changes.
- **Some potential issues are source-only (PI-01/02/03/04):** exact runtime
  reproduction in multi-browser/disconnected/long-error scenarios remains
  unverified; they are explicitly not counted as confirmed defects.
- **No exhaustive key/diacritic/locale testing** of search input/Unicode; no
  screen-reader or accessibility tooling coverage. Phase 7 added CJK/emoji/
  combining width unit + bridge PTY coverage and NO_COLOR/monochrome tests,
  but not a real-browser/terminal-emulator matrix or non-UTF-8 locale run;
  those remain documented limitations/deferred M21 compatibility scope.
- **Working tree preservation:** pre-existing untracked `.gitattributes` and
  lowercase `bugs.md` were untouched and unstaged; no build artifacts were
  staged; no tag/publish/release artifact was created.
- **M18 status:** remains INCOMPLETE/not release-ready; M19 overall completion
  does not change M18 release blockers or imply release approval.

---

## 17. Final M19 Implementation Recommendation

**Recommendation: M19 is COMPLETE for the planned M19 scope — Phases 1–7 are
implemented and verified.** Phase 1 provides the baseline; Phase 2 fixed the
only confirmed functional defect (BUG-082); Phase 3 fixed the help/footer/key/
search guidance and search copy consistency scope; Phase 4 fixed responsive
layout/footer/status consistency and selection visibility; Phase 5 fixed
multi-browser identity/filter/roster/window/move discoverability; Phase 6 fixed
hierarchy connector/indent/fold/header/marker clarity while retaining the
expanded default and leaving PI-07 maintainer-decision-gated; Phase 7 addressed
the accessibility/compatibility scope (`●`/`◉` mark/visual shapes, Help and
Native membership legends, monochrome/NO_COLOR verification, CJK/combining
cell-width budgeting/tests, disabled unused mouse capture, documented terminal/
mouse/size assumptions) and evaluated/deferred theme/ASCII preferences, broad
optional mouse interaction and context-aware per-view sorts to M20/M21
maintainer decisions. No new protocol/adapter/keybinding/selection/view
semantics or persistent config were introduced. M18 release blockers remain
independent and must stay visible/resolved before any release; **M19 completion
does not imply M18/release approval.**

Recommended sequence:

1. **Phase 2 (P1, BUG-082) — COMPLETE:** short-terminal modal safety fix and
   deterministic unit/PTY regression tests are implemented and verified; see
   §10.1. Keep BUG-082 closed at fixed unless new reproduction contradicts it.
2. **Phase 3 (P2, F02/F03/F04/F10) — COMPLETE:** central key-reference metadata,
   scrollable mode-specific Help with internal legends, Resource/Tree/Native
   help/footer consistency, Search Enter wording and shared search syntax hints
   are implemented and verified; see §10.2.
3. **Phase 4 (P2, F05/F06/F08) — COMPLETE:** width/height tiers, whole-hint
   footer priorities, header/summary/status adaptation, minimum contract and
   cached selection/group markers are implemented and verified; see §10.3.
4. **Phase 5 (P2) — COMPLETE:** multi-browser identity/filter discoverability,
   `b` footer publicity, browser-qualified window/move identity and row/move
   caching, non-clipping roster and dedicated PTY coverage are implemented and
   verified; see §10.4.
5. **Phase 6 (P2) — COMPLETE (F09; PI-07 evaluated):** cached connector bits,
   static `├`/`└`/`│` hierarchy prefixes/indentation, ASCII `-`/`+` fold
   controls distinct from `▸` cursor, bold/raised parent headers, stable
   right-side descendant counts and reduced redundant metadata are implemented
   and verified; expanded default deliberately retained with no config/
   persistence; see §10.5.
6. **Phase 7 (P3) — COMPLETE (F11 scope; PI-05/06/10 evaluated):** distinct
   shape markers and legends, CJK/combining width fix + monochrome/NO_COLOR/
   PTY coverage, mouse capture disabled for keyboard-first native selection,
   and explicit deferrals for M21 theme/ASCII/preferences and M20/M21 optional
   mouse/per-view sort decisions are implemented/evaluated and verified; see
   §10.6.
7. **Deferred/next-milestone scope (not M19 blockers):** theme/ASCII
   preferences and persistence remain M21 configuration foundation; optional
   broad mouse interaction remains a maintainer-priority decision; per-view
   context-aware sorts remain a product decision; PI-07 default-collapse
   policy remains maintainer-decision-gated; PI-01/PI-02/PI-03/PI-04/PI-08/
   PI-11 remain documented follow-ups. Do not start M20/M21 implementation
   solely from this report.

Acceptance for M19 work: findings addressed are covered by deterministic unit
+ mock/bridge PTY tests (real-browser PTY not rerun in Phase 7), layout lint
passes at narrow/wide sizes, docs/help/key tables stay consistent, existing
selection/operation/view/performance invariants remain intact, and no release
action occurs without explicit approval. **M19 overall is COMPLETE with
Phases 1–7 complete; M18 remains independent and incomplete.**
