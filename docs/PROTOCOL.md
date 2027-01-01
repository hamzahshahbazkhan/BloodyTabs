# BloodyTabs Browser Protocol

**Version:** `1` (`PROTOCOL_VERSION` in `protocol/protocol.blood`)

This document defines the browser-independent communication layer between
BloodyTabs and browser adapters. The core application does not depend on
Chromium, Firefox, or any transport. Native Messaging framing is a Milestone 3
transport concern; this document defines the JSON message model carried over
any transport.

## 1. Envelope

Every message is one JSON object:

```json
{
  "version": 1,
  "request_id": 42,
  "sequence": 3,
  "payload": {
    "type": "activate_tab",
    "tab_id": "tab-2"
  },
  "error": {
    "code": "unsupported_capability",
    "message": "activate_tab is not supported",
    "tab_id": "tab-2"
  }
}
```

| Field | Required | Description |
| --- | --- | --- |
| `version` | Yes | Protocol version. Version `1` is the only version accepted by this implementation. Unsupported versions fail with `UnsupportedVersion`. |
| `payload` | Yes | Tagged message payload. Its `type` field is the wire message type. |
| `request_id` | No | Correlates commands/responses. Required for requests, commands, and `command_response`. |
| `sequence` | No | Adapter-assigned monotonically increasing event/order number on emitted envelopes. |
| `error` | No | Structured failure information, usually on command response failures or protocol-level error messages. |

Missing optional envelope fields decode as absent (`None`). Unknown envelope
keys, duplicate required fields, wrong types, and missing required fields are
rejected. `error` and optional fields are omitted from encoded JSON when
unset.

## 2. Message types

Message types are snake_case values in `payload.type`.

### Connection and capabilities

| Type | Direction | Payload fields | Purpose |
| --- | --- | --- | --- |
| `client_hello` | App -> adapter | `client_name`, `client_version` | Initial application identification. |
| `browser_connected` | Adapter -> app | `browser_id`, `browser_name`, `adapter_name`, `capabilities`, optional `browser_family` | Initial browser connection and capability report. `browser_family` (`chromium`, `firefox`, `zen`, ...) is optional and omitted when unset; older adapters remain compatible and the core derives a deterministic fallback from browser/adapter metadata. |
| `request_capabilities` | App -> adapter (request) | none | Ask for current capabilities. |
| `capabilities_report` | Adapter -> app | `capabilities` | Capability discovery response. |
| `disconnected` | Adapter -> app | `reason`, optional `detail` | Connection closed; reasons are `browser_closed`, `transport_closed`, `app_shutdown`, `protocol_error`. |

### Snapshots and lifecycle events

| Type | Payload fields | Purpose |
| --- | --- | --- |
| `request_snapshot` | none | Request a full tab snapshot. |
| `tab_snapshot` | `tabs`, optional `groups` | Full replacement snapshot; commonly also the response to `request_snapshot`. Optional `groups` carries native group metadata; `Tab.group_id` carries membership. |
| `tab_created` | `tab` | A new tab exists. |
| `tab_updated` | `tab` | Full updated tab record, including native group membership (`group_id`) changes. |
| `tab_group_created` | `group` | A native browser group was created. |
| `tab_group_updated` | `group` | Native group metadata or window changed. |
| `tab_group_removed` | `group_id` | A native group disappeared. |
| `tab_activated` | `tab_id`, `window_id` | Tab became active in a window. |
| `tab_closed` | `tab_id` | Tab was closed. |
| `tab_replaced` | `old_tab_id`, `new_tab_id` | Browser remapped a tab identifier while preserving the same tab (for example Chromium discarding a tab in Chrome 159). |
| `tab_moved` | `tab_id`, `window_id`, `index` | Tab moved to a window/index. |
| `tab_pinned` | `tab_id`, `pinned` | Pin state changed. |
| `tab_discarded` | `tab_id`, `discarded` | Discard/sleep state changed. |
| `window_focused` | `window_id` | Browser window became focused. |
| `metrics_updated` | `tab_id`, `metrics` | Optional per-tab metric samples for adapters that can genuinely attribute them. Chromium does not emit this. |
| `metrics_snapshot` | `metrics: ResourceMetrics` | Browser/process resource snapshot from the Linux native host or deterministic mock adapter. |
| `set_metrics_sampling` | `enabled: bool` | App -> host/adapter command requesting start/stop of resource sampling. Acknowledged by host/mock. |

### Commands and responses

Commands require `request_id`.

| Type | Payload fields | Purpose |
| --- | --- | --- |
| `activate_tab` | `tab_id` | Activate a tab. |
| `close_tab` | `tab_id` | Close a tab. |
| `move_tab` | `tab_id`, `window_id`, `index` | Move a tab within a window or to another existing window. |
| `move_tab_to_new_window` | `tab_id` | Create a browser window and move the tab into it. Requires `move_tab`. |
| `restore_closed_tab` | none | Reopen the most recently closed tab/window entry via its captured session ID. Requires `restore_closed`. |
| `set_pinned` | `tab_id`, `pinned` | Pin or unpin a tab. |
| `set_discarded` | `tab_id`, `discarded` | Discard or wake a tab. |
| `focus_window` | `window_id` | Focus a browser window. |
| `create_tab_group` | `tab_ids`, optional `title`, `color`, `collapsed` | Create a native browser group from tabs in one window. |
| `update_tab_group` | `group_id`, at least one of optional `title`, `color`, `collapsed` | Update native group metadata or collapsed state. |
| `remove_tab_group` | `group_id` | Remove/ungroup a native group while keeping its tabs open. |
| `add_tabs_to_group` | `group_id`, `tab_ids` | Add tabs to an existing native group. |
| `remove_tabs_from_group` | `tab_ids` | Remove tabs from their native group. |
| `command_response` | `ok`, optional `message`, optional `restored`, optional `tab_group_id` | Correlated response to a command; failures also carry `error`. `restored` identifies tabs/window returned by `restore_closed_tab`; `tab_group_id` identifies a group created by `create_tab_group`. |
| `error` | `error` | Adapter-originated error notification. |

### Restore result metadata

`command_response` may include optional `restored` metadata for a successful
`restore_closed_tab` command:

```json
{
  "ok": true,
  "restored": {
    "kind": "window",
    "tab_ids": ["browser:tab:11", "browser:tab:12"],
    "window_id": "browser:win:3"
  }
}
```

`kind` is `tab` or `window`; `tab_ids` lists the browser-assigned IDs of the
restored tabs (new IDs after restoration); `window_id` is optional. The field
is optional for backwards compatibility: older adapters that omit it still
decode, and the TUI falls back to accepting their correlated success response
without using unrelated `tab_created` events as proof. Because the v1 decoder
rejects unknown fields, extension 0.5.0 changes should be deployed together
with the matching updated TUI/host binaries. When metadata is present,
the TUI waits until every reported restored tab ID is observed through
`tab_created` or is present in an authoritative snapshot before confirming the
operation. This prevents an unrelated new tab from confirming undo.

Chromium's `sessions.getRecentlyClosed` entries expose either `tab` or `window`
(with `sessionId`); the extension restores that exact session ID and returns
the shape returned by `chrome.sessions.restore(sessionId)`. Chromium does not
expose a reliable separate closed-tab-group kind through this API in the tested
version; a multi-tab window-shaped entry is reported as a window with its tab
count rather than claimed to be a single tab.

### Native tab group contracts (Milestone 12 Phase 1)

Native browser groups use the existing protocol v1 with additive optional
fields, events, commands and capability flags. No protocol version bump is
required; older adapters omit the new group capabilities (all default `false`),
and strict decoders remain synchronized with Blood.

- `NativeTabGroup`: required `id`, `browser_id`, `window_id`; optional `title`,
  `color`, `collapsed`. `id` is a browser-instance-scoped opaque string.
  Membership is not duplicated in this record; it is derived from `Tab.group_id`
  and authoritative tab ordering.
- `Tab.group_id`: optional browser-scoped group identifier. Absent/`null` means
  ungrouped when group membership capability is supported; old tab payloads
  without it remain valid.
- Group colors: `grey`, `blue`, `red`, `yellow`, `green`, `pink`, `purple`,
  `cyan`, `orange`.
- `tab_snapshot.groups`: absent/`null` means the adapter did not report native
  group metadata; explicit `[]` means an authoritative empty group list;
  populated list means authoritative group metadata for that snapshot.
- Group membership changes reuse `tab_updated` with the updated `Tab.group_id`.
- `ProtocolError` adds optional `group_id`; `ErrorCode` adds `stale_group_id`.
- Structural validation requires non-empty IDs/arrays, valid colors, at least
  one field on `update_tab_group`, and rejects unknown fields at every level.

The Phase 1 contracts are present in Blood and both JavaScript validators.
Milestone 12 Phase 3 (extension versions Chromium `0.5.0`, Firefox/Zen `0.2.0`)
implements them in the real adapters with runtime-detected capabilities,
manifest `tabGroups` permissions, snapshots/events, and all five commands;
older adapters omit the capability flags (decoded as `false`) and remain
compatible. The separate Native Groups TUI view (`T`) is implemented in Phase 4
without changing this protocol contract.

### Native tab group adapter implementation notes (Milestone 12 Phase 3)

- Extension versions: Chromium `0.5.0`, shared Firefox/Zen `0.2.0`. Both
  manifests request `tabGroups`; older/loaded extensions without it fall back
  gracefully (capabilities false, no fabricated metadata/groups).
- Real adapters emit `tab_group_created`/`tab_group_updated`/`tab_group_removed`
  and membership through `tab_updated`; event ordering differs by browser
  (Chromium membership-before-create and mostly single metadata updates;
  Firefox/Zen create-before-membership and intermediate Gecko updates) and is
  reconciled by the Phase 2 core.
- All five commands enforce same-window validation in both core and adapter,
  include structured `group_id`/`tab_id` context in errors where available,
  and never emit raw browser exceptions. Removal means ungrouping all current
  members while keeping tabs open.
- Full capability matrix, permissions/reload notes, event ordering, Zen
  workspace limitations and real-browser test commands are in
  `docs/NATIVE_GROUPS.md`.

## 3. Browser-independent tab model

`domain/tab.blood` defines `Tab`:

```json
{
  "id": "tab-1",
  "browser_id": "mock-chromium",
  "window_id": "window-1",
  "index": 0,
  "title": "Blood Language Guide",
  "url": "https://docs.blood-lang.org/guide",
  "domain": "docs.blood-lang.org",
  "favicon": {
    "url": "https://docs.blood-lang.org/favicon.ico",
    "mime_type": "image/x-icon",
    "width": 16,
    "height": 16
  },
  "active": true,
  "pinned": false,
  "discarded": false,
  "audible": false,
  "loading": false,
  "last_accessed_ms": 1767000000000,
  "metrics": {
    "memory": {
      "value": 155189248,
      "unit": "bytes",
      "scope": "tab",
      "timestamp_ms": 1767000000000,
      "estimated": false,
      "shared": false
    },
    "cpu": {
      "value": 24,
      "unit": "permille",
      "scope": "tab",
      "timestamp_ms": 1767000000000,
      "estimated": false,
      "shared": false
    }
  }
}
```

Required fields: `id`, `browser_id`, `window_id`.

Window IDs are browser-instance-scoped opaque strings
(`<browser_instance>:win:<chromium_window_id>` for Chromium). The v1 protocol
does not expose a separate window title field; presentation derives a stable
fallback label from the short window identifier and never fabricates titles.

All other fields are optional and decode as `None` when absent or `null`:

- `index`, `title`, `url`, `domain`, `favicon`
- `active`, `pinned`, `discarded`, `audible`, `loading`
- `last_accessed_ms`, `metrics`

`last_accessed_ms` is an optional browser-supplied last-access timestamp (not
tab creation time); Chromium maps it from `chrome.tabs.Tab.lastAccessed`, and
adapters must leave it absent/`null` when unavailable rather than inventing a
local clock value. Fresh snapshots and `tab_updated` records carry refreshed
values; `tab_activated` carries only IDs, so the core preserves the last known
timestamp until an authoritative update/snapshot unless an adapter explicitly
supplies a newer value.

Unavailable information is never replaced with fabricated defaults. The TUI
displays placeholders such as `Untitled` and `—` when optional data is absent.
Metric absence is also `None`; an absent metric is distinct from a measured
zero. `MetricSample` records value, unit (`bytes` or `permille`), scope (`tab`,
`window`, `process`, `browser`, `unknown`), timestamp, and `estimated`/`shared`
flags so future process-wide metrics are not misrepresented as exact per-tab
measurements.

### Resource snapshot metrics (Milestone 7)

`metrics_snapshot` carries:

```json
{
  "timestamp_ms": 27024525,
  "browser_memory": {
    "value": 255753216, "unit": "bytes", "scope": "browser",
    "timestamp_ms": 27024525, "estimated": true, "shared": true
  },
  "browser_cpu": {
    "value": 49, "unit": "permille", "scope": "browser",
    "timestamp_ms": 27025025, "estimated": false, "shared": true
  },
  "process_count": 11,
  "processes": [
    {
      "pid": 357146,
      "process_type": "browser",
      "memory": {
        "value": 118926336, "unit": "bytes", "scope": "process",
        "timestamp_ms": 27025025, "estimated": false, "shared": true
      },
      "cpu": {
        "value": 12, "unit": "permille", "scope": "process",
        "timestamp_ms": 27025025, "estimated": false, "shared": true
      }
    }
  ]
}
```

- `timestamp_ms` is the sampler's monotonic millisecond clock; the TUI treats a
  snapshot older than 6000 ms as stale.
- `process_count` and optional samples are absent (`null`) when unavailable,
  never fabricated as zero.
- On Linux, `bytes` means RSS from `/proc/<pid>/statm` (multiplied by the real
  page size); process memory is exact RSS for that process, while the browser
  sum is marked `estimated: true` because RSS can double-count shared pages.
  `permille` means thousandths of one CPU core over the interval derived from
  `/proc/<pid>/schedstat` runtime deltas; the first sample has no baseline and
  reports `browser_cpu: null`/`cpu: null`.
- Process rows are always `shared: true` (a process may serve multiple tabs);
  no tab or window metric is inferred from them.

### Multi-instance identity and compatibility (Milestone 11)

`browser_id` is the stable identity of one browser instance/profile; it is
deliberately separate from `browser_family`. Multiple instances (different
Chromium profiles, Chromium + Firefox, multiple Firefox profiles, etc.) may be
connected at the same time and may share the same family.

- Each instance owns independent connection state, capabilities, last errors,
  focused window, resource metrics, sampling state, snapshots/events and pending
  operation ownership. One instance disconnecting fails/cancels only its own
  work and leaves other instances and their tabs responsive.
- The core keeps per-instance snapshots and also preserves the legacy single-
  browser mirror fields for backward-compatible callers/tests. `tab_snapshot`
  from a source connection replaces only that source instance's tabs when
  multiple instances exist; untargeted legacy snapshots still replace all tabs.
- Wire tab/window IDs are expected to be browser-instance-scoped by adapters,
  but the core also tracks ownership by `(browser_id, tab_id)` and scopes
  window ordering/sections by browser instance so duplicate raw IDs across
  instances cannot corrupt another instance's state.
- `tab_created`/`tab_updated` from a wrong source are rejected; source-aware
  events validate ownership before mutating tabs. Per-instance metrics snapshots
  update only that instance, and the resource dashboard shows the selected/
  current instance rather than attributing one browser's totals to another.
- Capability-aware mixed operations evaluate eligibility per tab: supported
  tabs execute with commands routed to their owning instance, unsupported or
  disconnected tabs are skipped and explicitly counted separately (`skipped`,
  `unsupported`, `disconnected`) while their selection remains retryable.
- Compatibility: `browser_family` is an optional v1 field. Existing v1
  envelopes without it continue to validate/decode; all message types, error
  codes, framing limits and existing field semantics remain unchanged.

## 4. Capabilities

`Capabilities` is required on `browser_connected` and `capabilities_report`:

```json
{
  "tab_events": true,
  "tab_snapshot": true,
  "activate_tab": true,
  "close_tab": true,
  "move_tab": true,
  "move_tab_to_new_window": true,
  "pin_tab": true,
  "discard_tab": true,
  "focus_window": true,
  "restore_closed": true,
  "resource_metrics": true,
  "host_metrics": true,
  "favicon_metadata": true,
  "last_accessed": true,
  "tab_group_membership": true,
  "tab_group_metadata": true,
  "tab_group_create": true,
  "tab_group_remove": true,
  "tab_group_add_tabs": true,
  "tab_group_remove_tabs": true,
  "tab_group_update_title": true,
  "tab_group_update_color": true,
  "tab_group_collapse": true,
  "tab_group_expand": true
}
```

Native tab group capability flags (`tab_group_membership`,
`tab_group_metadata`, `tab_group_create`, `tab_group_remove`,
`tab_group_add_tabs`, `tab_group_remove_tabs`, `tab_group_update_title`,
`tab_group_update_color`, `tab_group_collapse`, `tab_group_expand`) are
independent booleans that default to `false` when omitted by older adapters.
No single flag implies full native group support. Phase 3 browser adapters
detect these flags at runtime per browser instance (including runtime
`tabGroups` permission/API availability); older adapters omit them and decode as
`false`. Chromium/Gecko without the `tabGroups` permission still report
membership/create/add-tabs/remove-tabs but report metadata/remove/update flags
false. In particular, `tab_group_remove` is conjunctively gated by
`tab_group_metadata` + `tab_group_membership` + `tabs.ungroup`: adapters must
never advertise it when metadata capability is unavailable, and the core still
requires the same conjunction before dispatching `remove_tab_group`. See
`docs/NATIVE_GROUPS.md` for the verified capability matrix.

A command for a capability reported as `false` fails with
`unsupported_capability`; it is not silently ignored. `restore_closed` and
`move_tab_to_new_window` and `host_metrics` were added in a
backwards-compatible way: older adapters that omit them decode them as `false`,
so undo/new-window moves are reported as unsupported instead of sending commands
an older adapter cannot parse, and older adapters do not receive metrics
subscription requests. The core uses `restore_closed` to gate
`restore_closed_tab`, `move_tab_to_new_window` to gate `move_tab_to_new_window`
and the move picker's New Window option, and `resource_metrics || host_metrics`
to decide whether the resource dashboard can request sampling. Chromium's
extension reports `resource_metrics: false`; on Linux the native host augments
`host_metrics: true` on `browser_connected` when `/proc` collection is
available.

## 5. Errors, validation, and timeouts

Error codes:

- `invalid_message`
- `invalid_json`
- `unsupported_protocol_version`
- `missing_field`
- `unknown_message_type`
- `disconnected`
- `request_timeout`
- `command_failed`
- `stale_tab_id`
- `stale_group_id`
- `unsupported_capability`
- `internal_error`

Decode classification (`decode_message`):

- Syntax errors -> `DecodeError.InvalidJson`
- Non-object root / wrong types / unknown or duplicate fields -> `DecodeError.InvalidMessage`
- Missing required fields -> `DecodeError.MissingField`
- Version other than `1` -> `DecodeError.UnsupportedVersion`
- Unknown `payload.type` -> `DecodeError.UnknownMessageType`
- Missing `request_id` on requests/commands/responses -> `DecodeError.MissingField { field: "request_id" }`

Commands are asynchronous. A successful response alone does not prove that the
browser accepted or applied the state change; the application keeps an
operation pending until an authoritative lifecycle event (or fresh snapshot)
reconciles the desired state. Event-before-response, response-before-event,
duplicate events, disconnects, and timeouts all resolve the pending operation
without optimistic tab mutations. `tab_replaced` must be applied to selected,
multi-selected, and pending-operation identifiers before subsequent events for
the replacement tab arrive.

The package-internal `RequestTracker` helpers correlate non-blocking requests
with timeouts:

- `request_tracker_new(timeout_ms)`
- `request_tracker_begin(tracker, now_ms) -> request_id` records a deadline.
- `request_tracker_complete(tracker, request_id) -> bool` removes a completed request.
- `request_tracker_take_expired(tracker, now_ms) -> Option<u64>` surfaces the
  first expired request so callers can produce a `request_timeout` error
  without blocking the UI.
- `request_tracker_pending_count(tracker) -> u64`

A disconnected adapter rejects new application messages with `disconnected`.
The TUI keeps its last cached tab snapshot and remains responsive while showing
the disconnected link state.

## 6. Mock adapter

`adapters/mock/adapter.blood` provides `MockTransport`, a deterministic in-memory adapter
using the exact same v1 envelope and validation code as real adapters.

It supports:

- `connect()` -> queues `browser_connected` and a full `tab_snapshot`.
- `poll_to_app()` / `send_from_app(envelope)` -> public transport boundary used by mock runtime and integration boundaries.
- Package-internal/test helpers (in `adapters/mock/adapter.blood` and `tests/mock/mock_adapter_tests.blood`): raw JSON polling/sending, virtual-clock advance, lifecycle emitters (`tab_created`, `tab_updated`, `tab_activated`, `tab_closed`, `tab_moved`, `tab_pinned`, `tab_discarded`, `window_focused`, `metrics_updated`, `metrics_snapshot`) and disconnect. These remain package-internal rather than production exports.
- `advance_to(now_ms)` -> deterministic virtual clock for delayed responses and timeout tests.
- `MockOptions`: capabilities override, `response_delay_ms`, `event_delay_ms`,
  `response_before_event`, `fail_commands`, per-tab `fail_tab_ids`, and
  resource metrics options `metrics_delay_ms`, `metrics_interval_ms`,
  `metrics_missing`, `metrics_stale`, `metrics_estimated`.
- `set_metrics_sampling` enables/disables deterministic synthetic browser and
  process snapshots (clearly mock data; no per-tab fixture metrics).
  `tick_metrics(now_ms)` (public runtime helper) emits periodic snapshots
  deterministically.

Simulated failures and ordering:

- **Failed command:** `fail_commands: true` or a tab in `fail_tab_ids` returns `command_failed` with `ok: false`.
- **Stale tab ID:** commands targeting a missing/closed tab return `stale_tab_id` with `error.tab_id`.
- **Unsupported capability:** commands whose capability flag is `false` return `unsupported_capability`.
- **Delayed response:** `response_delay_ms > 0` holds responses until the virtual clock advances.
- **Response/event ordering:** `response_before_event` emits the response before the event; the default emits the event first. `event_delay_ms` delays events independently.
- **Discard safety:** the mock rejects discarding active, audible, or loading tabs with `command_failed`.
- **Activation wake:** activating a discarded tab clears its discarded state and emits `tab_discarded: false` alongside `tab_activated`.
- **Move validation:** moving to an unknown window returns `command_failed`; indices are clamped and shifted consistently. Adapters additionally validate the browser move result (Chromium single Tab object, Gecko array): a no-op/empty result, unexpected destination window, or clamped placement that differs from the requested index returns `command_failed` instead of false `ok:true`. Cross-window core moves target the destination pinned block for pinned source tabs and the full destination tab count for unpinned source tabs. Legitimate browser differences (Chromium unpinning on cross-window move; Gecko preserving pin only at a valid pinned index) remain reflected by authoritative events/snapshots.
- **New window / undo:** `move_tab_to_new_window` creates a mock window and moves the tab; `restore_closed_tab` restores the mock closed-tab stack, returns `restored` metadata, or fails clearly when empty.
- **Pin ordering:** mock `set_pinned` physically moves pinned tabs into the front pinned block and unpinned tabs after the remaining pinned block, emitting `tab_pinned` then `tab_moved` when indices change, matching Chromium probe behavior.
- **Disconnection:** `disconnect(...)` emits `disconnected`; later sends return `disconnected`.
- **Invalid incoming JSON:** `send_raw_from_app(...)` returns the mapped protocol error and queues nothing.

The fixture lives in `adapters/mock/fixture.blood`; it is explicitly synthetic and separate from
real browser data. The TUI consumes the mock adapter's `browser_connected` and
`tab_snapshot` envelopes at startup rather than reading fixture internals.

## 7. Native Messaging framing and local bridge (Milestone 3)

The v1 JSON envelope remains unchanged when carried by Chromium Native
Messaging. Each message is framed as:

- 4-byte little-endian unsigned length (native byte order on all supported
  Blood targets)
- UTF-8 JSON envelope bytes

Limits enforced by the Blood native host:

- host -> browser: 1 MiB (`NATIVE_OUTGOING_LIMIT`), matching Chromium's
  native-host outgoing limit
- browser -> host: 16 MiB safety cap (`NATIVE_INCOMING_LIMIT`); Chromium allows
  larger browser-to-host messages, but the local host rejects frames above the
  safety bound rather than allocating unbounded memory

The Blood native host (`bloodytabs-host`, built from
`bloodytabs.host.main`) reads framed envelopes from Chromium stdin, validates
them with `decode_message`, and forwards validated framed JSON over a per-user
Unix-domain socket to the Blood TUI. Generic validated frames are re-framed
from their validated body bytes without re-encoding; `browser_connected` and
`capabilities_report` frames are rewritten only for host metrics injection.
It performs the same validation and byte-preserving forwarding in the reverse
direction before writing to stdout. Diagnostics go to stderr only; stdout
carries framed protocol JSON exclusively.

The local socket is created with mode `0600` at
`$XDG_RUNTIME_DIR/bloodytabs/chromium.sock` when `XDG_RUNTIME_DIR` is set, or
`/tmp/bloodytabs-<uid>/chromium.sock` otherwise (or at `--socket PATH` /
`BLOODYTABS_SOCKET`). The historical filename is retained for compatibility;
the socket is now the shared bridge for Chromium, Firefox and Zen native hosts.
The TUI checks peer effective UID and the host refuses malformed frames or
disconnects cleanly. This local socket is not a network listener.

Each native host keeps its browser native-messaging port alive when the TUI is
not running yet or exits. It waits event-driven for the socket (Linux inotify
directory watch integrated with its readiness poller; bounded 100 ms poll
fallback where native watching is unavailable), caches and replays the latest
`browser_connected`/`capabilities_report` to the next TUI, drops transient
events during the disconnected interval, and relies on the fresh snapshot
triggered by the TUI's `client_hello` for authoritative state. This avoids the
extension's reconnect timer on normal TUI start/restart without changing any
v1 wire message.

The worker multiplexes multiple concurrent native-host connections with one
readiness poller. Each connection has independent input/output byte buffers and
partial-write offsets, detects its `browser_id` from `browser_connected`, and
emits source-attributed UI messages (`AdapterFrameFrom`, `AdapterDisconnectedFor`,
`AdapterErrorFor`) while preserving the legacy single-source message variants
for mock/tests. Outbound TUI commands carry an internal target prefix only
between the TUI process and its local worker; the prefix is stripped before
normal v1 framing and never appears on the browser wire protocol. Unsolicited
`set_metrics_sampling` is broadcast per connected supported instance. Closing
one host connection cleans up only that connection and routes subsequent
commands to remaining instances.

Chromium adapters form browser-instance-scoped identifiers:

- `<browser_instance>:tab:<chromium_tab_id>`
- `<browser_instance>:win:<chromium_window_id>`

The browser instance is stored in `chrome.storage.session`, so it survives
service-worker restarts but changes on browser restart. Old tab/window IDs are
rejected as `stale_tab_id` and stale browser IDs are ignored by the core model.
Multiple Chromium profiles simultaneously use distinct instance IDs.

Firefox/Zen adapters form matching scoped IDs
(`<family>-<session-token>:tab:<local>`, `<family>-<session-token>:win:<local>`)
with the token persisted in `browser.storage.session`; `browser_family` is
`firefox` or `zen` based on `runtime.getBrowserInfo().zen`. Like Chromium,
Gecko `storage.session` survives host/background reconnects within one browser
session but clears on browser restart, when WebExtension tab IDs are
reassigned. See `docs/FIREFOX.md` and `docs/ZEN.md`.


## 8. Chromium adapter compatibility matrix (Milestone 6.1)

The v1 message union is shared by the Blood TUI, the Blood native host, the mock
adapter, and the Chromium MV3 extension. This table lists every payload type in
`protocol/protocol.blood` and where it is handled. `tests/integration/protocol_compat_smoke.py`
algorithmically checks the Blood/extension type and capability sets plus strict
envelope/payload/error validation in both Chromium and Firefox/Zen validators,
while `stabilization_chromium_smoke.py` checks runtime behavior against real
Chromium.

| Payload type | Direction | Blood TUI / host | Chromium extension 0.5.0 | Notes |
| --- | --- | --- | --- | --- |
| `client_hello` | App -> adapter | Encodes/decodes | Accepts | Sent once when the TUI bridge connection opens; triggers a snapshot. |
| `browser_connected` | Adapter -> App | Decodes | Emits | Carries capabilities and versioned `adapter_name`. |
| `request_capabilities` | App -> adapter | Encodes/decodes | Accepts | Returns `capabilities_report`. |
| `capabilities_report` | Adapter -> App | Decodes | Emits | Response to `request_capabilities`. |
| `request_snapshot` | App -> adapter | Encodes/decodes | Accepts | Returns `tab_snapshot` with the request ID. |
| `tab_snapshot` | Adapter -> App | Decodes | Emits | Full authoritative tab replacement, including after reconnect. |
| `tab_created` | Adapter -> App | Decodes | Emits | Also reconciles undo/restore completion. |
| `tab_updated` | Adapter -> App | Decodes | Emits | Full tab record; core reconciles changed indices and peers. |
| `tab_activated` | Adapter -> App | Decodes | Emits | Active-tab changes and activation confirmation. |
| `tab_closed` | Adapter -> App | Decodes | Emits | Close confirmation and state removal. |
| `tab_replaced` | Adapter -> App | Decodes | Emits | Chromium discard tab-ID replacement; remaps selection, visual range, marks, and pending operations; handles deferred discard/closure events and aliases. |
| `tab_moved` | Adapter -> App | Decodes | Emits | Same-window reorder, cross-window move, and new-window move. |
| `tab_pinned` | Adapter -> App | Decodes | Emits | Pin/unpin confirmation. |
| `tab_discarded` | Adapter -> App | Decodes | Emits | Discard/wake confirmation. Blood buffers out-of-order discard state until replacement reconciliation. |
| `window_focused` | Adapter -> App | Decodes | Emits | Browser window focus change. |
| `metrics_updated` | Adapter -> App | Decodes | Not emitted | Chromium reports `resource_metrics: false`; no fabricated per-tab metrics. |
| `metrics_snapshot` | Host/adapter -> App | Decodes | Not emitted by extension; Linux native host emits | Real Linux `/proc` browser/process snapshots on request; mock emits synthetic snapshots. |
| `set_metrics_sampling` | App -> host/adapter | Encodes | Accepted/no-op error if forwarded | Linux native host intercepts, controls `/proc` sampling, and acknowledges; mock handles directly. |
| `activate_tab` | App -> adapter | Encodes/decodes | Accepts | `Enter`/wake activation; also focuses the browser window on Chromium. |
| `close_tab` | App -> adapter | Encodes/decodes | Accepts | Close selected/marked tabs. |
| `move_tab` | App -> adapter | Encodes/decodes | Accepts | Existing-window moves and `J`/`K` physical reordering. |
| `move_tab_to_new_window` | App -> adapter | Encodes/decodes | Accepts | Gated by `move_tab_to_new_window`; calls `chrome.windows.create({tabId})`. |
| `restore_closed_tab` | App -> adapter | Encodes/decodes | Accepts | Gated by `restore_closed`; uses `chrome.sessions` and needs the `sessions` permission. |
| `set_pinned` | App -> adapter | Encodes/decodes | Accepts | Pin/unpin selected/marked tabs. |
| `set_discarded` | App -> adapter | Encodes/decodes | Accepts | Discard/wake; extension verifies real discarded state after possible ID replacement. |
| `focus_window` | App -> adapter | Encodes/decodes | Accepts | Browser-window focus command (not desktop workspace switching). |
| `create_tab_group` | App -> adapter | Encodes/decodes | Accepts (gated) | Creates a same-window native group and optional metadata; response carries `tab_group_id`; requires `tab_group_create` + membership (metadata fields require metadata/field flags). |
| `update_tab_group` | App -> adapter | Encodes/decodes | Accepts (gated) | Updates only requested title/color/collapsed fields with independent capability checks. |
| `remove_tab_group` | App -> adapter | Encodes/decodes | Accepts (gated) | Ungroups current members while keeping tabs open; no nonexistent `tabGroups.remove` call. |
| `add_tabs_to_group` | App -> adapter | Encodes/decodes | Accepts (gated) | Adds same-window tabs to an existing group; rejects cross-window requests before browser calls. |
| `remove_tabs_from_group` | App -> adapter | Encodes/decodes | Accepts (gated) | Ungroups only requested tabs; handles already-ungrouped/closed tabs explicitly. |
| `tab_group_created` | Adapter -> App | Decodes | Emits | Native group metadata created; requires metadata capability. |
| `tab_group_updated` | Adapter -> App | Decodes | Emits | Native group metadata/window updated; intermediate Gecko updates emitted in order. |
| `tab_group_removed` | Adapter -> App | Decodes | Emits | Native group disappeared; membership updates still arrive through `tab_updated`. |
| `command_response` | Adapter -> App | Decodes | Emits | Correlated response; failures carry structured `error`; restore responses include optional `restored`, create-group responses `tab_group_id` metadata. |
| `error` | Both directions | Encodes/decodes | Accepts/emits | Structured protocol/command failures. Unknown incoming command types return `unknown_message_type` with the offending type in `message` and `field: "payload.type"`; malformed browser frames are forwarded to the TUI by the host. The connection remains usable. |
| `disconnected` | Adapter -> App | Decodes | Not emitted | Chromium transport loss closes the native port/socket; the TUI marks the adapter disconnected and waits for reconnect. Used directly by the mock adapter/tests. |

### Legacy extension skew (0.1.0)

An unpacked extension already loaded in a running Chromium does not reliably
pick up changed JS or manifest permissions after rebuilding the repository. A
0.1.0 Milestone 3 extension lacked `tab_replaced`, the `sessions` permission and
`restore_closed` capability, and the Milestone 6 commands. It therefore
appeared to make discard/pin, undo, and New Window fail and emitted
`unknown payload type` errors. Extension 0.5.0 includes those handlers,
capabilities and restore metadata plus the Milestone 12 native group
permission/APIs/events/commands. It must be reloaded in `chrome://extensions`
after extension changes (including the new `tabGroups` permission); see
`docs/CHROMIUM.md` and `docs/NATIVE_GROUPS.md` for reload and verification
procedures. Older 0.4.1 adapters decode with group capabilities false and are
safe for non-group workflows; group commands are not sent to them unless the
capability flags are true.


## 9. Firefox and Zen adapter compatibility (Milestone 11)

`adapters/firefox/` implements the same v1 envelope, payload types,
capabilities and framing as Chromium, using Manifest V3 Gecko
`background.scripts` and a stable Gecko extension ID. Both adapters are checked
against `protocol/protocol.blood` by `tests/integration/protocol_compat_smoke.py`;
real-browser behavior is exercised by `tests/integration/gecko_adapter_smoke.py`
for Firefox and Zen.

| Area | Chromium adapter | Firefox/Zen adapter |
| --- | --- | --- |
| Wire protocol | v1, all payload types | Same v1 payloads; no protocol fork |
| `browser_family` | `chromium` | `firefox` or `zen` |
| Instance ID storage | `chrome.storage.session` | `browser.storage.session` |
| Background | MV3 `service_worker` | MV3 `background.scripts` (Gecko rejects service_worker) |
| Native manifest | `allowed_origins` | `allowed_extensions: ["bloodytabs@bloodytabs.dev"]` |
| Pin | `tabs.update({pinned})` | `tabs.update({pinned})` (`tabs.pin` absent) |
| Discard | verifies result/ID replacement | verifies `discarded:true`; no-op active discard fails clearly |
| Restore | `sessions` | `sessions`; tab/window metadata where Gecko exposes it |
| Per-tab metrics | `resource_metrics: false` | `resource_metrics: false`; Linux host `host_metrics: true` |
| Native groups | `tabGroups` permission; runtime-detected 10 flags; membership updates before create event; group remove via `tabs.ungroup` | Same shared manifest permission/runtime detection; create event before membership; intermediate metadata updates; group remove via `tabs.ungroup` |
| Group caveats | cross-window create/add rejected before browser APIs; create thread uses validated `windowId` | Same cross-window rejection; Zen default window-sync can mirror groups/tabs into new windows with same raw group ID (unsupported/experimental) |
| Known family caveat | discard can replace local tab ID; cross-window move unpins pinned tabs | Zen default window-sync mirrors windows/tabs; documented experimental gap; Gecko cross-window pinned move preserves pin only at a valid pinned index |
| Lifecycle/event reliability | Queued events bound to observing connection are dropped after replacement; transient `index:-1` normalized to `null` | Same shared Gecko adapter safeguards; validated move results reject empty/mismatched browser results |


## Post-M12 validation hardening

The v1 wire schema is unchanged. Both Blood `validate_envelope`/decode paths
and the Chromium/Firefox/Zen JavaScript validators now require non-empty
string IDs for all required identity fields (events, commands, responses,
errors, `Tab`, `ClientHello`, `BrowserConnected`, native groups) and map
wrong-type required fields consistently to `invalid_message` rather than
`missing_field` (missing fields remain `missing_field`). The fast
`tab_snapshot` decoder falls back to generic validation when IDs are invalid.
See `tests/protocol/protocol_tests.blood` and
`tests/integration/protocol_compat_smoke.py`.

M17 runtime state invariants (no wire change): source-attributed frames require
a known connected browser instance; source-attributed snapshots validate tab
and group ownership (including single-browser sessions) and reject duplicate
composite `(browser_id, tab_id)` identities; replacement aliases/deferred
caches never capture a raw ID reused by a live tab; and existing raw selection/
mark/overlay references are scoped when duplicate raw IDs appear across browser
instances. Legacy untargeted snapshots without a connection source retain their
historical first-occurrence fixture semantics. The ownership and alias
invariants are covered by the protocol and reliability tests.


## Transport frame and worker resource bounds

Framing limits are unchanged protocol v1 bounds and are enforced before payload
allocation: `NATIVE_INCOMING_LIMIT` is 16 MiB (browser/native-host → TUI;
10,000-tab snapshot frame measured 2,888,349 bytes in the memory audit) and
`NATIVE_OUTGOING_LIMIT` is 1 MiB (TUI/native-host → browser), matching the
Native Messaging host direction limits. Zero, oversized or malformed four-byte
length headers yield `InvalidLength` and close the offending bridge peer;
truncated frames remain bounded partial buffers until more bytes/EOF.

The TUI bridge worker (`transport/chromium_client.blood`) additionally enforces
local resource bounds: live bridge connections default 16
(`BLOODYTABS_MAX_BRIDGE_CONNECTIONS=2..64`) and per-connection queued outgoing
bytes default 2 MiB (`BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES=4096..67108864`).
Invalid/missing configuration values use documented defaults; numeric values are
clamped to the safe range. These local limits do not alter the v1 wire format.
