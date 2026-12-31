# Testing Guide

BloodyTabs separates deterministic Blood tests from browser/platform integration
harnesses so contributors can run fast checks anywhere and real-browser checks
where Chromium/Linux is available.

## CI-safe checks

These run on Linux with Blood 0.0.23, Python 3 standard library, Clang and the
built native host. They do not require a browser profile.

```sh
blood pkg lock
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host

# Release/install/package documentation checks
python3 tests/integration/release_tooling_smoke.py
for f in scripts/*.sh scripts/lib/*.sh; do sh -n "$f"; done
node --check adapters/chromium/background.js
node --check adapters/firefox/background.js

python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host
python3 tests/integration/transport_resilience_smoke.py
python3 tests/integration/multi_browser_worker_smoke.py
python3 tests/integration/browser_lifecycle_smoke.py
python3 tests/integration/bridge_limits_smoke.py
python3 tests/integration/startup_reconnect_smoke.py
python3 tests/integration/adapter_reliability_mock_smoke.py
python3 tests/integration/zen_adapter_mock_smoke.py
python3 tests/integration/reliability_transport_stress.py
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_navigation_mock_pty_smoke.py
python3 tests/integration/tui_window_sections_mock_pty_smoke.py
python3 tests/integration/tui_move_picker_mock_pty_smoke.py
python3 tests/integration/tui_short_terminal_modal_pty_smoke.py
python3 tests/integration/tui_help_search_consistency_pty_smoke.py
python3 tests/integration/tui_responsive_layout_selection_pty_smoke.py
python3 tests/integration/tui_multi_browser_identity_pty_smoke.py
python3 tests/integration/tui_hierarchy_clarity_pty_smoke.py
python3 tests/integration/tui_accessibility_consistency_pty_smoke.py
python3 tests/integration/tui_domain_tree_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_bridge_pty_smoke.py
python3 tests/integration/tui_m20_phase1_interaction_pty_smoke.py
python3 tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py
python3 tests/integration/tui_m20_phase3_operations_pty_smoke.py
python3 tests/integration/tui_stabilization_controls_pty_smoke.py
```

`release_tooling_smoke.py` validates shell syntax, manifest/JS metadata,
installer/check/uninstall/upgrade safety in isolated temp directories,
deterministic extension packaging, deterministic release-bundle fixture output
and checksum/content exclusions, `LICENSE`/`THIRD_PARTY_NOTICES.md` content,
and local Markdown links. It never writes to real browser configuration or
modifies the repository `LICENSE`/`THIRD_PARTY_NOTICES.md`; isolated temporary
fixture copies exercise placeholder/missing/empty-notice refusals and
successful packaging mechanics without producing a real release artifact. It
does not substitute for real-browser installation verification.

CI also runs `scripts/check-version.sh --toolchain "$BLOOD_VERSION"`, both
builds, shell/JS/manifest checks, the release search/sort benchmark smoke
command below, and the CI-safe integration suites. Real Chromium/Firefox/Zen
tests remain local/manual checks as described later in this guide; CI results
must not be described as real-browser coverage.

## Real-browser installer/package validation (local, temporary profiles)

These tests require real browser binaries and temporary profile/HOME isolation.
They exercise the actual Linux installer scripts, native-host discovery, the
real BloodyTabs TUI receiving a browser snapshot, idempotent reinstall,
host-path upgrade, safe uninstall, missing-executable recovery, and refusal of
ambiguous manifests. Firefox/Zen use temporary developer extension loading via
Marionette without changing signature enforcement; no persistent/signed XPI is
installed.

```sh
python3 tests/integration/release_real_browser_smoke.py chromium
python3 tests/integration/release_real_browser_smoke.py firefox
python3 tests/integration/release_real_browser_smoke.py zen
python3 tests/integration/release_real_browser_smoke.py all
```

If a browser binary is unavailable, the script reports it as untested rather
than pretending coverage; pass explicit browser names to fail on unavailability.

## Installer/package checks without a browser

```sh
# Isolated temp-directory installer/check/uninstall and packaging tests
python3 tests/integration/release_tooling_smoke.py

# Diagnostic view of current user manifests (does not modify files)
./scripts/check-installation.sh --all

# Deterministic unsigned local extension archives
./scripts/package-extensions.sh --out /tmp/bloodytabs-packages

# Release packaging retains refusal gates for placeholder/missing notices;
# a real release artifact/tag/publish still requires explicit maintainer approval.
./scripts/package-release.sh --out /tmp/bloodytabs-release
```

### Reliability test tiers (M17)

M17 separates fast deterministic invariants from longer stress benchmarking:

```sh
# 1. Fast deterministic unit/adversarial regression (includes all normal tests)
blood test --skip-tag bench

# 2. Deterministic adversarial + seeded state-machine tests only
blood test -k "M17"

# 3. Release stress benchmark (1000-tab churn, 5000-tab multi-browser,
#    connection churn, 2000-op group model, 10,000-op seeded model replay)
blood test --release -k "reliability stress" --show-output

# 4. CI-safe transport/resource fault injection (real TUI bridge worker PTY)
python3 tests/integration/reliability_transport_stress.py

# 5. Existing transport/host/framing fault injection + bridge limits
blood test -k "native framing|bridge outgoing queue|bridge connection limit"
python3 tests/integration/native_host_pipe_smoke.py
python3 tests/integration/transport_resilience_smoke.py
python3 tests/integration/bridge_limits_smoke.py
python3 tests/integration/multi_browser_worker_smoke.py
python3 tests/integration/browser_lifecycle_smoke.py

# 6. Real-browser lifecycle/chaos smokes (temporary profiles only)
python3 tests/integration/chromium_lifecycle_smoke.py
python3 tests/integration/gecko_multi_profile_smoke.py firefox
python3 tests/integration/gecko_multi_profile_smoke.py zen
```

Every seeded failure is deterministic: `tests/unit/reliability_state_machine_tests.blood`
uses fixed LCG seeds and operation traces; the stress benchmark prints
`BENCH m17_stress ...` timings. Long-running tiers are tagged `@tag("bench")`
so `--skip-tag bench` keeps ordinary development runs fast. `blood test` still
runs all tiers by default for full validation.

### Blood test suites

| Location | Responsibility |
| --- | --- |
| `tests/unit/model_tests.blood` | Tab model, selection, sorting, snapshot state |
| `tests/unit/multi_browser_tests.blood` | Multi-instance identity/snapshots, duplicate scoped IDs, source events/focus, disconnect isolation, per-browser capabilities and mixed skip reporting, filter/metrics/search isolation, Domain Tree badges, `browser_family` compatibility |
| `tests/unit/search_tests.blood` | Fuzzy matching, filters, sorting, navigation |
| `tests/unit/navigation_tests.blood` | First/last, page, visual, filtered, window/event and overlay navigation regressions |
| `tests/unit/sort_tests.blood` | Chronological directions, timestamps, ties/missing values, pinned boundaries, event updates and 5000-tab sorting |
| `tests/unit/window_sections_tests.blood` | Manual window headers/counts/active markers, non-manual header omission + `Win` ownership column, local/badge-scoped labels, filtered/event updates, navigation and responsive rendering |
| `tests/unit/operations_tests.blood` | Async commands, bulk operations, overlays, protocol confirmations |
| `tests/unit/move_operations_tests.blood` | Bulk move/reorder, visual actions, move sequences, pinned cross-window destination block and New Window/fallback indices |
| `tests/unit/reliability_adversarial_tests.blood` | M17 deterministic adversarial identity/source/snapshot/alias/deferred-cache/ambiguity/group-overlay/retirement/timeout/capability scenarios |
| `tests/unit/reliability_state_machine_tests.blood` | M17 seeded tab/group state-machine models with independent invariants plus mixed MockTransport operation load |
| `tests/unit/move_picker_tests.blood` | Move picker presentation/navigation, destination refresh/fallback, skips, bulk lifecycle, disconnect and 5000-tab cases |
| `tests/unit/stabilization_tests.blood` | Visual mode, discard/wake, layout and lifecycle regressions |
| `tests/unit/stabilization_correctness_tests.blood` | Post-M20 stabilization/recovery: single/bulk/group undo background restore and focus, relocation/relocation, Shift+U direct restore, partial-failure history/retry, bulk non-activating wake, reorder auto-Manual, Search Enter focus vs activation/return to base mode, `is:idle`, hierarchical single-marker parent toggles/dedupe/whole-window marking, browser color slots/stability/mono, Ctrl+Tab/Shift+Tab/bracket recent tabs across browsers and stale/disconnected refs, Domain Tree count sort/per-view cycles |
| `tests/unit/reconciliation_tests.blood` | Replacement/out-of-order events, snapshots, restore confirmation |
| `tests/unit/native_groups_tests.blood` | Native group identity, membership unknown/ungrouped/grouped, snapshot/metadata semantics, orphan/stale events, group search filters and cache invalidation |
| `tests/unit/native_group_operations_tests.blood` | Group create/update/remove/add/remove-tabs pending lifecycle, Chromium/Gecko intermediate updates, capability gating, cross-window/browser rejection, timeouts/disconnect, closures and selection retention |
| `tests/unit/snapshot_reconciliation_tests.blood` | Snapshot edge cases, replacement remapping and incremental event cache checks |
| `tests/unit/stable_id_index_tests.blood` | Stable-ID index invariants, deterministic structural churn, selection cleanup and visual conversion |
| `tests/unit/search_sort_optimization_tests.blood` | Search scoring/prepared-filter equivalence against reference, all sort-mode cache invalidation and active-search event relevance |
| `tests/unit/protocol_lifecycle_optimization_tests.blood` | Snapshot capacity/shrink/clear release, selection storage release and mock wake deadlines |
| `tests/unit/product_regression_audit_tests.blood` | Deterministic randomized mixed events/search/sort cache and ordering invariants across 400 operations |
| `tests/unit/domain_tree_tests.blood` | Domain normalization/edge hosts, grouping, navigation/collapse/expand-all, default-collapsed/indentation rendering/empty states, search counts, incremental cache invalidation, group operations, pending-cap skips and randomized tree invariants |
| `tests/unit/native_groups_view_tests.blood` | Native Groups hierarchy/order/mixed sections, default-collapsed branches/expand-all, unknown/orphan/ambiguous groups, duplicate browser-scoped IDs, metadata-unavailable membership-only flows, TUI vs native folding, pending state, selection/search/replacement stability, visual/mark actions, capability gating, disconnect/reconnect, empty states, narrow layouts and overlays |
| `tests/unit/browser_lifecycle_tests.blood` | Browser Connected/disconnected-grace/retired lifecycle, exact-before/at/after reconnect races, duplicate disconnect deadline stability, forgotten-state cleanup (pending/outbound/move/overlay/selection/marks/visual/aliases/deferred/groups/filter/views), same-family profile isolation, rapid restart/reload bounds, Domain Tree/Native Groups rebuild and Tick redraw |
| `tests/unit/bridge_limits_tests.blood` | Bridge/lifecycle environment config defaults/clamps/overflow, connection-limit boundary, outgoing queue byte accounting, exact-limit admission/overflow rejection, partial writes, WouldBlock, compaction/recovery/cleanup and slow-vs-healthy peer isolation |
| `tests/unit/metrics_tests.blood` | CPU deltas, metric freshness/units, `/proc` parsers, mock metrics, dashboard/sorting |
| `tests/unit/app_tests.blood` | TUI rendering, key handling and layout |
| `tests/unit/help_content_tests.blood` | Mode-specific shortcut metadata, categories, case-aware live Help search, Escape ownership, wrapped row scrolling and resize clamping |
| `tests/unit/tab_details_tests.blood` | Details identity, Unicode metadata, scrolling, disappearance cleanup, narrow resize and search-entry shortcut isolation |
| `tests/unit/responsive_layout_selection_tests.blood` | M19 Phase 4 responsive width/height tiers, whole-hint footer packing/fallback, mode/capability footers, header/summary/status/Resource compact layout, selection identity across sort/filter/browser-filter/duplicate IDs, collapsed/visual/mark group markers, replacement/resize reconciliation |
| `tests/unit/multi_browser_identity_tests.blood` | M19 Phase 5 cached browser identity/badges/filter/all indicators/hidden other-browser counts, non-clipping full/compact/badge roster with long names, browser-qualified window headers/Native/Tree/move targets/source/skip status, single-browser label preservation, disconnect/retire/reconnect refresh, marks/selection/visual/footers/overlays across Flat/Tree/Native/Resource at narrow/short sizes |
| `tests/unit/hierarchy_clarity_tests.blood` | M20 Phase 2 fold/cursor separation (`-`/`+` vs `▸`), indentation-only `hierarchy_prefix` wide/compact (no connector glyphs), Domain Tree indentation/right-side counts, Native multi-browser/window/group/empty/single-child hierarchy without repeated browser prefixes, boundary labels, omitted `0 groups` metadata, collapse/expand/mark/visual/filter/duplicate-identity preservation, all target responsive sizes/modes lint-clean |
| `tests/unit/accessibility_consistency_tests.blood` | M19 Phase 7/M20-post single `●` marked/unmarked marker across Flat/Native/monochrome, Help/Tree/Native mark/visual/cursor/fold/`G/U/?` legends and wide Native header membership legend, cell-width `text_cells` for CJK/emoji/combining labels and multi-browser responsive lint |
| `tests/unit/m20_phase1_interaction_tests.blood` | M20 Phase 1 Backspace edit/empty exit/cursor restore/persistent browser filter/modal isolation, Flat/Tree/Native Escape priority transition matrices, search action mode (`Tab` ACTIONS) non-activating actions/query isolation/Enter focus (no activation)/modal nesting/active-discarded guards/multiple results/failure-retry/selection cleanup, Domain Tree visual range/marks/visual counts/composite duplicate-ID ownership/collapsed-filtered scope/close confirmation/pin/discard/move/wake rejection/undo/partial-failure-selection retention |
| `tests/unit/m20_phase2_layout_hierarchy_tests.blood` | M20 Phase 2 no-idle-search/bottom Search+filter layout at wide/compact/tiny + status, boundary browser identity/raw titles/footer roster, metric-column hide/show/filter/selection stability with real tab metrics, `(local)`/scoped window labels + Manual headers vs non-manual `Win` column + ASCII `+ New Window` picker alignment, Tree/Native default collapse/manual/filter reveal+restore/H-L/no-dispatch, collapsed hidden counts, selection/ACTIONS query isolation after expansion |
| `tests/unit/m20_phase3_operations_tests.blood` | M20 Phase 3 non-activating background wake (`SetDiscarded false`, active/focus preservation, no `TabActivated`, response-before-event authoritative wait, failure preservation, capability/bulk rejection), Native footer `c/a/d` tab/selection context gating (PI-04), close-confirmation scope wording for Native group/window/browser and Domain Tree domain + safe clearing, Flat move same-window group/`New Group` targets with browser ownership/capability/pending/ambiguous/orphan/mixed-window/mixed-browser guards, reused group commands with partial-failure atomic retention and retry, rename/removal target refresh/fallback identity |
| `tests/protocol/protocol_tests.blood` | Protocol round-trips, validation, request tracker |
| `tests/protocol/framing_tests.blood` | Native Messaging framing/limits |
| `tests/mock/mock_adapter_tests.blood` | Deterministic mock transport/events/commands/metrics |
| `tests/mock/native_group_mock_tests.blood` | Mock group lifecycle, event ordering/intermediate Gecko updates, capability failures, cross-window/stale IDs, external emitters and reconnect snapshots |

Post-M12 reliability audit coverage is included in these suites and harnesses:
`multi_browser_tests.blood` (raw duplicate event isolation, targeted snapshot
validation/unchanged alignment, source-scoped pending/restore/error handling,
browser-scoped aliases/deferred events/marks, Domain Tree/Flat marks,
mixed-browser move source browser, single-browser restart filter reset);
`native_groups_tests.blood` and `native_groups_view_tests.blood` (membership-only
pending confirmation, duplicate window records/ambiguity dispatch rejection,
capability cache refresh, stale AddPicker/RemoveConfirm/Rename/Color target
revalidation, snapshot group-removal overlay close/warning, node-action
fallback, tombstone/collapse-key bounds); `domain_tree_tests.blood` (clamped
filtered navigation return key); `protocol_tests.blood` (empty required IDs
including `ClientHello`, Fast-path fallback); `native_group_mock_tests.blood`
(close/restore group cleanup, physical-index active promotion, no-op update
deduplication). `protocol_compat_smoke.py` checks aligned Blood/JS validation
including Node error-code cases when Node is available;
`native_host_pipe_smoke.py` covers TUI frame/write failure reconnect without
host exit; `transport_resilience_smoke.py` covers invalid UTF-8 close/reaccept
and replaced-socket shutdown preservation; `multi_browser_worker_smoke.py`
covers unnamed-probe close and duplicate same-browser reconnect semantics;
`browser_lifecycle_smoke.py` covers duplicate replacement connection/stale-close
suppression, grace visibility, reconnect recovery, retirement disappearance,
Native Groups updates and independent new profiles through the real bridge PTY;
`bridge_limits_smoke.py` covers the live connection cap, slot release, rapid
connect/disconnect churn, oversized header rejection before payload allocation,
truncated frame cleanup, slow-peer isolation and healthy-peer updates.

Post-M20 stabilization coverage additionally includes:
`tests/unit/stabilization_correctness_tests.blood`,
`tests/integration/tui_stabilization_controls_pty_smoke.py` (mock PTY:
`is:idle` composition, focus-first Search Enter, `●`/blank markers with visual
unmark toggle, bulk undo background restore, Ctrl+Tab/Shift+Tab/bracket
recent-tab cycling), updated marker/Search-Enter/help/footer expectations in
M20/accessibility/responsive/hierarchy/search PTY fixtures, mocked adapter
restore/focus/Zen refusal checks in `adapter_reliability_mock_smoke.py` and
`zen_adapter_mock_smoke.py`, and real-browser background restore/focus checks
in `stabilization_chromium_smoke.py` and `gecko_adapter_smoke.py` (including
vanished-window relocation on Chromium and single-window background restore +
multi-window honest refusal on Zen; Firefox single-window restore/focus).
Correctness-recovery unit coverage in `stabilization_correctness_tests.blood`
adds bulk wake, reorder auto-Manual, `U` direct restore/stale-history clearing,
recent tabs across browser instances, group repair with stale orphan group IDs,
view-switch sort normalization (labels, ordering, physical-order safety),
top-ranked Search Enter focus across views with prior matching selections, and
Domain Tree count sort/per-view cycles; existing reconciliation/adversarial
suites cover stale/replaced IDs, duplicate events and pin/unpin transitions. Decisions, root causes, marker
semantics, `is:idle`, Ctrl+Tab/recent-tab terminal limitations and the
group/window capability matrix are documented in `docs/STABILIZATION.md`.

Stabilization validation (2026-12-31): `blood check` passed; `blood
lint` 0 findings; `blood build` and host build passed; `blood test` 510 picked /
446 executed / 64 cached / 0 failed; `blood test --skip-tag bench` 477 picked /
413 executed / 64 cached / 0 failed; all 17 deterministic mock/bridge PTY
suites passed; CI-safe release/protocol/mock/lifecycle/transport smokes passed;
real Chromium stabilization (including vanished-window bulk restore), external
discard/wake, stabilization TUI and search/sort TUI passed; real Firefox and
Zen adapter smokes passed including Zen single-window background restore and
real multi-window refusal; release search/sort + domain-tree + chronological
benchmarks passed; `performance_baseline.py` reported startup 12.8 ms, idle
CPU 0.00%, idle RSS 5.16 MB, input-to-render avg 2.97 ms / p95 3.39 ms.

M17 stress benchmarks live in `tests/bench/reliability_stress_tests.blood`
(`@tag("bench")`) and print `BENCH m17_stress ...`; run with
`blood test --release -k "reliability stress" --show-output`.

Benchmarks live in `tests/bench/`:

```sh
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "window sections rendering" --show-output
blood test --release -k "move picker opening" --show-output
blood test --release -k "performance audit" --show-output
blood test --release -k "performance audit search scenarios" --show-output
blood test --release -k "performance audit sorting" --show-output
blood test --release -k "performance audit search and sort event updates" --show-output
blood test --release -k "performance audit reconciliation" --show-output
blood test --release -k "performance audit selection" --show-output
blood test --release -k "performance audit protocol snapshot breakdown" --show-output
blood test --release -k "performance audit protocol memory footprint" --show-output
blood test --release -k "performance audit reconnect recovery" --show-output
blood test --release -k "snapshot and event" --show-output
blood test --release -k "navigation latency" --show-output
blood test --release -k "domain tree construction updates" --show-output
blood test --release -k "multi browser snapshot event filter and tree latency" --show-output
blood test --release -k "native group snapshot update membership and search latency" --show-output
blood test --release -k "native groups view construction navigation search updates and rendering" --show-output
blood test --tag bench -k "M20 Phase 3 large selection" --show-output
blood test --release -k "move picker opening" --show-output
```

Interactive and IPC audit harnesses (measurement-only; built binary required):

```sh
python3 tests/integration/performance_baseline.py
python3 tests/integration/performance_audit.py
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/performance_memory_audit.py
python3 tests/integration/performance_host_audit.py ./bloodytabs-host
python3 tests/integration/native_group_performance_smoke.py
```

## Local real-Chromium integration tests (Linux)

These require headless Chromium on `PATH` (or `CHROMIUM_BIN`) and built
`bloodytabs`/`bloodytabs-host` binaries. They create temporary profiles and use
the unpacked extension from `adapters/chromium`; never run them against a
personal browser profile.

```sh
python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host
python3 tests/integration/chromium_lifecycle_smoke.py ./bloodytabs-host
python3 tests/integration/chromium_move_reliability_smoke.py ./bloodytabs-host
python3 tests/integration/native_group_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/multi_chromium_profiles_smoke.py
python3 tests/integration/stabilization_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/external_discard_wake_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/operation_capability_probe.py chromium
python3 tests/integration/operation_capability_probe.py firefox
python3 tests/integration/operation_capability_probe.py zen
python3 tests/integration/sort_timestamps_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/chromium_metrics_smoke.py ./bloodytabs-host
python3 tests/integration/tui_chromium_pty_smoke.py
python3 tests/integration/tui_search_sort_chromium_pty_smoke.py
python3 tests/integration/tui_operations_chromium_pty_smoke.py
python3 tests/integration/tui_stabilization_chromium_pty_smoke.py
python3 tests/integration/tui_multitab_chromium_pty_smoke.py
python3 tests/integration/tui_domain_tree_chromium_pty_smoke.py
python3 tests/integration/tui_metrics_chromium_pty_smoke.py
python3 tests/integration/tui_native_groups_chromium_pty_smoke.py
python3 tests/integration/tui_native_groups_gecko_pty_smoke.py firefox
python3 tests/integration/tui_native_groups_gecko_pty_smoke.py zen
```

If hosted CI cannot reliably provide Chromium, these remain local/manual browser
integration checks and CI runs the deterministic/CI-safe suite above.

## Startup latency audit (local real Chromium + synthetic large snapshots)

```sh
python3 tests/integration/startup_latency_audit.py \
  --suite all --real-tabs 0,10,100 --repeats 3 --sizes 0,10,100,1000,5000 \
  --json-out /tmp/startup-audit.json
```

The audit sets `BLOODYTABS_STARTUP_TRACE` for Blood TUI/native-host monotonic
timestamps, injects `console.log` trace markers into a temporary copy of
`adapters/chromium` (captured from Chromium `--enable-logging=stderr`), and uses
temporary profiles/HOME only. It records launch→initial TUI frame separately
from launch→first populated frame, cold/warm/repeated/multi-instance cases and
synthetic 0–5,000 tab host/TUI pipelines. `startup_reconnect_smoke.py` is the
faster CI-safe regression for first snapshot, persistent host reconnect, idle
CPU and fd/thread stability.

## Local real-Firefox/Zen integration tests (Linux)

These require installed `firefox` and/or `zen-browser` binaries (override with
`FIREFOX_BIN`/`ZEN_BIN`) plus built `bloodytabs` and `bloodytabs-host`. They
create temporary profiles and temporary `HOME` directories, install the
unpacked `adapters/firefox` extension temporarily through Marionette (no
`geckodriver` or `web-ext` required), register the native host at
`$HOME/.mozilla/native-messaging-hosts`, and use only Python's standard library.
They never touch personal browser profiles or `~/.mozilla`.

```sh
python3 tests/integration/gecko_adapter_smoke.py firefox
python3 tests/integration/gecko_adapter_smoke.py zen
python3 tests/integration/gecko_move_reliability_smoke.py firefox
python3 tests/integration/gecko_move_reliability_smoke.py zen
python3 tests/integration/gecko_multi_profile_smoke.py firefox
python3 tests/integration/gecko_multi_profile_smoke.py zen
python3 tests/integration/native_group_gecko_smoke.py firefox
python3 tests/integration/native_group_gecko_smoke.py zen
python3 tests/integration/multi_browser_worker_smoke.py
```

`gecko_adapter_smoke.py` verifies real `browser_connected` family/ID/
capabilities, initial and correlated snapshots, real tab creation/update,
`set_pinned` command/response and `tab_pinned` event, plus Phase 3 background
non-activating `set_discarded false` wake preserving the active tab;
`external_discard_wake_chromium_smoke.py` verifies Chromium activation and
background reload wake paths, active/focus preservation and no `tab_activated`
for background wake; `operation_capability_probe.py` records the reproducible
real wake and group-move capability probes for Chromium/Firefox/Zen. `native_group_gecko_smoke.py`
verifies real native group capability detection (with and without `tabGroups`),
snapshots, event ordering/intermediate updates, all five group commands,
cross-window rejection, stale IDs, closures, reconnect, and Zen workspace
mirroring observations; `native_group_chromium_smoke.py` covers the equivalent
Chromium behavior plus multi-profile isolation. Zen's verified path and
experimental window-sync caveats are documented in `docs/ZEN.md` and BUGS.md
(BUG-056). `multi_browser_worker_smoke.py` drives the real TUI in `--multi`
mode with two concurrent fake native-host bridge connections and verifies
simultaneous snapshots, browser filter cycling, targeted command routing and
independent disconnect status. `tui_multi_browser_identity_pty_smoke.py` is the
dedicated deterministic M19 Phase 5 bridge PTY fixture: it uses two fake bridge
clients with colliding raw tab/window IDs to verify persistent full/compact/
tiny filter/all indicators and hidden-other-browser counts across 150×30,
110×24, 100×24, 80×24, 60×20, 44×12, 20×5 and 80×7 short-height resize,
non-clipping browser roster fallback/markers, `b` footer hints, marks/selection
restoration, browser-qualified window headers/Native Groups/move-picker
source+targets/skip context, Domain Tree/Resource views, and disconnect/offline/
retirement/reconnect identity refresh (deterministic wait loops, no arbitrary
sync sleeps). `tui_hierarchy_clarity_pty_smoke.py` is the corresponding hierarchy bridge PTY
fixture updated for M20 Phase 2: two browsers with long/colliding window/group
IDs exercise indentation-only Native/Domain hierarchy (no connector glyphs),
boundary browser badges/raw act titles, full baseline expansion via `L`, ASCII
`-`/`+` fold markers distinct from `▸`, collapsed-parent mark/visual counts,
empty/single-child groups, Domain Tree default-collapsed expand/collapse/filter
restore, and responsive 150/100/80/60/44/20-column and 30/24/20/12/7/5/4/3-row
layouts across Tree/Native/Flat/Resource without crashes or double-arrow rows.
`tui_accessibility_consistency_pty_smoke.py` is the M19 Phase 7 deterministic
PTY fixture: normal mock run verifies production mouse capture is disabled,
Flat marks/visual shapes round-trip, and Flat/Native Help + wide Native header
legends; a `NO_COLOR=1` run asserts no color SGR while shapes/counts remain
distinct; a two-browser fake-bridge `--multi` run exercises CJK/emoji/combining
browser/title/domain data, wide active-filter label, responsive 150/100/80/60/
44/20-column and 30/24/20/12/5-row resize sweep and clean terminal restore.
`tui_help_search_consistency_pty_smoke.py` verifies mode-specific contextual
Help, scrolling over wrapped rows, category switching, description search,
empty results, search Escape priority, keyboard isolation and resize behavior.
`tui_m20_phase1_interaction_pty_smoke.py` is the M20 Phase 1 deterministic PTY
fixture: mock scenarios exercise Backspace editing/empty exit/modal isolation,
`ACTIONS` search result mode with non-activating discard and focus-first Enter,
visual→marks→filter Escape priority and short-terminal search Escape; a
two-browser fake-bridge `--multi` scenario exercises persistent browser filter
across search dismissal, Domain Tree visual range/cancel preserving marks,
mixed cross-browser duplicate-ID marks dispatching scoped `set_pinned` commands
with no `activate_tab`, pending selection retention and completion cleanup.
`tui_m20_phase2_layout_hierarchy_pty_smoke.py` is the M20 Phase 2 deterministic
PTY fixture: mock scenarios cover idle-search removal, bottom Search/filter
slot at wide/compact/tiny sizes, hidden empty metric columns, ASCII
`+ New Window` selected alignment, Tree/Native indentation-only default
collapse, filter auto-reveal/manual restore and ACTIONS H/L query isolation; a
two-browser fake-bridge scenario covers footer roster/boundary identity/raw
titles, real per-tab metric update hiding/restoring columns through browser
filter, scoped/local window labels, Tree/Native default collapse/filter
restore, no repeated group/leaf browser prefixes, and zero browser commands
from expansion/filter toggles.
`tui_m20_phase3_operations_pty_smoke.py` is the M20 Phase 3 deterministic PTY
fixture: mock scenarios cover background search-ACTIONS wake, bulk-wake
rejection, Flat picker `+ New Group`/existing-group destinations and Native
group close-scope confirmation; two-browser bridge scenarios cover explicit
`GROUP [chr1]` ownership/no cross-browser targets, authoritative
`add_tabs_to_group` pending/completion, Native footer context gating on
browser/window/group/member rows, and group/window/domain close-confirmation
scope.
`multi_chromium_profiles_smoke.py` launches two
real headless Chromium profiles/extensions/native hosts concurrently, verifies
`2/2 connected`, distinct snapshots and `[chr1]`/`[chr2]` ownership badges, and
browser filter cycling in the real TUI. Native Groups Phase 4 PTY tests cover
real Chromium with/without `tabGroups`, real Firefox/Zen, permission-less
membership-only create/add/remove-tabs, metadata/update/remove-group rejection,
native collapse vs TUI fold, remove-group keeping tabs open, TUI reconnect and
multi-profile isolation. They use temporary profiles/HOME only and never touch
personal browser data.

## M20/M21 testing strategy

M20 Phase 1 interaction coverage is implemented in
`tests/unit/m20_phase1_interaction_tests.blood` and
`tests/integration/tui_m20_phase1_interaction_pty_smoke.py`; **M20 Phase 2
layout/hierarchy/collapse coverage is implemented** in
`tests/unit/m20_phase2_layout_hierarchy_tests.blood` and
`tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py`; **M20 Phase 3
operation consistency, background wake and Flat group destinations are
implemented and verified** in
`tests/unit/m20_phase3_operations_tests.blood`,
`tests/integration/tui_m20_phase3_operations_pty_smoke.py`,
`tests/bench/m20_phase3_operations_bench_tests.blood`, the real wake additions
in `external_discard_wake_chromium_smoke.py`/`gecko_adapter_smoke.py`, and the
reproducible `operation_capability_probe.py`. Phase 1–3 are listed
above alongside updated responsive/hierarchy/multi-browser/help/accessibility
suites. Phase 3 verified non-activating background wake on Chromium, Firefox
and Zen; explicit close scopes and Native footer context gating (PI-04);
same-window Flat group/`New Group` destinations with capability, ownership,
ambiguity, pending and partial-failure/retry safety; whole-group move probes
(Chromium/Firefox reliable, Zen fails/mirrors per BUG-056, not exposed).
Remaining M20/M21 work is not implemented; until corresponding tests exist, do
not claim these checks passed:

- **Future capability probes:** mute, window-close, group-move exposure, URL
  navigation, copy/create/duplicate work requires real-browser
  Chromium/Firefox/Zen probes in isolated temporary profiles/HOME before
  capability flags or protocol additions are promised; unsupported/fallback
  paths need explicit tests.
- **Benchmark reproducibility standard:** when consolidating benchmarks (no
  `benchmarks/` directory exists yet), record git commit/dirty state, app/
  extension/protocol/toolchain versions, date, OS/kernel/arch, CPU/memory/load,
  build profile, terminal/screen size, seed/dataset sizes, synthetic vs real
  browser and browser versions, plus warmup/repeats and raw samples with
  median/p95/variance and RSS/HWM. Compare only similar environments, label
  noise, never invent thresholds, and keep real-browser runs isolated from
  personal profiles.

## Performance baseline

`tests/integration/performance_baseline.py` measures the built mock TUI's
startup, idle CPU/RSS and input-to-render latency. Release Blood benchmarks
measure search/sort and snapshot/event reconciliation. Record actual results and
environment in `docs/PERFORMANCE.md`; do not invent measurements.

```sh
python3 tests/integration/performance_baseline.py
METRICS_TEST_INTERVAL_MS=2000 python3 tests/integration/chromium_metrics_smoke.py
python3 tests/integration/native_group_performance_smoke.py
```

## Manual PTY / application checks

```sh
./bloodytabs --mock
```

Verify actual rendering, resizing, key behavior, overlays, resource dashboard,
clean exit and terminal restoration after UI changes.
