# Changelog

All notable changes to BloodyTabs are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

No tagged releases have been published yet. The application package is currently
`0.1.0` in development; the Chromium extension is currently `0.5.0` and the shared Firefox/Zen extension is `0.2.0`.

## [Unreleased]

### Fixed

- Licensing finalization: replaced the project MIT `LICENSE` copyright-holder
  placeholder with the maintainer-authorized `Copyright (c) 2026 Hamzah
  Shahbaz Khan`, added `THIRD_PARTY_NOTICES.md` reproducing pinned Blood MIT,
  Unicode License V3, notcurses Apache-2.0 and Ghostty MIT notices with
  attribution/scope/limitations, and updated packaging validation/tests and
  licensing documentation without weakening placeholder/missing-notice refusal
  checks or creating a release artifact.
- M18 Phase 2 native-host manifest validation (BUG-081): installer
  `--check`/ownership verification now parses and validates JSON manifest shape
  and required browser-specific fields instead of only matching marker text;
  truncated/malformed manifests are rejected explicitly and are not reported
  valid or silently overwritten. Release packaging now also requires and
  includes a maintainer-approved `THIRD_PARTY_NOTICES.md`; missing/empty notice
  files block release packaging alongside the unresolved `LICENSE` placeholder.
  Added real-browser temporary-profile installation verification for Chromium,
  Firefox, and Zen.
- M18 native-host installer hardening (BUG-080): Linux Chromium/Firefox/Zen
  installers now refuse symlinks, directories, and unrecognized existing
  manifests instead of overwriting them, write JSON-escaped manifests atomically
  with mode `0644`, support `--help`, `--check`/`--status`, `--host`, and safe
  `--uninstall`, and treat missing manifests as an idempotent uninstall no-op.
  Added aggregate installation diagnostics and isolated installer/package
  tests covering idempotency, upgrades, permission failures, symlinks, and
  unrelated-file preservation.
- M17 end-to-end reliability audit (BUG-075..079): core now enforces
  source-attributed ownership for snapshots/events and rejects unknown,
  disconnected/grace, or retired sources; prevents replacement aliases and
  deferred caches from capturing reused raw tab IDs; scopes selection/marks/
  visual/overlay references to their owning browser; and remaps Native Groups
  overlay targets on tab replacement. Added deterministic adversarial/seeded
  state-machine/stress tests, transport fault-injection coverage, and recorded
  real Chromium/Firefox/Zen lifecycle/multi-profile runs. BUG-056/057/065 were
  preserved unchanged.
- M16 cross-browser adapter reliability (BUG-070..074): both adapters validate
  `tabs.move` results and reject no-op/clamped placements; core targets valid
  destination pinned-block indices; stale queued events from replaced native
  ports are dropped; Gecko republishes actual unpinned state after new-window
  moves; Chromium normalizes transient negative indices to protocol `null`.
  Protocol v1 and browser-specific move semantics remain unchanged.
- M15 Zen snapshot/state reconciliation (BUG-066..069): the shared Gecko adapter
  tracks observed browser-session tab IDs and uses supported `tabs.get` checks
  so reconnect/snapshots retain known inactive-workspace tabs; browser identity
  moved to browser-session storage; unsafe inactive-workspace mutations are
  rejected with `command_failed`; inactive group removal uses verified tracked
  members. BUG-065 remains open; no undocumented Zen APIs were used.
- Milestone 13 lifecycle and resource-bound reliability (BUG-063/BUG-064):
  browser instances now use explicit Connected → Disconnected grace → Retired
  lifecycle with deterministic monotonic deadlines (default 30 s, env
  `BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100 ms–1 h), same-ID reconnect
  cancellation, bounded retirement cleanup of tabs/groups/pending/outbound/
  move/overlay/selection/cache state, duplicate-raw-ID isolation and
  independent-family-profile preservation. The TUI bridge worker now hard-caps
  live connections (default 16, env `BLOODYTABS_MAX_BRIDGE_CONNECTIONS`,
  clamped 2–64) and per-connection pending outgoing bytes (default 2 MiB, env
  `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped 4 KiB–64 MiB) with overflow-safe
  accounting, partial-write/WouldBlock compaction, slow-peer-only disconnect,
  bounded accept/outbound work per poll, 64 KiB chunked input reads against the
  existing 16 MiB frame limit and cleanup on all close/error paths. Added
  `browser_lifecycle_tests.blood`, `bridge_limits_tests.blood`, framing boundary
  coverage, `browser_lifecycle_smoke.py` and `bridge_limits_smoke.py`; updated
  architecture/protocol/testing/performance/browser lifecycle docs.
- Post-Milestone 12 reliability and product audit (BUG-058–BUG-062):
  owner-scoped browser identity/reconciliation and pending/error/selection
  handling across duplicate raw tab/window/group IDs; targeted snapshot
  validation, unchanged-snapshot alignment, browser-scoped replacement
  aliases/deferred events/cache cleanup and capability refresh; stale
  single-browser filter reset, snapshot group-removal overlay warning, Domain
  Tree clamped-filter return key and Native Groups node-action fallback;
  exact-window native-group duplicate/ambiguity handling, stale overlay target
  revalidation, tombstone/collapse-key bounds and mock close/restore/promotion/
  no-op-update fidelity; strict non-empty required IDs and Blood/JS validator
  error alignment; and transport/native-host resilience for unnamed probe
  closes, duplicate same-browser reconnects, invalid UTF-8/frame lengths, TUI
  write/frame failure reconnects and replaced-socket shutdown cleanup. Added
  regression coverage in unit/protocol/mock suites and
  `protocol_compat_smoke.py`, `native_host_pipe_smoke.py`,
  `transport_resilience_smoke.py` and `multi_browser_worker_smoke.py`; refreshed
  real-browser/PTY/performance measurements in `docs/PERFORMANCE.md` and
  backlog status in `BUGS.md`/`ROADMAP.md`. Existing BUG-056 Zen workspace
  limitation remains open and BUG-057 cross-instance move/reorder skip
  semantics are preserved; the two limitations recorded at that audit
  (BUG-063 retired disconnected instances retained and BUG-064 bridge
  connection/outgoing-queue hard caps) were subsequently resolved in Milestone
  13.

### Added

- M18 release-readiness tooling and documentation: aggregate Linux registration
  diagnostics (`scripts/check-installation.sh`), deterministic unsigned
  extension packaging (`scripts/package-extensions.sh`), deterministic local
  release-bundle packaging with SHA-256 checksums that refuses to run while the
  `LICENSE` copyright-holder placeholder remains unresolved
  (`scripts/package-release.sh`), `docs/TROUBLESHOOTING.md`, and
  `tests/integration/release_tooling_smoke.py`. CI now validates shell syntax,
  extension JavaScript/manifest metadata, installer/package behavior, and local
  documentation links. No protocol or Blood core runtime behavior changed.
- M17 reliability regression and stress coverage: deterministic adversarial
  identity/source/alias/ambiguity scenarios, seeded tab/group model state
  machines, stress benchmarks, transport/resource fault injection, and new
  real-browser lifecycle/multi-profile smoke harnesses.
- Milestone 12 Phase 4 Native Groups TUI: separate Native Groups view (`T`)
  preserving Flat/Domain Tree behavior and shared search/sort/query state,
  Browser → Window → Native group → member tabs plus ungrouped-tab hierarchy,
  multi-browser ownership badges, stable selected/return keys across
  filtering/sorting/snapshots/membership changes, duplicate raw ID isolation,
  unknown/orphan membership/metadata states and ambiguous duplicate-group-ID
  detection (Zen window-sync) that blocks unsafe operations explicitly.
  Added derived `NativeGroupsCache`/flattened nodes, TUI-only `h/l/Enter/arrow`
  fold state stored separately from browser-native collapsed state, `z` via
  `update_tab_group` with non-optimistic pending confirmation, capability-gated
  create/rename/color/add-picker/remove-tabs/remove-group actions and overlays,
  membership-only create/add/remove-tabs without metadata, explicit add-target
  disabled reasons/pending checks, removal confirmation stating all member tabs
  stay open, honest empty/disconnected/unsupported/no-match/narrow layouts and
  external-removal/disconnect/reconnect handling. Added Blood unit suite
  `native_groups_view_tests.blood`, deterministic mock and bridge PTY suites
  (`tui_native_groups_mock_pty_smoke.py`,
  `tui_native_groups_bridge_pty_smoke.py`), real Chromium/Firefox/Zen PTY suites
  (`tui_native_groups_chromium_pty_smoke.py`,
  `tui_native_groups_gecko_pty_smoke.py firefox|zen`) with permission-less,
  remove-keeps-tabs-open, reconnect and multi-profile coverage, and release
  `native_groups_view_bench_tests.blood` measurements (1,000/50, 5,000/500
  mixed and two-browser shapes) recorded in `docs/PERFORMANCE.md`. Updated
  lifecycle/event/state/move integration and Phase 4 docs/README/roadmap/bugs.
- Milestone 12 Phase 3 real browser native tab groups: Chromium `0.5.0` and
  shared Firefox/Zen `0.2.0` manifests request the minimal `tabGroups`
  permission (with existing permissions preserved); runtime per-instance
  capability detection for all ten flags using permission state, `Tab.groupId`
  membership, `tabGroups` query/get/events and `tabs.group`/`tabs.ungroup`
  (including no-permission fallback and explicit unsupported errors);
  scoped group metadata and tab membership snapshots with `groups: []` vs
  omitted metadata semantics; Chromium/Firefox/Zen group event mapping for
  create/update/remove and `tabs.onUpdated` membership changes (Chromium
  membership-before-create ordering; Gecko create-before-membership and
  intermediate metadata update convergence; duplicate/stale suppression,
  snapshot state seeding, invalid/negative tab-ID filtering and tolerant
  `onRemoved` argument handling); all five group commands with same-window
  validation and immediate revalidation, explicit validated `windowId` on
  create, field-specific metadata updates, removal by ungrouping current members
  via `tabs.ungroup` while keeping tabs open, closure/race handling, structured
  `stale_group_id`/`stale_tab_id`/`unsupported_capability`/`command_failed`
  errors with `group_id`/`tab_id` context, and strict Blood/JS validator
  alignment. Added real Chromium/Firefox/Zen native-group integration suites
  (`native_group_chromium_smoke.py`, `native_group_gecko_smoke.py`),
  measurement-only `native_group_performance_smoke.py`, permission/reload and
  verified capability/event/command/cross-window documentation, and Zen
  workspace-mirroring investigation (default window sync can expose mirrored
  group/tab state with the same raw group ID in multiple windows; remains
  unsupported/experimental under BUG-056). Existing Phase 2 mock/core behavior,
  protocol v1 compatibility, and Native Groups TUI deferral to Phase 4 remain
  intact.
- Milestone 12 Phase 2 core native tab groups: browser-instance-scoped
  `NativeTabGroup` state/index with derived `Tab.group_id` membership semantics
  (unknown vs ungrouped explicitly separated); scoped snapshot reconciliation
  preserving metadata when unavailable and honoring explicit empty metadata;
  group create/update/remove events with Chromium/Gecko ordering, intermediate
  Gecko updates, duplicates, stale/orphan/wrong-instance handling and
  disconnect/reconnect; pending operations for all five group commands with
  capability prerequisites, response/event authoritative confirmation,
  cross-browser/cross-window rejection, timeout/disconnect cleanup, removal
  without closing tabs and partial-closure reporting; deterministic mock group
  lifecycle, failure injection, external emitters, Gecko/Chromium ordering and
  capability-masked snapshots; `is:grouped`, `is:ungrouped` and `group:<text>`
  search filters with cached row metadata and query invalidation. Added native
  group unit/mock/benchmark suites and docs; real adapters still report group
  capabilities false until Phase 3 and the Native Groups TUI remains Phase 4.
- Milestone 12 Phase 1 native tab group protocol contracts: `NativeTabGroup`,
  strict `TabGroupColor` palette, optional `Tab.group_id`, optional
  `tab_snapshot.groups` distinguishing absent/empty/populated metadata,
  `tab_group_created`/`tab_group_updated`/`tab_group_removed` events,
  `create_tab_group`/`update_tab_group`/`remove_tab_group`/`add_tabs_to_group`/
  `remove_tabs_from_group` commands, `command_response.tab_group_id`,
  `stale_group_id` plus optional `ProtocolError.group_id`, and ten independent
  group capability flags defaulting false. Chromium and Firefox/Zen strict
  validators and protocol compatibility checks are aligned; browser/mock
  behavior remains unimplemented in this phase.
- Startup/first-snapshot latency optimization and instrumentation: persistent
  native hosts now stay attached to the browser across TUI absence/restart,
  wait event-driven for the TUI Unix socket (Linux inotify + existing poller;
  bounded fallback polling elsewhere), cache/replay browser-connected and
  capabilities state, and avoid the extension's 1-second reconnect timer on
  normal TUI launch/restart. Added opt-in `BLOODYTABS_STARTUP_TRACE` monotonic
  phase tracing in TUI/worker/host, `tests/integration/startup_latency_audit.py`
  (real cold/warm/repeated/multi-instance Chromium + synthetic 0–5,000 tab
  single/multi and slow-instance independence measurements), CI-safe
  `startup_reconnect_smoke.py`, native-host waits/reconnect regression tests,
  and before/after methodology/results/limitations in `docs/PERFORMANCE.md`.
  Warm browser-first TUI launch to first populated frame dropped from
  ~0.6–1.0 s (timer-phase dependent) to ~20–32 ms for 0–100 tabs and ~22 ms for
  two simultaneous Chromium profiles; idle CPU/fd/thread counts remained flat.
- Milestone 11 Multi-Browser Architecture: `BrowserInstance` state and helpers
  separating browser family from stable instance identity; multiple concurrent
  Chromium/Firefox/Zen instances with independent snapshots, events, ownership,
  pending operations/move sequences, capabilities, connection status, errors,
  reconnects, focused windows, metrics and sampling. Source-attributed core
  entrypoints and concurrent Unix-socket bridge worker (one poller, independent
  connection buffers/partial writes, internal targeted outbound routing) preserve
  protocol v1 compatibility; optional `browser_connected.browser_family` is
  omitted when unset with deterministic metadata fallback. Mixed-browser bulk
  operations execute supported tabs and report explicit skipped/unsupported/
  disconnected counts while retaining selection. UI adds multi-instance
  connected/total badges, `LINK n/m connected`, `b` browser filter cycling in
  flat/tree/visual/resource views, `[chr1]`/`[ffx2]` row and Domain Tree group
  ownership tags, and per-instance resource dashboard identity. Added shared
  Gecko Firefox/Zen MV3 adapter (`adapters/firefox/`, runtime Zen detection via
  `getBrowserInfo().zen`, storage.local profile identity, `tabs.update` pin,
  verified discard/wake and sessions restore), Firefox/Zen host install scripts,
  `--multi` mode alias, real Firefox 162.0.2 and Zen 1.28b Marionette/native-host
  smoke verification, two-connection TUI worker smoke verification, real
  two-Chromium-profile concurrent TUI verification, multi-browser unit coverage,
  and browser compatibility documentation (`docs/BROWSERS.md`,
  `docs/FIREFOX.md`, `docs/ZEN.md`). Zen default window-sync/workspace behavior
  remains explicitly experimental (BUG-056); cross-instance move/reorder skips
  other-instance tabs (BUG-057).
- Milestone 10 Domain Tree Mode: separate file-explorer-style view (`t`)
  grouping tabs by browser-scoped registrable domain with `std.url` host/IDNA
  normalization, curated multi-label public/private suffix heuristic, explicit
  localhost/IPv4/IPv6/non-HTTP-scheme/unknown handling, expandable/collapsible
  groups, hierarchy navigation (`j/k`, `h/l`, `Enter`, `gg/G`, PageUp/PageDown),
  group counts/metadata, responsive rendering, search/filter-aware visible vs
  total counts, tab sort integration inside groups and stable selection across
  mode/filter changes. Group-level close, pin/unpin, discard and move reuse the
  existing batch/confirmation/move-sequence infrastructure (including the
  256-pending cap, eligibility skips, partial failures and authoritative
  confirmation), with `Space` marking all tabs in a domain or a leaf tab.
  Added domain parser/unit/randomized cache-invariant tests, mock and real
  Chromium PTY coverage, domain tree benchmarks, and
  `docs/DOMAIN_TREE.md`/architecture/performance/README documentation.
- Lifecycle, protocol and memory performance optimization: strict single-pass
  `std.json.Pull` fast path for validated `tab_snapshot` decoding with exact
  generic fallback, byte-preserving validated native-host forwarding,
  same-ID/empty snapshot replacement-inference fast paths, move-based compact
  tab vector capacity, exact-capacity row caches, release/trim of oversized
  row/map/visible/selection storage on shrink/clear, wakeable mock shutdown via
  sink closure, and deadline-based mock worker waits (200 ms tick cap, fewer
  idle wakeups). Preserves protocol v1 validation/error reporting, framing and
  message-size limits, pending/selection reconciliation, capability rewrites
  and mock/Chromium lifecycle semantics. Added focused protocol/lifecycle
  benchmarks and unit/integration memory/host/host-lifecycle audits with
  before/after data in `docs/PERFORMANCE.md`; lone-Esc terminal timeout remains
  a documented dependency-owned limitation.
- Search, filtering and sorting performance optimization: cached query plans
  with exact-query reuse, precomputed window-filter matches, cheap filters
  before fuzzy scoring, tier-preserving early scoring/index shortcuts and
  per-rebuild browser/status/window score preparation, compact title/domain
  sort keys with exact fallback and lazily cached rank groups, sortedness
  prechecks, and explicit per-field active-search event invalidation. Preserves
  exact match tiers/weights, deterministic ties, missing/zero timestamps,
  pinned/active/chronological semantics, stable selection and window-section
  behavior. Added focused search/sort optimization tests and benchmarks with
  before/after measurements in `docs/PERFORMANCE.md`.
- Stable tab-ID indexing and selection/membership performance optimization:
  persistent O(1) tab-ID index maintained with structural row rebuilds,
  single-pass in-place selection pruning/consumed-ID cleanup, set-based visual
  conversion/dedup, and per-frame visible membership sets for large-selection
  rendering. Preserves visual-vs-Space mark semantics, replacement remapping,
  partial failures, move-picker behavior and protocol v1. Added focused
  selection-index benchmarks and deterministic invariant tests with before/after
  evidence in `docs/PERFORMANCE.md`.
- Deep snapshot/event performance optimization: linear temporary-set/map
  snapshot replacement detection (no quadratic ID scans or full old-snapshot
  clone), unchanged-snapshot fast path that preserves pending reconciliation,
  faster window-aware row cache construction, and incremental field/window
  updates for non-structural tab events. Preserves protocol v1, event ordering,
  replacement aliases, selection/move semantics and authoritative confirmations.
  Added focused reconciliation benchmarks/tests and updated performance/roadmap
  documentation with before/after measurements.
- Comprehensive Milestone 9.1 performance audit harnesses: release Blood
  benchmarks across 100–10000 tabs, 1–100 windows, workload shapes, rendering,
  selection, metrics, protocol and deterministic churn; a built-binary PTY
  lifecycle/input/soak audit; and a fake-bridge TUI IPC audit for snapshots,
  events, bursts, delayed responses and reconnects. Baseline results,
  identified bottlenecks, limitations and the prioritized M9.2–M9.5 plan are
  recorded in `docs/PERFORMANCE.md` and `ROADMAP.md`.
- Refined move-window picker with consistent aligned destination rows for
  existing windows and `New Window`, stable destination identity, source/active
  context, cached tab/pinned counts, responsive narrow layouts, full picker
  keyboard navigation (`gg`/`G`, Home/End, viewport PageUp/PageDown), live
  metadata refresh, explicit warned fallback when a selected destination
  disappears, clear already-destination skip reporting, and dedicated unit,
  mock-PTY and 1/5/20/100-window/100–5000-tab performance coverage.
- Compact browser-window section headers in the flat tab list with stable
  `WINDOW <id>` fallback labels, visible/total tab counts, pinned counts,
  `continued` markers for interleaved global sorts and text `ACTIVE` markers;
  headers are derived from cached tab/window state, stay out of tab navigation,
  and preserve global sort order.
- Bidirectional chronological tab sorting using browser `lastAccessed` values:
  `Recent` (`recent ↓`, newest→oldest) and new `Oldest` (`oldest ↑`,
  oldest→newest), with deterministic physical-order ties, missing timestamps
  last, clear UI labels/help, filtered-search compatibility, stable selection
  under visual/Space marks, 5000-tab coverage, real Chromium timestamp
  verification and a dedicated sort benchmark.
- Navigation polish: `gg`/`G` and Home/End first/last visible jumps,
  viewport-derived overlapping PageUp/PageDown movement (including visual
  ranges and move-picker navigation), terminal resize-aware layout height,
  pre-filter cursor restoration when clearing search, and a repeatable
  navigation benchmark across 100–5000 tabs.
- Real resource monitoring dashboard (`r`) with Linux native-host `/proc`
  browser/process-tree CPU, memory, process count and process sorting, plus
  deterministic mock metrics and real Chromium integration coverage.
- Direct visual-mode actions (`x`, `p`, `s`, `m`, `u`, `J`/`K`) and bulk
  move/reorder with authoritative confirmation and partial-failure reporting.
- Architecture audit and module layout under `core/`, `domain/`, `protocol/`,
  `transport/`, `adapters/`, `platform/` and `ui/`.
- Open-source project documentation (`README.md`, `CONTRIBUTING.md`,
  `SECURITY.md`, `CODE_OF_CONDUCT.md`, `docs/ARCHITECTURE.md`,
  `docs/TESTING.md`, `docs/VERSIONING.md`, `docs/LICENSING.md` licensing audit,
  issue/PR templates, `.editorconfig` and CI workflow).
- Repeatable performance baseline (`tests/integration/performance_baseline.py`,
  event benchmark, `docs/PERFORMANCE.md`).

### Changed

- M18 release documentation and CI consistency: corrected `SECURITY.md`
  verified versions and extension permissions (`tabGroups` included),
  backfilled M14–M17 changelog history, reconciled README release/install/
  unsupported-platform statements, and updated browser/versioning/licensing/
  platform/testing/troubleshooting docs without claiming release readiness.
- M14 cross-instance and workspace investigation (report only): verified that
  WebExtension move/reorder is same-instance/profile only, documented
  URL-recreation copy limitations and Design C explicit Copy-to-browser as a
  separate future feature, and confirmed Zen window-sync/workspace identity
  limits (BUG-056/057/065). No production or protocol changes were made.
- Extracted mock adapter tests from production sources into
  `tests/mock/mock_adapter_tests.blood`; organized Blood tests into
  `tests/unit/`, `tests/protocol/`, `tests/mock/` and `tests/bench/`.
- Split oversized core/UI files into responsibility-focused modules without
  changing protocol or behavior.
- Installation helper derives the extension version from the manifest and no
  longer prints a stale version.

### Fixed

- Milestone 12 Phase 3 capability correction: `tab_group_remove` is enforced
  as `metadata && tabs.ungroup && membership` in both Chromium and shared
  Firefox/Zen detection and capped by `metadata` again at emitted
  `capabilities()` serialization, so no permission-less browser instance can
  advertise `tab_group_remove=true`; permission-enabled instances still report
  it true, membership-based create/add/remove-tabs remain independent, and
  core metadata/remove gating plus adapter/mock `unsupported_capability` error
  paths now have explicit regression assertions. Documentation capability
  matrix/notes state the same contract.
- Post-M11 reliability audit: delayed restore responses now resolve replacement
  aliases so successful restores confirm the replacement tab instead of timing
  out (BUG-044); mock disconnects drop queued delayed commands/events/metrics
  and metrics snapshots require a connected, metrics-capable browser
  (BUG-051); mock `set_discarded(false)` now wakes/activates/focuses like
  Chromium (BUG-052); Chromium and Firefox/Zen extension validators reject
  unknown envelope/payload/`ProtocolError` fields and invalid error codes like
  the Blood host (BUG-055); zero-tab online/offline empty states show honest
  waiting/quit guidance instead of filter-miss text (BUG-040); the wide summary
  no longer shows the stale Milestone 6 label (BUG-041); and the active search
  caret renders at the editable cursor position (BUG-054). Zen window-sync
  (BUG-056) and cross-instance move/reorder (BUG-057) remain documented
  limitations.
- Milestone 11: browser metadata changes refresh per-tab cached search text;
  targeted snapshot replacement preserves other instances; source-attributed
  events reject wrong-owner mutations; duplicate raw tab/window IDs across
  instances are isolated; per-instance disconnect no longer fails unrelated
  pending operations; outbound commands route to their owning browser instance;
  Chrome/Firefox/Zen extension version and protocol compatibility checks now
  cover both adapters. Updated legacy single-browser restart tests to signal
  disconnect before a new browser ID (new IDs while another instance stays
  connected are additional instances by design).
- Milestone 10 prerequisites: `BrowserConnected` metadata changes rebuild
  active browser-text search results, and structural `tab_updated` events with
  optional/missing indices reconcile peer indices consistently (BUG-038,
  BUG-039). BUG-044 remains documented unchanged.
- Post-M9 product audit fixes: bulk close/pin/discard now count IDs beyond the
  256-pending-operation cap as skipped and report partial warning status
  instead of silently dropping work under a success message; bulk pin skips a
  tab with an in-flight opposite pin before its cached-state success shortcut,
  preventing false success/consumed selection while final browser state
  contradicts the operation. Kitty key-release events are ignored so `gg` and
  repeated-Enter confirmation suppression work on release-reporting terminals;
  modified Ctrl-C overmatching is tightened and resource-view `?` help accepts
  shifted symbols. An invalid bridge frame now disconnects only that connection
  so the Chromium worker keeps accepting reconnects; socket sends loop over
  partial writes; the listener only replaces stale Unix sockets owned by the
  current user and never unlinks arbitrary non-socket paths. Browser-derived
  titles/domains/queries/status/process labels are terminal-sanitized, and long
  resource process-type padding is fixed. Added randomized mixed-event/search/
  sort regression coverage, transport resilience smoke coverage and documented
  remaining audit findings in `BUGS.md`.
- Move picker no longer silently retargets Enter after the selected destination
  window disappears, no longer rebuilds window targets by scanning all tabs,
  and now reports direct single-tab moves to a tab's current window as a clean
  skip; sequential move ordering, duplicate-dispatch guards, partial-failure
  selection preservation and capability-gated `New Window` remain intact.
- Navigation clears and restores cursor identity predictably across
  filtering/sorting/events: original tabs are restored when a filter is
  cleared, page steps match the rendered viewport, and visual-mode navigation
  no longer rescans all tabs/builds full selection arrays per cursor move.
- Selection lifecycle now consumes only successfully acted tab IDs: bulk and
  move/reorder operations preserve failed/skipped selections on partial or
  total failure, full success exits visual mode to base, restore preserves
  independent Space marks, pending/reconnect/replacement/closure races keep
  selection accurate, and repeated confirmation keys cannot dispatch twice.
- Externally/browser-discarded active/focused Chromium tabs now wake reliably
  (`w`/`set_discarded:false`) by explicitly reloading a tab that remains
  discarded after activation/focus; active+discarded tabs display as Sleeping.
- Documentation references/benchmark duplication and project versioning guidance
  no longer drift across documents.

### Licensing

- M18 packaging/licensing audit: extension archives contain only
  project-authored `manifest.json`/`background.js`; local release bundles
  include `LICENSE` and documented release notices, and release-bundle
  packaging refuses to run while the copyright-holder placeholder remains.
  Compiled binary distribution still requires the upstream Blood/third-party
  notice audit documented in `docs/LICENSING.md`; no third-party components are
  currently redistributed by the source repository.
- Selected the MIT License and added `LICENSE` (copyright holder subsequently
  finalized as Hamzah Shahbaz Khan; see above). Documented dependency/artifact
  licensing and future binary-notice policy in `docs/LICENSING.md`; third-party
  notices for pinned binary components are now recorded in
  `THIRD_PARTY_NOTICES.md`.
