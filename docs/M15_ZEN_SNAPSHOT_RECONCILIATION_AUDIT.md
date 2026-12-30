# M15 — Zen Snapshot and State-Reconciliation Correctness Audit

**Milestone:** M15 correctness audit and fixes
**Status:** Complete — confirmed defects fixed; BUG-065 API limitation remains open
**Baseline:** M13 `6ecd20b7f82b121532e068a0756ec0ad18b3c13c`; M14 `94ab2ca7b8f1a315385b37e2ade1fd83b0e8c3f7` / `86f021b2c599a6d51344bb4e7f4ce6fc975f229e`
**Date:** 2026-12-30
**Repository:** `/home/friday/Projects/BloodyTabs`

Evidence labels used in this report:

- **[Verified experimentally]** — observed on an installed browser with isolated temporary profiles/extensions.
- **[Observed version-specific]** — observed on the recorded build; behavior may vary in other builds.
- **[Inferred from current implementation]** — consequence of reading tested BloodyTabs code/tests.
- **[Unverified / requires further research]** — not established by this audit.

All browser experiments used temporary profiles, temporary `HOME` directories, temporary extension installs, and local test pages under `/tmp/opencode/m15`; no personal profile or repository test asset was modified for an experiment. No production code, adapter, protocol, dependency, or unrelated lifecycle code was changed except the narrow Gecko adapter fixes described below.

## 1. Executive summary

**An actual production correctness defect was found and fixed.** Zen Browser 1.28b implements `browser.tabs.query({})` as an active-workspace-only enumeration. The shared Firefox/Zen adapter mapped that result directly to protocol `tab_snapshot`, which is defined as a complete replacement for its owning browser instance. On reconnect or a correlated `request_snapshot`, BloodyTabs therefore deleted previously known tabs belonging to inactive workspaces, pruning selection/marks/visual state and failing pending operations; native group metadata could remain orphaned without the tab membership that was dropped. This was reproduced and fixed in the adapter without inventing workspace identity or relying on undocumented Zen APIs (BUG-066).

Four production defects in total were confirmed and fixed:

1. **BUG-066:** Zen active-workspace-only query results were sent as complete replacement snapshots, removing known inactive-workspace tabs and their derived state on reconnect/request snapshot.
2. **BUG-067:** Gecko `browser_id` was stored in `storage.local` and persisted across browser restarts, while WebExtension tab IDs are browser-session-scoped and recycle small integers. A quick browser restart within the core disconnect grace period could remap old selection/marks/visual state onto different restored tabs. The adapter now uses a browser-session-scoped token in `storage.session`, matching Chromium.
3. **BUG-068:** Several commands on known inactive-workspace Zen tabs/groups could succeed while moving tabs across workspace boundaries or hiding them from their original workspace (pin, move, move to new window, add active tab to inactive group), and inactive create-group returned the misleading `stale_tab_id`. These mutations are now rejected with `command_failed`; safe inactive operations remain supported.
4. **BUG-069:** `remove_tab_group` on an inactive-workspace group returned `ok:true` without removing the group because member discovery used active-workspace-only `tabs.query({})`. Member discovery now uses verified tracked tabs, so inactive groups can be ungrouped safely; if metadata exists with no accessible members the adapter fails honestly instead of returning false success.

**Protocol v1 was not changed.** The fix stays within the existing `tab_snapshot` full-replacement contract by making the Zen adapter construct a snapshot that includes all live tabs it has actually observed during the current browser session: active-query tabs plus previously tracked IDs verified via the supported `tabs.get` API. Tabs that no longer resolve are dropped. A browser restart clears `storage.session`, rotates `browser_id`, and cannot resurrect stale IDs (BUG-067). The API limitation described by BUG-065 remains open because the adapter still cannot enumerate tabs in inactive workspaces that it has never observed, and there is no public workspace identity.

BUG-056 (Zen default window-sync ambiguity) and BUG-057 (cross-instance move/reorder limitation) were preserved unchanged. No workspace ID field, heuristic deduplication, internal Zen API dependency, or generic partial-snapshot protocol system was added.

## 2. Exact Zen version and environment

- **Zen Browser:** `1.28b` (`runtime.getBrowserInfo()` returns `name:"Firefox"`, `version:"162.0.2"`, `buildID:"20261222114315"`, `zen:{version:"1.28b"}`).
- **Engine:** Gecko `162.0.2`.
- **Installed source identity (read-only inspection):** `/opt/zen-browser-bin/browser/omni.ja`, source stamp `a9d7fd3da01c948c83b6d81608f12fdcc5198a72`.
- **Firefox comparison version:** Mozilla Firefox `162.0.2` (Linux x86-64), also exercised by existing Gecko integration smokes.
- **Chromium reference from M14:** `159.0.8154.112`; unchanged adapter path and snapshot semantics were not modified.
- **Host/platform:** Linux headless (`MOZ_HEADLESS=1`), Python standard-library Marionette harness, real `bloodytabs-host`, temporary `HOME`/profile directories, temporary unpacked extension install (`Addon:Install`), and `zen.window-sync.enabled=true` default runtime preference (except where noted). Test pages were local HTTP/data pages.
- **Isolation:** every experiment used fresh temporary profiles and temporary native-messaging manifests; no everyday browser profile or personal data was touched.

## 3. Current adapter data flow

### 3.1 Audited baseline (before M15 fixes)

**[Inferred from current implementation + verified experimentally]**

The shared `adapters/firefox/background.js` path used for both Firefox and Zen did the following:

1. **Connection and snapshot triggers.** `connectNative()` opens a native-messaging port, sends `browser_connected`, and registers listeners. `handleNativeMessage` sends a snapshot on `client_hello` and on correlated `request_snapshot`. The native host caches `browser_connected`/capabilities and the TUI sends `client_hello` when a host connection is accepted, which triggers a fresh snapshot on TUI/native-host reconnect.
2. **Snapshot generation (`sendSnapshot`).** Called `browser.tabs.query({})`, mapped each valid returned tab with `toProtocolTab`, optionally called `browser.tabGroups.query({})`, and posted one `{ type: "tab_snapshot", tabs, groups }` envelope with no completeness/scope marker.
3. **Core reconciliation (`core/events.blood`).** `apply_envelope_from` treats `TabSnapshot` as authoritative replacement for that browser instance: targeted snapshots replace only that browser's tabs; ownership mismatches are rejected; replacement inference runs; `confirm_new_window_snapshot`, `reconcile_snapshot_pending`, selection/marks/confirm cleanup and visible cache rebuild run. Omitted previously known tabs were therefore interpreted as genuinely gone.
4. **Events.** Registered listeners forwarded `tab_created` (`onCreated`), `tab_updated`/`tab_pinned`/`tab_discarded` (`onUpdated`), `tab_closed` (`onRemoved`), `tab_activated` (`onActivated`), `tab_replaced` (`onReplaced`), `tab_moved` (`onMoved`/`onAttached`), `window_focused`, and native group create/update/remove. There was no tab tracking set or snapshot union.
5. **Reconnect/resnapshot.** A new native host/TUI bridge connection generated `client_hello`; the adapter sent the active-workspace-only query result as a full `tab_snapshot`. On the baseline code this replaced previously known tabs from other workspaces. A browser restart also reused the same `storage.local` token, causing recycled raw IDs to match old cached state on fast reconnect.

### 3.2 Actual Zen behaviors determined in M15

**[Verified experimentally on Zen 1.28b unless marked]**

- `browser.tabs.query({})` returns only tabs in the currently active workspace.
- `browser.tabs.query({ windowId })` also returns only active-workspace tabs within that window.
- `browser.tabs.get(id)` succeeds for a known tab ID even when that tab belongs to an inactive workspace, returning a normal tab object (id/window/index/title/url/pinned/discarded/groupId/etc.).
- `browser.tabGroups.query({})` returned group metadata for groups in both workspaces in single-window tests, including groups whose member tabs were omitted from `tabs.query`.
- Ordinary workspace switching emits **no** `onCreated`, `onRemoved`, `onMoved`, `onDetached`, or `onAttached` events for existing tabs. When each workspace has a selected tab, switching emitted `onActivated` with the newly active tab ID and `previousTabId`.
- Existing tab IDs remained stable across workspace switches and across a controlled same-profile browser restart they were reassigned (old IDs 1–4 became a new mapping using IDs 1–4 again). Workspace UUIDs and a raw native group ID persisted across the controlled restart.
- Moving a tab between workspaces through Zen's internal chrome operation emitted no extension events; the tab silently stopped appearing in the active-workspace query while remaining alive and retrievable by ID.
- Genuine closes of active **and** inactive tabs emitted `onRemoved` with the correct tab ID (`isWindowClosing:false` for tab closes); closing a window emitted `onRemoved` with `isWindowClosing:true` for its tab set.
- Pinning/moving an inactive tab or grouping across workspaces changed active/query placement or workspace attributes in unsafe ways (details in §8 and BUG-068).
- No WebExtension workspace/space API or tab/group workspace field exists in 1.28b; `runtime.getBrowserInfo().zen` is the only Zen-specific extension surface. Internal `gZenWorkspaces`/`zen-workspace-id`/`ZenWindowSync` state is unstable chrome internals and is not used by production code.

### 3.3 Implemented after-audit adapter data flow

- The browser identity token is stored in `browser.storage.session` (browser-session scoped; new on restart, stable across native-host/background reload in the same session).
- For Zen only, observed tab IDs are tracked in memory and persisted in `browser.storage.session` (`trackedTabIds`), updated from snapshot query results and tab events (`onCreated`, `onUpdated`, `onRemoved`, `onActivated`, `onReplaced`, `onMoved`, `onAttached`).
- `sendSnapshot` maps active query tabs, adds their IDs to tracking, then for tracked IDs absent from the active query calls `tabs.get(id)`: live tabs are included as normal protocol tabs; IDs that reject are removed from tracking and omitted. Explicit `onRemoved` untracks immediately. `groups` continue to come from `tabGroups.query({})`.
- Firefox snapshots still use only its complete query result; Chromium adapter is untouched.
- Safe operation guards for Zen use `tabs.query({ windowId })` + `tabs.get` to reject unsafe inactive mutations with `command_failed`; group removal uses the tracked verified members to ungroup inactive groups and fails honestly if metadata exists with no accessible members.

## 4. Experimental methods

- Built a temporary probe extension (installed through Marionette into isolated Zen profiles) that used a native-messaging bridge to a Python control socket. It exposed commands for `tabs.query`, `tabs.get`, `windows.getAll`, `tabGroups.query`, `tabs.update`, `tabs.discard`, `tabs.move`, `tabs.remove`, `tabs.create`, `tabs.group`, `tabs.ungroup`, `tabGroups.update`, and captured all tab/group/window event callbacks with timestamps/order. It also reported `runtime.getBrowserInfo()` and extension namespace keys.
- Used a second harness with the **real repository adapter** (`adapters/firefox/background.js`), real `bloodytabs-host`, and a fake TUI Unix socket to capture actual protocol frames (`browser_connected`, `tab_snapshot`, events, command responses) and correlate `request_snapshot` results. Added these harnesses as reproducible repo tests after the audit (`tests/integration/zen_adapter_mock_smoke.py`, `tests/integration/zen_workspace_smoke.py`).
- Workspaces were created/switched in experiments via Zen chrome-context test setup (`gZenWorkspaces.createAndSaveWorkspace`/`changeWorkspaceWithID`) because no extension API exists; this was test setup only and is never used by production code. Tabs were created both via the probe extension and via `gBrowser.addTab` with system principal, and closed via extension `tabs.remove` and internal `gBrowser.removeTab`.
- Restart test: same temp profile, graceful `Marionette:Quit`, then relaunch with `browser.startup.page=3`, `browser.sessionstore.restore_on_demand=false`, `browser.sessionstore.resume_from_crash=true`; re-installed the temporary extension after restart (permanent-extension startup behavior is discussed as a limitation where relevant).
- All raw results were stored under `/tmp/opencode/m15` (not committed); report facts below are from those recordings and the committed repo tests.

## 5. Workspace switching observations

**[Verified experimentally; repeated cycles stable on Zen 1.28b]**

- With WS2 active and two tabs (ids 1,2) and WS1 inactive with two tabs (ids 3,4), repeated `changeWorkspaceWithID` cycles 6+ times showed:
  - IDs stayed stable for each underlying tab across switches.
  - `tabs.query({})` returned only the active workspace tab set after every switch.
  - Switching back reintroduced the same tab IDs/URLs/titles.
  - No `onCreated`/`onRemoved`/`onMoved`/`onDetached`/`onAttached` events were emitted.
  - When each workspace had a selected active tab, each switch emitted `onActivated` for the destination tab with `previousTabId`; repeated cycles consistently produced one `onActivated` per switch.
- Before the fix, `sendSnapshot` after a switch returned only active-workspace tabs. Since switching itself did not trigger a snapshot, the visible failure occurred on reconnect/request snapshot, where previously known inactive tabs disappeared from BloodyTabs state.
- Moving a tab between workspaces via internal `moveTabToWorkspace` while another workspace was active emitted **no** extension events; the tab disappeared from the active query but remained alive and `tabs.get`-able. The fixed adapter retains its known ID and includes it in later snapshots; without workspace identity the UI still cannot label its workspace.
- Closing a tab in an inactive workspace via chrome `gBrowser.removeTab` emitted `onRemoved` (tab ID, window ID, `isWindowClosing:false`) even though it was not in the active query.
- Closing a window containing tabs from multiple workspaces emitted `onRemoved` with `isWindowClosing:true` for the tabs in that window; with default window sync, counterpart/mirror observations from M14/BUG-056 remain relevant and are unchanged.

## 6. Snapshot completeness findings

**[Verified experimentally + core implementation audit]**

1. **Initial snapshot:** active workspace only. If the active workspace has no visible tabs, `tabs.query({})` can be empty even while inactive workspaces contain tabs.
2. **After switching workspace:** query/snapshot set changes to the newly active workspace; same IDs reappear when switching back. No snapshot/events fire merely because the user switched workspaces.
3. **Inactive-workspace tabs and known IDs:** a tab ID obtained while its workspace was active remains resolvable with `tabs.get(id)` after switching away; `tabs.update(active:true)` on it switched the active workspace and emitted `onActivated`.
4. **Closing inactive tabs:** explicit `onRemoved` is reliable in tested Zen 1.28b; external close and extension close both emitted it.
5. **Restart:** same profile workspace UUIDs persisted; tabs were restored by session restore with **new/recycled raw WebExtension tab IDs** (observed old ids `[1,2,3,4]` mapped onto new ids `[1,2,3,4]` for different tabs); a raw native group ID persisted across restart; no events were emitted merely by startup/restore or workspace switching after the temporary extension was installed post-startup.
6. **Core meaning of a snapshot:** `tab_snapshot` has no completeness marker and is full replacement. Therefore, before the fix, an active-workspace-only snapshot was unambiguously interpreted as deleting every omitted previously known tab. Core reconciliation is not at fault for that interpretation; the adapter was sending incomplete state as complete replacement.
7. **Why no generic partial-snapshot protocol was added:** a JSON schema review showed the existing protocol cannot distinguish a partial enumeration (the M15 baseline had no field), but experiments also established a safe adapter-side construction using supported APIs: active query + `tabs.get` verification of previously observed IDs + `storage.session` tracking (cleared on restart). This yields a complete replacement snapshot over all browser-session tabs the adapter can know, preserves the core/snapshot contract for all browsers, avoids stale ghosts (failed `tabs.get` removes IDs), and avoids needing a second semantics layer. Tabs never observed in the active workspace remain unenumerable — an API limitation (BUG-065), not a reconciliation bug. If Zen later exposes partial enumeration or workspace listing, a protocol enumeration-scope field can be evaluated separately.

## 7. Event ordering and reliability

**[Verified experimentally on Zen 1.28b; repeated observations]**

- **Workspace switch with selected tabs:** consistent single `onActivated` for destination selected tab (with `previousTabId`); no other tab events. Switches without selected tabs (e.g. only inactive-created tabs in test setup) emitted zero events.
- **Tab creation in active workspace:** `onCreated` arrived before several `onUpdated` lifecycle events (`status:loading`, `url`, `title`, `status:complete`). The adapter forwards both during load; IDs were stable.
- **Inactive tab mutation:** `tabs.update({url})`, pin, discard, group, and close emitted normal `onUpdated`/`onRemoved`/group events with the inactive tab's ID; events are not suppressed merely because the tab is outside the active query.
- **Internal workspace move:** no extension events observed; state changed only through query enumeration.
- **Restart:** after restart with session restore, no events were observed for restored tabs when the extension was installed afterward. Query enumerated active workspace tabs only; switching workspaces enumerated the other workspace's tabs without events. In production, the adapter's tracked-session approach avoids treating unseen inactive tabs as deleted until discovered; permanently installed extension startup ordering is noted as a limitation area for future verification (§14).
- **Window close:** `onRemoved` with `isWindowClosing:true` for tabs in that window; with default sync, mirrored tabs across windows can produce additional events per BUG-056.
- **Reliability:** repeated 6-cycle switching and 4-cycle active-tab switching produced consistent event sets/ordering in these runs. Timing/metadata propagation across window sync was not exhaustively soaked and remains version-specific/partial as documented for BUG-056.

## 8. Inactive tab access findings

**[Verified experimentally on Zen 1.28b; safe operations vs unsafe operations]**

| Operation on known inactive-workspace tab | Observed adapter/browser result before fix | M15 handling |
| --- | --- | --- |
| `tabs.get(id)` | Succeeds; returns full tab object (not visible in active query) | Used for snapshot verification and operation resolution |
| Activate (`tabs.update {active:true}` / `activate_tab`) | Succeeds, switches active workspace, emits `onActivated`; safe | Allowed (expected way to reach inactive tab) |
| Close (`tabs.remove` / `close_tab`) | Succeeds; emits `onRemoved`; tab removed | Allowed; tracking untracks |
| Discard/wake (`tabs.discard` / `set_discarded`) | Discard succeeded and emitted `onUpdated discarded:true`; wake path uses activation/reload semantics | Allowed (safe in tests; activation may switch workspace when waking) |
| URL/title update via API | Succeeds and emits `onUpdated`; tab stays in its workspace query | Adapter has no URL-update command; event tracking handles it |
| Pin/unpin (`set_pinned`) | Succeeds but pinned hidden tab appeared in active-workspace query and disappeared from its own workspace query | Rejected `command_failed` when tab is not in active workspace of its window (BUG-068) |
| Move within window / move to window (`move_tab`) | Succeeds but pulled hidden tab into active workspace query/surface; persisted state inconsistent | Rejected `command_failed` (BUG-068) |
| Move to new window (`move_tab_to_new_window`) | Succeeded; internal workspace attribute changed to active workspace; tab lost from original workspace | Rejected `command_failed` (BUG-068) |
| Create native group (`create_tab_group`) | Failed as `stale_tab_id` ("tab no longer exists") though tab existed because window revalidation queried active workspace only | Rejected `command_failed` with accurate "outside active Zen workspace" message (BUG-068) |
| Add active tab to inactive group (`add_tabs_to_group`) | Returned `ok:true`; moved/hid active tab under inactive group, creating cross-workspace group state | Rejected `command_failed` if targets or group members outside active workspace / group has no active members (BUG-068) |
| Update group metadata (`update_tab_group`) | Succeeds for inactive group; `tabGroups.get/update` works; metadata visible via `tabGroups.query` | Allowed (safe) |
| Ungroup member tab (`remove_tabs_from_group`) | Succeeds for inactive tab; removes membership without moving tab/workspace (verified tab remained in original workspace) | Allowed (safe) |
| Remove entire group (`remove_tab_group`) | Returned `ok:true` no-op for inactive group because member query was active-only | Fixed using verified tracked members; ungroups inactive members; fails honestly if no accessible members (BUG-069) |

- Truly missing tab IDs (`tabs.get` rejects with `Invalid tab ID`) produce adapter `stale_tab_id`; existing core pending-failure behavior removes pending operation, reports error, and preserves unrelated selection/marks. A core regression test covers failed inactive operation preserving selection/marks for retry.
- Colliding raw numeric IDs across browser instances remain protected by browser-scoped IDs and adapter prefix validation (`parseLocalId`); experiments did not send another instance's raw IDs to a mismatched browser.

## 9. Native group findings

**[Verified experimentally on Zen 1.28b + adapter/core audit]**

- Groups created in WS1 and WS2 in one window had distinct raw numeric IDs; `tabGroups.query({})` returned metadata for groups in both workspaces, even while the active workspace query exposed only one workspace's tabs. Group IDs and metadata persisted across a controlled restart (one raw group id observed preserved).
- Tab `groupId` membership was preserved in `tabs.get` for inactive tabs and was included in the fixed snapshot union. Before the fix, a snapshot after switching workspace dropped the inactive tab records while `tabGroups.query` still provided group metadata, leaving core metadata with missing member tabs/membership.
- Workspace switches did not remove inactive group metadata from `tabGroups.query` in these single-window tests; BUG-056 window-sync duplicate/mirror behavior remains unchanged.
- As documented in §8, inactive group update and per-tab ungroup work safely; add-to-inactive/cross-workspace group and create-group-on-inactive were unsafe/misclassified and are now guarded. Inactive group removal previously false-succeeded; now uses verified tracked members and removes the group while keeping tabs open in their workspace.
- Native group metadata removal lag after real ungroup remains handled by waiting/retrying and by authoritative events/snapshots; adapter does not invent `tab_group_removed`. Group tombstones/ambiguity hardening from BUG-060 remains intact; no tombstone/ambiguity logic was weakened.

## 10. Core reconciliation audit

Audited `core/events.blood`, `core/operations.blood`, `core/native_groups.blood`, `core/lifecycle.blood`, `core/state.blood`, `core/selection.blood`, `core/move.blood`, and relevant tests/docs.

- **`apply_snapshot` / `TabSnapshot` path:** targeted snapshots validate owner, reject wrong-owner records, replace only owner's tabs, preserve unchanged snapshots without cache churn, handle group metadata replacement/tombstones/overlay clear, infer discarded-tab replacements, call new-window/pending reconciliation, clear deferred events for owner, prune marked/confirm IDs, refresh rows/visible/move targets. Omitting an existing tab from a snapshot is intentionally authoritative deletion; no incomplete-snapshot representation existed. Fixing the Zen adapter so snapshots include verified known tabs preserves this contract and existing Chromium/Firefox behavior.
- **Tab indexes/removal/replacement:** owner-scoped lookup/index maps preserve duplicate raw IDs; `TabCreated`/`TabMoved` shift peers; `TabClosed` updates selection/marks/visual/pending and deferred closures; `TabReplaced` remaps aliases/references within owner. No core change was required for snapshot union; new unit tests confirm state retention and explicit-close cleanup.
- **Group metadata/tombstones:** exact `(browser_id, window_id, group_id)` records, duplicate-window ambiguity rejection, group removal tombstones and pending-group failure remain intact. Snapshot group list is authoritative when present; Zen returns all workspace group metadata in tested cases. Fixed adapter keeps group memberships on active and verified known inactive tabs.
- **Selection/marks/visual/filter state:** pruned against actual tabs after snapshots/closures; failing pending commands preserve selection/marks (new test). Old browser-instance state from a restarted browser is retired via new-ID replacement/grace, clearing stale references instead of remapping recycled raw IDs to different tabs (BUG-067).
- **Pending operations/timeouts:** each pending operation has one owning browser; confirmation requires response plus authoritative event/snapshot where applicable; command failure/timeout fails safely. Inactive-tab unsafe commands now return `command_failed`, so pending fails honestly instead of confirming a false success; inactive group removal now produces authoritative removal/ungroup rather than timing out after false adapter success.
- **Lifecycle/reconnect/retirement:** disconnect grace preserves cached tabs/groups; same-session reconnect reuses cached state until fresh complete snapshot; disconnected retirement removes owner tabs/groups/pending/overlays/marks/filter references; session-scoped Gecko `browser_id` aligns restart with this design. BUG-056 mirror ambiguity and BUG-057 move skip semantics untouched.
- **Group operations/pending confirmations:** no core changes; adapter error classification now accurate (`command_failed`, not `stale_tab_id`) for inactive-workspace create/add/pin/move; group remove success only after actual ungroup/authoritative events.
- **Core defect verdict:** no separate core reconciliation bug was confirmed once adapter snapshot completeness and browser-session identity were corrected; no generic partial-snapshot system was introduced. Core tests were added for the observed snapshot/restart/failure interactions.

## 11. Confirmed defects

1. **BUG-066 — Zen active-workspace-only snapshots treated as authoritative full replacement (P1, fixed).**
   - Reproduction on Zen 1.28b: two workspaces with tabs; trigger `client_hello`/`request_snapshot` after switching workspace/reconnect; adapter sends only active workspace tabs; core removes previously known inactive tabs, prunes selection/marks and pending work, loses tab group membership while group metadata may remain. Confirmed with real adapter harness and real Zen probe.
2. **BUG-067 — Gecko `browser_id` persisted across restart while tab IDs recycled (P1, fixed).**
   - Reproduction: same temporary profile, create tabs/workspace, mark/select tab, quit/restart with session restore within grace; pre-fix same `browser_id` and reused raw tab IDs could make old selection/marks/visual refer to different new tabs. Verified restart tab ID remapping experimentally on Zen 1.28b; shared code also affected Firefox 162 behavior/paths.
3. **BUG-068 — Zen inactive-workspace tab/group mutations cross workspace boundaries or misreport errors (P1, fixed).**
   - Reproduction: create WS2 tab/group, switch WS1, invoke pin/move/move-to-new-window/inactive create-group/add-active-to-inactive-group with known scoped IDs; pre-fix pin/move leaked tab into active query, move-to-new-window rewrote workspace attribution, add-to-inactive hid active tab/crossed groups, create-group returned stale_tab_id despite existing tab. Verified real Zen adapter/probe.
4. **BUG-069 — `remove_tab_group` on inactive Zen group returned false success (P2, fixed).**
   - Reproduction: create WS2 group, switch WS1, send `remove_tab_group`; pre-fix adapter returned ok:true but group/membership unchanged because member discovery used active-only query. Verified real Zen adapter.

No additional defect was found in Chromium behavior during this audit; Chromium adapter and protocol were unchanged. M14 cross-instance/workspace limitations BUG-056/BUG-057/BUG-065 remain as previously classified except BUG-065 mitigation updated below.

## 12. Fixes implemented

All production changes are narrow and confined to `adapters/firefox/background.js`:

1. **Browser-session identity (BUG-067):** `getBrowserId` now reads/writes `browser.storage.session` `browserInstanceToken`; falls back to a generated token in memory if session storage is unavailable. The old `storage.local` token is not read. Same-session native-host/background reloads retain the ID; browser restart generates a new one.
2. **Zen tracked-tab snapshot union (BUG-066):** added `storage.session` `trackedTabIds` helpers (serialized persistence), updated from `sendSnapshot` query results and tab event listeners (`onCreated`, `onUpdated`, `onRemoved`, `onActivated`, `onReplaced`, `onMoved`, `onAttached`). In `sendSnapshot`, for `browser_family === "zen"`, include query tabs + verified `tabs.get` results for tracked IDs absent from query; drop rejecting IDs from the set; persist changes; preserve existing group snapshot logic. Firefox/Chromium snapshot paths unchanged.
3. **Inactive-workspace operation guards (BUG-068):** added `activeTabIdsForWindow` and `rejectZenTabOutsideActiveWorkspace`; guarded `set_pinned`, `move_tab`, `move_tab_to_new_window`; `revalidateTabsInWindow` distinguishes an existing hidden Zen tab (`command_failed` with active-workspace guidance) from genuinely missing `stale_tab_id`; `handleAddTabsToGroup` verifies target tabs and existing group members are in the active workspace and rejects empty/inactive groups; `handleCreateTabGroup` uses corrected revalidation.
4. **Inactive group removal (BUG-069):** `collectGroupMemberTabs` augments active query with verified tracked tabs via `tabs.get` for Zen; `handleRemoveTabGroup` now ungroups those verified hidden members. When no members are found before any ungroup attempt, Zen group metadata is checked: if it still exists, the adapter returns `command_failed` instead of false success; the existing post-ungroup lag acknowledgement remains.
5. **Documentation updates:** `BUGS.md` (BUG-065 clarification + BUG-066..069), `docs/ZEN.md`, `docs/FIREFOX.md`, `docs/PROTOCOL.md`, `docs/ARCHITECTURE.md`, `tests/integration/README.md`, and this report.

No production code outside the adapter was changed. Protocol v1 unchanged; no workspace ID or completeness field added.

## 13. Tests and evidence

### Added deterministic tests

- `tests/integration/zen_adapter_mock_smoke.py` + `.js`: Node VM mock of `adapters/firefox/background.js` with fake WebExtension APIs. Covers Zen snapshot union after workspace switch, tracked persistence across background reload (same browser session/browser_id), offline close verification removing IDs, explicit removal untracking, new browser session generating new browser_id and not carrying old tracking, inactive guard failures (`command_failed`, no unsafe `tabs.group` call), inactive group removal ungrouping tracked hidden members, and active close behavior.
- `tests/unit/zen_workspace_tests.blood`: three deterministic Blood tests covering (a) full Zen snapshot union retaining inactive workspace tab, selection/marks/visual/pending/group membership and explicit close cleanup, (b) new browser-session ID with recycled raw tab IDs not remapping marks/selection/visual/pending, and (c) failed inactive operation preserving selection/marks and tab state.
- `tests/integration/zen_workspace_smoke.py`: real Zen 1.28b temporary-profile/host/adapter test covering inactive snapshot retention, unsafe inactive tab/group guards with no side effects, inactive group update/removal keeping tabs, active pin, inactive close, and real browser restart with new session browser_id/no old scoped snapshot tabs.

### Existing tests/integrations executed

- Blood full suite `blood test` after changes — passed: 387 passed, 0 failed, 0 skipped/refused (327 executed + 60 cached).
- `blood check` — passed; `blood lint` — 0 findings.
- `python3 tests/integration/protocol_compat_smoke.py` — passed.
- `python3 tests/integration/native_host_pipe_smoke.py` — passed.
- `python3 tests/integration/transport_resilience_smoke.py` — passed.
- `python3 tests/integration/multi_browser_worker_smoke.py` — passed.
- `python3 tests/integration/browser_lifecycle_smoke.py` — passed.
- `python3 tests/integration/bridge_limits_smoke.py` — passed.
- `python3 tests/integration/startup_reconnect_smoke.py` — passed.
- Mock PTY suites (`tui_mock_pty_smoke.py`, `tui_domain_tree_mock_pty_smoke.py`, `tui_native_groups_mock_pty_smoke.py`, `tui_native_groups_bridge_pty_smoke.py`, `tui_navigation_mock_pty_smoke.py`, `tui_window_sections_mock_pty_smoke.py`, `tui_move_picker_mock_pty_smoke.py`) — passed.
- Real browser integrations: `gecko_adapter_smoke.py firefox`, `gecko_adapter_smoke.py zen`, `native_group_gecko_smoke.py firefox`, `native_group_gecko_smoke.py zen`, `zen_workspace_smoke.py`, and Chromium integration suite (executed per completion report) — passed.
- `zen_adapter_mock_smoke.py` — passed.

## 14. Remaining limitations

- **BUG-065 remains open:** the adapter still cannot enumerate tabs that existed in inactive Zen workspaces before it ever observed their IDs. `storage.session` tracking covers observed tabs; once seen/verified they survive workspace switches/reconnects. Permanent-extension startup ordering versus Zen session restore (whether restored inactive tabs generate creation events before extension listeners attach) was not fully established in this audit; if they do not, unseen inactive tabs remain hidden until discovered. This requires upstream Zen workspace/enumeration support for a complete fix.
- No public workspace identity or workspace list exists in Zen 1.28b; the UI cannot label which workspace a tab belongs to, and two workspaces' tabs share window IDs/indices ambiguously. Workspace IDs remain internal/unused.
- Inactive-workspace operations that Zen implements by mutating active-workspace placement are rejected rather than performed; users must activate the tab's workspace first (`activate_tab` will switch workspace). This is honest safety, not feature support.
- Group removal for an inactive group whose members were never tracked (e.g. after restart with unseen inactive group members) now fails honestly (`command_failed`) rather than succeeding; the user can switch workspace/refresh discovery then retry.
- BUG-056 (default Zen window-sync mirroring duplicate raw group IDs/cross-window moves) and BUG-057 (cross-instance move limitation) remain open/unchanged.
- Tracking persistence relies on Gecko `storage.session` availability (verified Firefox/Zen 162). If session storage is unavailable, the adapter falls back to in-memory tracking; a background reload in an unsupported environment could lose known inactive tracking until tabs are seen again.
- Re-running with real Zen default window sync may expose mirror/duplicate behavior beyond workspace correctness; existing window-sync recommendation (`zen.window-sync.enabled=false` for deterministic per-window behavior) remains.

## 15. BUG-065 status

**Open.** The API limitation remains: Zen 1.28b exposes no workspace/space API and `tabs.query({})` returns only active-workspace tabs. M15 partially mitigates observable damage without inventing workspace identity: the adapter now retains verified known inactive-workspace tabs across snapshots/reconnects (BUG-066 fixed), rejects unsafe inactive mutations honestly (BUG-068), handles inactive group metadata/removal better (BUG-069), and rotates browser session identity on restart (BUG-067). However, unobserved inactive-workspace tabs still cannot be enumerated, and no workspace IDs are exposed. Keep BUG-065 open and do not rely on undocumented Zen internals. No speculative `workspace_id` was added.

## 16. Explicit non-goals

- No workspace identity field, workspace navigation, workspace list, or speculative protocol changes.
- No reliance on Zen internal `gZenWorkspaces`, `zen-workspace-id`, session files, databases, or scraping; no ID probing for unknown tabs.
- No change to protocol v1, Chromium adapter, cross-browser copy/move, or BUG-056/BUG-057 semantics.
- No generic partial-snapshot system or weakening of complete snapshot replacement semantics for Chromium/Firefox.
- No destructive experiments on personal profiles; no feature work beyond confirmed correctness fixes.
- No claim that Zen workspace mirroring/window-sync is fully supported.

## 17. Recommendations for future work

1. Track upstream Zen for a supported WebExtension workspace/space API. If it exposes stable workspace IDs and complete enumeration, revisit BUG-065 and consider capability-gated additive fields only with defined semantics and real tests across sync on/off and restart.
2. Keep recommending `zen.window-sync.enabled=false` for deterministic per-window/native-group operations; preserve BUG-056 ambiguity blocking.
3. Continue testing permanent-extension startup ordering against Zen session restore to confirm whether restored inactive tabs are observed; document behavior or add supported discovery only if upstream API permits.
4. Keep inactive-workspace mutations guarded unless Zen provides safe workspace-scoped command semantics; do not remove guards based on `tabs.get` success alone.
5. Retain the new deterministic adapter mock and real Zen workspace smoke tests in regression runs; extend them if Zen changes workspace query/event behavior.
