# Zen Browser Compatibility

Zen Browser 1.28b (based on Gecko 162.0.2) is supported by the same thin
`adapters/firefox/` extension (version `0.2.0`) and `bloodytabs-host` native
host as Firefox. The
adapter detects Zen through `runtime.getBrowserInfo().zen`, reports
`browser_family: "zen"` and `browser_name: "Zen Browser"`, and keeps the
browser-neutral protocol unchanged.

## Verified locally

Verified with real headless Zen 1.28b using
`python3 tests/integration/gecko_adapter_smoke.py zen` and
`python3 tests/integration/native_group_gecko_smoke.py zen`:

- temporary unpacked extension installation through Marionette;
- native messaging host resolution through `$HOME/.mozilla/native-messaging-hosts`
  using the shared Firefox/Zen manifest schema (`allowed_extensions`);
- `browser_connected` with family `zen`, browser-session-scoped `zen-*` ID (new
  on browser restart, stable across host/background reconnect), and
  capabilities;
- initial/empty snapshot handling and subsequent tab snapshots;
- real tab creation/update events and `tab_created`/`tab_updated` delivery;
- correlated `request_snapshot`;
- `set_pinned` command/response plus `tab_pinned` event;
- with the `tabGroups` manifest permission: all ten native group capabilities
  true and real same-window group create/update(title/color/collapse/expand)/
  add-tabs/remove-tabs/remove-group, authoritative snapshots, Gecko ordering
  (`tab_group_created` before membership, intermediate metadata updates
  converging), stale group/tab errors, cross-window create/add rejection,
  member closure, disconnect/reconnect, and duplicate/same-value handling;
- without `tabGroups`: membership/create/add-tabs/remove-tabs remain true and
  metadata/remove/update flags false (`tab_group_remove` is explicitly false
  whenever metadata is unavailable), with snapshots omitting `groups` and
  metadata commands rejected explicitly.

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
- Zen can emit `onUpdated` for `tabId: -1`; invalid/negative tab IDs are now
  ignored by the shared adapter (verified by `native_group_gecko_smoke.py zen`).
- Native group workspace behavior (Milestone 12 Phase 3 investigation): in a
  single window, grouping itself did not cause unexpected tab movement or
  duplicate creation, and all five group commands work. However, opening an
  additional Zen window while a workspace has an active group mirrors grouped
  tabs and group metadata into the new window, exposing the **same raw group ID
  in multiple windows**. Because the v1 protocol/group command identity is
  browser-instance-scoped (not window-scoped), this mirrored duplicate cannot
  be represented distinctly; the adapter passes actual browser state through
  and does not fabricate dedupe/window-scoped IDs or silently move tabs.
  Cross-window group commands are rejected before browser APIs (same as
  Firefox). Zen group metadata removal can also lag tab ungrouping slightly;
  the adapter relies on authoritative events/snapshots. The Native Groups TUI
  detects these duplicate raw group IDs across windows, labels them
  `ambiguous ID across windows`, and blocks unsafe update/remove/add operations
  with explicit errors rather than guessing. This remains an explicit
  unsupported/experimental workspace behavior under BUG-056; use
  `zen.window-sync.enabled=false` when deterministic per-window/group behavior
  is required. Do not interpret Firefox tests as proof of Zen workspace parity.
- `runtime.getBrowserInfo()` reports `name: "Firefox"` and normal Gecko version
  values; only the `zen` property identifies Zen, so the adapter never guesses
  from UA or name.
- Workspace/container interactions beyond the verified same-window native
  group path and the reproduced window-sync mirroring behavior above were not
  exhaustively verified in this environment. They remain an explicit
  compatibility gap rather than claimed support.
- **M14 workspace findings (verified on Zen 1.28b):** `browser.tabs.query({})`
  returns only tabs in the currently active workspace; inactive-workspace tabs
  are omitted from enumeration, although a known numeric tab ID can be resolved
  with `tabs.get(id)`. No WebExtension API exposes a workspace list or workspace
  ID (`runtime.getBrowserInfo().zen` is the only Zen-specific extension
  surface), and `tabs.Tab`/`tabGroups.TabGroup` have no workspace field. The
  internal `gZenWorkspaces` UUIDs/`zen-workspace-id` DOM attributes are not a
  supported extension contract. See
  `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md` and BUG-056/BUG-065
  for details and recommendations.
- **M15 snapshot/reconciliation findings (verified on Zen 1.28b):** workspace
  switching emits no `onCreated`/`onRemoved`/`onMoved`/`onDetached`/`onAttached`
  events for existing tabs; it may emit `onActivated` for the workspace's
  selected tab. Inactive tabs can be resolved by a previously known numeric ID
  with `tabs.get`, and genuine closes of inactive tabs emit `onRemoved`.
  The adapter now tracks observed tab IDs for the browser session in
  `storage.session` and builds each snapshot from the active-workspace query
  plus verified known tabs (`tabs.get`); tabs that no longer resolve are
  dropped. This prevents reconnect/request snapshots from deleting known
  inactive-workspace tabs and preserves selection, marks, pending operations,
  group membership, and window metadata across reconnects in the same browser
  session. It does **not** enumerate tabs that were never observed in the
  active workspace (BUG-065 remains open). A browser restart clears
  `storage.session`, generates a new `browser_id` (BUG-067), and replaces old
  session state rather than reusing recycled tab IDs.
- **M16 move/lifecycle findings (verified on Zen 1.28b):** the shared Gecko
  adapter now validates `tabs.move` results, so Zen's silent `[]` no-op for an
  invalid unpinned/pinned boundary move is reported honestly as
  `command_failed` instead of false success, and `windows.create({tabId})` of a
  pinned tab publishes the actual refreshed (unpinned) tab state via
  `tabs.get`/`tab_updated`. Cross-window move destination indices now respect
  the destination pinned block. Zen default window-sync mirroring still has
  separate semantics: cross-window moves can act on mirror tab IDs and return
  the mirror's record (BUG-056); this remains experimental and is not made
  identical to Firefox. Stale queued events from a replaced connection are
  dropped before the new connection's `browser_connected`/snapshot, and
  negative native indices normalize to `null`. See BUG-070..074 and
  `docs/M16_CROSS_BROWSER_RELIABILITY_AUDIT.md`.
- **Supported inactive-workspace operations (verified on Zen 1.28b):**
  activation switches to the tab's workspace and succeeds; close emits
  `onRemoved`; discard and wake work; updating group metadata and ungrouping
  known tabs work; removing a group uses verified tracked member tabs.
  Pin/unpin, move within/across windows, move to new window, create group, and
  add tabs to a group are rejected with `command_failed` when a target tab or
  existing group member is outside the active workspace, because Zen otherwise
  pulls the hidden tab into active-workspace UI state or corrupts workspace
  placement (BUG-068). Removing a group with inaccessible/unknown members fails
  honestly instead of reporting success (BUG-069). `tabGroups.query({})` was
  observed to return metadata for groups across workspaces even while tabs are
  active-workspace-scoped; no workspace ID is added to the protocol.

## Installation

Use `scripts/install-zen-host.sh` (which delegates to the shared Firefox host
installer), then load/install the shared extension:

```sh
./scripts/install-firefox-host.sh
# or ./scripts/install-zen-host.sh
# then validate or safely remove the shared Gecko manifest:
./scripts/install-zen-host.sh --check
./scripts/install-zen-host.sh --uninstall
./scripts/check-installation.sh --zen
```

Zen and Firefox share the same Linux user-level Gecko manifest path and
`safe install/check/uninstall` behavior described in
[FIREFOX.md](FIREFOX.md). `--uninstall` removes only the recognized
BloodyTabs manifest and retains browser/extension configuration. See
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) for Zen workspace/window-sync
limitations (BUG-056/BUG-065), unsupported platforms, and recovery steps; no
undocumented Zen APIs are used. Local extension ZIPs from
`scripts/package-extensions.sh` are unsigned and are not a signed XPI.

For Firefox release builds, extension installation requires a signed XPI.
Zen accepts unsigned permanent XPI only when `xpinstall.signatures.required` is
set to `false`; the default remains `true`, so a signed XPI is the safe
distribution path. Development smoke tests install the unpacked extension
temporarily through Marionette. The shared manifest (version `0.2.0`) requests
`tabGroups`; after updating an existing Firefox/Zen extension, reinstall/reload
the extension so the new permission/API is visible—updating only the native
host does not reload the extension. Without `tabGroups`, membership-based group
commands still work while metadata/update/remove are reported unsupported.

## Undo/restore safety (post-M20 stabilization + correctness recovery)

Real Zen 1.28b probing confirmed that `sessions.restore` interacts with Zen's
workspace/window-sync mirroring: with default window sync and more than one
window, restoring a closed tab can place it in another window, activate it,
leave an `about:blank` placeholder in the original window, and update mirror
entries inconsistently (reproduced on Zen 1.28b with two synced windows). With
a single window, or with `zen.window-sync.enabled=false`, restore behavior was
verified to recreate the tab in its original window/index. Supported
WebExtension APIs expose no workspace/window-sync setting or mirror identity,
so the shared Gecko adapter keeps single-window Zen restore available (with
background active/focus correction) and fails closed for multi-window Zen with
`unsupported_capability` and an explicit explanation; it never silently claims
success or mutates unrelated synced windows. Whole-window session entries are
not relocated; tab-shaped restores use the shared relocation logic only where
safe. Closing a native group and undoing it restores the tabs, but if a restored
member lands outside the active workspace, group repair does not cross
workspaces or claim success: it reports `group membership not restored` with the
reason. Focus via `focus_window`, recent-tab switching, markers, search and
`is:idle` work through the same core; Zen workspace mirror caveats in BUG-056
and BUG-065 remain open/experimental. Disabling `zen.window-sync.enabled` is
the deterministic recommendation for multi-window restore/group workflows.
