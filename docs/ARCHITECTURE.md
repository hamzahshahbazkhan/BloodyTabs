# BloodyTabs Architecture

## Structure audited before Milestone 8.2 refactor

BloodyTabs is a single Blood package (`package.blood`, namespace `bloodytabs`)
with a host entrypoint in namespace `bloodytabs.host`, a plain-JavaScript MV3
browser extension, Python integration harnesses and shell installation support.

Before the Milestone 8.2 refactor (recorded here as historical audit), production
Blood sources, tests and mock fixtures were mostly flat in the repository root:

| Area | Files | Notes |
| --- | --- | --- |
| Domain model | `tab.blood` | Tabs, capabilities and metric sample types |
| Protocol | `protocol.blood` | v1 envelope/message codecs, validation, request tracker |
| Core state/events | `model.blood` | `AppState`, rows, sort/search integration, event reconciliation (`apply_envelope`) |
| Core operations | `operations.blood` | Selection/visual mode, async pending ops, batches, move sequences, move picker, close confirmation and command dispatch |
| Search | `search.blood` | Query parsing, fuzzy matching and scoring |
| Resource metrics | `metrics.blood`, `linux_metrics.blood` | Metric freshness/formatting/process sort plus Linux `/proc` collector |
| TUI | `app.blood` | Rendering, overlays, resource dashboard and key/event handling |
| Application runtime | `main.blood`, `host_main.blood`, `adapter_ipc.blood`, `chromium_client.blood`, `native_framing.blood`, `native_host.blood` | Entrypoints, worker/runtime loops, Unix socket bridge, native messaging framing and host bridge |
| Mock adapter | `mock.blood`, `mock_adapter.blood`, `mock_runtime.blood` | Fixture, deterministic transport and embedded tests |
| Browser adapter | `adapters/chromium/background.js`, `manifest.json` | Thin Chromium MV3 adapter |
| Tests | Root `*_tests.blood`, `*_bench_tests.blood`, `tests/integration/*.py` | Blood tests mixed at root; mock adapter tests embedded in production file; Python integration scripts grouped by naming convention |

### Existing architectural boundaries

- `tab.blood` is domain data only (plus JSON derives) and does not depend on
  browser, TUI or runtime code.
- `protocol.blood` depends on domain types and encodes/decodes the versioned v1
  browser protocol; it has no browser implementation details.
- Browser-specific translation lives in `adapters/chromium/background.js`.
- Mock mode uses the same JSON protocol boundary as Chromium mode.
- `linux_metrics.blood` already keeps Linux `/proc` parsing/collection separate
  from platform-independent metric formatting/freshness in `metrics.blood`.
- TUI runtime I/O is kept off the render path by background worker tasks and a
  bounded inbox/wake channel.

## Problems found

1. **Oversized files with mixed responsibilities:** `operations.blood` (2455
   lines), `mock_adapter.blood` (1800), `model.blood` (1440) and `app.blood`
   (1241) each mix several independent concerns.
2. **Unclear state ownership:** `AppState` combines domain data, visible/sort
   state, input/mode state, protocol pending requests, mock/move/confirm overlay
   state, metrics and errors. Mutations are spread across model, operations,
   selection, metrics and TUI code.
3. **Conceptual cycles:** `model` calls operation confirmation helpers while
   `operations` and `metrics` depend on `AppState` and model helpers; all files
   share one flat namespace, making dependency direction hard to review.
4. **Test code mixed with production:** `mock_adapter.blood` contains ~630 lines
   of tests after the production transport; Blood tests are flat at root.
5. **Mixed TUI concerns:** `app.blood` contains retained-frame drawing, base
   table/overlay rendering, resource dashboard rendering, message handling and
   keyboard dispatch.
6. **Overlay/picker responsibilities inside operations:** move target
   construction, overlay navigation/refresh/confirmation and close confirmation
   live in the same file as pending-operation lifecycle and command dispatch.
7. **Platform coupling hidden in transport:** `native_host.blood` directly owns
   `LinuxMetricsCollector` and host timer state; the boundary works today but
   should be documented and kept isolated for future macOS/Windows collectors.
8. **Browser-mode naming in runtime:** `main.blood` has hardcoded mock/chromium
   modes and `chromium_client.blood`/`native_host.blood` are named for the first
   adapter family; generic adapter boundaries will be needed for Milestone 11.
9. **Duplicated logic/helpers:** test state builders and mock helpers repeat
   across test files; tab metric formatting (`model.blood`) partially overlaps
   resource metric formatting (`metrics.blood`); installation/launch/test
   commands are repeated across docs with drift (for example stale extension
   version text in `scripts/install-chromium-host.sh` and duplicate benchmark
   tables in `docs/SEARCH.md` vs `docs/PERFORMANCE.md`).
10. **Visibility gaps for tests:** mock transport lifecycle emitter methods are
    private only because tests lived in the same file; separating tests requires
    a deliberate public mock-test API.
11. **Unused scaffold directories:** empty `src/app`, `src/browser`, `src/platform`,
    `src/tabs`, `src/ui`, `tests/protocol`, `tests/tabs` directories exist but
    contain no tracked implementation.
12. **Missing open-source/project infrastructure:** no `README.md`,
    `CONTRIBUTING.md`, `CHANGELOG.md`, `SECURITY.md`, `.editorconfig`, CI
    workflow, release/versioning policy or license file; no explicit licensing
    or dependency-license policy; package version (`0.1.0`) and extension
    version (`0.5.0`) follow the separate release policies documented in
    `docs/VERSIONING.md`.

## Target structure

Blood supports internal subfolders in one package/namespace without extra
package manifests or runtime dependency overhead. Keep one `bloodytabs` package
and namespace for the current tightly coupled core/protocol/TUI types; use
folders to make responsibilities reviewable, while avoiding pointless tiny
files or artificial package boundaries.

```text
core/
  state.blood          # AppState, row cache, sort/search integration, selection state
  events.blood         # Protocol event reconciliation (snapshots, replacement, closures, moves)
  operations.blood     # Async pending operations, batches, command dispatch, confirmations
  selection.blood      # Space marks, visual range, selection prune/sync helpers
  move.blood           # Bulk move/reorder sequences + move picker/refresh/confirmation
  search.blood         # Fuzzy parsing/matching/ranking
  metrics.blood        # Metric model helpers, freshness, formatting, process view logic
  domain_tree.blood    # Derived Domain Tree cache, navigation, group action IDs, incremental invalidation
  native_groups.blood  # Native group identity, metadata/membership helpers, row/search caches
  native_groups_view.blood # Native Groups TUI cache/hierarchy/navigation/incremental updates
  native_groups_overlay.blood # Native Groups modal dialogs/pickers/confirmations/actions
domain/
  tab.blood            # Tabs, metrics model, capabilities
  domain.blood         # URL/host normalization, registrable-domain heuristic and special-host classification
protocol/
  protocol.blood       # v1 envelope/message schema, validation, codec, request tracker
transport/
  framing.blood        # Native Messaging framing
  ipc.blood            # Socket path/listener helpers
  native_host.blood    # Host bridge + host sampling loop
  chromium_client.blood# TUI background bridge worker
adapters/
  chromium/            # MV3 extension (JS) + manifest
  mock/
    fixture.blood      # Deterministic mock tab/metric fixture
    adapter.blood      # MockTransport implementation (production only)
    runtime.blood      # Mock worker driver
platform/
  linux/
    metrics.blood      # Linux /proc process-tree collector
ui/
  app.blood            # Retained TUI draw composition, base panels and overlays
  input.blood          # Message/key dispatch and TUI actions
  domain_tree_view.blood # Domain Tree Mode hierarchy/count rendering and empty states
  native_groups_view.blood # Native Groups Mode hierarchy/overlays and empty states
  resource_view.blood  # Resource dashboard draw/format helpers
main.blood             # TUI entrypoint
host_main.blood        # Native host entrypoint
tests/
  unit/                # Core/UI/model/operations/selection/stabilization/metrics tests
  protocol/            # Protocol + framing tests
  mock/                # Mock adapter tests
  bench/               # Search/sort + event/snapshot benchmarks
  integration/         # Python host/browser/mock PTY/real Chromium tests + baseline script
docs/                  # ARCHITECTURE, CHROMIUM, PROTOCOL, SEARCH, PERFORMANCE, PLATFORM, VERSIONING/RELEASING
```

### Dependency direction

- `domain` owns data types only.
- `protocol` depends on `domain`.
- `core/state` owns central state; `core/search`, `core/metrics`, `core/selection`,
  `core/move`, `core/operations` coordinate state/operations without browser
  implementation dependencies; `core/events` reconciles protocol events into
  state and invokes operation confirmation hooks.
- `ui` depends on core/domain/metrics; `input` dispatches commands to core and
  `app`/`domain_tree_view`/`resource_view` render state. `domain_tree` derives
  browser-scoped domain groups and flattened visible nodes from the existing
  authoritative tab/row/visible caches; it never mutates tab state directly.
- `transport` depends on protocol/framing/ipc and platform collectors; host
  timer/platform collection remains outside TUI.
- `adapters/mock` implements the protocol transport for deterministic tests;
  `adapters/chromium` is an external extension written in JavaScript.
- Tests may use public mock APIs plus same-package helpers; private methods stay
  within their owning file, so mock test-facing methods are explicitly public.

### Why folders instead of sub-packages now

Splitting `core`, `protocol`, `domain` and `ui` into separate Blood packages
would require duplicated manifests/capability grants and make the current
single `AppState`/protocol coupling harder to migrate safely. Internal folders
preserve the existing compiled package, FFI/capability declarations and runtime
performance while establishing clear file ownership. Package boundaries can be
introduced later when multi-browser adapters justify them.

## Post-refactor structure (Milestone 8.2 implemented)

The target layout above is now implemented; the historical audit table remains
for traceability. Production files currently live under `core/`, `domain/`,
`protocol/`, `transport/`, `adapters/mock/`, `adapters/chromium/`,
`platform/linux/` and `ui/`, with `main.blood` and `host_main.blood` as the two
entrypoints. Blood tests are separated into `tests/unit/`, `tests/protocol/`,
`tests/mock/` and `tests/bench/`; Python integration/PTY/browser harnesses remain
in `tests/integration/` with an index in `tests/integration/README.md`.

The migration preserved the single `bloodytabs` package/namespace and protocol
v1 wire contract. No behavior or protocol semantics changed during the file
split; mock test-only helpers remain package-internal (private free wrappers)
rather than production exports. The empty scaffold directories (`src/*` and
unused test directories) were removed.

Open-source readiness status is tracked in `README.md`, `CONTRIBUTING.md`,
`docs/TESTING.md`, `docs/VERSIONING.md` and `docs/LICENSING.md`. The MIT
License is finalized in `LICENSE` with Copyright (c) 2026 Hamzah Shahbaz Khan
for project-owned work. Third-party component attribution and license texts
are in `THIRD_PARTY_NOTICES.md`; source redistribution includes project code
and notices, while compiled-binary applicability/limitations are documented in
`docs/LICENSING.md`.

## Milestone 18 release tooling (implemented)

Release-readiness work is confined to Linux installation, diagnostics,
packaging, CI validation and documentation; it does not change the Blood
runtime, protocol v1, adapters, state ownership, or lifecycle/resource bounds
from M9–M17.

- `scripts/lib/host-install-common.sh` owns shared parent-path resolution,
  JSON escaping, manifest ownership recognition, atomic mode-`0644` writes,
  safe upgrade/check/uninstall behavior, and refusal of symlink/directory/
  unrelated-file targets.
- `scripts/install-chromium-host.sh`, `scripts/install-firefox-host.sh` and
  `scripts/install-zen-host.sh` handle Linux user-level native-host manifest
  registration with `--help`, `--check`/`--status`, `--host`, and `--uninstall`.
  `scripts/check-installation.sh` aggregates read-only diagnostics.
- `scripts/package-extensions.sh` builds deterministic unsigned extension ZIPs
  from explicit adapter allowlists; `scripts/package-release.sh` builds a
  reproducible local Linux bundle plus `SHA256SUMS` only after version
  validation, built binaries, a finalized `LICENSE`, and a readable non-empty
  `THIRD_PARTY_NOTICES.md` exist; it retains refusal checks for placeholders
  and missing/empty notices. It never tags, publishes, or uploads;
  Firefox/Zen signing remains external.
- CI adds shell syntax, JS syntax, manifest/metadata, installer/package
  smoke-test and local documentation-link checks. `docs/TROUBLESHOOTING.md`
  documents install recovery, missing manifests/permissions, bridge socket
  issues, stale extensions, safe uninstall, and unsupported platforms.
- Project `LICENSE` and `THIRD_PARTY_NOTICES.md` are finalized from pinned
  evidence (with final stripped-link-map/notcurses-NOTICE limitations
  documented). Remaining release blockers stay explicit: no actual release
  tag/artifact or distribution approval, no macOS/Windows support, no signed
  XPI fabrication, and no release-readiness claim.

## Milestone 10 Domain Tree (implemented)

Domain Tree Mode is a separate `ViewMode` derived from the existing tab model;
there is no second source of truth and no protocol v1 change. `domain/domain.blood`
normalizes `Tab.url`/`Tab.domain` through `std.url` and classifies browser-scoped
registrable domains, localhost, IPv4/IPv6, non-HTTP schemes and an explicit
unknown group. Public/private suffix matching uses a compact curated table with
a documented deterministic fallback (no new dependency).

`core/domain_tree.blood` caches groups, flattened visible nodes, per-tab group
mapping, collapse state and stable selected keys in `AppState.domain_tree`.
Structural/domain changes mark it dirty; active search/sort rebuilds update
visible membership/counts; expand/collapse splices only the affected group's
nodes; pin/discard/active events adjust the affected group counts in place; and
unrelated title/metrics updates do not rebuild the tree. Flat Mode keeps its
existing visible/row/search/sort caches and behavior.

`ui/domain_tree_view.blood` renders only the viewport slice with cached
`├`/`└` leaf connectors, `-`/`+` fold markers distinct from the `▸` cursor,
bold/raised group headers, right-side descendant counts/marks, group
counts/metadata, pin/status indicators and responsive columns. `ui/input.blood` isolates tree keys (`t`, `j/k`, `h/l`, `Enter`,
`gg/G`, `PageUp/PageDown`, `x/p/s/m`, `Space`, `w`, `n`, `Esc`, `?`) from flat
list, overlay, search and terminal-protocol handling. Group operations reuse
existing batch/pending/move-sequence infrastructure and selection lifecycle.

## Migration plan (incremental, behavior-preserving)

1. Extract embedded mock adapter tests into a dedicated test file; make the
   documented mock lifecycle API public where tests need it.
2. Split `operations.blood` into selection, move/overlay and operations modules,
   preserving all function names/behavior so same-namespace calls remain valid.
3. Split `model.blood` into state and event-reconciliation modules; split
   `app.blood` into rendering, input and resource-dashboard modules.
4. Move existing small files into responsibility folders (domain, protocol,
   transport, adapters/mock, platform/linux, ui, core) and Blood tests into
   test category folders; update docs/reference paths.
5. Add architecture/open-source docs, CI, versioning/release policy, roadmap
   revision and licensing recommendation (license file only after maintainer
   approval).
6. Verify full Blood checks/tests/lint/builds, integration tests, and compare
   `docs/PERFORMANCE.md` baseline measurements.

## Risks and compatibility concerns

- **Private methods across files:** Blood sibling free functions are callable
  within the package/namespace, but private methods stay file-local. Keep mock
  emitter helpers that tests use public.
- **Nested test discovery:** verify `blood test` discovers moved `*_tests.blood`
  files before finalizing directories.
- **Protocol compatibility:** no wire type, field, capability or semantics may
  change in this milestone; files may move without renaming types/messages.
- **Performance:** moving files/adding folders must not add runtime abstraction
  layers or per-frame allocations; re-run baseline comparisons after split.
- **Docs/scripts references:** `protocol_compat_smoke.py` reads `protocol.blood`
  and `tab.blood` by path; update it and documentation commands if files move.
- **User-owned files:** never stage or modify `.gitattributes` or lowercase
  `bugs.md`; the MIT `LICENSE` copyright holder is finalized as Hamzah Shahbaz
  Khan for project-owned work.

## Milestone 11 Multi-Browser Architecture (implemented)

BloodyTabs now distinguishes **browser family** (`chromium`, `firefox`, `zen`,
`mock`, `unknown`) from **browser instance identity** (`BrowserInstance.id`).
The browser-neutral core remains the authority; Chromium and Firefox/Zen
specifics stay in adapters.

### Core model

- `core/browsers.blood` defines `BrowserInstance` records held in
  `AppState.browsers`: stable instance ID, family, display name, adapter name,
  per-instance capabilities, connection state/label, focused window, last error,
  metrics and sampling state. Legacy mirror fields on `AppState` remain for
  compatibility with single-browser tests/callers and are synchronized by
  `sync_legacy_browser_mirror`.
- `AppState` stores per-instance tabs in the existing unified tab vector plus a
  browser-scoped tab index and browser-scoped window order keys when multiple
  instances are present. `browser_filter_id` supports per-instance UI filtering;
  duplicate raw tab/window IDs across instances do not corrupt ownership,
  window sections or source-attributed events.
- `core/events.blood` accepts source attribution (`apply_adapter_frame_from`,
  `apply_envelope_from`) while retaining the legacy untargeted APIs. Snapshots,
  capability reports, metrics, focus/tab events, errors and disconnects update
  only the owning instance. A new `browser_id` while another instance remains
  connected is an additional instance; restart replacement applies when the
  previous single instance disconnected first.
- `core/operations.blood` records `PendingOp.browser_id`, tracks per-browser
  outbound routing targets, evaluates readiness/capabilities per owning browser,
  and supports mixed-browser bulk operations: supported tabs dispatch, while
  unsupported/disconnected tabs are counted as skipped with explicit
  `unsupported`/`disconnected` breakdown in final batch status. Move/reorder
  filters cross-browser tabs as skipped because one destination window belongs
  to a single browser instance. Disconnect cancels/fails only that instance's
  pending operations and move sequences and removes only its outbound queue.
- `core/metrics.blood` stores resource snapshots/metrics sampling per instance.
  The resource dashboard displays the active/selected browser instance's
  metrics; sampling subscription is sent per supported connected instance.
- `core/state.blood` and `core/search.blood` cache browser ownership/search
  metadata per row, keeping single-browser search on its existing prepared
  scoring path while supporting per-instance browser-name matching. Browser
  filters apply before visible construction and Domain Tree rebuilds.

### Transport

- `transport/chromium_client.blood` is a concurrent bridge worker: one poller
  watches the Unix listener, wake fd and all accepted native-host connections.
  Each connection has independent incoming/outgoing buffers, partial-write
  offset, browser ID learned from `browser_connected`, and disconnect cleanup.
- TUI commands carry internal target metadata over `out_ch` (target + JSON)
  parsed only by the local worker; the wire protocol v1 envelope is unchanged.
  The worker emits source-attributed `Msg` variants to the UI, preserving
  legacy mock/single-browser Msg variants.
- `transport/native_host.blood` remains one per browser native-messaging
  session and forwards frames over the shared socket. Upstream/downstream frame
  limits, validation, metrics interception and metrics injection are unchanged.
  The host stays attached to the browser when the TUI is absent/disconnects,
  waits event-driven for the TUI socket (Linux inotify plus poller; bounded
  fallback elsewhere), caches/replays browser-connected/capability state, and
  requests a fresh snapshot when the TUI sends `client_hello`;
  `BLOODYTABS_STARTUP_TRACE` optionally records monotonic startup milestones.
- `main.blood` accepts `--multi` (and legacy `--chromium`) for bridge mode and
  routes outbound envelopes to the local worker; mock mode remains `--mock`.

### UI

- Header shows connected/total instance count and a persistent tiered browser
  filter/all indicator when multiple browsers exist (full name/hidden count at
  wide/standard widths, compact badge at compact widths, `B:` tiny form,
  including Resource and short-height headers); summary shows `LINK n/m
  connected` and adaptive filter/windows/source fields, and rows / Domain Tree
  group labels / Native hierarchy rows include cached per-instance badges
  (`[chr1]`, `[ffx2]`, etc.) when multiple instances are present so identical
  domains/windows are distinguishable.
- `b` cycles browser filter (all instances → each instance), in flat, Domain
  Tree, Native Groups, visual and resource views; filtering hides other
  instances (hidden other-browser tab count shown in the filter indicator) and
  the resource view follows the selected instance's metrics. Disconnected
  instances remain visible as offline entries (`○`/`(off)`/`!`) and last-known
  snapshots until replaced. Full/compact/badge browser rosters, filter labels,
  row titles and `WINDOW <badge>:<short>` multi-browser window/move labels are
  cached in state and refreshed only on browser metadata/filter/lifecycle
  changes (never formatted per frame); the roster falls back to shorter badge
  variants or omits rather than clipping.

### Adapters

- `adapters/chromium/` remains the MV3 service-worker adapter and now sends
  `browser_family: "chromium"`; each profile has its own instance ID.
- `adapters/firefox/` is a shared Gecko MV3 event-page adapter for Firefox and
  Zen. Runtime `getBrowserInfo().zen` determines `firefox` vs `zen`, while
  operations/capabilities follow verified Gecko API behavior (pin via
  `tabs.update`, verified discard, sessions restore, no reliance on `onReplaced`).
- `adapters/mock/` remains the deterministic protocol fixture; its custom
  browser IDs/names infer families through the same fallback rules.

### Compatibility and limitations

- Protocol v1 remains wire-compatible; `browser_connected.browser_family` is
  optional and omitted when unset. Legacy untargeted test/mock APIs continue to
  work, and all prior single-Chromium tests pass.
- Zen default window-sync/workspace behavior is explicitly experimental and
  documented in `docs/ZEN.md`; mixed cross-browser move/reorder skips tabs from
  another instance rather than pretending a window destination is shared.


## Milestone 12 Native Tab Groups (Phases 1–4 implemented)

`domain/tab.blood` adds `NativeTabGroup`, `TabGroupColor`, and optional
`Tab.group_id`; `protocol/protocol.blood` carries group metadata in snapshots,
three group lifecycle events, five group commands, `command_response.tab_group_id`,
`StaleGroupId`/optional `ProtocolError.group_id`, and ten independent group
capability flags. Phase 1 added these strict v1 contracts.

Phase 2 adds `core/native_groups.blood` and integrates groups into `AppState`:

- `state.native_groups` plus a composite `(browser_id, group_id)` index and
  removed-key tombstones; `Tab.group_id` remains the sole membership authority.
- Derived row/search caches (`TabRow.group_membership`,
  `group_search_text`) refreshed incrementally on membership or relevant group
  metadata changes; no second mutable member list is stored.
- Snapshot reconciliation scoped to the owning browser instance. `groups:
  Some(list)` replaces that instance's metadata, `groups: None` preserves known
  metadata, and legacy untargeted snapshots retain full-replacement behavior.
- Event reconciliation for create/update/remove events and tab membership
  updates, handling Chromium/Gecko event orderings, intermediate updates,
  duplicates, stale updates, wrong-instance events, orphans, and disconnect/
  reconnect.
- `core/operations.blood` pending kinds for all five commands with response/
  event confirmation, capability prerequisites, mixed-instance/cross-window
  rejection, timeout/disconnect cleanup, selection retry semantics, and
  remove-group closure reporting.
- `core/search.blood` adds `is:grouped`, `is:ungrouped`, and `group:<text>`
  filters with cached plan/query relevance and no change to existing operators
  or scoring.
- `adapters/mock/adapter.blood` simulates groups, membership, snapshots/events,
  deterministic Chromium/Gecko event styles, intermediate updates, failures,
  capabilities, duplicate raw IDs across transports, external changes, and
  disconnect/reconnect.

Phase 3 adds real group integration to `adapters/chromium/background.js` and
the shared `adapters/firefox/background.js`:

- Both manifests request the minimal `tabGroups` permission in addition to
  existing permissions (Chromium `0.5.0`, Firefox/Zen `0.2.0`); no host
  permissions/content scripts added. Runtime detection checks the actual
  permission state, `tabs.query` `groupId` membership, `tabGroups`
  query/get/events and `tabs.group`/`tabs.ungroup` APIs per browser instance
  and populates all ten capability flags independently.
- Snapshots emit scoped `Tab.group_id` membership and `groups` only when
  metadata is available (`groups: []` when authoritative empty; omitted when
  unavailable/query failure). Events map `tabGroups` create/update/remove and
  `tabs.onUpdated` membership changes with Chromium/Gecko ordering,
  intermediate Gecko updates, duplicate/stale suppression, snapshot state
  seeding, wrong-connection isolation and invalid/negative tab-ID filtering.
- All five commands validate same-window requests in the adapter as well as the
  core, revalidate immediately before browser calls, create groups with an
  explicit validated `windowId`, update only requested fields, remove groups by
  ungrouping current members via `tabs.ungroup` (no nonexistent remove API),
  keep tabs open, tolerate member closures, and map browser failures to
  structured `stale_group_id`/`stale_tab_id`/`unsupported_capability`/
  `command_failed` errors with context. Removal is asynchronous browser state;
  the core confirms through authoritative events/snapshots, not optimistic
  mutation.
- Zen's default window-sync workspace mirroring (same raw group ID/tabs in
  multiple windows) remains unsupported/experimental and documented under
  BUG-056; single-window group commands and cross-window rejection are verified.

Phase 4 adds the separate Native Groups TUI view (`T`) without changing Flat or
Domain Tree behavior:

- `core/native_groups_view.blood` defines `NativeGroupsCache` and derives the
  Browser → Window → Native group → member tabs plus ungrouped-tab hierarchy from
  authoritative `Tab.group_id` membership and group metadata. It stores stable
  selected/return keys, TUI-only collapsed keys, member/visible indices, cached
  counts/meta text, cached primitive connector branch bits, pending-group text,
  ambiguous duplicate-ID detection and incremental metadata/pin/discard/active
  refresh. Membership changes rebuild
  lazily; metadata-only updates refresh group presentation in place without a
  full node rebuild where possible. No second mutable member list is stored.
- `core/native_groups_overlay.blood` implements modal create/rename/color/
  add-picker/remove-confirm state and action dispatch with capability, offline,
  ambiguous, metadata, cross-window and stale-selection checks. Create/add/
  remove-tabs use membership operations where metadata is unavailable;
  metadata/update/remove-group operations remain gated by the existing
  capability flags and never fabricate metadata. TUI `h/l/Enter` folding never
  calls browser APIs; native collapse/expand uses `update_tab_group`.
- `ui/native_groups_view.blood` renders only the viewport slice, cached
  `├`/`└`/`│` hierarchy connectors/indentation from node branch bits, ASCII
  `-`/`+` TUI fold markers distinct from the `▸` cursor, distinct leaf `✓`/`»`
  mark/visual shapes with partial `✓N/M`/`»N/M` parent counts (visual
  precedence when both), bold/raised parent headers, right-side descendant
  mark/visual counts, responsive group/member
  metadata, wide-header `G/U/?` membership legend, pending/offline/ambiguous/
  membership-unknown markers, honest empty states and capability-aware
  overlays; `ui/responsive.blood` measures terminal cell widths for CJK/
  combining/emoji labels; production `main.blood` disables unused mouse capture
  for keyboard-first native terminal selection; Domain Tree uses the same connector/
  fold visual language for its folder/leaf depth while preserving its distinct
  derived-domain semantics and expanded default (PI-07 decision-gated);
  `ui/input.blood` isolates
  Native Groups key handling (`j/k`, `h/l`, `Enter`, `gg/G`, PgUp/PgDn,
  `/`, `n`, `b`, `Space`, `v`, `c`, `a`, `d`, `R`, `C`, `z`, `X`, `x/p/s/m/w`,
  `Esc`, `?`, `q`) and modal overlays, while `ui/app.blood` adds the `GROUPS`
  badge, view branch, footer hints/help. The mode switch preserves Flat/Domain
  Tree search/sort/selection state.
- `core/state.blood`, `core/events.blood`, `core/operations.blood`,
  `core/domain_tree.blood` and `core/move.blood` integrate cache invalidation,
  incremental metadata/pin/discard/active notes, pending-group confirmation,
  tab-replacement key remapping, disconnect/reconnect and active-window refresh;
  existing authoritative snapshot/event/pending/selection lifecycles remain the
  single source of truth.
- Real-browser PTY suites (`tests/integration/tui_native_groups_chromium_pty_smoke.py`,
  `tui_native_groups_gecko_pty_smoke.py firefox|zen`), deterministic mock/
  bridge PTY suites, unit coverage (`tests/unit/native_groups_view_tests.blood`)
  and the release `native_groups_view_bench_tests.blood` benchmark cover
  capability/permission-less behavior, remove-group-keeps-tabs-open, reconnect,
  multi-profile isolation, ambiguous Zen groups, empty states and 1,000/5,000
  tab mixed/multi-browser performance.

See `docs/NATIVE_GROUPS.md`, `docs/SEARCH.md`, `docs/PROTOCOL.md`,
`docs/TESTING.md`, and `docs/PERFORMANCE.md`.


## Post-M12 reliability audit (stabilization boundary)

The post-Milestone 12 audit tightened existing boundaries without adding a new
feature layer or protocol version:

- `core/events.blood` reconciles targeted snapshots only for their owning
  browser, rejects unknown-source or wrong-owner records, preserves
  unchanged-snapshot tab/row/index alignment, and scopes replacement aliases,
  deferred discard/closure caches and reconciliation cleanup to the owning
  browser. `core/state.blood`/`core/operations.blood`/`core/move.blood` route
  tab/group/pending/error/selection/move operations through owner-aware lookups
  even when raw IDs collide across instances.
- `core/native_groups.blood` treats exact `(browser_id, window_id, group_id)`
  records as identity, preserves duplicate-window metadata, and marks duplicate
  metadata or cross-window membership ambiguous so dispatch and overlays reject
  unsafe targets instead of guessing. `core/native_groups_overlay.blood` and
  `core/native_groups_view.blood` revalidate overlay targets and prune stale
  tombstone/collapse caches; Domain Tree collapse keys are likewise bounded.
- `protocol/protocol.blood` and both JavaScript adapters validate non-empty
  required IDs and aligned error categories; `transport/chromium_client.blood`,
  `transport/native_host.blood` and `transport/ipc.blood` isolate bridge
  connections by browser identity, retire superseded/invalid peers safely,
  keep the native host alive across TUI bridge failures and avoid unlinking a
  replaced socket path on shutdown. Worker poll idle timeout is 200 ms; dead
  connections are reaped each poll.
- The two resource-lifecycle limitations recorded at the end of the post-M12
  audit (BUG-063 retained disconnected browser instances/cached tabs and
  BUG-064 uncapped bridge connections/outgoing bytes) were subsequently resolved
  in Milestone 13 below. Zen workspace mirroring (BUG-056) and cross-instance
  move/reorder skips (BUG-057) remain documented limitations.


## Milestone 13 lifecycle and resource-bound reliability

The post-M12 engineering milestone (BUG-063/BUG-064) adds two separate
resource-safety boundaries without changing protocol v1 or feature scope.

### Browser instance lifecycle (BUG-063)

`BrowserInstance` lifecycle states are Connected, Disconnected/grace and Retired
(removed). Browser identity remains the adapter-supplied `browser_id`: both
Chromium and Firefox/Zen use a browser-session-scoped UUID persisted in
`storage.session` (Gecko behavior aligned in M15/BUG-067), so reconnects with
the same ID reuse cached state while a new ID/profile is never merged by
family and browser restarts cannot collide recycled tab IDs with cached tabs. Disconnect records monotonic `disconnected_at_ms` and
`disconnect_deadline_ms = now_ms + state.disconnect_grace_ms` (default 30,000 ms;
`BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100–3,600,000 ms). Duplicate disconnect
events do not extend the deadline; `BrowserConnected` with the same ID clears
the deadline and cancels retirement, preserving cached tabs/groups/capabilities/
selection until authoritative snapshots arrive. The existing 200 ms UI tick
calls `tick_browser_lifecycle`; an expired disconnected instance is retired by
`retire_browser_instance`, which fails/cancels owned pending work, move
sequences and outbound frames, closes owned overlays, removes owned tabs,
native groups/tombstones, aliases/deferred events, metrics and browser entry,
clears stale filter/selection references, and rebuilds rows/visible/domain/native
view caches before the next draw. Other instances and duplicate raw IDs are
untouched. Legacy single-browser replacement remains immediate; in multi-browser
sessions a new ID remains independent during the old instance's grace period.

### Bridge worker resource bounds (BUG-064)

`transport/bridge_limits.blood` defines hard caps and testable queue accounting.
The worker (`transport/chromium_client.blood`) allows at most 16 live bridge
connections by default (`BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, clamped 2–64);
excess accepted peers are closed immediately and healthy peers are never
evicted. Each connection has a bounded `BridgeOutgoingQueue` of unsent bytes
(default 2 MiB, `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped 4 KiB–64 MiB),
including partially written frames; successful writes advance/compact pending
accounting, WouldBlock leaves only unsent bytes, and overflow disconnects only
that slow connection so its existing disconnect notification fails owned
pending work while other browsers continue. Socket reads use a reusable 64 KiB
scratch buffer before the existing 16 MiB `NATIVE_INCOMING_LIMIT` framing check
(10,000-tab snapshot measured 2,888,349 bytes), so oversized declared lengths
are rejected without allocating their payload. Accept and outbound routing work
per poll iteration are bounded (64 accepts/256 frames with immediate continuation
for outbound backlog), preserving event-driven/idle behavior. See BUGS.md,
docs/PROTOCOL.md and docs/PERFORMANCE.md.
