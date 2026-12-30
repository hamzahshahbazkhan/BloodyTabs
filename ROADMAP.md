# BloodyTabs — Development Roadmap

## Project Vision

BloodyTabs is a lightweight, high-performance, keyboard-driven terminal application for managing browser tabs.

The experience should combine:

- The visual clarity of btop.
- The navigation and search experience of Vim and Telescope.
- The responsiveness of a native terminal application.
- The convenience of a global desktop launcher.

BloodyTabs should be:

- **Blood-first:** Blood owns the application and its core logic.
- **Browser-agnostic:** Chromium, Firefox and Zen Browser through browser-neutral adapters (Firefox/Zen adapter-sharing investigation is tracked in Milestone 11).
- **OS-agnostic:** Linux, macOS and Windows as supported platform capabilities permit.
- **Window-manager-agnostic:** No dependency on Hyprland, KDE, GNOME or another specific environment.
- **Terminal-agnostic:** Works in standard terminal emulators.
- **Performance-focused:** Event-driven, lightweight, responsive and resource-conscious.
- **Keyboard-first:** Normal operation should not require a mouse.

The application must manage real browser tabs, not just display information.

---

# Current Status

| Milestone | Description                                      | Status   |
| --------- | ------------------------------------------------ | -------- |
| 1         | Native Blood TUI foundation                      | COMPLETE |
| 2         | Browser protocol and mock adapter                | COMPLETE |
| 3         | Chromium extension and native bridge             | COMPLETE |
| 4         | Real tab management operations                   | COMPLETE |
| 5         | Search, sorting and advanced interaction         | COMPLETE |
| 6         | Stabilization, bug fixes and visual selection    | COMPLETE |
| 6.4       | Multi-tab operations and visual mode             | COMPLETE |
| 7         | Resource monitoring and performance dashboard     | COMPLETE |
| 8         | Reliability, navigation and UX refinement        | COMPLETE |
| 9         | Performance engineering                          | COMPLETE |
| 10        | Domain tree and group operations                 | COMPLETE |
| 11        | Multi-browser architecture                       | COMPLETE |
| 12        | Native browser tab groups                        | COMPLETE |
| 13        | Action history and undo                          | PLANNED  |
| 14        | Platform support and distribution                | PLANNED  |

The post-M12 engineering milestone M13 (Lifecycle and Resource-Bound
Reliability, BUG-063/BUG-064) is **COMPLETE**. Planned Milestone 13 — Action
History and Undo remains **PLANNED** and was not started.

### Upcoming roadmap revision (confirmed after Milestone 7)

The upcoming sequence prioritizes reliability and measured performance before
new structural views, multi-browser support and distribution. Historical
Milestone 1–7 and 6.1–6.4 records above are preserved with their original
numbering. Previously planned future milestones are reconciled without losing
their tasks:

| Previous planned milestone | Now covered by |
| -------------------------- | -------------- |
| 8 — Firefox Integration | Milestone 11 — Multi-Browser Architecture (expanded with Chromium/Firefox/Zen unification and adapter-sharing investigation) |
| 9 — Cross-Platform Launcher and Focus Integration | Milestone 14 — Platform Support and Distribution |
| 10 — Performance and Polish | Milestone 9 — Performance Engineering (measurement/optimization) and Milestone 14 (configuration/UI polish/distribution) |
| 11 — Release and Packaging | Milestone 14 — Platform Support and Distribution |

Confirmed product decisions recorded in this revision:

- **Domain Tree is a separate view/mode:** the flat tab list remains intact;
  users switch between Flat Mode and Tree Mode. Tree Mode groups by
  registrable domain and adds expand/collapse, group selection and group-level
  operations. Native browser tab groups are implemented separately in
  Milestone 12 and remain distinct from the virtual domain tree.
- **Multi-browser is the long-term direction:** a unified TUI for Chromium,
  Firefox and Zen Browser with capability-aware operations across browsers;
  unsupported operations must be reported accurately. Firefox/Zen adapter
  sharing will be investigated against real browser differences rather than
  assumed.
- **Action history is separate from existing undo:** `u` retains its existing
  closed-tab/window restoration behavior; `Shift+u` will open an action-history
  popup for inspecting and reversing actions. This is a future feature
  (Milestone 13), not part of the immediate implementation.
- **Performance is a project-wide requirement:** every milestone must account
  for CPU, memory, rendering, input latency, allocation overhead and large tab
  collections. Milestone 9 provides dedicated baseline/optimization work, but
  earlier milestones must not introduce avoidable regressions.

---

# Milestone 1 — Native Blood TUI Foundation

**Status: COMPLETE**

### Objective

Establish a functioning native terminal application using Blood.

### Implemented

- Branded BloodyTabs interface.
- Header and tab count.
- Full-width responsive tab table.
- Columns for index, title, domain, memory, CPU and status.
- Selected-row highlighting.
- Mock tab dataset with explicit mock-data indicator.
- Keyboard navigation using j/k and arrow keys.
- Search activation using `/`.
- Search filtering by title, domain and status.
- Name sorting.
- Help overlay.
- Empty search and filtered states.
- Responsive column hiding and viewport scrolling.
- Terminal restoration on exit and Ctrl-C.
- Retained rendering and allocation-conscious draw path.
- No busy polling loop.

### Verified

- Blood compiler: 0.0.23.
- `blood pkg lock --offline`
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- PTY launch and keyboard smoke tests.

All reported checks passed.

### Git

Commit:

`9c0cdfb73ff54d3a3028668590c5d536bc0599fb`

Message:

`feat(tui): implement Milestone 1 native TUI foundation`

### Completion criteria

- [x] Native Blood application compiles.
- [x] TUI launches.
- [x] Keyboard interactions work.
- [x] Terminal restores correctly.
- [x] Tests pass.
- [x] Git commit created.

---

# Milestone 2 — Browser Protocol and Mock Adapter

**Status: COMPLETE**

### Objective

Design the communication layer between BloodyTabs and browser adapters.

Before connecting an actual browser, establish a stable protocol that allows the core application to work independently of browser implementation details.

### 2.1 Define the browser-independent tab model

Each tab should support fields such as:

- Stable tab identifier.
- Browser identifier.
- Window identifier.
- Tab title.
- URL.
- Domain.
- Favicon metadata, when available.
- Active state.
- Pinned state.
- Discarded/sleeping state.
- Audible state.
- Loading state.
- Last-accessed timestamp, when available.
- Optional resource metrics.

Do not assume every browser provides every field.

Represent unavailable information explicitly rather than inventing defaults.

### 2.2 Define the versioned protocol

Create a documented protocol for communication between the Blood application and browser adapters.

Every message should support:

- Protocol version.
- Message type.
- Request identifier, where applicable.
- Payload.
- Error information, where applicable.

Define messages for:

- Initial browser connection.
- Browser capability discovery.
- Full tab snapshot.
- Tab creation.
- Tab update.
- Tab activation.
- Tab closure.
- Tab movement.
- Pin/unpin.
- Discard/wake.
- Window focus.
- Resource metric updates.
- Command responses.
- Errors and disconnections.

The protocol must be versioned so future browser adapters can evolve without breaking the core.

### 2.3 Implement a mock browser adapter

Create a mock transport that behaves like a real browser connection.

It should:

- Supply tab snapshots.
- Emit tab lifecycle events.
- Respond to tab commands.
- Simulate browser disconnection.
- Simulate failed commands.
- Simulate stale tab IDs.
- Simulate unsupported capabilities.
- Simulate delayed responses.

This allows the application to be developed and tested without requiring a browser connection for every change.

### 2.4 Error handling

Handle:

- Invalid messages.
- Invalid JSON.
- Unsupported protocol versions.
- Missing fields.
- Unknown message types.
- Disconnected adapters.
- Request timeouts.
- Failed browser commands.
- Stale tab identifiers.

The TUI must remain responsive when an adapter is unavailable.

### 2.5 Tests

Add tests for:

- Protocol serialization and parsing.
- Message validation.
- Request/response correlation.
- Tab model updates.
- Event ordering.
- Adapter disconnection.
- Error handling.
- Capability negotiation.

### Implemented

- Browser-independent `Tab` model with explicit optional metadata, state flags,
  favicon information, last-accessed timestamps and optional resource metrics.
- Metric samples record value, unit, scope, timestamp, estimated and shared flags.
- Versioned v1 JSON protocol envelope with `version`, tagged `payload`,
  optional `request_id`, `sequence`, and `error`.
- Messages for connection, capability discovery, snapshots, tab lifecycle
  events, commands, command responses, errors and disconnections.
- Strict decode validation for invalid JSON, unknown/missing fields, unknown
  message types and unsupported protocol versions.
- Non-blocking request correlation and timeout tracking helpers.
- Deterministic `MockTransport` with snapshot/tab lifecycle emitters, command
  handling, capability checks, failed commands, stale tab IDs, delayed
  responses, virtual clock and disconnection simulation.
- TUI now consumes mock adapter envelopes through the protocol JSON boundary
  and displays the adapter link state while preserving Milestone 1 behavior.
- Protocol documentation in `docs/PROTOCOL.md`.
- No Chromium extension or native messaging host was implemented.

### Verified

- Blood compiler: 0.0.23.
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- PTY launch, keyboard interaction, resize and terminal-restoration smoke test.

All reported checks passed.

### Git

Commit message:

`feat(protocol): implement Milestone 2 browser protocol and mock adapter`

### Completion criteria

- [x] Browser-independent tab model implemented.
- [x] Protocol documented and versioned.
- [x] Mock adapter implemented.
- [x] Command request/response flow works.
- [x] Error handling tested.
- [x] TUI can consume mock adapter data.
- [x] Existing Milestone 1 functionality remains intact.
- [x] Tests and Blood checks pass.
- [x] Git commit created.

---

# Milestone 3 — Chromium Extension and Native Messaging

**Status: COMPLETE**

### Objective

Connect BloodyTabs to a real Chromium browser.

The extension must be a thin browser adapter, not a second application.

### 3.1 Chromium extension

Build a Manifest V3 extension.

Use browser APIs to:

- Query open tabs.
- Retrieve titles and URLs.
- Retrieve window identifiers.
- Identify active and pinned tabs.
- Listen for tab creation.
- Listen for tab updates.
- Listen for tab removal.
- Listen for tab activation.
- Listen for tab movement.
- Listen for window changes.

The extension must send events to BloodyTabs instead of forcing the application to repeatedly request the complete tab list.

### 3.2 Native Messaging host

Implement the native messaging bridge.

Requirements:

- Communicate over stdin/stdout.
- Use the browser's length-prefixed JSON message format.
- Validate incoming messages.
- Send structured responses.
- Handle browser disconnection.
- Handle application shutdown.
- Avoid writing debug logs to protocol stdout.
- Support reconnecting cleanly.

Keep the bridge as small as possible.

Investigate whether Blood can implement the host directly using its current standard-library capabilities. Do not introduce another runtime without demonstrating that Blood cannot reasonably support the required functionality.

### 3.3 Connect the Blood application

BloodyTabs should:

- Discover a connected Chromium adapter.
- Receive the initial tab snapshot.
- Update its state from browser events.
- Display real tabs.
- Show connection status.
- Handle browser restart and reconnection.

### Implemented

- Manifest V3 Chromium extension (fixed extension ID, minimal `tabs`,
  `nativeMessaging`, `storage`, and `alarms` permissions, no content scripts
  or browser UI).
- Event-driven initial snapshot and lifecycle events: tab creation, updates,
  activation, closure, movement within and between windows, pin changes,
  discard state, and window focus.
- Browser-instance-scoped tab and window identifiers backed by
  `chrome.storage.session`; stale identifiers and old browser instances are
  safely rejected.
- Reconnect logic using a short timer plus a service-worker alarm fallback and
  fresh-snapshot resynchronization after host/browser disconnection.
- Blood native messaging host (`bloodytabs-host`) with 4-byte little-endian
  length framing, strict protocol validation in both directions, stderr-only
  diagnostics, message-size limits, malformed-frame handling, clean EOF
  shutdown, and a mode-0600 Unix-domain bridge socket.
- Blood TUI `--chromium` mode with background poller task, bounded inbox
  channel, connection status display, malformed-message handling, and
  disconnect/reconnect behavior while preserving responsive rendering.
- `--mock` default mode and Chromium/mock environment and CLI selection.
- Installation script, Chromium documentation, and pipe/Chromium integration
  smoke harnesses.
- Resource metrics remain explicitly unavailable in Chromium mode rather than
  being fabricated.

### Verified

- Blood compiler: 0.0.23; Chromium 159.0.8154.112 on Arch Linux x86-64.
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- `blood build bloodytabs.host.main -o bloodytabs-host`
- Native host pipe test: `python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host`
- Real Chromium adapter test: `python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host`
- Real Chromium + BloodyTabs PTY smoke test:
  `python3 tests/integration/tui_chromium_pty_smoke.py` — initial real tab
  displayed, created tab appeared, Chromium disconnect showed disconnected,
  terminal restored, clean TUI exit.
- Native host manifest installed and loaded by real Chromium from the fixed
  extension origin.

All reported checks passed.

### Git

Commit message:

`feat(chromium): integrate Chromium extension and native messaging bridge`

### Completion criteria

- [x] Chromium extension loads successfully.
- [x] Native Messaging host registers correctly.
- [x] Blood application connects to Chromium.
- [x] Real tabs appear in the TUI.
- [x] Tab lifecycle events update the display.
- [x] Browser disconnection is handled.
- [x] Mock adapter remains available for tests.
- [x] Git commit created.

---

# Milestone 4 — Real Tab Management Operations

**Status: COMPLETE**

### Objective

Make BloodyTabs a real tab manager rather than a read-only browser monitor.

### Operations

Implement:

- Enter: activate selected tab.
- x: close selected tab.
- p: pin/unpin selected tab.
- s: discard selected tab.
- w: activate/wake selected tab.
- m: move selected tab to another browser window.
- Space: toggle multi-selection.
- Bulk close.
- Bulk pin/unpin.
- Bulk discard, subject to safety checks.

### Important behavior

Activating a tab should:

1. Activate the selected tab in the browser.
2. Focus its browser window.
3. Request platform-level focus/workspace switching where supported.

Do not assume that browser tab activation automatically changes the operating-system workspace.

### Safety

Before discarding tabs:

- Protect the active tab.
- Protect audible tabs.
- Protect tabs with active downloads where detectable.
- Handle unsupported browser states.
- Clearly communicate failed operations.

Manual user actions should be distinguishable from automatic policies.

### Implemented

- Asynchronous command lifecycle with unique request IDs, pending-operation
  tracking, request timeouts, correlation with `command_response`, and
  confirmation from authoritative browser events or fresh snapshots.
- Enter activation + window focus, `x` close, `p` pin/unpin, `s` safe discard,
  `w` wake-via-activation, `m` destination-window picker, Space stable-ID
  multi-selection, and Esc cancel/clear behavior.
- Bulk close with confirmation, bulk pin/unpin, and bulk discard with aggregate
  success/failure/skipped counts. Partial failures do not abort other tabs.
- Capability checks before sending commands; concise TUI status feedback for
  pending, confirming, success, failure, skipped, selection count, and overlays.
- Safe discard guards for active, audible, loading, and already-discarded tabs
  in both the Blood core and the Chromium extension.
- Chromium `tab_replaced` v1 event (emitted from `tabs.onReplaced`) to remap
  selection, marks, and pending operations when Chromium changes a tab ID on
  discard (observed in Chromium 159 and documented in `docs/PROTOCOL.md`).
- Mock adapter support for deterministic response/event ordering, per-tab
  failures, discard safety, move validation, wake state updates, and a
  background mock worker using the same JSON protocol boundary as Chromium.
- Updated help overlay, responsive footer hints, move picker, confirmation
  overlay, status line, and selection indicator.
- Bulk move, Firefox, resource metrics, and cross-platform launcher work remain
  in later milestones.

### Verified

- Blood compiler: 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`
- `blood check` — ok.
- `blood test` — 62 tests passed, 0 failed.
- `blood lint` — 0 findings.
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host`.
- Native host pipe smoke test passed.
- Mock PTY operations smoke test passed (keys → protocol → mock worker →
  status/list updates → terminal restoration).
- Real Chromium adapter smoke test passed activation, pin/unpin, discard with
  tab-ID replacement, wake, cross-window move, close, stale-ID errors, and
  reconnect.
- Real Chromium TUI operations PTY test passed activation, pin/unpin, discard,
  wake, single close, bulk selection confirmation/close, actual browser target
  verification, and terminal restoration.

### Completion criteria

- [x] All supported single-tab operations work.
- [x] Multi-selection works.
- [x] Bulk operations work safely.
- [x] Browser responses update the TUI.
- [x] Failed operations show useful feedback.
- [x] Tests cover command success and failure.
- [x] Git commit created.

---

# Milestone 5 — Search, Sorting and Advanced Interaction

**Status: COMPLETE**

### Objective

Make managing large numbers of tabs fast and intuitive.

### Search

Implement fuzzy search.

Search should support:

- Tab title.
- Domain.
- URL.
- Browser name.
- Window information.

Requirements:

- Immediate filtering.
- Case-insensitive matching.
- Useful fuzzy ranking.
- Keyboard-driven search editing.
- Clear search without losing the selected record unnecessarily.
- Responsive behavior with large tab collections.

### Sorting

Support:

- Memory: highest first.
- CPU: highest first.
- Name: alphabetical.
- Recent activity.
- Browser.
- Window.

Unavailable metrics must sort consistently and remain distinguishable from zero.

### Interaction

Implement:

- Direct keyboard actions.
- Multi-selection.
- Selection persistence across sorting.
- Clear visual operation feedback.
- A help overlay.
- A command palette, if it improves discoverability.
- Configurable keybindings.

### Implemented

- Deterministic fuzzy search over title, full URL, domain, browser name/id,
  window id, and status with case-insensitive Unicode-lowercased cached fields.
- Explicit ranking tiers: exact > prefix > consecutive substring > ordered
  subsequence, with field weights keeping title matches above incidental URL
  matches and domain matches useful without overwhelming title matches.
- Lightweight search operators `is:pinned`, `is:active`, `is:discarded`
  (`is:sleeping`), `is:audible`, `is:loading`, `domain:`, and `window:` with
  AND combination, fuzzy text, and explicit invalid-filter errors.
- Live filtering while typing, Backspace editing, active-filter editing with
  `/`, search-result navigation, Enter-to-activate, result counts, empty-state
  guidance, and stable-ID selection preservation.
- Sort modes: Manual, Name A-Z, Name Z-A, Domain, Recent, Pinned, and Active,
  with deterministic tie-breaking, missing-metadata-last behavior, selectable
  sort labels/indicators, and no mutation of browser tab order.
- Navigation fixes: hidden selected tabs move to the top-ranked result; closed
  tabs move to a neighboring result; overlays consume keys before normal
  actions; selection/multi-selection remain tied to stable IDs.
- Presentation improvements: pinned `★` indicator, window short-id column at
  wide widths, window count in summary, status/pin/selection clarity, and
  documented search filters/sort modes in the help overlay and `docs/SEARCH.md`.
- Bug backlog established in `BUGS.md` from user-reported issues, with P0
  issues to be fixed immediately if discovered and other reports tracked for
  stabilization.
- Performance benchmark covering 100, 500, 1000, and 5000 synthetic tabs.

### Verified

- Blood compiler: 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`
- `blood check` — ok.
- `blood test` — all tests passed (0 failed/skipped/refused).
- `blood lint` — 0 findings.
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host`.
- `python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host`
- `python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host`
- `python3 tests/integration/tui_mock_pty_smoke.py`
- `python3 tests/integration/tui_chromium_pty_smoke.py`
- `python3 tests/integration/tui_operations_chromium_pty_smoke.py`
- `python3 tests/integration/tui_search_sort_chromium_pty_smoke.py` — real
  Chromium fuzzy search, filters, Enter activation, sorting modes and selection
  stability verified.
- Release benchmark (`blood test --release -k "search and sorting latency"
  --show-output`): 5000 synthetic tabs — fuzzy search ~1.31 ms, filter search
  ~50 µs, average sort mode ~1.12 ms.

### Completion criteria

- [x] Fuzzy search implemented.
- [x] Sorting works.
- [x] Selection remains stable.
- [x] Large collections remain responsive.
- [x] Keyboard interactions are consistent.
- [x] Tests cover search and sorting.
- [x] Git commit created.

---

# Milestone 6 — Stabilization, Bug Fixes and Vim-Style Visual Selection

**Status: COMPLETE**

### Objective

Stabilize existing Milestone 1–5 behavior, fix reported bugs using
`bugs.md`/`BUGS.md` as the source of truth, add Vim-style visual selection, and
verify risky browser operations against real Chromium.

### Implemented

- Consolidated backlog in `BUGS.md` preserving original user wording from
  `bugs.md` (kept untouched) and tracking reproduction/verification per issue.
- Vim-style visual selection: `v` enters visual mode selecting the current tab
  (stable ID anchor + immediate red `●` dot), `j/k`/arrows extend/shrink the
  range from the stable anchor, `v` exits retaining selected tabs, `Esc`
  cancels only the visual session while preserving pre-existing Space marks.
  Header/footer display `VISUAL`, selection IDs survive sorting/replacement,
  and search filtering never selects hidden/unrelated rows.
- Discard/sleep investigation and hardening: real Chromium discard verified
  (unpinned and pinned inactive tabs become `discarded: true`/unloaded, active
  tabs are refused with a clear reason, tab-ID replacement is remapped through
  `tab_replaced`, wake via activation works). Extension verification now
  checks discard results even when Chromium returns an ambiguous/replaced tab.
- Physical tab reordering: `J`/`K` (Shift+J/Shift+K) move the selected tab
  down/up in its Chromium window via `move_tab`, respecting pinned boundaries
  and window edges. Core `TabUpdated`/`TabMoved` reconciliation and stable
  window order make Manual sort follow real browser tab order; verified in
  mock and real Chromium.
- Move picker gained a `New Window` option backed by the minimal
  `move_tab_to_new_window` command (`chrome.windows.create({tabId})`), with
  failure handling and authoritative `tab_moved` reconciliation.
- Undo close: `u` sends minimal `restore_closed_tab`; Chromium uses
  `chrome.sessions` (`sessions` permission added) and mock keeps a closed-tab
  stack. Clear errors when no closed tab exists; verified real Chromium.
- Fixed pin/unpin after discard ID replacement path and reconciled full
  `tab_updated` index changes; added real Chromium regression coverage for
  "tab no longer exists" pin/pin-after-discard behavior.
- Search quality fix: URL matching requires exact/prefix/substring (no loose
  subsequence over URL boilerplate such as `data:text/html`).
- Workspace focus investigation documented in `docs/PLATFORM.md`: Chromium
  browser-window focus works; compositor workspace switching requires a future
  platform adapter (no Hyprland coupling in core; BUG-008 deferred).
- Protocol additions (backwards-compatible): `move_tab_to_new_window`,
  `restore_closed_tab`, optional capability `restore_closed` (defaults false
  for older adapters). Help overlay documents `v`, `u`, `J/K`, and new window.

### Verified

- Blood compiler 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`, `blood check`, `blood test` (113 passed),
  `blood lint` (0 findings), `blood build`,
  `blood build bloodytabs.host.main -o bloodytabs-host`.
- All existing integration harnesses passed.
- New real Chromium adapter test `stabilization_chromium_smoke.py`: active
  protection, real discard/unload, tab-ID replacement, pinned discard,
  pin/unpin replacement ID, wake, same-window reorder, new-window move,
  restore/undo.
- New real Chromium TUI test `tui_stabilization_chromium_pty_smoke.py`:
  visual red dots/VISUAL/range/cancel, pinned discard + pin replaced ID, J/K
  reorder rows, New Window picker, undo close, terminal restoration.

### Completion criteria

- [x] Both bug files inspected and entries handled/tracked.
- [x] P0/P1 issues investigated or fixed where reproducible.
- [x] Visual selection implemented with stable-ID ranges and Esc/`v` semantics.
- [x] Discard path verified against real Chromium state.
- [x] Physical reordering implemented and verified.
- [x] New-window move implemented and verified.
- [x] Undo closed tab implemented and verified.
- [x] Workspace focus investigation documented.
- [x] Regression and new tests pass.
- [x] Git commit created.

---

### Milestone 6.1 — Real Chromium Failure Audit and Integration Repair

**Status: COMPLETE**

**Trigger:** user testing of the Milestone 6 build still reported Sleep,
Undo, New Window, and protocol failures despite passing repository tests.

**Root cause:** the user's long-running normal Chromium profile had cached an
older loaded unpacked extension (0.1.0 / Milestone 3) and never picked up the
Milestone 4/M6 extension handlers or the new `sessions` manifest permission.
Evidence: Preferences lacked the `sessions` granted API and the service-worker
ScriptCache script lacked `tab_replaced`, `restore_closed`, and
`move_tab_to_new_window`. Sleep/pin failures followed from the missing
`tab_replaced` remap after Chromium replaced the discarded tab ID; Undo failed
because old capabilities lacked `restore_closed`; New Window/Undo commands were
rejected as unknown payload types. The rebuilt Blood TUI/host binaries and host
manifest were current, and clean-profile real Chromium 159 tests passed.

**Repairs and hardening:**

- Extension version bumped to `0.2.0` with versioned adapter name
  `bloodytabs-chromium-extension/0.2.0`; adapter advertised capabilities check
  live `chrome.sessions` and `chrome.windows.create` APIs.
- Added backwards-compatible `move_tab_to_new_window` capability (default
  `false`); New Window picker option is hidden and command rejected clearly on
  older adapters instead of emitting an unknown payload.
- Unknown payload type errors now include the offending type and validation
  context and log it; protocol errors leave the connection usable.
- Native host forwards rejected/malformed browser frame errors to both browser
  and TUI (and logs TUI-side rejections), instead of dropping them silently.
- Added `protocol_compat_smoke.py` (27 payload types / 13 capabilities static
  check), `native_host_pipe_smoke.py` error-forwarding checks, real Chromium
  capability/unknown-command checks, and a fake legacy-adapter capability test.
- Documented mandatory unpacked-extension Reload in `docs/CHROMIUM.md`,
  protocol compatibility matrix in `docs/PROTOCOL.md`, and added reminder to
  `install-chromium-host.sh`.

### Milestone 6.2 — Full Application Bug and Gap Audit

**Status: COMPLETE**

A systematic follow-up audit covered keybindings, selection/visual mode,
search/sort, tab identity/lifecycle, window/move overlays, protocol/capability
negotiation, native messaging/reconnection, async timeouts/errors, Chromium
extension lifecycle, TUI rendering/resizing/terminal restoration, status/error
messages, and documentation. Confirmed fixes (see `BUGS.md` for full details):

- **BUG-015 (P1):** `tab_created` / `tab_closed` did not shift peer physical
  indices; duplicate/gapped index labels and broken `J`/`K` bounds after tab
  insert/close. Fixed in Blood model; verified with real Chromium TUI test.
- **BUG-016 (P1):** move picker could silently retarget Enter to another
  window or `New Window` after the target list changed; now preserves target
  identity or cancels cleanly.
- **BUG-017 (P2):** stale `Browser disconnected` status remained after
  reconnect; now shows `Browser reconnected` and clears stale error state.
- **BUG-018 (P2):** sort tie-breakers used array arrival order instead of
  physical manual order; all modes now use physical `window_rank`/`index` tie
  order.
- **BUG-019 (P2):** snapshot during pending restore failed it as stale tab;
  restore now stays pending.
- **BUG-020 (P2):** close confirmation retained externally closed tab IDs;
  confirmations now prune/cancel cleanly on close/snapshot.
- **BUG-021 (P2):** mock new-window command checked wrong capability and
  omitted activation events; fixed and covered by mock tests.
- **BUG-023 (P3):** immediate disconnect overwrote specific bridge protocol
  error status; error now preserved.
- **BUG-022 (P3, deferred):** mock pin command does not physically reorder
  pinned tabs like Chromium; fixture/test redesign needed, real Chromium path
  is correct.

Potential races recorded as BUG-024..026 were resolved in Milestone 6.3;
missing features/gaps and intentional limitations are separated in `BUGS.md`.

**Verified:** all Blood checks/tests/lint/build, native-host and protocol
compatibility tests, all real Chromium adapter/TUI suites including discard
(pinned/unpinned/active-refusal/ID replacement), undo, reorder, New Window,
unknown-command handling, and middle tab insert/close peer-index reconciliation.
See `BUGS.md` BUG-013..023 and audit inventories.

---

### Milestone 6.3 — Race Conditions, Mock Fidelity and Lifecycle Correctness

**Status: COMPLETE**

Resolved every outstanding finding from the Milestone 6.2 audit without
starting Resource Monitoring or adding unrelated features:

- **BUG-024 (P1, fixed):** pending Move confirmation no longer accepts
  unrelated browser moves or rewrites the requested target; New Window
  confirmation requires an observed new-window destination (or snapshot
  window-set proof) rather than any window change. Deterministic controlled
  ordering tests cover external moves and snapshot reconciliation.
- **BUG-025 (P1, fixed):** restore confirmation now uses optional
  `CommandResponse.restored` metadata (`kind`, new `tab_ids`, optional
  `window_id`). Unrelated `tab_created` events cannot confirm undo; matching
  restored IDs through events or snapshots do. Legacy metadata-less responses
  fall back to correlated response success rather than unrelated events.
- **BUG-026 (P1, fixed):** out-of-order `tab_discarded`/`tab_replaced`,
  deferred closures, duplicate events, missing replacement events reconciled
  by snapshot ID inference, aliases and closure during replacement are handled
  without duplicate tabs, stale IDs, lost selection or lost pending operations.
- **BUG-027 (P2, fixed):** undo captures the exact recently-closed `sessionId`,
  restores that session, reports restored tab vs window with tab count, and no
  longer mislabels a restored window as a single tab. Real Chromium probe/test
  verified tab and multi-tab window restoration metadata; Chromium does not
  expose reliable group-vs-window distinction through `sessions` in 159.
- **BUG-022 (P3, fixed):** mock fixture now has a valid contiguous pinned
  block; mock pin/unpin physically reorders tabs with `tab_pinned` followed by
  `tab_moved`, peer index reconciliation and stable selection IDs, matching
  real Chromium probe behavior. Existing fixture/test expectations updated
  deliberately.

**Verified:** `blood check`, `blood test` (113 passed), lint 0, builds, native
host/protocol integration, mock PTY smoke, all real Chromium adapter/TUI suites
including real tab + closed-window restore metadata, pin ordering and existing
discard/reorder/new-window/visual tests. See `BUGS.md` BUG-022, BUG-024..027.

---

### Milestone 6.4 — Multi-Tab Operations and Visual Mode

**Status: COMPLETE**

*(Originally delivered on the Milestone 7 task track; retained as completed
Milestone 6.4 history before Resource Monitoring.)*

Extended the Milestone 6 selection/visual foundation without changing the
browser protocol or starting Resource Monitoring:

- Direct visual-mode actions: `v` enters visual mode; `x`, `p`, `s`, `m`, `u`,
  and `J`/`K` operate immediately on the selected stable IDs. Confirmation
  guards and discard safety remain intact, and selection clears back to base
  mode after the action completes (from lowercase `bugs.md` feedback).
- Visual range and independent Space marks are visually distinct (red vs
  amber `●`); selection survives sorting/filtering by stable ID; externally
  disappearing anchors/ranges are reconciled without silently discarding
  visible selections.
- Bulk close/pin/discard use existing protocol commands with aggregate
  success/failure/skip reporting, duplicate-dispatch guards, and coherent
  selection lifecycle during pending/confirmation.
- Bulk move moves all selected tabs in physical source order to an existing
  window or groups them into one newly created window using one
  `move_tab_to_new_window` plus sequential appends. Destination/window
  disappearance, external moves/closures, delayed responses and partial
  failures are handled with progress status and authoritative final state.
- Bulk reorder (`J`/`K`) preserves selected relative order for contiguous and
  non-contiguous selections and stops at pinned/unpinned boundaries. A
  Blood-side `MoveSequence` coordinator runs existing single-tab protocol
  commands one at a time, waiting for matching browser events; no protocol
  change was required.
- Mock adapter gained deterministic peer-index reconciliation for external
  moves, and tests cover bulk workflows, partial failures, delayed /
  response-before-event ordering, external moves/closures, and index changes.
- Real Chromium 159 PTY integration (`tui_multitab_chromium_pty_smoke.py`)
  verifies visual pin/unpin/discard/close, bulk move to existing and new
  windows, and bulk reorder.

**Verified:** `blood check`, `blood test`, `blood lint`, builds, native host and
protocol compatibility integration, mock/PTY smoke suites, and real Chromium
multi-tab PTY smoke. See `docs/SEARCH.md` and `BUGS.md` BUG-028.

---

# Milestone 7 — Resource Monitoring and Performance Dashboard

**Status: COMPLETE**

### Objective

Display useful browser resource information and enable resource-based sorting
without fabricating per-tab or per-window attribution.

### Implemented

- **Feasibility verified on Chromium 159:** extension APIs expose no
  `chrome.processes`/`chrome.system` in this context and no reliable tab↔renderer
  PID mapping (`performance.memory` is undefined in the MV3 service worker).
  Per-tab/per-window metrics remain unavailable and are shown as `N/A`/`—`.
- **Linux native-host collector:** `/proc` process-tree collection rooted at the
  native host's parent Chromium browser process; browser CPU from schedstat
  deltas in permille of one core; browser memory as process-tree RSS sum (marked
  estimated/shared; individual process RSS values shared); verified process
  count and process types (browser/zygote/gpu/utility/renderer/other).
- **Protocol additions:** `set_metrics_sampling` (App→host/adapter control),
  `metrics_snapshot` (host/adapter→App), `ResourceMetrics`/`ProcessMetrics`
  using existing `MetricSample`, and optional backwards-compatible
  `host_metrics` capability (default false; Linux host supplies true).
- **Low-overhead sampling:** host timer only runs while resource view is open;
  default 2000 ms (clamped env override 500–60000 ms), no busy polling or
  process scans while disabled; ~0.2% of one core measured at default interval.
- **Resource dashboard (`r`):** browser CPU/memory, process count, freshness
  (`LIVE`/`STALE`/`WAITING`/`DISCONNECTED`/`UNSUPPORTED`), unavailable
  explanations, process table sorted by `m` memory / `c` CPU / `t` PID with
  missing/stale values last, responsive narrow/wide layout, per-tab attribution
  limitation note. Mock adapter provides deterministic synthetic snapshots only
  on demand and no fabricated fixture tab metrics.
- **Tests/docs:** Blood tests for CPU deltas/first sample/counter reset/process
  restart/zero/invalid intervals, metric freshness/units/flags, parsers, mock
  missing/stale/estimated/delayed sampling, sorting, dashboard states,
  disconnect/reconnect/restart, large tab lists and redraw throttling; native
  host pipe test; real Chromium/Linux `/proc` collector integration and PTY
  dashboard test; updated `docs/CHROMIUM.md`, `docs/SEARCH.md`, `BUGS.md`.

### Deferred / limitations

- Reliable per-tab and per-window resource attribution remains unsupported by
  Chromium's public APIs; no fake tab metrics are displayed.
- Browser memory is a process-tree RSS sum upper bound (estimated due shared
  pages), not PSS/private memory; CPU is sampled over the interval, not
  cumulative counters.
- Non-Linux native hosts do not supply host resource metrics yet.

### Completion criteria

- [x] Available browser metrics investigated.
- [x] Measurement scope documented.
- [x] Reliable memory display implemented.
- [x] Reliable CPU display implemented where possible.
- [x] Unsupported measurements handled honestly.
- [x] Resource sorting works where data is available.
- [x] Performance impact measured.
- [x] Git commit created.

---

# Milestone 8 — Reliability, Navigation and UX Refinement

**Status: COMPLETE (sub-milestones 8.1–8.8 delivered; 8.8 baseline recorded and follow-on performance audits completed in Milestone 9)**

### Objective

Harden correctness and everyday usability before architectural expansion. This
milestone resolves known reliability/selection issues, refines navigation and
sorting, adds window separators and settles move-picker consistency, then
records an honest performance baseline for Milestone 9.

### Sub-milestones

#### Milestone 8.1 — External discard/wake reliability

- Reproduce the reported external discard → wake failure against real
  Chromium, not only mock fixtures.
- Inspect lifecycle ordering (`tab_discarded`, `tab_replaced`, `tab_updated`,
  `tab_activated`, snapshots), tab ID replacement, discarded state, activation
  behavior and pending-operation confirmation.
- Identify and fix the actual root cause before changing UI behavior.
- Preserve active-tab discard guards, pinned discard behavior, stable IDs and
  existing wake-by-activation semantics.
- Add deterministic mock regression coverage plus a real Chromium integration
  test for externally discarded tabs woken through BloodyTabs.
- **Completed:** Root cause fixed for active/focused externally discarded tabs
  (activation/focus were no-ops, so extension 0.4.1 explicitly reloads a tab
  still discarded; active+discarded status displays Sleeping). Added Blood
  pending-wake regression, real Chromium
  `external_discard_wake_chromium_smoke.py`, and real TUI PTY coverage in
  `tui_stabilization_chromium_pty_smoke.py`. See `BUGS.md` BUG-029.

#### Milestone 8.2 — Project Foundations, Modularization and Open-Source Readiness

**Status: COMPLETE (MIT `LICENSE` added with copyright-holder placeholder tracked in Current Next Action)**

- **8.2.1 Architecture audit:** document current structure, boundaries, problems,
  proposed target structure, migration plan and risks in
  `docs/ARCHITECTURE.md`. Preserve completed history and outstanding future
  plans (Domain Tree, multi-browser, browser tab groups, action history,
  distribution).
- **8.2.2 Modularization:** organize Blood sources into clear
  `core/`, `domain/`, `protocol/`, `transport/`, `adapters/`, `platform/` and
  `ui/` folders; extract embedded mock adapter tests; split oversized
  operations/state/UI files; separate Blood tests into unit/protocol/mock/bench
  directories without behavior or protocol changes.
- **8.2.3 Open-source documentation and repository hygiene:** add `README.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`,
  `docs/ARCHITECTURE.md`, `docs/TESTING.md`, `docs/VERSIONING.md`,
  `docs/LICENSING.md`, `.editorconfig`, issue/PR templates and `.gitignore`
  updates. Keep documentation accurate to implemented behavior only.
- **8.2.4 Licensing audit and approval gate:** audited Blood toolchain/dependency
  licensing, extension dependencies and third-party notices; maintainer approved
  MIT and `LICENSE` was added with the exact placeholder
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` (no inferred copyright
  holder; 2026 matches first-publication history). Dependency/source/binary
  redistribution policy documented in `docs/LICENSING.md`; source repository
  currently redistributes no third-party components, so no bundled notice file
  is required yet. Copyright-holder confirmation remains pending before the
  license is finalized.
- **8.2.5 CI and quality gates:** add CI-safe workflow for Blood check, tests,
  lint, TUI/host builds, version validation, protocol compatibility, native
  host pipe tests and mock PTY smoke; document real-Chromium tests as local
  Linux/browser checks with temporary profiles.
- **8.2.6 Versioning and release management:** document SemVer policy,
  application vs extension vs protocol compatibility, changelog rules, tag and
  release checklist, version consistency script and future reproducible
  artifact workflow. Do not publish a release or create a tag without approval.
- **8.2.7 Performance sanity check:** compare post-refactor startup, idle CPU/RSS,
  input-to-render, search/sort, snapshot/event and metrics-collector baselines
  against the initial baseline; modularization must not introduce runtime
  overhead.

#### Milestone 8.3 — Selection lifecycle correctness

**Status: COMPLETE**

- Audit visual mode, Space marks, effective selection and pending/confirmed
  bulk operations across sort/filter/event/rebuild changes.
- Ensure actions auto-return to base mode only after completion, cancellation
  preserves correct pre-existing marks, partial failures report accurately and
  externally closed/replaced IDs never leave phantom selection.
- Cover hidden/filtered selections, duplicate action keys, browser
  disconnect/reconnect and destination disappearance.
- **Completed:** Replaced blanket `clear_selection` behavior with consumed-ID
  lifecycle tracking on single pending operations, bulk batches and move/
  reorder sequences (including replacement remapping and visual session
  tokens). Full success consumes only succeeded IDs and returns to base mode;
  partial success removes successful IDs and preserves failed/skipped
  selections as marks; total failure/cancel/pending preserve retryable
  selection; restore exits visual mode without clearing independent Space
  marks; unrelated marks stay untouched. Close/move overlays isolate keys,
  cancels preserve selection, repeated confirmation Enter/action keys cannot
  duplicate-dispatch or fall through, pending move targets reject duplicate
  overlays, and disconnect/reconnect/snapshot/external-closure/pending races
  keep stable selection IDs and clear status outcomes. Added focused
  deterministic coverage in `tests/unit/selection_lifecycle_tests.blood`,
  updated existing partial-failure expectations, and extended real Chromium
  PTY coverage for confirmation cancel + external closure pruning. See
  `BUGS.md` BUG-030/BUG-031 and `docs/SEARCH.md`.

#### Milestone 8.4 — Navigation improvements

**Status: COMPLETE**

- Improve large-list keyboard navigation and scroll predictability while
  preserving existing `j`/`k`, arrow, search and overlay behavior.
- Define and document deliberate movement/jump keys where useful (for example
  boundary/page movement) after inspecting current gaps; avoid accidental key
  conflicts with tab actions.
- Keep selection visible and stable across filtering, sorting, window
  boundaries, visual extension and terminal resizing.
- **Completed:** Audited existing `j`/`k`/arrows/search/overlay navigation and
  added non-conflicting `gg`/`G` + Home/End first/last jumps plus viewport-
  derived overlapping PageUp/PageDown movement shared with the real draw layout
  (including status-line and terminal resize changes). Visual navigation
  extends/shrinks stable-ID ranges through line/page/jump keys without exiting
  visual mode; Space marks remain independent. Filtering remembers the
  pre-filter cursor tab and restores it when search is cleared/edited empty,
  with explicit navigation/activation/click committing the chosen result and
  replacement/closure remapping or clearing safely. Search-mode and move-picker
  navigation are consistent and overlay keys stay isolated. Optimized selection
  union counting/IDs to avoid full-tab scans during visual navigation, added
  focused deterministic tests (`tests/unit/navigation_tests.blood`), a real PTY
  navigation smoke (`tests/integration/tui_navigation_mock_pty_smoke.py`), and
  repeatable 100–5000-tab navigation benchmarks (`tests/bench/navigation_bench_tests.blood`).
  See `BUGS.md` BUG-032/BUG-033 and `docs/SEARCH.md`.

#### Milestone 8.5 — Chronological sorting in both directions

**Status: COMPLETE**

- Add clear oldest-to-latest and newest-to-oldest chronological sorting based
  on available timestamps, in addition to preserving existing sort modes.
- Missing timestamps sort consistently last; ties use physical browser order
  and never mutate browser tab order or selection IDs.
- Document sort labels/keys/help and update search/sort tests and benchmarks.
- **Completed:** Audited timestamp semantics: chronological sorting uses the
  optional browser-supplied `last_accessed_ms` (`chrome.tabs.Tab.lastAccessed`
  in Chromium), not a creation timestamp, and never fabricates missing values.
  Preserved existing `Recent` newest-first meaning with clearer `recent ↓`
  label and added `Oldest` oldest-first `oldest ↑` immediately after it in the
  `n` cycle (`manual → name A-Z → name Z-A → domain → recent ↓ → oldest ↑ →
  pinned → active → manual`). Both directions use physical manual order as
  deterministic tie-breaker and place missing timestamps last (`Some(0)` valid).
  Sorting remains view-only: cursor/visual/Space-mark identities survive,
  pinned flags/order are untouched (only Pinned mode groups pinned tabs first),
  filtered/fuzzy results respect active mode, and no separators/creation-time
  mode were added. Audit found Chromium refreshes `lastAccessed` on
  activation/restore in authoritative snapshots while `tab_activated` carries
  no timestamp; no extra browser calls or fabricated timestamps were added
  (documented as BUG-035 deferred). Added `tests/unit/sort_tests.blood`,
  `tests/bench/sort_bench_tests.blood`, real Chromium
  `tests/integration/sort_timestamps_chromium_smoke.py`, updated existing
  cycle/PTY expectations and docs. See `BUGS.md` BUG-034/BUG-035 and
  `docs/SEARCH.md`/`docs/PERFORMANCE.md`.

#### Milestone 8.6 — Window separators

**Status: COMPLETE**

- Add clear visual separators between browser windows in the flat tab view,
  including pinned/sorted modes and wide/narrow layouts.
- Separators must not be selectable phantom tabs, must not break index labels,
  stable-ID selection, visual ranges, search/sort/actions or layout lint.
- Handle window creation/closure/move and sorted views incrementally without
  excessive redraws or allocations.
- **Completed:** Added compact one-line cached window section headers before
  each contiguous visible window run with stable `WINDOW <short id>` fallback
  labels (no fabricated titles; Chromium exposes no window title in the current
  protocol), visible/total tab counts, optional pinned counts, text `ACTIVE`
  markers using `window_focused`/active-tab fallback, and `continued` markers
  when a global sort splits a window into multiple runs. Preserved global sort
  semantics explicitly: only Manual order naturally forms contiguous window
  sections; other modes never reorder tabs by window merely for presentation.
  Headers never create selectable rows or alter stable cursor/visual/Space-mark
  identity; `j`/`k`/jumps skip headers and PageUp/PageDown follow cached display
  lines including headers. Window sections/display rows are derived caches
  rebuilt on tab/window/filter/sort events and rendering walks only the visible
  slice. No domain grouping, native tab groups or extra browser polling were
  added. Added `tests/unit/window_sections_tests.blood`,
  `tests/integration/tui_window_sections_mock_pty_smoke.py`,
  `tests/bench/window_sections_bench_tests.blood`, updated navigation/visual/layout
  expectations and documentation. See `BUGS.md` BUG-036, `docs/SEARCH.md` and
  `docs/PERFORMANCE.md`.

#### Milestone 8.7 — Move window picker consistency

**Status: COMPLETE**

- Make the `New Window` destination presentation consistent with existing
  window entries (clear window styling/ID/iconography rather than an
  inconsistent special-case row) while keeping it unmistakably new.
- Preserve target identity when windows close/open, bulk source/count display,
  single/bulk confirmation behavior and capability gating for older adapters.
- Verify navigation, Esc cancellation, narrow layout and real Chromium
  new-window moves.
- **Completed:** Unified existing-window and `New Window` destination rows with
  shared alignment, selection marker, stable identity, source/active context,
  cached tab/pinned metadata and responsive narrow-width columns (no fabricated
  window titles; Chromium keeps `WINDOW <short id>` fallback labels). Picker
  navigation supports `j`/`k`, arrows, `gg`/`G`, Home/End and picker-viewport
  PageUp/PageDown while consuming overlay keys without touching list selection.
  Live refresh preserves selected destination identity on window focus/pin/tab
  changes, updates active/count metadata, and explicitly falls back with a
  warning (or cancels) when the selected destination disappears instead of
  silently retargeting. Single/bulk moves skip tabs already in the destination
  and report the result clearly; sequential `MoveSequence` ordering, partial
  failure selection semantics, duplicate Enter/pending guards, disconnect safety
  and capability-gated `New Window` remain intact. Existing-window lookup and
  picker targets use cached window metadata rather than full tab scans.
  Added `tests/unit/move_picker_tests.blood`,
  `tests/integration/tui_move_picker_mock_pty_smoke.py`,
  `tests/bench/move_picker_bench_tests.blood`, updated existing move/PTY
  expectations, and re-ran real Chromium single/multi-window and new-window
  move suites. See `BUGS.md` BUG-037, `docs/SEARCH.md`,
  `docs/CHROMIUM.md` and `docs/PERFORMANCE.md`.

#### Milestone 8.8 — Performance baseline measurements (initial baseline recorded under original 8.7)

- Establish a repeatable baseline without inventing numbers: startup, idle
  CPU/memory, input-to-render latency, redraw count, search/sort latency,
  event/snapshot reconciliation, large tab collections and metrics collection
  overhead.
- Record exact commands, environment and measured results in repository
  documentation/tests so Milestone 9 can compare before/after changes.
- Do not optimize blindly inside Milestone 8; use findings to prioritize
  Milestone 9 work.
- **Initial baseline complete:** originally delivered as old Milestone 8.7;
  `tests/integration/performance_baseline.py`,
  `tests/bench/event_bench_tests.blood`, `tests/bench/search_bench_tests.blood`
  and `docs/PERFORMANCE.md` record measured startup/idle/input/search/sort/
  event/metrics-collector baselines. Redraw-count instrumentation and broader
  multi-browser/large-real-session scenarios remain before closing 8.8.

### Verified so far

- Milestone 8.1 fixed and verified with Blood regression + real Chromium
  external discard/wake integration + real TUI PTY.
- Milestone 8.2 architecture audit, modularization, open-source docs/CI,
  versioning policy and post-refactor sanity checks verified with `blood check`,
  `blood test`, `blood lint`, builds, protocol/native/mock integration tests,
  full local real-Chromium harness suite and measured performance comparison.
- Milestone 8.3 selection lifecycle correctness verified with `blood check`,
  `blood test` (full unit/protocol/mock/bench scope including new selection
  lifecycle regressions), `blood lint`, builds, protocol/native/mock
  integration tests, real Chromium stabilization PTY coverage and repeatable
  performance baseline comparison.
- Milestone 8.4 navigation improvements verified with `blood check`,
  `blood test` (including `navigation_tests.blood` and release navigation
  benchmark), `blood lint`, builds, mock and navigation-key PTY tests,
  protocol/native integration, real Chromium PTY regression suites and
  before/after performance comparisons recorded in `docs/PERFORMANCE.md`.
- Milestone 8.5 chronological sorting verified with `blood check`,
  `blood test` (including `sort_tests.blood` and release chronological sort
  benchmark), `blood lint`, TUI/host builds, mock PTY sort cycle, real Chromium
  sorting/timestamp integration and PTY regression suites, and recorded
  100–5000-tab benchmark results in `docs/PERFORMANCE.md`.
- Milestone 8.6 window sections verified with `blood check`, `blood test`
  (including `window_sections_tests.blood` and release window-section
  benchmark), `blood lint`, TUI/host builds, mock/window-section/navigation PTY
  tests, real Chromium PTY and metadata suites, and recorded 100/1000/5000-tab
  multi-window render/navigation/filter/sort measurements in
  `docs/PERFORMANCE.md`.
- Milestone 8.7 move picker verified with `blood check`, `blood test`
  (including `move_picker_tests.blood` and release move-picker benchmark),
  `blood lint`, TUI/host builds, mock move-picker/navigation/window-section PTY
  tests, real Chromium single/multi-window and new-window move suites, and
  recorded 1/5/20/100-window and 100/1000/5000-tab opening/navigation/destination
  switching/bulk-initiation measurements in `docs/PERFORMANCE.md`.
- Licensing: MIT selected by maintainer, `LICENSE` added with exact
  copyright-holder placeholder, dependency/source/binary notice policy audited
  and documented; copyright-holder legal name confirmation still pending.
- CI workflow audited (pinned Blood 0.0.23, build prerequisites, lock/check/test/
  lint/build/protocol/native-host/mock-PTY/release benchmark smoke); hosted CI
  could not be triggered in this environment because `gh` is unauthenticated;
  closest equivalent local and clean-worktree checks passed.
- Each remaining sub-milestone must leave the build, Blood tests, lint and
  relevant integration tests passing.

### Completion criteria

- [x] External discard/wake root cause reproduced and fixed with regression
      tests (mock + real Chromium).
- [x] Project foundations modularization, documentation, CI and quality gates
      implemented; MIT license file added with copyright-holder placeholder
      pending maintainer confirmation (8.2).
- [x] Selection lifecycle correctness audited and covered (8.3).
- [x] Navigation improvements implemented and tested (8.4).
- [x] Chronological sorting both directions implemented (8.5).
- [x] Window separators implemented without breaking selectable rows (8.6).
- [x] Move window picker consistent and covered (8.7).
- [x] Initial performance baseline recorded with repeatable commands/results
      (old 8.7; now 8.8 remaining redraw/broader scenarios).
- [x] Existing tab/multi-tab/visual/search/sort/metrics behavior preserved
      through remaining Milestone 8 changes.
- [x] `blood check`, `blood test`, `blood lint`, builds and integration tests
      pass for completed 8.1/8.2/8.3/8.4/8.5/8.6/8.7 work.
- [x] Git commit(s) created for completed work.

---

# Milestone 9 — Performance Engineering

**Status: COMPLETE — Milestones 9.1–9.5 complete**

### Objective

Make BloodyTabs feel instantaneous and keep its resource footprint low through
measured optimization, using the baseline established at the end of Milestone 8.

### Focus areas

- Profile rendering and redraws, including responsive resizing and large tab
  collections.
- Optimize input-to-render latency and retained-frame updates.
- Optimize fuzzy search, filtering and sorting (including chronological/window
  behavior added earlier).
- Reduce unnecessary allocations, copies and display-label formatting.
- Optimize event processing and snapshot reconciliation without weakening
  authoritative browser confirmation.
- Measure large tab collections (100/500/1000/5000+ tabs).
- Reduce idle CPU and memory overhead, including worker/polling behavior and
  metric-sampling lifecycle.
- Record before-and-after benchmarks for every substantive optimization.

### Performance work

Measure:

- Cold startup time.
- Warm startup time.
- Idle memory consumption.
- CPU usage while idle.
- Input-to-render latency.
- Browser event processing latency.
- Search performance.
- Rendering performance with large tab collections.
- Resource monitoring overhead.

### Optimization

Investigate:

- Incremental rendering.
- Event batching.
- Bounded message queues.
- Efficient tab indexing.
- Cached display labels.
- Allocation reduction.
- Efficient fuzzy search.
- Avoiding unnecessary full snapshots.
- Avoiding unnecessary redraws.
- Copy-on-write or borrow-friendly hot paths where supported by Blood.
- Avoiding repeated process/file scans outside active monitoring.

Optimize measured bottlenecks rather than guessing, and retain correctness and
honest metric scoping.

### Completion criteria

- [x] Performance baseline from Milestone 8 reproduced and compared (M9.1).
- [x] Major bottlenecks profiled (M9.1).
- [x] Measured optimizations implemented (M9.2–M9.5 complete).
- [x] Before-and-after benchmarks recorded for every optimization.
- [x] No regressions in correctness, async confirmation or UI behavior.
- [x] Large tab collections tested (100/500/1000/5000/10000-tab M9.1 baseline;
      revalidate after each optimization).
- [x] Idle overhead and input-to-render latency measured (M9.1).
- [x] Git commit(s) created for completed work (M9.1–M9.5).

#### Milestone 9.1 — Comprehensive Performance Audit and Profiling

**Status: COMPLETE**

- **Completed audit:** Inspected the hot paths in `core/state.blood`,
  `core/events.blood`, `core/operations.blood`, `core/selection.blood`,
  `core/move.blood`, `core/search.blood`, `core/metrics.blood`, `ui/app.blood`,
  `ui/input.blood`, `ui/resource_view.blood`, transport/IPC and mock runtime;
  added measurement-only Blood benchmarks, a real-PTY lifecycle/input/soak
  harness and a fake-bridge TUI IPC harness; reproduced the Milestone 8
  baseline and recorded all results/methodology/limitations in
  `docs/PERFORMANCE.md`.
- **Measured findings:** Snapshot re-application is quadratic (`infer_snapshot_replacements`
  O(n²); 5k tabs ~80 ms vs ~7 ms initial; 10k ~329 ms vs ~18 ms). Every tab
  event rebuilds all rows/labels and visible/window caches (5k event ~5 ms,
  10k ~11 ms; real IPC 5k event avg ~4 ms; 100-event burst ~335 ms). Sort/search
  over full lists costs ~2–16 ms at 5k–10k tabs depending on mode/shape.
  Stable-ID lookup is linear causing O(k×n) selection cleanup (256 marks
  3.9/7.4 ms at 5k/10k) and position-dependent move-picker latency. Full-list
  visual draw is 1.2/2.1 ms vs ~0.2–0.3 ms normal. Large snapshot protocol
  decode is 30–33 ms at 10k. Realistic resource metrics are already cheap;
  normal rendering is effectively flat across tab scales. PTY lone-Esc actions
  show ~26–29 ms terminal escape-disambiguation latency; mock shutdown waits
  ~34–50 ms due to a 50 ms worker timeout. Idle RSS/cpu/threads/fds are stable
  with zero idle output bytes in mock and fake-bridge sessions.
- **Deliverables:** `tests/bench/performance_audit_bench_tests.blood`,
  `tests/bench/performance_stress_tests.blood`,
  `tests/integration/performance_audit.py`,
  `tests/integration/performance_ipc_audit.py`, and the M9.1 evidence/plan
  section in `docs/PERFORMANCE.md`. No production optimization was performed
  in this audit milestone.
- **Evidence-backed priorities:** See M9.2–M9.5 below and the detailed ranking,
  evidence, complexity/risk and validation matrix in `docs/PERFORMANCE.md`.

#### Milestone 9.2 — Snapshot/event reconciliation and row-cache pipeline

**Status: COMPLETE**

- **Completed:** Replaced quadratic snapshot replacement detection with linear
  temporary ID sets + collision-free replacement candidate map; removed the
  full old-tab snapshot clone; added an unchanged-snapshot fast path that
  still preserves deferred cleanup/pending reconciliation; optimized
  `refresh_rows` with presence/rank maps and per-window label/lowercase
  computation; added incremental changed-field row updates and direct
  pin/discard/metrics/activation cache updates; avoided redundant mark pruning
  on non-removal events. Structural create/close/move/replace still use full
  reconciliation by design.
- **Measured results (preserved M9.1 baseline vs M9.2):** Snapshot reapply
  5000 tabs 79.1 ms → 2.36 ms (-97.0%), 10000 tabs 326.0 ms → 6.88 ms (-97.9%);
  changed snapshot 5000 68.8 → 6.17 ms, 10000 372.3 → 18.4 ms; 16-replacement
  snapshot 5000 1,093 ms → 10.7 ms (-99.0%), 10000 6,067 ms → 16.1 ms
  (-99.7%); row-cache 5000 4.59 → 2.60 ms, 10000 7.96 → 5.45 ms; changed-title
  `TabUpdated` 5000 4.93 ms → 16 µs and 10000 11.7 ms → 39 µs; pin/discard/
  metrics/activation events ~99%+ faster at 5000/10000; 100-event/5000-tab
  burst 561 ms → 0.27 ms (-99.95%), 1000-event burst 5.97 s → 11.9 ms
  (-99.80%); real fake-bridge 101-event burst 335.3 ms → 1.41 ms and event
  delivery 4.04 → 0.68 ms. Structural create/close/move remain ~3.8–10.9 ms at
  5k–10k and are documented as deferred. No event batching/coalescing added;
  protocol event decode was not the bottleneck and FIFO/confirmation semantics
  remain intact. Idle/input/memory tests show no regressions; snapshot ingest/
  protocol decode remains for M9.5.
- **Validation:** `tests/bench/reconciliation_bench_tests.blood`,
  `tests/unit/snapshot_reconciliation_tests.blood`, full existing unit/mock/
  protocol/move/selection/stabilization suites, all mock PTY suites, release
  audit benchmarks, real IPC/PTY audit harnesses and all real Chromium
  integration suites. See `docs/PERFORMANCE.md` M9.2 section for tables,
  commands, complexity changes, trade-offs and residual risks.

#### Milestone 9.3 — Stable-ID index, selection and visual membership

**Status: COMPLETE**

- **Completed:** Added persistent `tab_indices: Map<str,u64>` rebuilt/cleared
  with tabs during structural reconciliation (`refresh_rows`/`clear_tabs`);
  `find_tab_index` is now O(1) with defensive bounds/ID validation and replaces
  linear `find_tab_by_id` call sites. Selection pruning and consumed-ID cleanup
  compact in place in a single pass; visual-to-marks conversion uses temporary
  membership sets and index lookups; effective selection dedup/count use set
  membership; move physical ordering dedups with `Set<u64>` and uses O(1)
  lookups. Large-selection rendering builds temporary visible-row membership
  sets per frame (small selections keep direct checks) so rendered membership
  is O(1) per row without persistent selection-cache staleness risk.
- **Measured results (M9.2 baseline vs M9.3):** stable-ID lookup at end of
  10000 tabs 57.96 µs → 27 ns (~2100×); middle lookup 26.0 µs → 28 ns; move
  open at middle/end 99–162 µs at 5000–10000 tabs → ~3.6 µs constant; bulk
  64-ID order 2.19 ms → 15.1 µs at 10000 (-99.3%); full 10000-mark prune
  416.3 ms → 0.66 ms (-99.84%); visual-to-marks exit 608.3 ms → 2.19 ms at
  10000; full visual render 1.81 ms → 0.34 ms and full marked render 1.72 ms →
  0.50 ms at 10000. Structural event timings remained neutral within noise
  (~2.9–4.6 ms at 5000, ~8–13 ms at 10000); M9.2 non-structural event/snapshot
  gains preserved and TabUpdated burst improved further (1000-event/5000-tab
  11.9 ms → 1.25 ms). IPC RSS/mock idle RSS/startup/input all within shared-host
  variance (no material regression; one map entry per unique tab ID).
- **Validation:** `tests/bench/selection_index_bench_tests.blood`,
  `tests/unit/stable_id_index_tests.blood`, all existing unit/protocol/mock/
  selection/visual/move/snapshot/stabilization tests, mock PTY suites, M9.1/M9.2
  audit benchmarks, IPC/PTY/baseline audits and all real Chromium integration
  suites. See `docs/PERFORMANCE.md` M9.3 section for full tables, complexity,
  trade-offs and residual risks.
- **Deferred:** structural `TabCreated`/`TabClosed`/`TabMoved`/`TabReplaced`
  still use full row/visible reconciliation and can revisit incremental row
  splicing after M9.4/M9.5 if still a priority; direct standalone
  `is_visual_tab`/`is_marked_tab` calls remain O(k) (render path is optimized);
  visual range extension still materializes ranges per step.

#### Milestone 9.4 — Search, filter and sort hot paths

**Status: COMPLETE**

- **Completed:** cached exact query/SearchPlan reuse in `AppState` without
  caching tab-dependent results; precomputed per-window filter matches and
  cheap status/domain/window filtering before fuzzy scoring; fast empty-query
  path; tier-preserving scoring shortcuts (title dominance, URL-only
  substring scanning, early field exits, first/last-byte substring prechecks)
  and per-rebuild browser/status/window score preparation; compact title/domain
  prefix keys with exact byte fallback and lazily cached rank groups; sortedness
  prechecks to skip already-sorted sorts; explicit per-field query relevance for
  active-search `TabUpdated`/`TabPinned`/`TabActivated`/`TabDiscarded` events.
  Preserved exact match tiers/weights, deterministic ties, missing/zero
  timestamps, pinned/active/chronological ordering, stable selection and
  window-section behavior; no protocol or dependency changes.
- **Measured results (M9.1/M9.4 baseline vs M9.4, release 1000–10000 tabs):**
  multi-term/substring/subsequence/no-match search improved ~1.7–2.7× and
  repeated/typing improved ~1.7–2.2× at 5k–10k; browser ~1.4–1.5×, URL
  ~1.6–1.8×; long fuzzy 10k 9.94→4.64 ms, long URL 10.75→7.73 ms, domain text
  8.52→5.78 ms. Name/domain sorting improved ~2.0–3.8× at 5k–10k with exact
  tie semantics; chronological/pinned/active modes were neutral within shared
  host variance. Active-search irrelevant timestamp/audible events at 5000
  dropped ~1.4–1.5 ms→~1.1–1.4 µs, irrelevant pin toggles ~1.6 ms→~26 µs,
  while relevant title updates still re-rank (~1.66→0.95 ms). Simple operator
  filters and parse microbenchmarks stayed within shared-host noise; no
  benchmark-only hacks were added. Full tables/caveats/commands are in
  `docs/PERFORMANCE.md`.
- **Validation:** `tests/unit/search_sort_optimization_tests.blood` and
  `tests/bench/search_sort_bench_tests.blood` plus all unit/protocol/mock tests
  (244 passed), `blood lint` (0 findings), builds, version check,
  protocol/native-host/mock PTY suites, all 11 real Chromium suites, IPC/PTY/
  baseline audits, and M9.1–M9.3 search/sort, reconciliation and selection
  benchmarks.
- **Deferred/remaining:** structural lifecycle events still use full row/
  visible reconciliation; long cached-string scans and single-filter operator
  paths remain; lifecycle/shutdown, protocol/memory polish are M9.5.

#### Milestone 9.5 — Lifecycle, protocol/memory and polish

**Status: COMPLETE**

- **Completed:** added a strict single-pass `std.json.Pull` fast path for
  `tab_snapshot` envelopes with exact fallback to the existing generic decoder
  for unhandled/invalid shapes; byte-preserving validated forwarding in the
  native host (retaining capability rewrites); early skips in snapshot
  replacement inference for empty/same-ID-order snapshots; move-based compaction
  of oversized decoded tab vectors; exact-capacity row caches; release/trim of
  oversized row/map/visible/selection storage on significant shrink/clear; and
  wakeable mock shutdown via command-sink closure plus deadline-based worker
  waits (200 ms tick cap, ~5 idle wakes/s instead of 20/s). Lone-Esc timeout
  investigation confirmed the fixed private 25 ms `pkg/terminal` decoder
  constant with no application configuration; documented without hacks.
- **Measured results (pre-M9.5 vs M9.5):** 10k snapshot decode ~30.4 ms →
  ~9.4 ms (~3.2×); native-host 10k browser→TUI forward ~49.2 ms → ~24–27 ms;
  host shutdown ~3.2 ms; 10k apply initial ~13.3 → ~8.8 ms and unchanged
  reapply ~4.2 → ~2.6 ms; reconnect+changed-snapshot 10k ~20.9 → ~9.0 ms;
  1k real IPC reconnect avg ~7.38 → ~5.33 ms; retained estimated state at 10k
  ~12.67 → ~8.64 MB (-32%), fresh-process 10k RSS ~21.1 → ~17.3–18.0 MB;
  large→small replacement RSS 22.73→22.73 MB (unchanged) → 17.13→10.52 MB
  (-6.6 MB) with retained estimate 5.30 MB → 85 KB; cleared selection
  capacities 16,384 → 8; mock shutdown ~33.8–49.9 ms → 0.51–0.66 ms normal
  (0.86 ms after stress); IPC 10k snapshot ingest ~38.0 → ~22.7 ms and
  bridge shutdown ~8.2 → ~2.0 ms. Repeated reconnect cycles plateau at
  ~15.3 MB RSS (no unbounded leak); VmHWM remains historical peak. Escape
  latency remains ~26–28 ms legacy-mode decoder timeout.
- **Validation:** `tests/bench/protocol_lifecycle_bench_tests.blood`,
  `tests/unit/protocol_lifecycle_optimization_tests.blood`, fast/generic
  protocol equivalence tests, `tests/integration/performance_memory_audit.py`,
  `tests/integration/performance_host_audit.py`, all existing M9.1–M9.4
  benchmarks, full `blood check`/`blood test` (251 passed)/`blood lint`
  (0 findings), both builds, version check, protocol/native-host/mock PTY and
  all 11 real Chromium suites, IPC/PTY/baseline audits.
- **Deliberately deferred/remaining:** structural lifecycle events still rebuild
  rows/visible order; long-string search scans and generic non-snapshot protocol
  decoding remain; lone-Esc timeout remains dependency-owned; no heap-profiler
  attribution or multi-hour soak; resource metrics path remains opportunistic.
  Full M9 cumulative summary, caveats and commands are in
  `docs/PERFORMANCE.md`.

---

# Milestone 10 — Domain Tree and Group Operations

**Status: COMPLETE**

### Objective

Add a dedicated Domain Tree Mode without replacing or compromising the existing
Flat Mode.

### Confirmed behavior

- Domain Tree must be a separate view/mode.
- The existing flat tab list remains intact.
- Users can switch between Flat Mode and Tree Mode.
- Tree Mode groups tabs by registrable domain and supports expand/collapse,
  group selection and group-level operations.
- Native browser tab groups (Milestone 12) remain distinct from the virtual
  domain tree.

### Requirements

- Registrable-domain grouping (eTLD+1 where practical, with explicit handling
  for localhost/IP/file/internal URLs and unknown domains).
- Expand/collapse with predictable keyboard navigation and clear visual
  hierarchy.
- Group selection and group-level close, pin/unpin, discard and move using
  existing safety guards, confirmations and aggregate partial-failure reporting.
- Stable selection and filtering across mode switches, sort/search changes,
  external tab creation/closure/move/replacement and refresh events.
- Preserve Flat Mode behavior, visual selection, Space marks and existing
  keybindings; define mode-switch and tree keys without conflicts.
- Efficient incremental updates and caching for large tab collections; avoid
  rebuilding the entire tree or allocating unnecessary labels on every event or
  render.
- Resource-monitoring dashboard remains available and unaffected.
- Clear documentation/help for Tree Mode and group operation semantics.

### Completion criteria

- [x] Flat Mode and Tree Mode switchable with existing flat behavior preserved.
- [x] Registrable-domain grouping implemented with edge-case handling.
- [x] Expand/collapse and tree navigation work.
- [x] Group selection and group-level close/pin/discard/move implemented safely.
- [x] Stable selection/filtering across mode changes and live updates.
- [x] Incremental updates/caching keep large collections responsive.
- [x] Help/docs updated and tests cover mock + real Chromium.
- [x] Performance measured against Milestone 8/9 baselines.
- [x] Git commit(s) created.

### Implemented

- **Prerequisite fixes:** BUG-038 (browser metadata search invalidation) and
  BUG-039 (optional-index structural reconciliation) fixed with regression
  tests before building the tree; BUG-044 remains documented unchanged.
- **Domain identity (`domain/domain.blood`):** `std.url` URL/IDNA host
  normalization, curated multi-label public/private suffix table with
  deterministic fallback, explicit `localhost`, IPv4/IPv6, non-HTTP scheme, and
  `(no domain)` handling.
- **Derived model (`core/domain_tree.blood`):** browser-scoped stable group
  identities, groups for all tabs with visible filtered counts, flattened node
  cache, stable selection keys with filter restoration, collapsed set, and
  explicit invalidation. Pin/discard/active events update counts in place; URL
  changes within the same registrable domain do not rebuild groups; structural
  and domain changes rebuild lazily/while active; expand/collapse splices only
  the affected nodes.
- **Separate view (`ui/domain_tree_view.blood`, `ui/input.blood`):** file-
  explorer style domain folders with indented tab leaves, expand/collapse,
  group counts/pinned/sleeping/ACTIVE metadata, tree header/badge, responsive
  narrow rendering, tree-specific help/footer, isolated key dispatch, flat
  mode selection/marks preserved across `t`/`Esc` switching.
- **Group operations:** close, pin/unpin, discard and move reuse existing
  batch/confirmation/pending/move-sequence systems; 256-cap and partial
  failures are reported; `Space` marks all tabs in a domain (or one leaf) for
  existing bulk operations. Group actions operate on all tabs in the domain.
- **Search/sort integration:** existing query syntax/scoring/filtering rebuilds
  filtered tree membership; empty parent groups disappear; visible/total counts
  are shown; tabs inside groups follow existing sort modes; flat search/sort
  behavior is unchanged.
- **Coverage:** `tests/unit/domain_tree_tests.blood` (normalization, grouping,
  navigation, rendering, filtering, cache invalidation, group ops, 300-tab cap,
  randomized 160-step invariants), mock and real Chromium PTY smoke tests,
  `tests/bench/domain_tree_bench_tests.blood`, and docs including
  `docs/DOMAIN_TREE.md`. Actual measurements are recorded in
  `docs/PERFORMANCE.md`.

---

# Milestone 11 — Multi-Browser Architecture

**Status: COMPLETE**

### Objective

Evolve BloodyTabs into a unified TUI for Chromium, Firefox and Zen Browser
without hardcoding browser-specific logic into the application core.

### Architecture requirements

- Browser-neutral core with explicit browser adapter boundaries.
- Browser-instance identity so multiple browser instances can connect
  independently and coexist.
- Unified search and tab management across connected browsers.
- Capability-aware operations across browsers: perform an operation when the
  relevant adapter supports it; report unsupported operations accurately rather
  than hiding or faking success.
- Independent connection, reconnection, timeout and failure handling per
  browser instance; one browser failing must not freeze or corrupt others.
- Preserve existing Chromium integration, protocol compatibility,
  v1 extensions and mock tests; evolve protocol minimally and compatibly.
- Resource metrics remain scope-honest per browser/host; do not attribute one
  browser's totals to another.

### Firefox integration

Add Firefox without changing the core application.

Implement a Firefox-specific browser adapter using its supported extension and
native communication APIs using the same browser-independent protocol.

Requirements:

- Firefox tab discovery.
- Tab lifecycle events.
- Tab activation.
- Tab closure.
- Pin/unpin.
- Tab movement.
- Discard/wake where supported.
- Capability reporting.
- Error handling.
- Native Messaging integration.
- Real Firefox verification and clear reporting of unsupported operations.

### Zen Browser investigation and integration

Investigate whether Firefox and Zen Browser can share an adapter, accounting for
actual browser-specific differences rather than assuming identical APIs.

- Compare extension API support, native messaging host registration/paths,
  process model, window/tab/group behavior, discard/tab lifecycle behavior and
  capabilities in real Firefox and Zen builds.
- Decide and document whether a shared adapter with capability/profile
  detection or separate thin adapters is justified.
- Integrate Zen Browser with the same unified browser-neutral core and
  capability semantics.
- Add mock/deterministic fixtures where browser APIs permit, and real integration
  tests where available in the test environment; document what cannot be
  verified locally.

### Completion criteria

- [x] Browser-neutral core and adapter boundaries documented/implemented.
- [x] Browser-instance identity and multiple concurrent instance connections work.
- [x] Firefox adapter implemented and verified with real Firefox tabs.
- [x] Zen Browser adapter-sharing investigation documented and integration
      implemented where feasible.
- [x] Unified search/management works across connected browsers.
- [x] Capability-aware cross-browser operations report unsupported actions
      accurately.
- [x] Independent per-browser connection/failure handling tested.
- [x] Chromium remains functional and all prior tests pass.
- [x] Git commit(s) created.

### Implemented

- **Core identity/state:** added `core/browsers.blood` (`BrowserInstance`),
  per-instance capabilities/connection/focus/error/metrics/sampling state and
  browser-scoped tabs/windows/indices. Legacy single-browser mirror fields are
  preserved and synchronized for existing callers/tests. `browser_filter_id`
  supports per-instance UI filtering; tab/window IDs from different instances
  cannot corrupt each other even when raw IDs collide.
- **Source-aware events and snapshots:** `apply_envelope_from` /
  `apply_adapter_frame_from` attribute snapshots, capabilities, tab events,
  focus, metrics, errors and disconnects to their owning instance. Targeted
  snapshots replace only that instance's tabs; legacy untargeted snapshots still
  replace all tabs. A new browser ID while another instance remains connected is
  an additional instance; disconnect followed by restart replaces the old
  single instance compatibly.
- **Per-instance operations/metrics:** pending operations, move sequences and
  outbound targets own their browser ID; disconnect cancels/fails only that
  instance. Capability checks are per owning tab/browser. Mixed-browser bulk
  operations execute supported tabs and explicitly report skipped/unsupported/
  disconnected tabs while retaining selection. Metrics storage/sampling and
  dashboard mirror are per instance; sampling subscriptions are sent per
  supported connected browser.
- **Concurrent transport:** `transport/chromium_client.blood` now multiplexes
  multiple native-host Unix connections in one poller with independent
  input/output buffers and partial-write handling, learns `browser_id` from
  `browser_connected`, sends source-attributed UI messages and routes targeted
  TUI outbound commands per instance. Internal routing prefix never changes the
  v1 wire protocol. `main.blood` accepts `--multi` (legacy `--chromium` alias).
- **Protocol compatibility:** added optional omitted-when-unset
  `browser_connected.browser_family` field; all v1 payloads/errors/framing are
  compatible. `browser_family` fallback derives family from browser/adapter
  metadata for older adapters. Chromium also declares `chromium`; Firefox/Zen
  declare `firefox`/`zen`.
- **UI:** multi-instance count badge, `LINK n/m connected`, browser filter
  indicator and `b` cycling in flat/tree/visual/resource views, `[chr1]`/
  `[ffx2]` ownership badges on rows and Domain Tree groups so identical domains
  across instances are distinguishable; resource dashboard names current
  instance.
- **Firefox/Zen adapter:** shared `adapters/firefox/` Gecko MV3 extension
  (`background.scripts`, stable Gecko ID, permissions tabs/sessions/storage/
  alarms/nativeMessaging) with runtime `getBrowserInfo().zen` family detection,
  profile-scoped storage.local identity, Gecko pin/discard/restore behavior,
  reconnect/disconnect handling and no reliance on `tabs.onReplaced`. Setup:
  `docs/FIREFOX.md`, `docs/ZEN.md`, `scripts/install-firefox-host.sh`,
  `scripts/install-zen-host.sh`.
- **Real-browser verification:** `tests/integration/gecko_adapter_smoke.py`
  passed against real Firefox 162.0.2 and real Zen 1.28b (temporary extension
  via Marionette, real native host, BrowserConnected family/ID/capabilities,
  snapshot, tab creation/update, correlated snapshot request, pin command and
  event). `tests/integration/multi_browser_worker_smoke.py` passed with two
  concurrent bridge connections through the real TUI (simultaneous snapshots,
  filter cycling, targeted command routing, independent disconnect).
  `tests/integration/multi_chromium_profiles_smoke.py` verified two real
  headless Chromium profiles/extensions/native hosts connected simultaneously
  with distinct snapshots, `[chr1]`/`[chr2]` ownership badges and browser filter
  cycling.
- **Coverage/docs:** `tests/unit/multi_browser_tests.blood` covers identity,
  snapshots, duplicate IDs, source events, focus, disconnect isolation,
  per-instance capabilities/mixed skip reporting, filter/metrics isolation,
  per-tab search, Domain Tree badges and protocol `browser_family`/fallback.
  Updated `README.md`, `BUGS.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md`,
  `docs/PROTOCOL.md`, `docs/TESTING.md`, `docs/PERFORMANCE.md`,
  `docs/BROWSERS.md`, `docs/FIREFOX.md`, `docs/ZEN.md`, `docs/CHROMIUM.md`,
  `tests/integration/README.md` and version-check/protocol-compat scripts.
- **Compatibility gaps:** Zen default window-sync/workspace behavior
  (mirrored tabs, cross-window move ID changes, noisy events) is documented as
  experimental in `docs/ZEN.md` and BUGS.md; mixed cross-browser move/reorder
  skips tabs owned by another browser instance rather than pretending a window
  destination is shared. Per-instance resource metrics are shown for the
  selected/current instance, not as a combined cross-browser total.

---

# Milestone 12 — Native Browser Tab Groups

**Status: COMPLETE (Phases 1–4: protocol, core/mock, real Chromium/Firefox/Zen adapters, Native Groups TUI)**

### Objective

Support browser-native tab groups where the browser exposes them, while keeping
them distinct from BloodyTabs' virtual Domain Tree (Milestone 10).

### Requirements

- Discover and display native browser groups with their metadata/state where
  available.
- Create, rename and remove native groups where supported.
- Move tabs between native groups where supported.
- Browser-specific capability handling: unavailable operations fail clearly or
  stay hidden; never fabricate group support.
- Clearly distinguish native browser groups from virtual registrable-domain
  groups and support showing both without conflating their semantics.
- Preserve stable tab/group selection, filtering, move/reorder safety,
  confirmations and aggregate partial-failure reporting.
- Extend protocol/mock adapter minimally and compatibly; add capability flags
  and real Chromium tests (and Firefox/Zen where supported by their adapters).

### Progress

- [x] Phase 1 protocol/domain contracts (`NativeTabGroup`, palette, `Tab.group_id`, capability flags, group events/commands/errors, strict Blood + JS validation).
- [x] Phase 2 core/mock: browser-scoped state and reconciliation, pending group operations, capability gating, deterministic mock Chromium/Gecko behavior, group search filters, tests/benchmarks/docs. (Real adapter implementation completed in Phase 3 below.)
- [x] Phase 3 real Chromium/Firefox/Zen adapters: `tabGroups` permission + runtime capability detection (permission/no-permission verified), scoped metadata/membership snapshots, event mapping/ordering/intermediate convergence, all five commands with same-window validation/revalidation, structured error mapping and strict validation, real integration/performance harnesses, installation/compatibility docs. Verified on Chromium 159.0.8154.112, Firefox 162.0.2 and Zen 1.28b; Zen workspace mirroring remains experimental/BUG-056.
- [x] Phase 4 Native Groups TUI: separate `T` view with hierarchy, TUI-only vs native folding, search/sort/selection integration, capability-gated create/add/remove-tabs/rename/color/collapse/remove-group overlays, metadata-unavailable membership-only flow, ambiguous Zen-group blocking, honest empty/offline states, real Chromium/Firefox/Zen + mock/bridge PTY coverage, unit suite and 1,000/5,000/multi-browser performance measurements.

### Completion criteria

- [x] Native group discovery/display implemented for supported browsers.
- [x] Create/rename/remove group operations implemented where supported.
- [x] Move tabs between groups implemented where supported.
- [x] Capability handling and unsupported-browser reporting verified.
- [x] Native groups clearly separated from virtual domain tree in UI/docs.
- [x] Mock + real browser integration tests pass.
- [x] Git commit(s) created.

---

# Post-M12 Engineering Milestone 13 — Lifecycle and Resource-Bound Reliability

**Status: COMPLETE (stabilization; no feature milestone)**

- Resolved BUG-063: explicit browser Connected/Disconnected-grace/Retired
  lifecycle with monotonic deadlines, same-instance reconnect recovery, bounded
  retirement cleanup and duplicate-raw-ID isolation. Default grace 30,000 ms
  (`BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100–3,600,000 ms).
- Resolved BUG-064: hard bridge limits for live connections (default 16,
  `BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, clamped 2–64) and per-connection queued
  outgoing bytes (default 2 MiB, `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped
  4 KiB–64 MiB), bounded accept/outbound work, chunked input reads, existing
  16 MiB frame limit documented, slow-peer disconnect isolation and cleanup.
- Added deterministic Blood unit tests (`browser_lifecycle_tests.blood`,
  `bridge_limits_tests.blood`), framing boundary tests and controlled-socket
  PTY integration smokes; preserved protocol v1, multi-browser isolation, real
  Chromium/Firefox/Zen behavior and no new feature work. BUG-056 and BUG-057
  remain unchanged documented limitations. Planned Milestone 13 Action History
  and Undo remains PLANNED and was not started.

---

# Milestone 13 — Action History and Undo

**Status: PLANNED**

### Objective

Provide inspectable, reversible action history beyond the existing quick
closed-tab/window restoration.

### Confirmed key behavior

- `u` retains its existing closed-tab/window restoration behavior.
- `Shift+u` opens an action-history popup.
- The user selects an action to inspect and reverse.
- This is a future feature, not part of the immediate Milestone 8 work.

### Requirements

- Track reversible operations across single-tab, bulk, visual/multi-selection,
  move/reorder, pin/unpin, discard/wake and close actions where reversal is
  supported by the adapter.
- Record action metadata required for inspection: action type, affected stable
  IDs/titles/window/destination, timestamp/sequence, before/after state,
  partial-failure outcome and capability requirements.
- Implement `Shift+u` action-history popup with keyboard navigation, inspection
  details and explicit reverse confirmation.
- Preserve `u` restoration semantics and help/documentation distinctions.
- Handle external changes, missing/replaced IDs, closed windows, changed tab
  state and partial failures safely; never claim undo succeeded without
  authoritative browser confirmation.
- Avoid persistent storage/database unless separately justified; keep session
  history bounded and allocation-conscious.
- Coordinate with async pending-operation lifecycle to prevent duplicate
  dispatch or conflicting in-flight reversals.

### Completion criteria

- [ ] Existing `u` closed-tab/window restore behavior unchanged and verified.
- [ ] `Shift+u` action-history popup implemented and documented.
- [ ] Reversible actions tracked with inspectable details.
- [ ] Reversal implemented with authoritative confirmation and partial-failure
      reporting.
- [ ] External changes/replaced IDs/window closure handled safely.
- [ ] Mock + real browser tests cover success, failure, stale targets and
      duplicate dispatch.
- [ ] Git commit(s) created.

---

# Milestone 14 — Platform Support and Distribution

**Status: PLANNED**

### Objective

Allow BloodyTabs to be launched conveniently from any workspace, support
platform-specific behavior where feasible, and prepare the project for daily use
and distribution.

### Cross-platform launcher and focus integration

Allow BloodyTabs to be opened globally from any workspace without depending on
one window manager or desktop environment.

The application must remain independent of the launch mechanism.

Implement platform adapters for:

- Global shortcut registration or integration.
- Opening the user's preferred terminal.
- Identifying the BloodyTabs window.
- Focusing the browser window.
- Workspace switching where supported.
- Returning to the previous application when BloodyTabs closes.

#### Linux

Investigate:

- Hyprland.
- KDE Plasma.
- GNOME.
- Other common window managers.

Do not hardcode Hyprland-specific logic into the core.

Provide documented manual shortcut configuration where universal registration
is unavailable.

#### macOS

Investigate:

- Supported global shortcut mechanisms.
- Terminal launching.
- Browser-window focus.
- Space switching limitations.

#### Windows

Investigate:

- Global shortcut mechanisms.
- Terminal launching.
- Browser-window focus.
- Virtual desktop behavior.

Windows support must be tested against the actual Blood toolchain and platform
APIs.

### Native host, browser and platform installation

- Extend native-host installation automation beyond the current Linux/Chromium
  scope to supported browsers/platforms where feasible.
- Browser extension packaging/installation instructions for Chromium, Firefox
  and Zen.
- Non-Linux native-host resource metrics/platform collectors where justified
  and feasible, preserving honest unavailable states.
- Platform-specific shortcuts/terminal integration documentation.

### Configuration and UI polish

Consider preserving existing planned polish/configuration tasks:

- Themes.
- Configurable colors.
- Compact and detailed layouts.
- Browser indicators across multi-browser instances.
- Favicon support where practical.
- Better status indicators.
- Optional detail pane.
- Optional command palette.
- Configuration file.
- Persistent preferences.
- Configurable keybindings where it improves discoverability without breaking
  existing defaults.

### Release and packaging

Prepare BloodyTabs for actual daily use and distribution.

Deliverables:

- Installation instructions.
- Build instructions.
- Configuration documentation.
- Browser extension installation instructions.
- Native Messaging registration instructions.
- Platform-specific launcher instructions.
- Troubleshooting guide.
- Architecture documentation.
- Supported browser/platform matrix.
- Versioned release artifacts.

Quality checks:

- Fresh installation.
- Clean startup.
- Browser connection and reconnection.
- All supported operations.
- Error handling.
- Shutdown and terminal restoration.
- Platform-specific behavior.
- Performance regression checks.

### Completion criteria

- [ ] Platform abstraction defined.
- [ ] Linux launcher/global shortcut implemented and tested.
- [ ] macOS support investigated and implemented where feasible.
- [ ] Windows support investigated and implemented where feasible.
- [ ] Browser focus/workspace switching works where supported; unsupported
      behavior documented.
- [ ] Installation/packaging supports documented browser/platform targets.
- [ ] Configuration/UI polish tasks reconciled and implemented where planned.
- [ ] README complete.
- [ ] Installation documented.
- [ ] Browser setup documented.
- [ ] Platform setup documented.
- [ ] Release build tested.
- [ ] Known limitations documented.
- [ ] Versioned release created.
- [ ] Git commit(s) created.

---

# Development Rules

## Blood-first development

Blood is the primary application language.

Do not move application logic into another language because it is more familiar or convenient.

Before using an unfamiliar Blood feature:

1. Read the official documentation.
2. Inspect installed examples.
3. Verify the actual API.
4. Test the smallest example.
5. Integrate it into BloodyTabs.

Keep the compiler version pinned once a working baseline is established.

## Architecture

Keep these layers separate:

1. Application core.
2. Browser protocol.
3. Browser adapters.
4. Platform adapters.
5. Terminal UI.

The core must not directly depend on Chromium, Firefox, Hyprland or a specific terminal emulator.

## Performance

Performance is a project-wide requirement. Every milestone must account for CPU,
memory, rendering, input latency, allocation overhead and large tab
collections; Milestone 9 provides dedicated baseline/optimization work but is
not the only milestone responsible for performance.

- Avoid busy loops.
- Prefer event-driven updates.
- Avoid unnecessary allocations in hot paths.
- Cache tab state.
- Use incremental rendering.
- Keep I/O out of blocking UI operations.
- Avoid excessive browser polling.
- Measure before optimizing.
- Record repeatable before-and-after benchmarks for substantive changes.

## Git

Git commits are mandatory at every completed milestone.

Use Conventional Commits.

Examples:

- `feat(tui): implement native tab interface`
- `feat(protocol): define browser communication protocol`
- `feat(chromium): connect browser tab events`
- `feat(tabs): implement tab management commands`
- `perf(search): optimize fuzzy filtering`
- `fix(platform): handle browser window focus`

Before each commit:

1. Inspect `git status`.
2. Review `git diff`.
3. Run relevant tests and checks.
4. Stage only relevant files.
5. Create a descriptive commit.

Never:

- Force-push.
- Rewrite published history.
- Use destructive Git commands without approval.
- Discard unexpected user changes.
- Commit secrets or personal browser data.
- Claim a milestone is complete without testing it.

After each task, report:

- Files changed.
- Tests executed.
- Test results.
- Commit hash.
- Commit message.
- Remaining uncommitted changes.

## Milestone discipline

Implement one milestone at a time.

Do not start later milestones prematurely.

Each milestone must preserve existing functionality.

If a feature cannot be implemented using the current Blood capabilities, investigate the limitation and explain it before introducing another language or dependency.

---

# How to Run and Inspect BloodyTabs

Run commands from the project root.

## Launch the application

```bash
blood run
```

Or build and execute:

```bash
blood build
./bloodytabs
```

## Run checks

```bash
blood check
blood test
blood lint
blood build
```

## Inspect the latest changes

```bash
git status
git diff
git diff --stat
```

## Inspect recent commits

```bash
git log --oneline --decorate -10
```

## Inspect the latest commit

```bash
git show --stat HEAD
git show HEAD
```

## Compare against the previous milestone

```bash
git diff HEAD~1..HEAD
```

## Run the application after every UI change

```bash
blood run
```

Verify the actual interface and keyboard interactions, not just compilation.

---

# Current Next Action

Milestone 8.1 (external discard/wake reliability), Milestone 8.2
implementation (project foundations, modularization, open-source documentation,
CI, versioning policy and licensing audit), Milestone 8.3 (selection lifecycle
correctness), Milestone 8.4 (navigation improvements), Milestone 8.5
(chronological sorting in both directions), Milestone 8.6 (window sections),
Milestone 8.7 (move window picker consistency), and Milestone 9.1
(comprehensive performance audit/profile),
Milestone 9.2 (snapshot/event reconciliation and row-cache pipeline),
Milestone 9.3 (stable-ID indexing and selection/visual membership),
Milestone 9.4 (search, filtering and sorting hot paths) and Milestone 9.5
(lifecycle, protocol/memory and polish) are complete. The MIT `LICENSE` still
contains the explicit placeholder
`[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` awaiting maintainer
confirmation before the license is finalized.

Milestone 9 is complete; review the cumulative M9 results and limitations in
`docs/PERFORMANCE.md`. **Milestone 10 — Domain Tree and Group Operations** is
now complete with domain grouping, separate Tree Mode, group operations,
search/sort integration, incremental cache updates, mock/real Chromium coverage
and recorded performance measurements (see `docs/DOMAIN_TREE.md` and
`docs/PERFORMANCE.md`). Preserve all completed Milestone 1–10 behavior,
including stabilized mock/Chromium operations, visual/multi-tab actions, move
picker, search/sorting, navigation, window sections, performance/memory
behavior, honest resource monitoring and the flat list's default behavior.
Milestone 11 is complete as well: BloodyTabs now supports multiple concurrent
Chromium/Firefox/Zen instances through browser-neutral core contracts, source-
aware concurrent bridge transport, capability-aware mixed operations and a
shared verified Firefox/Zen adapter. The subsequent post-M11 reliability audit
closed confirmed issues BUG-040, BUG-041, BUG-044, BUG-051, BUG-052, BUG-054
and BUG-055 with regression tests; BUG-056 (Zen window-sync) and BUG-057
(cross-instance move/reorder skips) remain documented limitations. **Milestone
12 — Native Browser Tab Groups** is now complete across Phases 1–4 (protocol,
core/mock, real Chromium/Firefox/Zen adapters and the separate Native Groups
TUI view; see `docs/NATIVE_GROUPS.md` and `docs/PERFORMANCE.md`). A post-M12
reliability and product audit then closed confirmed issues BUG-058–BUG-062
(browser-scoped identity/reconciliation, stale view/filter/overlay state,
native-group ambiguity/overlay safety, protocol validator alignment and
transport/native-host lifecycle resilience) with regression tests and refreshed
performance/memory measurements; BUG-056 (Zen workspace mirroring) and BUG-057
(cross-instance move/reorder skip limitation) remain documented, and newly
subsequent post-M12 engineering milestone M13 (Lifecycle and Resource-Bound
Reliability) closed BUG-063 and BUG-064 with deterministic browser grace/
retirement and hard bridge connection/queue bounds. Preserve all completed
Milestone 1–12 behavior. Planned Milestone 13 (Action History popup) remains
planned and was not started.
