# Zen Browser Compatibility

Zen Browser 1.28b (based on Gecko 162.0.2) is supported by the same thin
`adapters/firefox/` extension and `bloodytabs-host` native host as Firefox. The
adapter detects Zen through `runtime.getBrowserInfo().zen`, reports
`browser_family: "zen"` and `browser_name: "Zen Browser"`, and keeps the
browser-neutral protocol unchanged.

## Verified locally

Verified with real headless Zen 1.28b using
`python3 tests/integration/gecko_adapter_smoke.py zen`:

- temporary unpacked extension installation through Marionette;
- native messaging host resolution through `$HOME/.mozilla/native-messaging-hosts`
  using the shared Firefox/Zen manifest schema (`allowed_extensions`);
- `browser_connected` with family `zen`, profile-scoped `zen-*` ID, and
  capabilities;
- initial/empty snapshot handling and subsequent tab snapshots;
- real tab creation/update events and `tab_created`/`tab_updated` delivery;
- correlated `request_snapshot`;
- `set_pinned` command/response plus `tab_pinned` event.

## Experimental differences and gaps

Zen is marked **experimental** for operations that interact with its default
window-sync/workspace model:

- With `zen.window-sync.enabled=true` (the default), opening a new window can
  mirror existing workspace tabs into it as additional WebExtension tab objects,
  and cross-window `tabs.move` may return a different mirrored tab ID while
  omitting normal `onDetached`/`onAttached` events. Duplicate/noisy
  `onCreated`/`onMoved`/`onRemoved` events have been observed. The adapter
  consumes the browser's actual snapshot/events; it does not fabricate deduped
  logical tabs. Use `zen.window-sync.enabled=false` in the Zen profile when
  predictable per-window move/new-window behavior is required.
- Zen may expose no tabs initially (`tabs.query({}) == []`) while a hidden
  `zen-empty-tab` exists, and exposed tab indices can start at 1 due to that
  hidden slot. The adapter handles zero/empty snapshots and preserves reported
  indices rather than assuming index 0 exists.
- Zen can emit `onUpdated` for `tabId: -1`; invalid IDs are ignored.
- `runtime.getBrowserInfo()` reports `name: "Firefox"` and normal Gecko version
  values; only the `zen` property identifies Zen, so the adapter never guesses
  from UA or name.
- Workspace/container interactions beyond the basic verified path above were
  not exhaustively verified in this environment. They remain an explicit
  compatibility gap rather than claimed support.

## Installation

Use `scripts/install-zen-host.sh` (which delegates to the shared Firefox host
installer), then load/install the shared extension:

```sh
./scripts/install-firefox-host.sh
# or ./scripts/install-zen-host.sh
```

For Firefox release builds, extension installation requires a signed XPI.
Zen accepts unsigned permanent XPI only when `xpinstall.signatures.required` is
set to `false`; the default remains `true`, so a signed XPI is the safe
distribution path. Development smoke tests install the unpacked extension
temporarily through Marionette.
