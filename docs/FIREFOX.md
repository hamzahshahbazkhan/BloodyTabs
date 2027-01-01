# Firefox and Zen Browser Integration

Firefox and Zen Browser share the same Gecko WebExtension engine and the same
BloodyTabs native-messaging host. They use one thin adapter in
`adapters/firefox/` with runtime capability/identity detection rather than
separate protocol or extension implementations.

## Verified versions and status

| Browser | Verified version | Status |
| --- | --- | --- |
| Mozilla Firefox | 162.0.2 (Gecko 162.0.2, Linux x86-64) | Supported; verified with real headless Firefox including native tab groups |
| Mozilla Zen Browser | 1.28b (Gecko 162.0.2, Linux x86-64) | Verified basic + single-window native group path; **experimental** for default window-sync/workspace mirroring — see `docs/ZEN.md` |

Real verification is performed by `tests/integration/gecko_adapter_smoke.py`
and `tests/integration/native_group_gecko_smoke.py` using a temporary profile
and temporary `HOME`, installing the unpacked extension through Marionette (no `geckodriver`, `web-ext`, or external Python
packages required), and connecting the real `bloodytabs-host` binary to a fake
TUI Unix socket.

## Why one shared adapter

Gecko 162 APIs are effectively identical between Firefox and Zen for the
BloodyTabs protocol: tabs, windows, sessions, storage, nativeMessaging, and
their event shapes match. Zen patches a small set of extension files and wraps
Gecko; the reliable extension-side discriminator is
`browser.runtime.getBrowserInfo()` returning an object with a `zen` property.
Zen reports `name: "Firefox"` and the same core version as Firefox, so browser
name/version/User-Agent detection is intentionally not used.

The adapter reports:

- `browser_family`: `firefox` or `zen`
- `browser_name`: `Firefox` or `Zen Browser`
- `browser_id`: `<family>-<browser-session UUID>`
- `adapter_name`: `bloodytabs-firefox-adapter/0.2.0`

The browser-session UUID is persisted in `browser.storage.session`, matching
Chromium's lifecycle semantics: it survives native-host/background reloads in
the same browser session but changes on browser restart, when WebExtension tab
IDs are reassigned. Tab/window IDs are prefixed with the browser-instance ID
(`<browser_id>:tab:<id>`, `<browser_id>:win:<id>`), matching the
browser-independent protocol conventions.

## Manifest and loading

`adapters/firefox/manifest.json` is a Manifest V3 Gecko manifest:

- `background.scripts` is used instead of `background.service_worker` because
  verified Firefox 162 and Zen 1.28b builds reject the service-worker key.
- `browser_specific_settings.gecko.id` is fixed to
  `bloodytabs@bloodytabs.dev`, required for native-messaging allow-list matching
  and stable storage identity.
- The declared Firefox minimum is `140.0`. The manifest marks
  `browsingActivity` as required because tab URLs, titles, identifiers, and
  state are sent to the local native host for the extension's primary tab
  management function. Firefox 140+ provides the built-in data collection
  consent flow. This is a compatibility increase from the previously declared
  minimum `128.0`; see [extension distribution preparation](EXTENSION-DISTRIBUTION.md).
- Permissions: `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`,
  `sessions`. `tabGroups` supports native group metadata/updates/events;
  `sessions` supports user-requested recently closed tab restore.
- No content scripts or host permissions are required; no page content is read
  or injected.

Firefox release builds require a signed XPI for permanent installation. For
development, load `adapters/firefox` temporarily via `about:debugging#/runtime/this-firefox`
or install it through Marionette/BiDi as the smoke test does. Zen can install
an unsigned XPI when `xpinstall.signatures.required=false`, but signed XPI is
still the default-safe distribution path.

## Native Messaging host

Both Firefox and Zen resolve user manifests from:

```text
$HOME/.mozilla/native-messaging-hosts/com.bloodytabs.host.json
```

The system-wide location is `/usr/lib/mozilla/native-messaging-hosts/` on this
Linux setup. The manifest schema uses `allowed_extensions`:

```sh
./scripts/install-firefox-host.sh
# or, equivalently for Zen:
./scripts/install-zen-host.sh
# custom HOME/profile identity/testing environment:
BLOODYTABS_FIREFOX_HOME=/path/to/home ./scripts/install-firefox-host.sh ./bloodytabs-host
# validate, safely uninstall, or show options:
./scripts/install-firefox-host.sh --check
./scripts/install-firefox-host.sh --uninstall
./scripts/check-installation.sh --firefox
./scripts/install-firefox-host.sh --help
```

Installers atomically write JSON-escaped manifests with mode `0644`, refuse
symlinks/directories/unrecognized files, and leave unrelated files untouched.
`--uninstall` removes only a recognized shared Gecko manifest; a missing
manifest is a successful no-op. Host binary, extension, profile, and directory
are retained. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for missing
manifests, permissions, stale extensions, signed-XPI limits, and socket
diagnostics. `scripts/package-extensions.sh` produces deterministic unsigned
ZIPs for local testing; permanent Firefox/Zen distribution still requires an
appropriate signed XPI path and is not fabricated by this project.

Generated manifest:

```json
{
  "name": "com.bloodytabs.host",
  "description": "BloodyTabs Native Messaging Host (Firefox/Zen)",
  "path": "/absolute/path/to/bloodytabs-host",
  "type": "stdio",
  "allowed_extensions": ["bloodytabs@bloodytabs.dev"]
}
```

The same native host binary and manifest serve all Gecko profiles under that
`HOME`. Each browser profile gets its own extension instance identity from
`storage.session` for the browser session; the native host inherits
`BLOODYTABS_SOCKET` and connects to the shared TUI bridge socket. Multiple
Firefox/Zen instances can therefore connect concurrently alongside Chromium
profiles.

## Adapter behavior on Gecko

- Snapshots use `browser.tabs.query({})`; hidden/invalid IDs (`<= 0`, missing
  window ID) are omitted. Zen may legitimately return zero tabs initially.
  Firefox snapshots are complete for the browser context. Because Zen's query
  only returns the active workspace, the Zen path also tracks tab IDs observed
  during this browser session in `storage.session`, verifies previously known
  IDs with `tabs.get`, and includes still-live known tabs in snapshots (removing
  IDs that no longer resolve). This is not workspace enumeration: tabs never
  observed while active remain unknown (BUG-065).
- Lifecycle events use `tabs.onCreated/onUpdated/onRemoved/onActivated/onMoved/onAttached`
  and `windows.onFocusChanged`. `tab_updated` is emitted for title, URL, favicon,
  status, audible, active, and lastAccessed changes; pin/discard changes are
  also emitted as dedicated protocol events.
- Pin/unpin uses `tabs.update({pinned})` because Gecko does not provide
  `tabs.pin`/`tabs.unpin`.
- Discard uses `tabs.discard()` and verifies that `discarded` actually became
  true. Active/audible/loading tabs are rejected before dispatch, and an active
  tab that silently ignores discard is reported as a clear failure rather than
  false success. Background wake uses `set_discarded {discarded:false}` →
  `tabs.reload` without activation/focus change; bulk wake batches eligible
  discarded tabs and skips awake tabs. Explicit activation reloads a still
  discarded tab.
- On Zen, operations that would mutate a tab outside the active workspace
  through its inactive-workspace tab ID (pin, move, move to new window, create
  group, add to group) are rejected with `command_failed` after checking
  `tabs.query({ windowId })`; activation switches workspace and close/discard/
  update/ungroup remain valid for known inactive tabs. Removing a group uses
  verified tracked members so inactive groups can be removed safely; if group
  metadata exists but no members are accessible, the adapter fails honestly
  instead of returning success.
- Activation uses `tabs.update({active:true})`, focuses the window, and reloads
  a still-discarded tab. Background wake uses `set_discarded {discarded:false}`
  → `tabs.reload` without activation/focus change; bulk wake batches eligible
  tabs and skips awake ones. Deactivation of the active tab is never relied upon.
- `restore_closed_tab` uses `sessions.getRecentlyClosed`/`sessions.restore` with
  the captured `sessionId` and returns restore metadata (`tab`/`window` and
  restored IDs) where Gecko exposes it. It captures active tabs per window,
  existing normal windows and the focused window before restore, re-activates
  previous active tabs and refocuses the prior window afterwards so restored
  content stays in the background (verified real Firefox 162). Tab-shaped
  restores that create a new window after the original disappeared relocate
  into the prior focused existing window at the original/clamped index and
  remove the empty created window; whole-window entries keep window semantics.
  On Zen, single-window restore is supported and verified in the background;
  multi-window restore is refused honestly with `unsupported_capability`
  because default workspace/window sync can mirror restored tabs across windows
  and add placeholder tabs (BUG-056).
- `tabs.onReplaced` is registered defensively but is a no-op in verified Gecko
  builds; the adapter does not depend on it.
- Move validation and lifecycle (M16, verified on real Firefox 162.0.2 and Zen
  1.28b): `browser.tabs.move` returns an array for a single tab and returns an
  empty array `[]` when a pinned/unpinned ordering request is invalid (for
  example moving an unpinned tab before a pinned tab or moving a pinned tab
  behind destination unpinned tabs) without moving the tab or emitting events.
  The adapter now validates the returned tab array, destination window and
  index and reports empty/mismatched results as `command_failed` rather than
  false success. Core cross-window moves target the destination pinned count for
  pinned source tabs and the full destination count for unpinned source tabs.
  `windows.create({tabId})` on Gecko can move a pinned tab to a new window and
  silently clear its pinned flag without emitting pinned-change events; the
  adapter reads `tabs.get` after success and publishes a refreshed `tab_updated`
  so core does not retain stale pin/group/window state. Transient negative
  indices are normalized to `null` like Chromium, and queued events from a
  replaced native port are dropped instead of being posted before the new
  connection's `browser_connected`/snapshot. See BUG-070..074.
- Resource metrics: Gecko extension APIs do not provide reliable per-tab/per-
  process attribution, so the extension reports `resource_metrics: false`; on
  Linux the native host injects `host_metrics: true` and collects `/proc`
  process-tree metrics for its parent browser process.
- `browser.runtime.Port` on Gecko has `onDisconnect` but no `onError`; the
  adapter treats disconnect as failure and reconnects via timer/alarm.
- Native tab groups (Milestone 12 Phase 3): snapshots include scoped
  `Tab.group_id` membership and `groups` only when metadata capability is
  available (`groups: []` for authoritative empty; omitted when metadata is
  unavailable/query fails). `tabGroups.onCreated/onUpdated/onRemoved` and
  `tabs.onUpdated` `groupId` changes map to group/membership protocol events;
  Gecko emits `tab_group_created` before membership updates and multiple
  intermediate metadata states, all forwarded in order and converged by core.
  All five commands validate same-window requests, create groups with explicit
  validated `windowId`, update only requested fields, and remove groups by
  ungrouping current members while keeping tabs open (no `tabGroups.remove`).
  Group removal metadata can lag tab ungroup events, especially on Zen; the
  adapter relies on authoritative events rather than fabricating membership.
  `onRemoved` callback argument shape is accepted as either numeric ID or group
  object (verified Gecko 162/Zen pass an object). Without `tabGroups`,
  membership/create/add/remove-tabs remain available and metadata/update/remove
  report `unsupported_capability` (`tab_group_remove` is always false when
  `tab_group_metadata` is false). Verified capability matrix and event/command
  details are in `docs/NATIVE_GROUPS.md`; `native_group_gecko_smoke.py` covers
  Firefox and Zen separately (Zen workspace mirroring remains BUG-056).

## Known limitations

- Firefox release requires signed XPI for permanent extension installation;
  temporary installation is for development/testing.
- Verified builds reject `background.service_worker`; the adapter keeps
  `background.scripts`.
- Firefox `sessions` entries can be tab- or window-shaped; no separate reliable
  closed-tab-group shape is claimed.
- Cross-window pinned move semantics differ legitimately by browser: Chromium
  unpins a cross-window moved pinned tab (events reflect this), while Gecko
  preserves pin only when the destination index is inside the pinned block.
  The core computes a valid pinned-block destination index rather than forcing
  identical browser behavior.
- Headless Gecko focus flags are not fully trustworthy for testing window focus;
  the protocol path is implemented and the adapter calls `windows.update({focused:true})`.
- Zen default window-sync/workspace behavior introduces additional differences;
  see `docs/ZEN.md`.

## Verification commands

```sh
blood check
blood test
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/gecko_adapter_smoke.py firefox
python3 tests/integration/gecko_adapter_smoke.py zen
python3 tests/integration/native_group_gecko_smoke.py firefox
python3 tests/integration/native_group_gecko_smoke.py zen
python3 tests/integration/gecko_move_reliability_smoke.py firefox
python3 tests/integration/gecko_move_reliability_smoke.py zen
python3 tests/integration/adapter_reliability_mock_smoke.py
python3 tests/integration/multi_browser_worker_smoke.py
```

Set `FIREFOX_BIN=/path/to/firefox` or `ZEN_BIN=/path/to/zen-browser` when the
browsers are not on `PATH`.
