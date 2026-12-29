# Native Browser Tab Groups — Milestone 12 (Phases 1–3)

Native browser groups are implemented for the browser-neutral core/mock
(Phase 2) and for real Chromium, Firefox and Zen adapters (Phase 3). The
Native Groups TUI (group browsing, keybindings, overlays) belongs to Phase 4
and is not implemented yet.

## Scope implemented

- Browser-instance-scoped native group state and composite identity.
- Snapshot and event reconciliation.
- Membership-derived row/search caches.
- Pending operations for all five v1 group commands.
- Capability-gated dispatch and authoritative confirmation.
- Deterministic `MockTransport` group simulation.
- `is:grouped`, `is:ungrouped`, and `group:<text>` search filters.
- Real Chromium MV3 and shared Firefox/Zen adapters:
  - `tabGroups` manifest permission and runtime permission/API detection.
  - All ten independent group capability flags.
  - Group metadata and tab membership snapshots.
  - Browser event mapping (`tab_group_created`, `tab_group_updated`,
    `tab_group_removed`, membership through `tab_updated`).
  - All five group commands with same-window validation, structured errors and
    strict payload validation.
  - Real browser integration and performance harnesses.

Protocol v1 is unchanged. Only additive optional fields, events, commands,
errors and capability flags from Phase 1 are used.

## State and identity

`AppState` stores `NativeTabGroup` metadata records plus a composite key index
keyed by `(browser_id, group_id)`. Raw group IDs are never treated as globally
unique; duplicate raw IDs across Chromium profiles or Chromium/Firefox/Zen
instances stay isolated. Adapters scope group IDs as
`<browser_id>:grp:<local_group_id>`.

Membership is **not stored as a second authoritative member list**. A tab's
membership comes from `Tab.group_id`; derived member queries, counts, row
search text, and pending confirmations scan/filter the authoritative tab list.
Group records remain metadata only (`id`, `browser_id`, `window_id`, optional
`title`/`color`/`collapsed`).

### Membership availability semantics

- `tab_group_membership == true` plus `Tab.group_id = Some(...)` → **grouped**.
- `tab_group_membership == true` plus `Tab.group_id = None` → **ungrouped**.
- `tab_group_membership == false` → **unknown**; missing `group_id` is never
  interpreted as ungrouped.
- Missing metadata (`tab_group_metadata == false` or `groups: None`) does not
  fabricate titles/colors. Membership can still be authoritative while metadata
  is unavailable; rows show opaque membership/search only when metadata exists.
  In that partial mode create, add-tabs and remove-tabs can operate from
  authoritative membership; update/remove-group require metadata and fail
  explicitly without sending a command.
- Orphan membership references (tab group ID without metadata) are retained
  safely and resolve if metadata arrives later.

## Snapshot reconciliation and generation

Core `tab_snapshot` reconciliation:

- `groups = Some(list)` (including `Some([])`) is authoritative metadata for
  that instance and replaces only that instance's group records.
- `groups = None` means metadata was not reported. Existing known metadata is
  preserved rather than erased; unavailable snapshots do not cause data loss.
- Untargeted legacy snapshots replace all group metadata when `groups` is
  present, preserving single-browser compatibility.
- Group records with no current members are retained until explicit removal or
  authoritative snapshot replacement.
- Snapshot group metadata is indexed/reconciled independently from tabs so an
  unchanged-tab snapshot with metadata changes refreshes only group row/search
  caches and relevant group metadata queries, not unrelated tab state.
- Removed metadata is tombstoned until a new creation or authoritative snapshot
  to guard against stale delayed updates.

Real adapter generation:

- Both adapters request `tabGroups` in their manifests and query
  `tabs.query({})` plus (when metadata capability is available)
  `tabGroups.query({})`.
- When membership capability is true, a grouped tab's scoped group ID is emitted
  from `Tab.groupId`; ungrouped tabs omit `group_id`. When membership capability
  is false, membership is omitted rather than claiming ungrouped.
- When metadata capability is true, the snapshot includes `groups` (including
  `Some([])` when there are no groups). If the metadata query fails, `groups` is
  omitted (`None`) rather than fabricating an empty list; tabs with group IDs
  remain safe orphan references.
- Group records include `id`, `browser_id`, `window_id`, `title`, `color`,
  `collapsed`; invalid/missing group records are skipped rather than invented.
- Snapshots include tabs referencing groups whose metadata query failed without
  losing membership; `tabGroups.onRemoved`/updates reconcile metadata later.

## Snapshot/event reconciliation (core behavior)

Supported events:

- `tab_group_created`
- `tab_group_updated`
- `tab_group_removed`
- `tab_updated` for membership changes through `Tab.group_id`

Reconciliation accepts Chromium and Gecko event orders:

- Group creation metadata can arrive before or after membership updates.
- Group updates can arrive before or after tab movement; multiple intermediate
  Gecko metadata updates are applied sequentially and converge on final state.
- Duplicate events are idempotent.
- Wrong-instance events are rejected and cannot mutate another instance.
- Group removal clears metadata/tombstone and does not invent ungrouped tab
  state; membership becomes ungrouped when authoritative tab updates arrive.
- Stale updates after removal cannot resurrect removed metadata.
- A browser-instance disconnect preserves cached metadata like tabs; pending
  group work fails only for that instance and reconnect snapshots reconcile
  owned state.

## Real adapter permissions and reload requirements

Both extension manifests now request `tabGroups` in addition to the existing
minimal permissions:

- Chromium `adapters/chromium/manifest.json` (`0.5.0`): `tabs`, `tabGroups`,
  `nativeMessaging`, `storage`, `alarms`, `sessions`.
- Shared Firefox/Zen `adapters/firefox/manifest.json` (`0.2.0`): `tabs`,
  `tabGroups`, `nativeMessaging`, `storage`, `alarms`, `sessions`.

No unrelated permissions, host permissions, content scripts or page injection
were added. `tabGroups` is required for group metadata queries, metadata
updates and group lifecycle events in the verified Chromium 159 and Gecko 162
environments; without it `browserApi.tabGroups` is undefined even though
`tabs.group`, `tabs.ungroup` and `Tab.groupId` still exist.

Because modern Chromium/Gecko cache unpacked extension manifests/scripts:

- Reload the unpacked Chromium extension in `chrome://extensions` after
  updating (and reload/restart the browser/profile if `tabGroups` is still not
  listed or capabilities remain metadata-false). Rebuilding `bloodytabs-host`
  alone does not reload the extension.
- Reinstall/reload the shared Firefox/Zen extension (temporary add-on through
  `about:debugging`/Marionette or a new signed XPI) after updating. Updating
  only the native host does not reload the extension/manifest.
- Older already-loaded extensions keep their old manifest without `tabGroups`;
  the adapter fallback below keeps them safe and explicit instead of claiming
  unsupported metadata operations.

## Runtime capability detection

Capabilities are detected independently per browser instance at connection,
reconnect and explicit capability requests (not inferred from family/version
strings). Detection checks:

- **membership (`tab_group_membership`):** live `tabs.query` tab objects expose
  a numeric `groupId` field (falling back to `tabs.group`/`tabs.ungroup`
  availability when there are no tabs yet).
- **metadata (`tab_group_metadata`):** runtime `permissions.contains` for
  `tabGroups` is granted AND `tabGroups.get`, `tabGroups.query`, and the
  `onCreated`/`onUpdated`/`onRemoved` event listeners exist.
- **create/add:** `tabs.group` function exists and membership reporting works.
- **remove tabs:** `tabs.ungroup` function exists and membership works.
- **remove group:** metadata is available (verification/removal events),
  `tabs.ungroup` exists and membership works. Removal is implemented by
  ungrouping current members; no nonexistent `tabGroups.remove` API is called.
  `tab_group_remove` is therefore always false whenever
  `tab_group_metadata` is false; the emitted capability payload enforces the
  same conjunction (`remove && metadata`), so no permission-less instance
  advertises `tab_group_remove=true`. Membership-based create/add/remove-tabs
  remain independent of this flag.
- **title/color/collapse/expand:** metadata permission/API is available and
  `tabGroups.update` exists. The four flags are wired and gated independently;
  each update request checks the exact requested field(s) and sends only those
  fields. The tested browsers expose one `update` method supporting all four
  fields; browsers without that method report all four false and field calls
  without support fail explicitly with `unsupported_capability`.

### Verified capability matrix

All values below were verified by real-browser integration tests on
2026-12-30 with the repository manifests and temporary profiles:

| Capability | Chromium 159.0.8154.112 (with `tabGroups`) | Chromium without `tabGroups` | Firefox 162.0.2 (with `tabGroups`) | Firefox without `tabGroups` | Zen 1.28b / Gecko 162.0.2 (with `tabGroups`) | Zen without `tabGroups` |
| --- | --- | --- | --- | --- | --- | --- |
| `tab_group_membership` | true | true | true | true | true | true |
| `tab_group_metadata` | true | false | true | false | true | false |
| `tab_group_create` | true | true | true | true | true | true |
| `tab_group_remove` | true | false | true | false | true | false |
| `tab_group_add_tabs` | true | true | true | true | true | true |
| `tab_group_remove_tabs` | true | true | true | true | true | true |
| `tab_group_update_title` | true | false | true | false | true | false |
| `tab_group_update_color` | true | false | true | false | true | false |
| `tab_group_collapse` | true | false | true | false | true | false |
| `tab_group_expand` | true | false | true | false | true | false |

Without `tabGroups`, the extension still supports membership-based create,
add-tabs and remove-tabs through `tabs.group`/`tabs.ungroup`, while metadata
queries/updates and group removal return `unsupported_capability` (or are
gated by the core) and snapshots omit `groups`. Specifically,
`tab_group_remove` is **false** for every permission-less Chromium, Firefox and
Zen instance; the with-permission value is **true** only when the metadata,
membership and `tabs.ungroup` APIs are all available.

## Real adapter event mapping and ordering

Both adapters map browser group APIs to the Phase 1 protocol events while
keeping browser-instance scoping and strict validation:

- `tabGroups.onCreated` → `tab_group_created`
- `tabGroups.onUpdated` → `tab_group_updated`
- `tabGroups.onRemoved` → `tab_group_removed`
- `tabs.onUpdated` with `groupId` changes → `tab_updated` carrying updated
  `Tab.group_id` (also emits tab updates for other changed fields)

Adapter safeguards:

- Events are mapped to the owning browser instance and source connection; only
  active-connection envelopes are posted.
- Duplicate metadata updates with identical serialized mapped state are
  suppressed; removal events are deduplicated per connection; stale updates
  after a removal are suppressed until recreation/snapshot reconciliation.
- Snapshots seed per-connection last-known group state so a snapshot followed
  by a duplicate browser event does not emit spurious updates.
- Invalid/negative local tab IDs (including Zen `tabId: -1` events) are ignored
  rather than mapped as real tabs.
- Group removal does not fabricate tab membership; membership becomes ungrouped
  when browser `tab_updated` events/snapshot provide it.
- `onRemoved` argument shape differs across versions (observed Gecko and
  Chromium builds passing a group object; the API also historically uses a
  numeric group ID). The adapter accepts both a numeric ID and a group object
  with `id`.

Observed real event ordering (verified in integration tests):

- **Chromium 159:** group creation emits membership `tab_updated` events before
  `tab_group_created` (the final metadata `tab_group_updated` follows when
  title/color were supplied); group metadata updates usually emit one final
  `tab_group_updated`; removing the last group member emits ungrouping
  `tab_updated` events and `tab_group_removed` asynchronously (after the
  command response in observed runs). The adapter handles response/event races
  either way through core pending confirmation.
- **Firefox 162 / Zen 1.28b:** creation emits `tab_group_created` before
  membership `tab_updated` events; multi-field metadata updates emit multiple
  intermediate `tab_group_updated` states (for example collapsed → color →
  title) that all preserve unrelated fields and converge on final state; group
  removal emits `tab_group_removed` and ungrouping `tab_updated` events. Zen can
  delay group metadata removal slightly after tab ungroup events.
- Same-value updates are deduplicated by the adapter and do not produce
  duplicate metadata events in verified browsers.

## Real group command implementation

All five commands are validated strictly by both JavaScript validators (same
accepted/rejected shapes as Blood) and implemented in the adapters:

- **`create_tab_group`**
  - Validates all requested tabs exist and belong to the same window; rejects
    mixed-window requests before calling browser APIs with structured
    `command_failed` and context.
  - Revalidates tab windows immediately before invoking `tabs.group`.
  - Uses `tabs.group({ tabIds, createProperties: { windowId } })` so the group
    is explicitly created in the validated window (real Chromium testing
    showed omitting `windowId` can choose another/focused window when multiple
    windows exist).
  - Applies requested optional metadata title/color/collapsed through
    `tabGroups.update` only when each field capability is available; failures
    return structured errors with `group_id`.
  - Returns correlated `command_response` with the browser-scoped
    `tab_group_id`; relies on normal browser events for authoritative state.
- **`update_tab_group`**
  - Requires metadata capability and the specific title/color/collapse/expand
    field flags; unsupported fields fail before browser calls.
  - Resolves the scoped group via `tabGroups.get` (stale/missing →
    `stale_group_id` with `group_id`), sends only requested fields, preserving
    unrelated metadata, and maps API errors to structured protocol errors.
- **`remove_tab_group`**
  - Requires metadata/remove/membership capabilities; never calls a nonexistent
    `tabGroups.remove`.
  - Resolves the group, queries current member tabs via authoritative tab
    membership, and calls `tabs.ungroup` on them so tabs stay open.
  - Retries remaining live members if a member closes/moves concurrently and
    reports explicit errors if the requested state cannot be achieved; if no
    live members remain, lets authoritative events/snapshot confirm removal
    (important for Zen's asynchronous metadata deletion).
- **`add_tabs_to_group`**
  - Requires add-tabs and membership capabilities; resolves the target group
    (using metadata when available or membership-derived existence/window when
    metadata is unavailable) and all requested tabs.
  - Rejects cross-window requests before browser APIs, verifies the group again
    and revalidates tab windows immediately before `tabs.group({ groupId,
    tabIds })`, skips tabs already in the target group, and maps stale group/tab
    errors with context.
- **`remove_tabs_from_group`**
  - Requires remove-tabs and membership capabilities; resolves tabs, skips
    already-ungrouped tabs, ungroups only requested grouped tabs, and handles
    closures/races with explicit `stale_tab_id` errors.
- All commands preserve the core's non-optimistic model: responses do not
  mutate state; core confirms only after authoritative events/snapshots.
  Browser API failures map to `stale_group_id`, `stale_tab_id`,
  `unsupported_capability` or `command_failed` with `group_id`/`tab_id`
  context where available; raw exceptions are never emitted as protocol data.

## Cross-window restrictions and Zen limitations

- Core Phase 2 rejects cross-browser and cross-window create/add selections
  before dispatch. Adapters repeat the same-window validation and revalidate
  immediately before browser calls; tests verify rejected cross-window
  create/add leave tabs in their original windows and ungrouped (no silent
  cross-window migration). Tab movement remains an explicit move command.
- **Zen Browser (1.28b, default `zen.window-sync.enabled=true`)** was verified
  separately from Firefox. Same-window group create/update/add/remove/ungroup,
  snapshots, intermediate updates, cross-window command rejection, closures,
  reconnect and no-permission fallback all pass. However, opening an additional
  Zen window while a workspace group exists mirrors grouped tabs and group
  metadata into the new window, including the **same raw group ID in multiple
  windows**. Because v1 group identity is browser-instance-scoped (not
  window-scoped) and commands carry only one group ID, that workspace mirroring
  cannot be represented distinctly; the adapter passes actual browser state
  through rather than fabricating dedupe/window IDs. Grouping itself in a
  single window did not duplicate tabs. This remains documented BUG-056
  (experimental Zen window-sync/workspace behavior); disable
  `zen.window-sync.enabled` when deterministic per-window behavior is needed.
  Invalid Zen `tab:-1` tab updates are suppressed.

## Pending group operations (core)

All five commands integrate with the existing asynchronous pending/tracker
lifecycle:

- **Create:** correlates with `command_response.tab_group_id`; events before
  response store metadata/membership but cannot confirm until the response
  supplies the expected group ID. Response before event waits for requested
  tabs in the group and, when metadata is supported/requested, metadata/fields
  matching. Unrelated group creation cannot confirm; a response lacking the ID
  times out without false success.
- **Update:** confirms every requested field reached its final value while
  preserving unrelated fields. Intermediate Gecko updates do not confirm until
  all requested fields match.
- **Add/remove tabs:** confirm exact requested tab IDs. Tab closure during a
  pending membership operation fails promptly and preserves retryable selection
  state. Mixed cross-browser/cross-window operations are rejected explicitly.
- **Remove group:** ungroups members while keeping tabs open. Confirmation
  requires the group record gone and live members ungrouped; if all captured
  members were closed it fails rather than claiming success. Partial member
  closure reports warning status with the closed count.
- Timeouts clean tracker/outbound state; disconnect fails only the owning
  instance's pending work; stale responses/events are ignored; external removal
  fails pending group mutations promptly.

### Core capability gating

- create requires `tab_group_create` + membership reporting; optional metadata
  fields also require `tab_group_metadata` and the corresponding title/color or
  collapse/expand flag.
- update requires metadata plus the field-specific title/color/collapse/expand
  flag (`collapsed: true` → collapse flag, `collapsed: false` → expand flag).
- remove group requires remove + metadata + membership.
- add tabs requires add-tabs + membership; remove tabs requires remove-tabs +
  membership.
- Missing requirements are rejected explicitly with no outbound command.
- Selection IDs are consumed only on successful tab-membership operations and
  retained on failure/skip.

## Mock behavior (Phase 2 preserved)

`MockTransport` stores deterministic group records and tab membership:

- Supports all five commands, failure injection (`fail_group_ids`,
  `fail_commands`, `fail_tab_ids`), stale group/tab errors with `group_id`/
  `tab_id`, unsupported capabilities, and external emitters for group
  created/updated/removed and membership changes.
- Snapshots include `groups: Some(...)` when metadata capability is reported
  and omit/`None` when metadata is unavailable. Membership is masked to unknown
  (`group_id: None`) when membership capability is false.
- Cross-window group creation/addition is rejected and never moves tabs.
- Default ordering (Chromium-style) emits membership updates before group
  creation; `gecko_group_events: true` emits creation before membership and
  multiple intermediate metadata updates for multi-field updates, with no event
  for a same-value update.
- Group removal/ungroup emits membership changes and `tab_group_removed`,
  keeping tabs open and removing groups that lose their last member.
- Disconnect clears queued delayed events; reconnect snapshots carry groups.
- All Phase 2 mock/unit/benchmark determinism is retained alongside new real
  browser coverage.

## Search and filtering

Added without changing existing operators or scoring:

- `is:grouped` matches only authoritative grouped tabs.
- `is:ungrouped` matches only authoritative ungrouped tabs.
- Unknown membership matches neither filter.
- `group:<text>` matches available native group metadata (title substring,
  `untitled` for a known empty title, and canonical color label); orphan or
  metadata-unavailable groups do not match.
- Group filters combine with AND semantics alongside existing text/domain/window/
  status filters and preserve existing fuzzy scoring/sort behavior.
- Row caches hold membership and lowercase group search text; only relevant
  membership/metadata changes trigger visible rebuilds for active group queries.

## Real browser verification

Real-browser integration tests added in Phase 3:

```sh
python3 tests/integration/native_group_chromium_smoke.py ./bloodytabs-host
python3 tests/integration/native_group_gecko_smoke.py firefox
python3 tests/integration/native_group_gecko_smoke.py zen
python3 tests/integration/native_group_performance_smoke.py
```

They use temporary profiles/HOME/sockets only and verify capabilities with and
without `tabGroups`, snapshots, event ordering/intermediate convergence,
all five commands, title/color/collapse/expand updates, cross-window rejection,
stale IDs, closures, reconnect, permission-less fallback, duplicate-profile
isolation, and Zen workspace mirroring. Existing Chromium/Firefox/Zen smoke
suites, protocol compatibility, mock PTY suites and Phase 2 core/mock tests
remain part of regression coverage.

Known browser-version limitations:

- Verified on Chromium 159.0.8154.112, Firefox 162.0.2 and Zen 1.28b (Gecko
  162.0.2). Other versions may expose a subset of APIs/events; runtime
  detection reports actual availability instead of assuming family support.
- The manifests keep existing minimum-version declarations; Chromium builds
  without `tabGroups` support or Gecko builds before their group API simply
  report metadata/update/remove capabilities false and use membership-only
  fallback where available.
- No polling is used for group state: browser events and explicit
  snapshot/capability requests only; reconnect timer/alarm remain
  disconnect-only fallbacks.
