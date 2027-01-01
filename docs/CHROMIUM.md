# BloodyTabs Chromium Integration (Milestones 3–7, 12)

Chromium support is a thin Manifest V3 extension plus the Blood native-messaging
host. The Blood TUI remains the primary application; the extension only maps
Chromium tab/window APIs to the v1 protocol in `docs/PROTOCOL.md`.

## Build and verify

From `/home/friday/Projects/BloodyTabs`:

```sh
blood pkg lock --offline
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host
```

Run integration harnesses:

```sh
python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host
python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host
python3 tests/integration/chromium_move_reliability_smoke.py ./bloodytabs-host
python3 tests/integration/adapter_reliability_mock_smoke.py
python3 tests/integration/native_group_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/native_group_performance_smoke.py
python3 tests/integration/external_discard_wake_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/sort_timestamps_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/chromium_metrics_smoke.py ./bloodytabs-host
python3 tests/integration/tui_chromium_pty_smoke.py
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_move_picker_mock_pty_smoke.py
python3 tests/integration/tui_operations_chromium_pty_smoke.py
python3 tests/integration/tui_search_sort_chromium_pty_smoke.py
python3 tests/integration/stabilization_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/tui_stabilization_chromium_pty_smoke.py
python3 tests/integration/tui_multitab_chromium_pty_smoke.py
python3 tests/integration/tui_metrics_chromium_pty_smoke.py
```

See `docs/TESTING.md` for the full test-category/CI separation and
`tests/integration/README.md` for harness descriptions. General build commands
are in `README.md`/`CONTRIBUTING.md`.

The Chromium harnesses need `chromium` on `PATH` (or
`CHROMIUM_BIN=/path/to/chromium`) and use headless Chromium with a temporary
profile. The PTY harness also requires the built `bloodytabs` and
`bloodytabs-host` binaries in the repository root.

## Register the native messaging host (Arch Linux / Chromium)

The extension has a fixed public key and extension ID:

```text
hbifdeolpkkkidgfmiolfhppbjnjjbeb
```

Install the host manifest into Chromium's native messaging host directory:

```sh
cd /home/friday/Projects/BloodyTabs
./scripts/install-chromium-host.sh
```

This writes `com.bloodytabs.host.json` to:

```text
${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts/com.bloodytabs.host.json
```

with `path` pointing at the absolute `bloodytabs-host` binary and
`allowed_origins` restricted to `chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/`.
The script requires an executable `bloodytabs-host`; pass a path as the first
argument or `--host PATH`, or set
`BLOODYTABS_CHROMIUM_PROFILE=/path/to/profile` when using a custom Chromium
`--user-data-dir`. For a custom profile directory, Chromium looks for
`<user-data-dir>/NativeMessagingHosts/com.bloodytabs.host.json`.

The installer writes JSON-escaped paths atomically with mode `0644`, refuses
symlinks/directories/unrecognized existing files, and is idempotent on repeat
or upgrade. Check, uninstall, and help:

```sh
./scripts/install-chromium-host.sh --check
./scripts/install-chromium-host.sh --uninstall
./scripts/check-installation.sh --chromium
./scripts/install-chromium-host.sh --help
```

`--uninstall` removes only a recognized BloodyTabs manifest (missing manifest
is a successful no-op) and retains the host binary, extension, profile, and
directory. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for registration,
permission, stale-extension, and bridge-socket diagnostics. Local deterministic
unsigned extension packages can be built with `scripts/package-extensions.sh`;
they are not signed store packages. Project `LICENSE` is finalized MIT and
`THIRD_PARTY_NOTICES.md` is present; release bundling/tagging/publishing still
requires explicit maintainer release approval and remains blocked by other
distribution gates.

Equivalently, create the manifest manually:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts"
cat > "${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts/com.bloodytabs.host.json" <<'JSON'
{
  "name": "com.bloodytabs.host",
  "description": "BloodyTabs Native Messaging Host",
  "path": "/home/friday/Projects/BloodyTabs/bloodytabs-host",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/"
  ]
}
JSON
chmod 0644 "${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts/com.bloodytabs.host.json"
```

## Load the Chromium extension

1. Open `chromium` and navigate to `chrome://extensions`.
2. Enable **Developer mode**.
3. Click **Load unpacked**.
4. Select `$HOME/.local/share/bloodytabs/adapters/chromium`, the persistent
   unpacked copy created by the installer. With `--prefix DIR`, select
   `DIR/.local/share/bloodytabs/adapters/chromium`. If the installer is not
   used, the repository's `adapters/chromium` directory is suitable for
   development.
5. Verify the extension ID is `hbifdeolpkkkidgfmiolfhppbjnjjbeb`.
6. Restart Chromium if the native host manifest was installed after Chromium
   started, or simply let the adapter reconnect.

Verify the loaded extension card shows version **0.5.0** and its details list
the permissions `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`,
and `sessions` (for undo/restore of closed tabs). `tabGroups` is required for
native group metadata/updates/events; no unrelated permissions, host
permissions, content scripts or browser UI are added.

> **Important: reload unpacked extensions after every extension change.**
> Chromium caches an unpacked extension's service-worker script and manifest
> permissions in the profile. Rebuilding `bloodytabs`/`bloodytabs-host`, or
> even restarting Chromium in some cases, does not reliably load new files from
> `adapters/chromium`. After editing `background.js`, `manifest.json`, or
> pulling a new revision, open `chrome://extensions`, find **BloodyTabs
> Chromium Adapter**, click **Reload**, and confirm the version/status. If the
> version still shows an older value, `sessions` is missing, or `tabGroups` is
> missing from permissions, remove the unpacked extension and load it again (or
> restart Chromium/profile after reload). `tabGroups` is a required permission,
> so an already-loaded older extension without it will report metadata/update/
> removal group capabilities false and omit `groups` until reloaded.
>
> `./scripts/install-chromium-host.sh` updates only the native-host manifest;
> it does not reload the extension. The native host executable is launched per
> connection, so rebuilding `bloodytabs-host` takes effect on the next
> extension reconnect/reload (or restart Chromium if a stale host process
> remains).

## Launch BloodyTabs

Browser bridge mode is the default and connects to Chromium, Firefox, or Zen
native hosts. `--multi` explicitly selects the same mode; `--chromium` remains
a legacy alias:

```sh
cd /home/friday/Projects/BloodyTabs
./bloodytabs
# explicit mode and legacy alias:
./bloodytabs --multi
./bloodytabs --chromium
```

Mock mode runs without a browser when explicitly selected:

```sh
cd /home/friday/Projects/BloodyTabs
./bloodytabs --mock
# or: blood run -- --mock
```

Multiple Chromium profiles can run simultaneously with the same native-host
manifest: each profile gets its own `chrome.storage.session` browser ID and its
own native-host connection, and the TUI shows both instances/filter badges.
See `docs/BROWSERS.md` for the cross-browser matrix.

Optional socket override (must match between TUI and native host):

```sh
./bloodytabs --chromium --socket /tmp/bloodytabs-test.sock
# and when launching Chromium:
BLOODYTABS_SOCKET=/tmp/bloodytabs-test.sock chromium
```

If the TUI is started before Chromium, it shows `LINK offline`; once the
extension connects through the native host and the TUI sends `client_hello`,
the snapshot arrives and `LINK connected` appears. If Chromium closes, the TUI
shows `LINK disconnected` and keeps its last snapshot responsive. When Chromium
reconnects, the extension launches a fresh native host that connects to the
same TUI socket and sends a fresh snapshot.

## Tab management operations

The TUI dispatches keyboard operations through the same v1 protocol commands
and awaits correlated responses plus authoritative events or snapshots:

| Key | Operation |
| --- | --- |
| `Enter` | Activate selected tab and focus its window (`activate_tab`); in Search/ACTIONS first Enter only focuses the top-ranked visible TUI result, second Enter activates |
| `Ctrl+Tab` / `]` | Activate next older recently used tab across browser instances (`Ctrl+Shift+Tab` / `[` reverse; modified Tab requires Kitty/modifyOtherKeys support; brackets always work) |
| `x` | Close selected tab, or close confirmed marked tabs (`close_tab`) |
| `p` | Toggle pin state, or pin/unpin all marked tabs (`set_pinned`) |
| `m` | Open destination-window picker (`move_tab` / `move_tab_to_new_window`) |
| `s` | Sleep awake eligible selected tabs; when all eligible selected tabs sleep, background-wake them via `tabs.reload` (`set_discarded: false`) |
| `gg` / `G` | Jump to first/last visible tab result (`Home`/`End` equivalent) |
| `PageUp` / `PageDown` | Move one derived list viewport with overlap; extend visual range |
| `Space` | Toggle independent stable-ID multi-selection |
| `v` | Enter/exit Vim-style visual selection range using the same `●`/blank marked state as Space marks; repeat visual pass over a marked range unmarks it |
| `Esc` | Cancel visual session, overlay/search, or clear selection |
| `J` / `K` | Physically move selected tab down/up in Chromium order (`move_tab`) |
| `m` → `New Window` | Create a Chromium window and move the tab (`move_tab_to_new_window`) |
| `u` / `U` | `u` undo last close batch from bounded close history (background `restore_closed_tab` via `chrome.sessions`, preserving active/focus and original window/index/pin; group membership restored where supported); `U` restore browser recently-closed stack directly |
| `4` | Toggle resource monitor dashboard; `m`/`c`/`t` sort processes by memory/CPU/PID |

- Multi-selection stores protocol tab IDs, so sorting and filtering cannot
  select the wrong row; closed tabs and replaced IDs are pruned/remapped.
  Navigation follows filtered/sorted result slots; clearing a filter restores
  the pre-filter cursor tab if it still exists, and page movement derives its
  step from the actual rendered list viewport rather than a fixed row count.
- Bulk close asks for confirmation when more than one tab is marked. Bulk
  pin/unpin and discard report aggregate success/failure/skipped counts.
- Discard guards prevent active, audible, loading, and already-discarded tabs
  from being sent to the extension; the extension repeats those checks against
  live Chromium tab state and verifies the discarded result.
- Chromium changes a tab's local ID when it is discarded (Chrome 159 behavior)
  and fires `chrome.tabs.onReplaced`. The extension emits `tab_replaced` so the
  Blood core remaps selection, marks, and pending operations before processing
  the subsequent `tab_discarded`/`tab_updated` event.
- Moving a tab clamps the destination index to Chromium's actual window length
  and uses source index shifting in the core model so unaffected resets stay
  consistent without repeated full snapshots.
- The move picker uses the same stable `WINDOW <short window id>` fallback
  labels as window section headers (Chromium exposes no window title through
  the current tab APIs; multi-browser sessions qualify them as
  `WINDOW <badge>:<short id>`), shows active state and cached tab/pinned counts,
  supports `j`/`k`/arrows, `gg`/`G`, Home/End and picker-viewport
  PageUp/PageDown, and hides `New Window` when `move_tab_to_new_window` is not
  advertised. Existing-window and `New Window` moves remain sequential
  `MoveSequence` operations (not falsely atomic): selected stable IDs preserve
  relative order, the first tab creates the new window and later tabs append,
  already-destination tabs are skipped/reported, and partial failures retain
  failed selections. While the picker is open, focus/tab/closure/snapshot
  events refresh counts and active markers; a vanished selected destination is
  replaced only with an explicit warning (or cancels when none remain), never
  silently retargeting Enter. See `docs/SEARCH.md` for the complete picker
  behavior. Real Chromium verification covers single existing-window moves,
  bulk moves, new-window moves and destination metadata through
  `chromium_adapter_smoke.py`, `stabilization_chromium_smoke.py`,
  `tui_stabilization_chromium_pty_smoke.py` and
  `tui_multitab_chromium_pty_smoke.py`; deterministic mock PTY coverage is in
  `tui_move_picker_mock_pty_smoke.py`.
- Wake (`s` when all eligible selected tabs sleep) uses `set_discarded {discarded:false}` → `chrome.tabs.reload` in
  the background without activation or focus change; `activate_tab` remains
  explicit activation and reloads a still-discarded active/focused tab.
  Bulk wake batches each eligible target; active/awake tabs are skipped.
- Visual mode stores stable tab IDs for its range: sorting preserves selected
  IDs, search filtering never selects hidden/unrelated rows, and `v` retains
  the range while `Esc` cancels only the visual session (pre-existing Space
  marks are preserved). Operation completion consumes only successfully acted
  IDs: full success returns to base mode, partial success keeps failed/skipped
  selections as marks, total failure preserves the selection for retry, and
  restore exits visual mode without clearing independent Space marks. Pending
  work, disconnect/reconnect, tab replacement, external closure and repeated
  confirmation keys cannot prematurely clear or duplicate-dispatch selection-
  based operations.
- Stable window order plus physical `tab.index` ordering keep Manual sort
  aligned with Chromium's real tab order after `J`/`K` reorders, window moves,
  tab insertion/restoration, and tab closure. Peer indices are reconciled from
  Chromium's `tab_created`/`tab_closed`/`tab_updated`/`tab_moved` events. The
  `New Window` picker option calls `chrome.windows.create({tabId})` and waits
  for authoritative `tab_moved` reconciliation.
- Undo uses `chrome.sessions.getRecentlyClosed` to identify the most recent
  closed entry and its exact `sessionId`, restores that session ID, and returns
  `restored` metadata with `kind` (`tab` or `window`), the new tab IDs, and
  optional window ID. Blood confirms undo only when the reported restored tab
  IDs are observed through `tab_created` or an authoritative snapshot, so an
  unrelated new tab cannot confirm undo. Status wording reports
  `Restored closed tab` or `Restored closed window (N tabs)` accurately.
  Chromium's `sessions` API exposes tab/window-shaped entries; no separate
  reliable closed-tab-group kind is available in tested Chromium 159, so
  multi-tab group/window-shaped entries are reported as windows with tab count.
  Before restoring, the adapter captures active tabs per window, existing
  normal windows and the focused window, then re-activates prior active tabs
  and refocuses the prior window after `sessions.restore`; original
  window/index/pinned state and restored metadata are verified in real smoke
  coverage. If a tab-shaped restore makes Chrome create a new window because
  the original window disappeared while another normal window exists, the
  adapter relocates the tab into the prior focused existing window at its
  original/clamped index, removes the empty created window, and preserves the
  active tab. Whole-window entries keep window semantics. (Headless Chromium
  keeps a newly restored window focused after `windows.update`, a headless
  focus-reporting limitation; pre-existing active tabs remain intact and normal
  headed Chromium uses the same refocus request.) Legacy adapters omitting
  `restored` metadata fall back to their correlated success response.
- Discard verification checks `chrome.tabs.discard`'s result and, if Chromium
  replaces the tab ID or returns an ambiguous result, verifies the discarded
  tab in the same window by index/URL before reporting success. Chromium
  discard ID replacement is remapped through `tab_replaced`, and pin/unpin works
  on the replacement ID.
- Undo and New Window are capability-gated (`restore_closed`,
  `move_tab_to_new_window`). Extension 0.5.0 checks the live `chrome.sessions`,
  `chrome.windows.create` and native group APIs before advertising them, so an
  outdated manifest fails honestly rather than claiming support. The move
  picker hides `New Window` when the connected adapter lacks that capability.
- Native tab group support (Milestone 12 Phase 3): `tabGroups` permission plus
  runtime detection of all ten independent group capabilities; scoped group
  metadata/tab membership snapshots; `tabGroups.onCreated/onUpdated/onRemoved`
  and `tabs.onUpdated` `groupId` mapping; all five group commands with same-
  window validation, immediate revalidation, explicit validated `windowId` on
  create, metadata field gating, remove-by-ungroup (tabs stay open) and
  structured stale/unsupported errors. Without `tabGroups`, membership-based
  create/add/remove-tabs still work while metadata/update/remove return
  `unsupported_capability`. `tab_group_remove` is always false when
  `tab_group_metadata` is false (both detection and emitted capability
  payloads enforce the conjunction). See `docs/NATIVE_GROUPS.md` for the
  verified Chromium 159 matrix/ordering and reload requirements. Native Groups
  TUI keybindings/overlays are implemented in Phase 4 (see `docs/NATIVE_GROUPS.md`).
- The extension identifies itself as
  `bloodytabs-chromium-extension/0.5.0`; unknown payload types return a
  structured `unknown_message_type` error naming the offending type instead of
  a bare "unknown payload type".
- Workspace focus: only Chromium window focus is implemented; workspace
  switching is deferred to a platform adapter. See `docs/PLATFORM.md`.

### Move validation and lifecycle reliability (M16)

Verified on real headless Chromium 159.0.8154.112:

- `chrome.tabs.move` for a single tab returns a single `Tab` object (not an
  array). The adapter accepts either a single object or a non-empty array and
  validates the returned destination `windowId` and `index`. A clamped request
  (for example moving an unpinned tab to index 0 past a pinned tab, which
  Chromium clamps to index 1) is reported as `command_failed` with the actual
  mismatch instead of a false `command_response ok:true`; valid out-of-range
  indices clamped to the adapter's computed destination maximum are accepted at
  the clamped index.
- Chromium can expose a transient `tab.index = -1` with the old `windowId`
  during cross-window detach/group-membership updates (`onUpdated`). The
  adapter normalizes negative indices to protocol `index: null` (unknown
  index) rather than emitting an invalid negative `u64` that the host rejects;
  the final `tab_moved`/snapshot supplies the new window and index.
- Browser events are bound to the native-messaging connection that observed
  them. If a connection is replaced before a queued event task runs, the stale
  event is dropped rather than posted to the replacement connection ahead of
  its `browser_connected`/fresh snapshot.
- Cross-window pinned moves follow Chromium's native behavior: Chromium unpins
  a pinned tab when it moves to another window and emits the corresponding
  update; BloodyTabs reflects that authoritative state rather than forcing
  Firefox-style pin preservation.

## Troubleshooting stale extension or protocol failures

Run these checks if a feature appears to fail in your normal Chromium profile:

1. Open `chrome://extensions` and inspect **BloodyTabs Chromium Adapter**.
   - Expected version: `0.5.0` (or newer).
   - Expected permissions include `sessions` and `tabGroups`.
   - Expected source path: `/home/friday/Projects/BloodyTabs/adapters/chromium`.
2. Click **Reload** on the extension card. Reload the TUI (`q`, then restart
   `./bloodytabs --chromium`) so it reconnects and receives fresh capabilities.
3. Re-run `./scripts/install-chromium-host.sh` if `bloodytabs-host` moved or
   was rebuilt, and confirm the manifest path is executable.
4. Confirm the TUI is not linked to an old running process: close old
   `bloodytabs --chromium` sessions and start one fresh session.

| Symptom in old loaded extension (0.1.0 / pre-Milestone 4) | Missing behavior | Fix in repository/extension 0.4.1+ (current 0.5.0) |
| --- | --- | --- |
| `s` does not make a tab sleep; after discarding, pin/unpin says tab no longer exists | Older loaded extension did not emit `tab_replaced` when Chromium replaced the tab ID during discard; TUI kept the stale ID | 0.4.1+ emits `tab_replaced`, verifies discarded state, and Blood remaps pending/selection/mark IDs |
| `u` says the browser does not support restoring closed tabs | `restore_closed` capability and `sessions` permission absent | Manifest requests `sessions`; 0.4.1+ advertises `restore_closed` only when the API is actually available |
| `m` → New Window shows unknown payload type | Old extension did not recognize `move_tab_to_new_window` | 0.4.1+ handles it; new `move_tab_to_new_window` capability gates the picker option for older adapters |
| `changeInfo` / protocol errors were vague | Unknown types reported without the type name; host dropped rejected browser frames without telling TUI | Extension error names the payload type; host forwards rejected browser frames to both browser and TUI; connection remains usable |

Real-Chromium verification should always be done in a clean temporary profile
with the current source files loaded; the integration harnesses do this so a
stale profile cache cannot mask failures.

## Window sections with live Chromium tabs

The flat tab list renders compact one-line headers per contiguous run of tabs
from each Chromium window (`WINDOW <short window id>`—browser-qualified as
`WINDOW <badge>:<short id>` when multiple browser instances connect—with
visible/total tab counts, pinned count, `continued` for repeated runs under
global sorts and text `ACTIVE` for the focused/active window). Chromium's
extension tab APIs do
not expose a reliable window title in this adapter, so the stable browser
window identifier is used as the fallback; no extra window-title queries or
polling are added. `window_focused`, `tab_moved`, creation/closure and
snapshot/reconnect events update section membership and active markers.
Global sort modes keep their existing ordering instead of grouping by window;
only Manual order naturally yields contiguous window sections. See
`docs/SEARCH.md` for the complete behavior.

## Search and sorting with live Chromium tabs

Search, fuzzy ranking, filter operators, sort modes, selection navigation, and
table presentation are implemented in Blood (`docs/SEARCH.md`). They operate on
the same cached protocol tab snapshot/events as mock mode and do not add
browser calls or snapshots. `tui_search_sort_chromium_pty_smoke.py` verifies
fuzzy search, Backspace editing, `is:pinned` and `domain:` filters,
focus-first Search Enter and explicit second-Enter activation, all sort modes (including `recent ↓` newest-first and
`oldest ↑` oldest-first), selection stability, and terminal restoration against
real Chromium tabs served from two local HTTP origins.

Chronological modes use Chromium's `lastAccessed` value mapped to
`last_accessed_ms` (last access/activation time, not tab creation time).
`sort_timestamps_chromium_smoke.py` verifies real Chromium 159 snapshots,
created/updated events, activation refresh, window movement, discard ID
replacement, close/restore timestamps, stable consecutive snapshots, and
reconnect snapshots. `chrome.tabs.onActivated` supplies only IDs, so
`tab_activated` intentionally carries no fabricated timestamp; the cached value
refreshes on the next authoritative `tab_updated` or snapshot. No extra
browser query is added solely for sorting.

## Resource monitoring (Milestone 7)

Verified against Chromium 159 on Arch Linux x86-64 and Linux `/proc`:

- **Chromium extension APIs:** the MV3 service worker has no `chrome.processes`
  API (Chrome Apps only / absent here), no `chrome.system` API without extra
  `system.cpu`/`system.memory` permissions (host-wide, not browser-specific),
  and no useful `performance.memory` (undefined in the service worker). There is
  no reliable public mapping from tabs to renderer PIDs: site isolation may
  split one tab across processes, multiple tabs often share a renderer, service
  workers/utility processes are separate, and Chromium replaces renderer
  processes dynamically. Per-tab and per-window CPU/memory attribution is
  therefore unavailable and is displayed as `N/A`/`—`, never as browser totals.
- **Native host Linux collector:** on Linux, the Blood native host reads
  `/proc` for the process tree rooted at its parent PID (the main Chromium
  browser process in real Chromium runs). It emits `metrics_snapshot` events only
  after the TUI requests `set_metrics_sampling {enabled: true}` while the
  resource view is open, and stops when disabled, disconnected, or shut down.
  The default interval is 2000 ms; `BLOODYTABS_METRICS_INTERVAL_MS` overrides it
  (clamped 500–60000 ms) for diagnostics. A sample scans only the browser tree
  (`/proc/<pid>/task/<pid>/children`) and reads `/proc/<pid>/stat`,
  `/proc/<pid>/cmdline`, `/proc/<pid>/schedstat`, and `/proc/<pid>/statm`.
- **Browser totals:** CPU is the delta sum of process CPU runtime nanoseconds
  from `/proc/<pid>/schedstat` divided by wall elapsed time, expressed in
  permille of one CPU core (1000 = 100% of one core over the interval). First
  sample has no baseline and reports CPU unavailable rather than cumulative
  ticks. Memory is the sum of per-process RSS (`statm` resident pages × real
  Linux page size from `/proc/self/auxv`), in bytes; because RSS can double-count
  shared pages, the browser aggregate is marked `estimated: true` and
  `shared: true`. Individual process values are RSS in bytes, `scope: process`,
  `shared: true` (a renderer process may serve multiple tabs). Browser memory is
  a process-tree RSS upper bound, not PSS/private memory.
- **Process count:** verified count of `/proc` processes in the parent browser
  process tree at sample time, including browser, zygote, GPU, utility,
  renderer, and any other child processes present. No process list means
  unavailable (`null`), never zero.
- **Freshness:** timestamps are monotonic milliseconds from the host Linux
  clock; snapshots older than 6000 ms are marked `STALE` in the TUI. Process
  sorting (memory/CPU) treats stale/missing samples predictably (missing last).
- **Overhead:** measured on the Arch Linux test machine at the default 2000 ms
  interval, host collector CPU was about 0.2% of one CPU core (0.67% at the
  500 ms diagnostic interval), with ~50 ms initial snapshot latency including
  IPC. Collection uses one non-busy poller timeout and no scans while disabled.
- **Mock adapter:** deterministic synthetic browser/process snapshots are
  produced only on demand in mock mode and are clearly labeled `MOCK DATA`.
  Mock fixture tabs have no fabricated per-tab metrics.

## Architecture

```text
Chromium extension (MV3 service worker)
        |  chrome.runtime.connectNative()  [4-byte LE length + JSON]
        v
Blood native host: bloodytabs-host
  - validates frames/messages both directions
  - bridges stdin/stdout <-> local Unix stream socket
        |  mode 0600 Unix socket (peer uid checked by TUI)
        v
Blood TUI process: bloodytabs --chromium
  - background poller accepts host connections
  - sends client_hello, decodes v1 envelopes
  - updates AppState / TUI retained renderer
```

- The TUI has no blocking browser I/O: the worker task communicates via a bounded
  channel and wakes the retained TUI runtime only when messages arrive.
- The native host is implemented in Blood and speaks length-prefixed native
  messaging directly; no bridge in another runtime is used.
- The extension is event-driven (`chrome.tabs.*`, `chrome.windows.onFocusChanged`)
  and requests a fresh snapshot only on connection/hello or explicit
  `request_snapshot`. The native host now keeps the browser port alive while
  the TUI is absent, waits for the TUI socket event-driven and replays cached
  connection state; normal TUI start/restart therefore does not wait for the
  extension's 1-second reconnect timer. The timer plus 30-second alarm remain
  only as fallback for an unexpected host crash/disconnect or MV3 service-worker
  restart, without continuous polling.
- Tab state is keyed by browser-instance-scoped IDs. A browser restart gets a
  new `browser_id` from `chrome.storage.session`; stale events/IDs cannot mutate
  the new session's state.
- Chromium's extension APIs do not expose reliable per-tab or per-window
  memory/CPU attribution. The extension keeps `resource_metrics: false` and
  every tab's `metrics` stays `null` (never fabricated). Browser/process-tree
  metrics on Linux are collected separately by the native host (`host_metrics`
  capability) and shown in the `4` resource dashboard; see Resource monitoring
  below.

## Chromium limitations in this milestone

- The extension API itself cannot measure browser processes; Linux browser-tree
  metrics come from the native host's `/proc` collector only while the resource
  dashboard is open.
- Discard true uses `chrome.tabs.discard`; Chromium 159 assigns the discarded
  tab a new local ID and emits `tabs.onReplaced`, handled through the v1
  `tab_replaced` event. Wake (`discarded: false`) activates and focuses the tab,
  because Chromium exposes no separate background-undiscard API.
- Capturing tab lifecycle events is done with the `tabs` API (`onUpdated`,
  `onCreated`, `onRemoved`, `onActivated`, `onMoved`, `onAttached`, and
  `windows.onFocusChanged`); no page content is read or injected.
- Verified on Arch Linux x86-64 Chromium 159.0.8154.112 with extension 0.5.0
  in clean temporary profiles, including real discard state
  (pinned/unpinned), tab-ID replacement, same-window reorder, new-window move,
  `sessions.restore` undo (tab and multi-tab window metadata), peer-index
  reconciliation after middle tab insertion/close, and native group
  permissions/capabilities/snapshots/events/commands/error paths (`0.5.0`).
  Earlier Chromium testing also identified stale extension caching during
  development; reload the extension after updating it.
  macOS/Windows native-host installation paths are not implemented yet.
- Native messaging's browser-to-host limit is larger than the host's practical
  16 MiB safety cap; extremely large snapshots above that cap are rejected and
  logged rather than exhausting memory.
