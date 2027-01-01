# Native Browser Tab Groups — Milestone 12 (Phases 1–4)

Native browser groups are implemented end-to-end: protocol contracts
(Phase 1), browser-neutral core/mock state and operations (Phase 2), real
Chromium/Firefox/Zen adapter integration (Phase 3), and the separate Native
Groups TUI view (Phase 4). Flat and Domain Tree views remain unchanged and
available; none of these layers fabricate group metadata or capabilities.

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

## Native Groups TUI (Phase 4 implemented)

`3` opens the separate **Native Groups** view. Use `1` for Flat tabs, `2` for
Domain Tree, and `4` for Resources. The view is derived from the existing authoritative tab
membership and group metadata; it is not a second mutable group model and it
does not replace Flat or Domain Tree views.

### Hierarchy and stable selection

The flattened visible tree is:

```text
Browser instance
  Window
    Native group (metadata when available, or membership-derived)
      Member tabs
    Ungrouped tabs
```

- Member order follows the existing flat filtered/sorted tab order; entering
  Native Groups normalizes unsupported Flat `domain` or Tree `count ↓` sorts to
  `manual` (shared modes are preserved), matching the displayed `SORT` label.
  Browsers and windows follow stable browser/window order.
- In multi-browser sessions, `[chr1]`/`[ffx2]` badges appear once at the
  browser row boundary and browser-scoped window labels (`WINDOW chr1:10`)
  identify ownership; native group and member tab labels use raw cached titles
  without repeated per-tab browser prefixes. Duplicate raw tab/group IDs across
  browser instances stay isolated by browser-scoped keys and composite
  selection refs.
- Stable node keys (`b:`, `w:`, `g:` with `browser|window|group`, and `t:` with
  the tab selection ref) preserve selection across sorting, filtering, group
  metadata updates, membership events and snapshots where the node still
  exists. Filtering remembers a hidden selection and restores it when cleared
  unless the user explicitly moves/commits while filtered.
- Tabs referencing a group with no metadata are shown as an `Unknown group` with
  `metadata unavailable`; missing metadata is never filled with invented titles
  or colors. A membership-unsupported browser shows `group information
  unavailable` and `?` membership markers rather than pretending tabs are
  ungrouped.
- `NativeGroupsCache` mirrors the Domain Tree design: browsers/windows/groups,
  member indices and flattened nodes are cached lazily while the view is active;
  `Tab.group_id` remains the sole membership authority, and derived indices are
  never a second mutable member list.
- If the same raw group ID appears under the same browser instance in more than
  one group entry/window (observed with Zen default window-sync, BUG-056), every
  involved cache row is marked `ambiguous ID across windows`; rename, color,
  native collapse/expand, remove-group and add-to-target operations are blocked
  with an explicit status instead of guessing which window/group command should
  target. The real browser state is still displayed honestly.

### TUI expansion is separate from browser native collapsed state

- **Default policy and filter auto-reveal:** Browser, Window and native Group
  branches all start collapsed for the session (the manual expansion set is an
  empty keyed `expanded` set). Expanding a browser shows Window rows; expanding
  a Window shows its Group rows and ungrouped tabs; expanding a Group shows its
  member tabs. Active search/filter auto-reveals matching paths on rebuild
  without mutating the manual expansion set; clearing restores the prior manual
  state and stable selection. Collapsed/filtered descendants keep their
  mark/visual aggregate counts and hidden-selection reporting.
- `h`/Left, `l`/Right, arrow keys and `Enter` on browser/window/group rows only
  expand/collapse the **TUI tree**; `H`/`L` collapse/expand all TUI branches for
  the session. They never call a browser API, never change
  `NativeTabGroup.collapsed`, never dispatch tab/group operations, and preserve
  explicit marks/query. TUI expansion keys are stored separately in the Native
  Groups cache; they are session-only (no config/persistence yet).
- `z` sends `update_tab_group` for the selected group's browser-native
  `collapsed` state and remains non-optimistic: the UI waits for authoritative
  events/response confirmation and displays pending state (`pending: ...`) in
  the group row/meta until confirmed.
- `h` on a member tab moves to its parent group; `l` on an expanded group moves
  to its first child. `Enter` on a member tab activates the tab; `Enter` on a
  group/window/browser toggles only the TUI fold.

### Keyboard model

| Key | Behavior in Native Groups view |
| --- | --- |
| `j`/`k` or Down/Up | Move between visible hierarchy rows |
| `h`/Left, `l`/Right | TUI collapse/parent or TUI expand/first child (no browser call) |
| `H` / `L` | Collapse all / expand all TUI branches for the session (no browser call) |
| `Enter` | Toggle TUI fold on non-tab rows, or activate selected member tab |
| `gg` / `G`, Home / End | First/last visible hierarchy node |
| `PageUp` / `PageDown` | Move one viewport with overlap |
| `/` | Existing search/filter editor over the same search/sort caches; filters groups/tabs together; `Tab` enters search result action mode (`ACTIONS`) |
| `n` | Cycle sort mode for member/ungrouped tabs (manual/name A-Z/Z-A/recent/oldest/pinned/active; omits Flat-only domain/tree count) |
| `b` | Cycle the browser filter (all / each connected or known profile) |
| `Space` | Mark/unmark all descendant tabs for a Browser/Window/Group node (deduped; second pass unmarks only descendants) or toggle the selected member tab (`●` marked / blank unmarked) |
| `v` | Start/end visual selection over visible member/ungrouped tab nodes using the same `●` mark; repeat pass over a marked range unmarks it |
| `Ctrl+Tab` / `]` | Activate next older recently used tab across browser instances (`Ctrl+Shift+Tab` / `[` reverse; brackets fallback for legacy terminals) |
| `c` | Create a native group from selected/marked tabs (same browser/window required) |
| `a` | Open add-to-group picker for selected/marked tabs and an existing same-window group |
| `d` | Remove selected/marked tabs from their native groups (ungroup only; tabs stay open) |
| `R` | Rename selected group (metadata + title capability required) |
| `C` | Change selected group color (metadata + color capability required) |
| `z` | Toggle browser-native collapsed state via `update_tab_group` (collapse/expand flags required) |
| `X` | Remove group / ungroup all member tabs after explicit confirmation (never closes tabs) |
| `x` `p` `s` `m` `u` `U` | Existing close/pin/sleep-or-wake/move/undo/direct-browser-restore actions for effective selection, falling back to selected node tabs |
| `Esc` | Priority: active overlay → visual range → independent marks → search/filter query → return to Flat mode |
| `?` | Native Groups-specific help overlay |
| `q` | Quit |

Leaf rows use one marked/unmarked marker (`●` when marked, blank unmarked) for
both Space marks and visual ranges; parent rows show `●` when any descendant
is marked. Whole-window Space marking covers all grouped and ungrouped tabs in
the window; second-pass Space unmarks them. Marks and visual ranges retain
stable composite tab IDs across refresh/sort/filter, and parent toggles never
duplicate entries or remove unrelated marks. Existing
overlays (`move`, close confirmation) and global search/sort/selection behavior
continue to work; overlay keys are modal and never leak to the underlying tree. Escape follows the shared priority contract (modal/active
search editor, visual range, marks, query, view return), so clearing marks no
longer leaves Native Groups as a side effect. Search result action mode (`Tab`
while searching) reuses the same effective selection, x/p/s/m and group
actions without editing the query or activating tabs; successful completion
clears consumed selection/marks and returns to base mode with the filter
retained. No configurable keybinding system or generic command palette was
added in this milestone.

### Overlays and capability gating

- **Create group (`c`)** requires selected/marked tabs from one browser and one
  window. The dialog edits an optional title with a separate title input and
  cycles the optional color palette with `Tab`/Up/Down. When metadata update
  capabilities are unavailable, the dialog explicitly shows
  `metadata unavailable (membership-only create)` and disables title/color
  input; confirming creates an untitled/no-color group using membership-only
  `create_tab_group`.
- **Add to group (`a`)** lists native groups in the same browser/window and
  disables unsafe targets with a visible reason shown in the picker footer:
  ambiguous group ID across windows, missing metadata when the browser reports
  metadata support, selected tabs already in that group, or a pending operation
  on that group. Already-in-target tabs are filtered out before dispatch, and
  failed operations retain retryable selection.
- **Remove tabs (`d`)** ungroups selected/marked tabs; already-ungrouped tabs are
  skipped, successful member marks are consumed, and skipped tabs keep their
  marks. No tab is closed.
- **Scope and confirmations:** multi-tab close on a Native group, window or
  browser node shows explicit scope in the confirmation title (for example
  `Close 3 tabs in group [chr1] Work?`, `Close 4 tabs in WINDOW chr1:10?`, or
  `Close 6 tabs in browser [chr1] Chromium Alpha?`) and states that only those
  tabs close. Explicit marks/visual selection keeps the generic selected-tabs
  wording; cancellation preserves selection and the confirmation context is
  cleared on completion/disconnect/closure.
- **Move destinations:** the shared move picker (`m`) in Flat, Domain Tree,
  Native Groups and search Actions can add selected tabs to an existing
  same-browser/same-window native group or create `+ New Group`
  using the existing `add_tabs_to_group`/`create_tab_group` commands. Labels
  show `GROUP <title>` (or `GROUP [badge] <title>` in multi-browser sessions);
  mixed-window/cross-browser selections and ambiguous/pending/metadata-invalid
  group destinations are omitted. Window and new-window targets remain
  available where the selection and adapter support them. Native Groups also
  retains its full create/add/remove/rename/color/native-fold/remove-group
  workflows.
- **Whole-group move probe:** `tabGroups.move` was probed in
  `tests/integration/operation_capability_probe.py` (M20 Phase 3). Chromium and
  Firefox moved whole groups between windows preserving group ID/members/order
  and active/focus state; Zen returned an unexpected error and mirrored group/
  tab entries across windows (BUG-056). Whole-group `tabGroups.move` is **not
  exposed** in M20 because no protocol capability was added and Zen remains
  unsafe; it stays a capability-gated M21 candidate with ambiguity blocking.
- **Background wake:** `s` sends existing `set_discarded {discarded:false}` when
  every eligible selected tab is sleeping;
  both adapters use `tabs.reload(id)` without activation/focus and confirm via
  events. Bulk eligible discarded tabs now dispatch as one background batch
  with skipped awake/ineligible counts; Chromium discard ID replacement/alias
  handling is unchanged.
- **Rename (`R`)** and **color (`C`)** prefill the current title/color, show
  explicit capability/metadata/ambiguous/offline errors without opening an
  overlay or sending a command, and dispatch only when the browser supports the
  required metadata/field flags.
- **Remove group (`X`)** requires metadata/remove/membership capabilities and
  shows a confirmation stating that all member tabs are ungrouped and kept open
  (`This ungroups N member tabs and keeps them open. No tabs will be closed.`).
  Cancellation consumes nothing; confirmation sends `remove_tab_group`, never a
  close command.
- Failed/declined operations never optimistically mutate metadata or membership.
  External group removal closes an affected overlay with a warning; browser
  disconnect cancels the affected overlay and rejects subsequent actions cleanly;
  reconnect preserves last-known state and reconciles with the fresh snapshot.

### Empty, pending and offline states

Native Groups distinguishes honest states instead of showing a fabricated empty
hierarchy:

- no tabs (`No tabs exist`), browser disconnected (`Browser disconnected`),
  membership unsupported (`Group support unavailable`), no native groups with
  tabs present (`No native groups` / hierarchy still shown), no matches for the
  active filter/search (`No native groups or tabs match the current search`),
  and no visible rows for the current browser filter.
- Groups display visible/total counts, color/native collapsed/pending/offline
  metadata where known; metadata-unavailable groups show only their membership
  and `metadata unavailable`; ambiguous groups show their warning; membership
  unknown windows show `group membership unknown`.
- Hierarchy rendering is indentation-only (no continuous connector lines) with
  capped per-depth spaces wide/compact (Browser → Window → Group → Tab, plus
  depth-2 ungrouped tabs), browser badges at the boundary, bold/raised parent
  headers vs plain leaf rows, and ASCII `-`/`+` TUI fold markers distinct from
  the `▸` cursor. Leaf rows use
  one marked/unmarked marker (`●` for Space marks and visual range; blank when
  unmarked; parent rows show `●` when any descendant is marked). Help includes
  “Marks and legend” rows. Headers stay brief; the help view explains
  `G grouped · U ungrouped · ? unknown` and the TUI fold controls. These cues
  remain readable under `NO_COLOR`/monochrome terminals.
  Group/browser/window counts omit redundant `0 groups` when no groups exist;
  all parent counts share a right-aligned column from 60 columns. Narrower
  count columns show tab totals without group counts. Fixed parent marker slots
  keep labels stable when marking begins; collapsed parents retain their
  descendant marker. CJK/
  emoji/combining labels are measured by terminal cell width for responsive
  layout.
- Browser footer action hints are dynamically capability- and context-gated;
  unsupported actions are not advertised as enabled. `c`/`a`/`d` appear only
  when the selected tab row or an explicit mark/visual selection makes them
  actionable (`d` additionally requires a grouped selection/tab); browser,
  window and group rows do not advertise create/add/ungroup-tab actions that
  would be rejected (PI-04). Search `is:grouped`, `is:ungrouped`, `is:idle`
  and `group:<text>` operators apply to the Native Groups view through the same
  flat caches, with unknown metadata intentionally not matching `group:` and
  missing active state never matching `is:idle`.

### Testing and performance (Phase 4)

- Blood unit tests: `tests/unit/native_groups_view_tests.blood` cover hierarchy
  ordering, mixed grouped/ungrouped sections, unknown/orphan/ambiguous groups,
  duplicate raw IDs across browsers, metadata-unavailable membership-only
  flows, TUI vs native fold separation, pending display, stable selection
  through sorting/filtering/search/events/replacement, visual/mark removal
  skips, capability gating, external removal, disconnect/reconnect, empty states,
  narrow layout and overlay rendering/scrolling.
- Deterministic PTY smoke: `tests/integration/tui_native_groups_mock_pty_smoke.py`
  (the `3` view shortcut, all overlays/operations, TUI vs native fold, removal
  keeping tabs open, narrow terminal, clean terminal restore),
  `tests/integration/tui_native_groups_bridge_pty_smoke.py` (failed commands
  preserving retryable selection, permission-less membership-only bridge,
  multi-browser filter, offline/reconnect, larger hierarchy) and
  `tests/integration/tui_hierarchy_clarity_pty_smoke.py` (multi-browser long/
  duplicate IDs, indentation-only hierarchy, `-`/`+` and H/L folds, collapsed
  parent mark/visual counts, empty/single-child groups and responsive target
  sizes), `tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py`
  (Phase 2 default collapse/filter restore/boundary labels/roster/metrics),
  `tests/integration/tui_m20_phase3_operations_pty_smoke.py` (Phase 3 Native
  footer gating, group close scope, Flat group destinations) and
  `tests/unit/m20_phase3_operations_tests.blood` cover Phase 3 Native/footer/
  group-target consistency; `tests/integration/operation_capability_probe.py`
  records real wake/group-move results, and
  `tests/unit/hierarchy_clarity_tests.blood` and
  `tests/unit/m20_phase2_layout_hierarchy_tests.blood` cover Native hierarchy
  indentation/selection/fold/filter/default-collapse/ACTIONS invariants.
- Real browser PTY smoke:
  `tests/integration/tui_native_groups_chromium_pty_smoke.py` (full permission,
  permission-less membership-only, remove group keeping tabs open, real TUI
  reconnect, two-profile isolation) and
  `tests/integration/tui_native_groups_gecko_pty_smoke.py firefox|zen`
  (full/permission-less flows, native collapse, reconnect, removal keeping tabs
  open).
- Release benchmark: `tests/bench/native_groups_view_bench_tests.blood` measures
  mixed 1,000-tab/50-group, 5,000-tab/500-group and two-browser 5,000-tab/
  500-group shapes (cold build, cache rebuild, metadata-only incremental update,
  membership update, search/filter, navigation, fold and viewport render).
  Actual results are recorded in `docs/PERFORMANCE.md`; the M20 Phase 2
  comparison is in `docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md` §10.4.

### Known limitations

- Whole-group move via `tabGroups.move` is not exposed (probe-only in M20;
  Zen fails/mirrors unsafely, BUG-056); cross-window group add/move remains
  rejected by the adapter/core guards. TUI expansion state and selection are
  in-memory only; there is no persistence
  across process restarts. M20 Phase 2 changed the default to all branches
  collapsed with session-only manual/`H`/`L` state and filter auto-reveal;
  M21 config plans persist explicit collapse defaults (no config added yet).
- Native Groups TUI follows the existing non-optimistic operation model, so
  browser-event latency is visible as pending state rather than an optimistic
  local change.
- Zen default window-sync can still mirror the same raw group ID across windows;
  the TUI marks and blocks unsafe operations but cannot distinguish mirrored
  groups because protocol v1 group identity is browser-instance-scoped
  (BUG-056). Cross-instance move/reorder skip semantics remain BUG-057;
  group create/add separately reject cross-browser or cross-window selections
  as part of the same-window group-operation contract.
- No drag-and-drop, mouse group editing, configurable keybindings or generic
  command palette. Production terminal mouse capture is intentionally disabled
  for keyboard-first/native text selection; optional broad mouse interaction
  remains deferred to an explicit future decision.


## Post-M12 audit hardening

The reliability audit preserved the Phase 1–4 protocol and UI behavior while
closing duplicate/ambiguity and reconciliation gaps:

- Group metadata lookup/upsert/update/remove is exact-window scoped
  (`browser_id`, `window_id`, `group_id`). Duplicate metadata records across
  windows are preserved; a created duplicate appends rather than overwriting;
  a unique-record update records window moves; removal removes matching
  duplicate records.
- Same raw group ID appearing in multiple windows or duplicate metadata records
  is ambiguous. Core update/remove/add dispatch and Native Groups overlay
  actions reject ambiguous targets explicitly (`native_group_is_ambiguous`);
  add-picker targets are disabled with their reason.
- AddPicker, RemoveConfirm, Rename and Color confirmations revalidate target
  existence, metadata availability, ambiguity and pending work before
  dispatch. External group removal, snapshot group omission and disconnect
  close affected overlays with an explicit status/warning.
- Membership-only pending `AddGroupTabs` cannot be confirmed by a snapshot
  when metadata is unavailable; ambiguity blocks update/add confirmation and
  reconciliation. Snapshot group removals tombstone removed keys with a
  1024-entry bound; TUI expansion-key sets prune keys for removed groups.
- Native Groups `x/p/s/m` fall back from a selected group/window/browser node
  to that node's authoritative member tabs when no leaf tab is selected.
- Mock group close/remove-tab paths clean empty group metadata and emit
  `tab_group_removed` when metadata is enabled; restore clears orphan group
  IDs; active promotion uses physical tab index; default-style same-value
  `UpdateTabGroup` suppresses no-op metadata events.

The Zen workspace-sync duplicate-ID limitation remains open (BUG-056); the
above checks make ambiguity safe but do not fabricate logical tab/group IDs.
The resource-lifecycle limits BUG-063/BUG-064 recorded at the end of the
post-M12 audit were resolved by Milestone 13 (browser disconnect grace/retirement
and hard bridge connection/queue bounds); cross-instance move/reorder skip
semantics remain BUG-057.
