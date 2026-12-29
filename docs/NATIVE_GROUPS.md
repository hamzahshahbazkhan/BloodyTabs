# Native Browser Tab Groups — Core and Mock (Milestone 12 Phase 2)

This document records the browser-neutral core native-group implementation
completed in Phase 2. Real browser API execution and the Native Groups TUI are
deferred to later phases.

## Scope implemented

- Browser-instance-scoped native group state and composite identity.
- Snapshot and event reconciliation.
- Membership-derived row/search caches.
- Pending operations for all five v1 group commands.
- Capability-gated dispatch and authoritative confirmation.
- Deterministic `MockTransport` group simulation.
- `is:grouped`, `is:ungrouped`, and `group:<text>` search filters.
- Unit, mock, and benchmark coverage.

Adapters still report all native group capability flags as `false`; real
`tabGroups` manifest permissions/calls and browser capability detection belong
to Phase 3. The Native Groups TUI belongs to Phase 4.

## State and identity

`AppState` stores `NativeTabGroup` metadata records plus a composite key index
keyed by `(browser_id, group_id)`. Raw group IDs are never treated as globally
unique; duplicate raw IDs across Chromium profiles or Chromium/Firefox/Zen
instances stay isolated.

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

## Snapshot reconciliation

`tab_snapshot` applies tabs and group metadata to the owning browser instance:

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

## Event reconciliation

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

## Pending group operations

All five v1 commands are integrated with the existing asynchronous pending
request/tracker lifecycle:

- `create_tab_group`
- `update_tab_group`
- `remove_tab_group`
- `add_tabs_to_group`
- `remove_tabs_from_group`

Commands are non-optimistic: responses do not mutate authoritative group state
and success waits for response plus authoritative state confirmation.

- **Create:** correlates with `command_response.tab_group_id`. Events before
  response store metadata/membership but cannot confirm until the response
  supplies the expected group ID. Response before event waits for all requested
  tabs to be in the group and, when metadata is supported/requested, for the
  metadata and requested fields to match. Unrelated group creation cannot
  confirm; a response lacking the ID times out without false success.
- **Update:** confirms every requested field reached its final value while
  preserving unrelated fields. Intermediate Gecko updates do not confirm until
  all requested fields match.
- **Add/Remove tabs:** confirm exact requested tab IDs. Tab closure during a
  pending membership operation fails promptly and preserves retryable selection
  state. Mixed cross-browser or cross-window operations are rejected explicitly
  instead of moving tabs or mutating another instance.
- **Remove group:** ungroups members while keeping tabs open. Confirmation
  requires the group record gone and live members ungrouped; if all captured
  members were closed it fails rather than claiming success. Partial member
  closure reports warning status with the closed count.
- Timeouts complete pending operations and clean tracker/outbound state.
  Disconnect fails only the owning instance's pending work. Stale responses and
  events are ignored; external removal fails pending group mutations promptly.

### Capabilities and prerequisite gating

Each operation checks the specific Phase 1 flags for its browser instance:

- create requires `tab_group_create` + membership reporting; optional metadata
  fields also require `tab_group_metadata` and the corresponding title/color or
  collapse/expand flag.
- update requires metadata plus the field-specific title/color/collapse/expand
  flag; `collapsed: true` uses the collapse flag and `collapsed: false` uses the
  independent expand flag.
- remove group requires remove + metadata + membership.
- add tabs requires add-tabs + membership; remove tabs requires remove-tabs +
  membership.
- Missing requirements are rejected explicitly with no outbound command.
- Selection IDs are consumed only on successful tab-membership operations and
  retained on failure/skip.

## Mock behavior

`MockTransport` now stores deterministic group records and tab membership:

- Supports all five commands, failure injection (`fail_group_ids`,
  `fail_commands`, `fail_tab_ids`), stale group/tab errors with `group_id`/
  `tab_id`, unsupported capabilities, and external emitters for created/updated/
  removed groups and membership changes.
- Snapshots include `groups: Some(...)` when metadata capability is reported and
  `groups: None` when metadata is unavailable. Membership is masked to unknown
  (`group_id: None`) when membership reporting capability is false.
- Cross-window group creation/addition is rejected and never moves tabs.
- Default ordering (Chromium-style) emits membership updates before group
  creation; `gecko_group_events: true` emits creation before membership and
  multiple intermediate metadata updates for multi-field updates, with no event
  for a same-value Gecko update.
- Group removal/ungroup emits membership changes and `tab_group_removed`,
  keeping tabs open and removing groups that lose their last member.
- Disconnect clears queued delayed events (including group events); reconnect
  snapshots carry current groups.

## Search and filtering

Added without changing existing operators or scoring:

- `is:grouped` matches only authoritative grouped tabs.
- `is:ungrouped` matches only authoritative ungrouped tabs.
- Unknown membership matches neither filter.
- `group:<text>` matches available native group metadata (title substring,
  `untitled` for a known empty title, and canonical color label); orphan or
  metadata-unavailable groups do not match.
- Group filters are AND terms alongside existing text/domain/window/status
  filters and preserve existing fuzzy scoring/sort behavior.
- Row caches hold membership and lowercase group search text. Only relevant
  membership/metadata changes trigger visible rebuilds for active group queries;
  unrelated metadata events update only affected row/header caches.

## Browser-specific behavior still awaiting Phase 3

The real browser API compatibility matrix from Phase 0 remains the Phase 3
implementation contract: Chromium/Firefox/Zen permission `tabGroups`, runtime
capability detection, group snapshots/events/commands, Gecko intermediate update
and event ordering, cross-window rejection policy, and Zen window-sync/workspace
caveats. No real browser group integration is claimed in Phase 2.
