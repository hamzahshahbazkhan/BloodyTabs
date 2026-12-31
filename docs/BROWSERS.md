# Browser Support and Adapter Matrix

BloodyTabs uses one browser-neutral core/protocol and thin per-browser adapters.
All adapters connect to the same per-user Unix socket, and the TUI worker
multiplexes concurrent native-host connections with independent source identity.

| Browser family | Adapter/package | Verified status | Notes |
| --- | --- | --- | --- |
| Chromium | `adapters/chromium/` (MV3 service worker) | Verified real headless Chromium 159.0.8154.112 including native tab groups (`tabGroups` permission, `0.5.0`) | Multiple profiles can connect concurrently; each profile has its own `chromium-*` instance/protocol IDs; duplicate raw group IDs across profiles are browser-scoped. |
| Firefox | `adapters/firefox/` (MV3 event-page `background.scripts`) | Verified real Firefox 162.0.2 including native tab groups (`tabGroups` permission, `0.2.0`) | Shared Gecko adapter with runtime family detection and intermediate metadata updates. |
| Zen Browser | `adapters/firefox/` shared package | Basic path + same-window native groups + single-window background restore verified with real Zen 1.28b; **experimental** for default window-sync/workspace mirroring | Mirrored groups/tabs in new windows can share raw group IDs across windows; multi-window `u` restore is refused honestly with an explicit error because workspace/window sync can mirror/place restored tabs wrongly; see `docs/ZEN.md` and BUG-056. |
| Mock | `adapters/mock/` (Blood) | Deterministic test/development fixture | Same v1 JSON protocol and state machine. |

## Native host registration

Linux x86-64 is the only verified platform. Registration helpers write only
the per-user manifest path, using an atomic temporary file and mode `0644`;
they refuse symlinks, directories, and unrecognized existing files. Re-running
is idempotent and upgrades a recognized manifest. `--check` validates the
manifest and registered executable, and `--uninstall` removes only a
recognized BloodyTabs manifest while retaining binaries, extensions, profiles,
and directories.

- Chromium: `${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts/com.bloodytabs.host.json`
  via `scripts/install-chromium-host.sh`
- Firefox and Zen: `$HOME/.mozilla/native-messaging-hosts/com.bloodytabs.host.json`
  via `scripts/install-firefox-host.sh` or `scripts/install-zen-host.sh`
- Aggregate diagnostic: `scripts/check-installation.sh --all`

The host executable is `bloodytabs-host` for all browsers (pass `--host PATH`
or a positional path when it is not at the repository root). The Chromium
manifest uses `allowed_origins`; the Gecko manifest uses
`allowed_extensions: ["bloodytabs@bloodytabs.dev"]`.

Extension packaging is local and unsigned: `scripts/package-extensions.sh`
creates deterministic extension ZIPs for Chromium and shared Firefox/Zen.
Firefox permanent installation still requires a signed XPI; unsigned packs
are for development/testing and Zen's non-default signature-disabled path.
`LICENSE` is finalized MIT (Copyright (c) 2026 Hamzah Shahbaz Khan) and
`THIRD_PARTY_NOTICES.md` is present. `scripts/package-release.sh` retains
safety refusal checks for an unresolved copyright placeholder or missing/empty
third-party notices and includes both notices in a reproducible bundle. See
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) for missing manifests, permissions,
socket errors, stale extensions, upgrades, and safe uninstall.

## Launching and multi-instance operation

```sh
./bloodytabs --multi                      # Chromium + Firefox + Zen bridges
./bloodytabs --chromium                   # legacy alias for --multi
./bloodytabs --multi --socket /tmp/bt.sock
```

Start each browser with the same `BLOODYTABS_SOCKET` when overriding the
default socket. Each browser profile/process connects independently; browser
identity is never inferred from raw tab/window IDs alone. The TUI header shows
the connected-instance count and a persistent browser filter/all indicator
(full name + hidden other-browser tab count at wide/standard widths, compact
`B:code` at compact widths, `B:code[!][+N]` tiny form), the summary line shows
`LINK n/m connected`, rows and Domain Tree/Native Groups rows show cached
browser badges when multiple instances are present, and `b` cycles the
browser-instance filter (all → each instance). The normal footer carries a
restrained non-clipping full/compact/badge browser roster with `●`/`○`
connection and filter markers; browser boundary labels also use stable
per-instance accent colors while badges/names remain primary identity; `b` is listed in applicable footers (Flat, filtered, Visual,
Domain Tree, Native Groups, Resource) and Help. Window headers, Native Groups
windows, move-picker source/targets and same-window skip status use
`WINDOW <badge>:<short>` qualification when multiple instances exist (single-
browser labels remain `WINDOW <short>`). Mixed capability-aware operations
execute supported tabs and report skipped unsupported/disconnected tabs
explicitly.

Disconnected browser instances retain cached state during a bounded grace period
(default 30 s; `BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100–3,600,000 ms) and
are retired deterministically afterward; exact same-`browser_id` reconnects
cancel retirement while distinct profiles remain independent. The TUI bridge
caps live connections (default 16; `BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, clamped
2–64) and per-connection queued outgoing bytes (default 2 MiB;
`BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped 4 KiB–64 MiB), closing excess or
stalled peers without evicting healthy browsers. See `docs/ARCHITECTURE.md`,
`docs/PROTOCOL.md`, and BUGS.md BUG-063/BUG-064.

## Cross-browser reliability notes (M16)

Move validation, pinned-boundary destination targeting, transient negative-index
normalization and stale-connection event ordering are covered across Chromium,
Firefox and Zen by `tests/integration/adapter_reliability_mock_smoke.py`,
`chromium_move_reliability_smoke.py`, `gecko_move_reliability_smoke.py` and the
architecture report `docs/M16_CROSS_BROWSER_RELIABILITY_AUDIT.md`. Browsers are
not forced to identical move-pinning semantics: Chromium unpins cross-window
moved pinned tabs, while Firefox/Zen preserve pin only at a valid pinned-block
index; Zen window-sync mirroring remains the documented experimental gap
(BUG-056).

## Compatibility docs

- `docs/CHROMIUM.md` — Chromium extension, extension ID, host registration and verification
- `docs/FIREFOX.md` — shared Gecko adapter behavior, installation and verification
- `docs/ZEN.md` — Zen detection, verified path and experimental gaps
- `docs/NATIVE_GROUPS.md` — native group permissions, runtime capability matrix, event/command behavior, cross-window/Zen limits
- `docs/PROTOCOL.md` — v1 wire protocol, optional `browser_family`, source semantics
