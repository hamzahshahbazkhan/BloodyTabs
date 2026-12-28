# BloodyTabs Chromium Integration (Milestones 3–5)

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
python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host
python3 tests/integration/tui_chromium_pty_smoke.py
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_operations_chromium_pty_smoke.py
python3 tests/integration/tui_search_sort_chromium_pty_smoke.py
```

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
argument or set `BLOODYTABS_CHROMIUM_PROFILE=/path/to/profile` when using a
custom Chromium `--user-data-dir`. For a custom profile directory, Chromium
looks for `<user-data-dir>/NativeMessagingHosts/com.bloodytabs.host.json`.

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
4. Select `/home/friday/Projects/BloodyTabs/adapters/chromium`.
5. Verify the extension ID is `hbifdeolpkkkidgfmiolfhppbjnjjbeb`.
6. Restart Chromium if the native host manifest was installed after Chromium
   started, or simply let the adapter reconnect.

The extension requests only `tabs`, `nativeMessaging`, `storage`, and `alarms`.
It injects no content scripts and defines no browser UI.

## Launch BloodyTabs

Mock mode (default, no browser needed):

```sh
cd /home/friday/Projects/BloodyTabs
./bloodytabs --mock
# or: blood run -- --mock
```

Chromium mode:

```sh
cd /home/friday/Projects/BloodyTabs
./bloodytabs --chromium
# or: BLOODYTABS_ADAPTER=chromium ./bloodytabs
```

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
| `Enter` | Activate selected tab and focus its window (`activate_tab`) |
| `x` | Close selected tab, or close confirmed marked tabs (`close_tab`) |
| `p` | Toggle pin state, or pin/unpin all marked tabs (`set_pinned`) |
| `m` | Open destination-window picker (`TabMoved`) |
| `s` | Discard selected or marked eligible tabs (`set_discarded: true`) |
| `w` | Wake a discarded selected tab via activation (`activate_tab`) |
| `Space` | Toggle stable-ID multi-selection |
| `Esc` | Cancel overlay/search or clear multi-selection |

- Multi-selection stores protocol tab IDs, so sorting and filtering cannot
  select the wrong row; closed tabs and replaced IDs are pruned/remapped.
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
- Wake (`w`) uses `activate_tab`; Chromium has no separate background-wake API.

## Search and sorting with live Chromium tabs

Search, fuzzy ranking, filter operators, sort modes, selection navigation, and
table presentation are implemented in Blood (`docs/SEARCH.md`). They operate on
the same cached protocol tab snapshot/events as mock mode and do not add
browser calls or snapshots. `tui_search_sort_chromium_pty_smoke.py` verifies
fuzzy search, Backspace editing, `is:pinned` and `domain:` filters,
Enter-to-activate, all sort modes, selection stability, and terminal
restoration against real Chromium tabs served from two local HTTP origins.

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
  `request_snapshot`. It uses a 1-second reconnect timer plus a 30-second alarm
  fallback so MV3 service-worker restarts and interrupted host connections
  recover without continuous polling.
- Tab state is keyed by browser-instance-scoped IDs. A browser restart gets a
  new `browser_id` from `chrome.storage.session`; stale events/IDs cannot mutate
  the new session's state.
- Chromium does not expose per-tab memory/CPU metrics, so `resource_metrics` is
  reported as `false` and `metrics` stays `null` (never fabricated).

## Chromium limitations in this milestone

- Resource metrics are unavailable from the extension API.
- Discard true uses `chrome.tabs.discard`; Chromium 159 assigns the discarded
  tab a new local ID and emits `tabs.onReplaced`, handled through the v1
  `tab_replaced` event. Wake (`discarded: false`) activates and focuses the tab,
  because Chromium exposes no separate background-undiscard API.
- Capturing tab lifecycle events is done with the `tabs` API (`onUpdated`,
  `onCreated`, `onRemoved`, `onActivated`, `onMoved`, `onAttached`, and
  `windows.onFocusChanged`); no page content is read or injected.
- This milestone was verified on Arch Linux x86-64 Chromium 159.0.8154.112.
  macOS/Windows native-host installation paths are not implemented yet.
- Native messaging's browser-to-host limit is larger than the host's practical
  16 MiB safety cap; extremely large snapshots above that cap are rejected and
  logged rather than exhausting memory.
