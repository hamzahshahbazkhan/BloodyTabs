# M14 — Cross-Browser Operations and Workspace Identity Investigation

**Milestone:** M14 investigation and design only  
**Status:** Investigation complete — no implementation or protocol change made  
**Baseline:** `6ecd20b7f82b121532e068a0756ec0ad18b3c13c` (`fix(lifecycle): bound browser state and bridge resources`)  
**Date:** 2026-12-30  
**Repository:** `/home/friday/Projects/BloodyTabs`

Classification labels used throughout this report:

- **[Verified experimentally]** — observed against an installed real browser in an isolated temporary profile.
- **[Confirmed by official documentation]** — stated by Mozilla/MDN, Chrome documentation, Chromium source/documentation, or Zen's installed source/build metadata.
- **[Inferred from current implementation]** — consequence of reading the current BloodyTabs source/tests, not an independent browser experiment.
- **[Unverified / requires further research]** — not established by this investigation.

No production code, adapter, protocol, or existing test was modified during this investigation. Temporary experiment extensions, profiles, headers and native-message collectors were created only under `/tmp/opencode/m14`; none were added to the repository.

## 1. Executive summary

### 1.1 Cross-instance tab operations

1. **There is no native WebExtension API to move a tab between browser instances, profiles, or browser families.** **[Verified experimentally + confirmed by official documentation]**
   - Chromium 159 and Firefox 162 `tabs.move` operate only on windows in the same browser profile/session/process. Chromium source/docs scope `tabs.query` and `tabs.move` to the extension's `browser_context()`/Profile.
   - Testing against a second isolated Chromium profile produced `No tab with id` / `No window with id` errors. Testing Firefox profile isolation showed an additional hazard: tab/window IDs are small local session integers in each profile (both started at tab `1`, window `1`), so passing a raw numeric ID from another profile can **collide with and address an unrelated local tab/window**. BloodyTabs' browser-scoped IDs and adapter prefix validation prevent this class of bug.
   - Different-profiles and different-families cannot be handled by `tabs.move`, `tabs.remove`, `sessions.restore`, Native Messaging routing, or a single extension context. Each browser/profile has its own extension instance, storage, cookie jar, native host connection, and WebExtension API view.

2. **Cross-instance transfer can only be emulated as URL recreation (a copy/new tab), optionally followed by closing the source tab.** **[Verified experimentally + confirmed by official documentation]**
   - `tabs.create` can open a URL in a destination window with some properties (`pinned`, `index`, `active`, `openerTabId`); Firefox can also request `discarded` + `title`, and with extra permissions can select `cookieStoreId` containers.
   - A recreated tab is **not** the original browser tab: it gets a new tab ID, does not preserve session history/back-forward state/form/scroll/page session, cannot preserve cross-process opener relationships, loses source group membership (cross-window moves also drop group membership), and in Chromium cannot preserve pinned state even via `tabs.move` across windows (verified: Chromium unpins a pinned tab when moved to another window).
   - There is no atomic cross-browser transaction. Create-first leaves a duplicate if source close fails; close-first risks data loss if create fails. Design C (explicit copy, source retained) is the only safe non-destructive direction. Design D (staged create + later source close) can be safe only with explicit confirmation, verified destination creation/properties, and honest partial/duplicate reporting; it still is not a native move.

3. **Recommendation for BUG-057:** keep it as a documented limitation. Do **not** overload same-instance move/reorder with automatic URL recreation. A future explicit capability-gated **“Copy tab to browser/window…”** action (Design C) could be valuable, labelled as copy/recreate, never “move”; staged source closure (Design D) should remain separately opt-in and is lower priority/riskier.

### 1.2 Zen workspace identity and BUG-056

1. **Zen 1.28b exposes no workspace API or workspace identity to WebExtensions.** **[Verified experimentally + inferred from installed Zen source]**
   - `browser.runtime.getBrowserInfo()` returns `{ zen: { version: "1.28b" } }`; no `browser.workspace`/`workspace`/`zen` API namespace exists.
   - `browser.tabs.Tab` objects contain no workspace ID. `browser.tabs.query({})` in Zen 1.28b returns only tabs in the **currently active workspace** (verified with two workspaces: query returned only the active workspace's tab; `tabs.get(id)` could still resolve a known tab ID from the inactive workspace).
   - Zen's internal `gZenWorkspaces`/`ZenSpaceManager` keeps workspace UUIDs and per-tab `zen-workspace-id` DOM attributes, and `ZenWindowSync` mirrors logical tabs/groups across synced windows. These are internal chrome objects/DOM attributes, not a stable public extension contract.

2. **BUG-056 is real and reproducible, and workspace identity cannot be constructed reliably from supported APIs today.** **[Verified experimentally + inferred from installed Zen source]**
   - With default `zen.window-sync.enabled=true`, opening a second Zen window creates separate WebExtension tab objects in both windows (different numeric tab IDs) with the **same raw tab-group ID** in each window and duplicate `tabGroups.query()` records with the same `id` but different `windowId`. This is the exact root cause of BUG-056.
   - Moving a grouped tab across windows returned the destination mirrored tab ID rather than the source ID; both mirrored tabs emitted `onMoved`; the source tab remained in its original window. Removing a mirrored tab removed its counterpart too and could remove the whole group. Updating a group by the duplicate raw ID produced inconsistent results across windows in one run (title updated on both, color changed on only one).
   - A tuple `(browser_instance_id, workspace_id, window_id, group_id)` is **not obtainable** via supported WebExtensions: no workspace ID, no mirror/canonical identity, and even with an internal workspace UUID, two windows in the same workspace still expose the same raw group ID without a portable logical tab identity. A workspace field alone would not solve the mirror/canonical question.
   - **Recommendation:** keep BUG-056 open/experimental. Preserve the current exact-window storage and ambiguity blocking. Recommend `zen.window-sync.enabled=false` for deterministic per-window/native-group behavior. Revisit only if Zen ships a stable public extension API exposing workspace and logical-tab/mirror identity plus defined event/command semantics.

3. **Recommendation for BUG-056 fixability:** **not reliably fixable in BloodyTabs alone with Zen 1.28b WebExtensions.** Do not depend on internal `gZenWorkspaces`/DOM attributes or heuristic deduplication. An upstream Zen API/protocol change is the dependency.

## 2. Existing architecture and relevant code paths

### 2.1 Browser-instance identity and ownership

- `core/browsers.blood`: `BrowserInstance` stores adapter-supplied `id`, `family`, display/adapter metadata, per-instance capabilities/connected/grace/retirement lifecycle, focus/error/metrics. `browser_id` is the stable protocol identity; family is never used to merge instances. **[Inferred from current implementation]**
- Adapter identity generation:
  - Chromium `adapters/chromium/background.js`: `chrome.storage.session` `browserInstanceId`, or fresh `chromium-<crypto.randomUUID()>`; session-scoped identity. **[Inferred from current implementation]**
  - Firefox/Zen `adapters/firefox/background.js`: profile `storage.local` `browserInstanceToken`, then family-prefixed `firefox-*`/`zen-*`. **[Inferred from current implementation]**
- `core/state.blood`: collisions of raw tab IDs across instances are tracked by `ambiguous_tab_ids`; selection references become composite `browser|tab` via `tab_selection_ref`/`selection_ref_for_browser`; `find_tab_index_for_browser` never falls back to another owner once browser context is known; `tab_indices`/`scoped_tab_indices` and native-group keys are browser-scoped. **[Inferred from current implementation]**
- `core/browsers.blood`/`core/events.blood`: targeted `BrowserConnected`, events, errors, snapshots, metrics, focus and disconnect are source-scoped; untargeted legacy snapshots still exist for single-browser compatibility. Lifecycle grace/retirement preserves cached state and cleans only the retired instance. **[Inferred from current implementation]**

### 2.2 Move/reorder and pending-operation assumptions

- `core/move.blood`:
  - `MoveSequence` has a single `browser_id`, `destination_window`, `member_ids`, `remaining_ids`, `kind` (`ExistingWindow`/`NewWindow`/`Reorder`), progress and cancellation fields. **[Inferred from current implementation]**
  - `dispatch_move_tabs_existing_for_browser`/`dispatch_move_tabs_new_window_for_browser` capture a source browser, validate `require_ready_for_browser`, require destination window in that browser (`state_has_window_for`), and select eligible IDs only where `owner == first_browser && operation_supported_for_browser(owner, .Move/.NewWindow)`. Ineligible/mixed-browser tabs are counted as skipped and retain selection. **[Inferred from current implementation]**
  - Move picker `build_move_targets_for(state, source_browser, source_window)` lists windows only for the captured source browser. Mixed-browser selection preserves the captured source browser through confirmation (BUG-058 fix). **[Inferred from current implementation]**
  - `dispatch_move` emits `.MoveTab { tab_id, window_id, index }`; `dispatch_move_to_new_window` emits `.MoveTabToNewWindow { tab_id }`. Both are addressed to the source browser by operation ownership; there is no destination-browser field or cross-browser message. **[Inferred from current implementation]**
  - Reorder uses same-instance source browser and window/index; cross-instance members are skipped. **[Inferred from current implementation]**
- `core/operations.blood`:
  - `OperationKind` covers Activate/Wake/Close/Pin/Move/NewWindow/Discard/Restore and native-group operations; no Copy/CreateTab operation. **[Inferred from current implementation]**
  - `PendingOp` has one `browser_id`, request ID, tab/selection IDs, desired pin/discard/window/index, batch/sequence linkage, restore/group fields. `begin_pending` resolves one owning browser from the selected tab and enqueues one outbound envelope; responses/events confirm only the owning instance. **[Inferred from current implementation]**
  - `fail_pending_for_browser`, grace/retirement cleanup, source-aware protocol errors, selection consumed-ID lifecycle and operation caps (`MAX_PENDING_OPERATIONS = 256`, 5 s timeout) are built around one owner per pending operation. **[Inferred from current implementation]**
- `core/events.blood` reconciliation:
  - Tab events are owner-scoped when source is known; `TabCreated` rejects duplicate owner-scoped IDs; `TabReplaced` maps old/new IDs within that browser; aliases/deferred events are browser-scoped; `TabMoved`/snapshot reconcile indexes per browser. **[Inferred from current implementation]**
  - Targeted snapshots replace only that browser, reject unknown source/wrong-owner records, and preserve unchanged snapshots without reordering/caches corruption. **[Inferred from current implementation]**

### 2.3 Native-group identity and ambiguity safeguards

- `core/native_groups.blood`: `NativeTabGroup` keyed by `(browser_id, group_id)` index plus exact-window lookup helpers `(browser_id, window_id, group_id)`. Metadata lookup/update/remove preserves duplicate window records; ambiguity checks detect duplicate metadata records and cross-window membership for the same raw group ID; update/remove/add dispatch and overlays reject ambiguous targets instead of guessing. **[Inferred from current implementation]**
- Adapter group IDs are `<browser_id>:grp:<local_group_id>`; group metadata includes `window_id`; group events include `browser_id` via group and source; commands carry only `group_id` and tab IDs. There is no workspace field. **[Inferred from current implementation]**
- `docs/NATIVE_GROUPS.md` and BUG-056 already document Zen's mirrored duplicate raw group ID across windows and the policy of passing through actual browser state while blocking unsafe operations. **[Inferred from current implementation + verified experimentally]**

### 2.4 Protocol and capabilities

- `protocol/protocol.blood` (v1):
  - `BrowserConnected { browser_id, browser_name, adapter_name, browser_family?, capabilities }`.
  - `Tab` fields: `id`, `browser_id`, `window_id`, `index`, `title`, `url`, `domain`, `favicon`, `active`, `pinned`, `discarded`, `audible`, `loading`, `last_accessed_ms`, `metrics`, optional `group_id`.
  - Commands include `move_tab`, `move_tab_to_new_window`, `restore_closed_tab`, `set_pinned`, `set_discarded`, `focus_window`, group commands. There is **no** `create_tab`/`copy_tab`/cross-instance transfer message and **no** workspace field. **[Inferred from current implementation]**
  - `Capabilities` has single-instance flags plus group flags; `move_tab`/`move_tab_to_new_window` are local same-instance capabilities; no create-copy capability. **[Inferred from current implementation]**
  - Strict validation rejects unknown fields/types and empty required IDs; adapters have strict Node JS validators aligned with Blood. **[Inferred from current implementation]**
- Adapter command execution:
  - Both Chromium/Firefox adapters parse scoped `browser_id:tab:<local>` and `browser_id:win:<local>` before calling `tabs.move`/`windows.create`/`tabs.remove`; same-browser/window revalidation is repeated immediately before browser APIs, especially for native groups. **[Inferred from current implementation]**
  - `move_tab_to_new_window` uses `windows.create({ tabId: localId })` within its own browser context; capability gated by `windows.create` availability. **[Inferred from current implementation]**
  - Adapter manifests request minimal `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`, `sessions`; Firefox/Zen does not request `cookies` or `contextualIdentities`; neither maps `cookieStoreId`, `openerTabId`, history, split view, or workspace. **[Inferred from current implementation]**

### 2.5 Invariants that must remain

- Never send one browser's raw/scoped tab/window/group ID to another browser adapter.
- Never merge instances by family; never infer workspace identity from family/name.
- Preserve per-instance source ownership for events, pending operations, failures and disconnect/lifecycle handling.
- Preserve duplicate raw tab/window/group handling and Zen ambiguity blocking; do not introduce heuristic deduplication.
- Preserve `move_tab`/`move_tab_to_new_window` same-instance semantics; do not silently turn a move into a recreate/close operation.
- Preserve non-optimistic confirmation from browser responses + authoritative events/snapshots; never claim success from an unconfirmed command.

## 3. Cross-instance API findings, separated by browser family

### 3.1 Chromium 159.0.8154.112 (Linux, temporary profiles)

**[Verified experimentally]**

- Installed experiment extension (manifest mirroring project permissions, same extension key/ID convention) ran API calls in an isolated temporary profile with a local HTTP test server.
- `tabs.move(tabId, {windowId, index})` within the **same Chromium profile** moved a tab between two normal windows:
  - Tab ID unchanged; URL/title/status preserved.
  - Events: `onDetached` → `onAttached`; no `onMoved` for cross-window moves.
  - A grouped tab was removed from its group; `onUpdated` with `change: {groupId: -1}` fired before detach/attach; when it was the only member the group disappeared (`tabGroups.query` returned `[]`).
  - A tab with `openerTabId` lost `openerTabId` after cross-window move; no `onUpdated` event for the opener removal was observed in that run.
  - A pinned tab moved to another window became **unpinned**: `onUpdated change:{pinned:false}`, then detach/attach; returned tab and post-move query both had `pinned:false`. This was reproduced in a targeted fresh two-window test.
  - A moved active tab became inactive (`active:false`); source window selected another active tab (`onActivated`), destination window retained its previous active tab.
- `tabs.create`:
  - Supports `windowId`, `url`, `index`, `active`, `pinned`, `openerTabId` within the same window; returned tab had pinned true/active false as requested.
  - Rejects `discarded` as an unexpected property (`Unexpected property: 'discarded'`); no title option tested because Chrome docs do not list it for creation.
  - `tabs.duplicate` produced a new tab ID with the same URL/title, `active:true`, `highlighted:true`, and an `openerTabId` pointing to a tab in the same window; it did not preserve group membership of an ungrouped source (source was ungrouped at that point).
- `tabGroups` in two windows of one profile: `tabGroups.query({})` returned distinct IDs for groups in different windows in the same profile (`Group One` vs `Group Two`), both with distinct `windowId`s. IDs are documented as unique IDs but not guaranteed across restarts (MDN says an ID may be reused when a group is restored). **[Verified experimentally + confirmed by official documentation]**
- Calling `tabs.group({ groupId: groupInWindow1, tabIds: [tabInWindow2] })` **moved the tab from window2 into window1's group** rather than failing; this confirms that adapters must not rely on the browser to reject cross-window group operations (current BloodyTabs adapters/core explicitly reject them, which is an important safeguard).
- Cross-profile test: a separate isolated Chromium profile received its own extension/context and tab/window IDs. Passing the other profile's numeric tab/window IDs to `tabs.get`, `tabs.move`, and `windows.get` in the current profile returned `No tab with id`/`No window with id` (no access to the other profile). **[Verified experimentally]**
- Chromium documentation confirms `tabs.move` moves tabs to another window in the extension's browser context and only normal windows; tab IDs are unique within a browser session; extension APIs are profile-scoped (Chromium `tabs.query` implementation filters by extension `Profile::FromBrowserContext`, and official guidance says extensions are installed/managed at profile level). **[Confirmed by official documentation]**
- Incognito/spanning-mode cross-context behavior was not tested here (no incognito profile test); it remains **[Unverified / requires further research]** and is not needed for the recommendation because BloodyTabs does not request incognito spanning behavior or map incognito state.

### 3.2 Firefox 162.0.2 (Linux, temporary profiles)

**[Verified experimentally]**

- Experiment extension installed temporarily through Marionette in a temporary profile/HOME; same WebExtension permissions as project adapter (plus separate containers run with `cookies,contextualIdentities`).
- `tabs.move` within the same Firefox profile across two normal windows:
  - Tab ID unchanged; URL/title/status preserved.
  - Events: `onDetached` → `onAttached`; title/article `onUpdated` events followed; no cross-window `onMoved`.
  - Grouped tab moved cross-window was removed from its group (`groupId` became `-1`, group disappeared when empty if sole member; with a peer remaining, group remained with peer in source window).
  - Opener tab lost `openerTabId` after cross-window move; no `onUpdated` opener change observed.
  - Pinned tab moved to destination index `0` preserved `pinned:true`; moving pinned tab to index `-1` (after unpinned destination tabs) silently returned an empty array `[]` and left the tab in place with no events (consistent with documented pinned/unpinned ordering restriction). This is important validation evidence: browser APIs can silently no-op moves depending on pinned ordering.
  - Moved active tab became inactive (`active:false`); source selected another active tab (`onActivated`); destination active tab unchanged.
- `tabs.create`:
  - `pinned`, `active`, `index`, `windowId`, `url`, `openerTabId` supported.
  - `discarded:true` + `title:"Custom Discard Title"` succeeded; returned tab was `discarded:true`, `status:"complete"`, URL retained, custom title retained.
  - `cookieStoreId` rejected without `cookies` permission: `No permission for cookieStoreId: firefox-container-1`. With `cookies` and `contextualIdentities` permissions, creating a tab in a container succeeded (`cookieStoreId:"firefox-container-6"`), querying by container worked, and same-profile cross-window `tabs.move` preserved `cookieStoreId`. Creating with a non-existent container ID failed: `No cookie store exists with ID firefox-container-99`. `contextualIdentities.query({})` returned four built-in identities plus the created one.
  - Firefox `tabs.Tab` includes `cookieStoreId`, `hidden`, `attention`, `isArticle`, `isInReaderMode`, `sharingState`, `successorTabId`, `splitViewId`, etc.; BloodyTabs' model/adapter currently maps only a subset (`id/window/index/title/url/domain/favicon/active/pinned/discarded/audible/loading/lastAccessed/group_id`).
- Cross-profile test:
  - Firefox tab/window IDs are small local session integers; fresh profiles started with tab `1` and window `1`. Passing profile B's tab ID `1` into profile A resolved **profile A's own tab 1** (`tabs.get` succeeded; `tabs.move` targeted local tab 1), while passing a higher ID (`2`) produced `Invalid tab ID: 2`. `windows.get(1)` succeeded in profile A because local window ID 1 existed. This proves raw numeric IDs are not globally or profile-unique in a way safe for cross-instance operations; BloodyTabs scoping is necessary.
- Firefox `tabs.group` cross-window behavior mirrored Chromium: grouping a tab from window2 into a group ID in window1 moved the tab to window1's group. Core/adapter same-window validation remains necessary.
- Two groups in two windows of one profile had distinct group IDs; MDN states tab group IDs are unique IDs and may be reused when restored. **[Verified experimentally + confirmed by official documentation]**

### 3.3 Zen Browser 1.28b (Gecko 162.0.2)

**Versions:** Zen 1.28b, Gecko 162.0.2, BuildID `20261222114315`, SourceStamp `a9d7fd3da01c948c83b6d81608f12fdcc5198a72`, installed application at `/opt/zen-browser-bin` (temporary profiles only).

**[Verified experimentally]**

- WebExtension namespace/API probe (`browser` global) listed standard Firefox namespaces (`tabs`, `windows`, `tabGroups`, `sessions`, `storage`, `contextualIdentities`, etc.) and **no** `workspace`, `spaces`, or Zen-specific extension API namespace. `Object.keys(api).filter(/workspace|space|zen/i)` returned `[]`. `browser.runtime.getBrowserInfo()` returned `{name:"Firefox", vendor:"Mozilla", version:"162.0.2", buildID:"20261222114315", zen:{version:"1.28b"}}`.
- `tabs.Tab` returned by `browser.tabs.query` had no workspace/space field. `browser.tabs.query({})` returned only tabs in the currently active workspace:
  - After creating two workspaces internally and adding one tab to each, `tabs.query({})` returned only the active workspace's tab.
  - `tabs.get(1)` and `tabs.get(2)` both succeeded by known ID even when one belonged to the inactive workspace (IDs 3–8 returned `Invalid tab ID`); direct ID probing works today but is undocumented, assumes dense/small IDs, and is not a reliable workspace-discovery API.
  - Calling `tabs.update(inactiveWorkspaceTabId,{active:true})` switched the active workspace and subsequent `tabs.query({})` returned the newly active workspace's tab.
- Workspace UUID persistence experiment: created a second workspace (`M14 Persist`) and a tab attributed to it internally, quit, and restarted same profile; both workspace UUIDs (`{...}` braces form) were unchanged after restart. The tab was not restored in that run because `browser.startup.page=0` / controlled restart configuration was used; full session-restore behavior was not tested. **[Verified experimentally for workspace UUIDs in this controlled setup; tab restoration remains partially unverified]**
- Window sync experiment (default fresh profile runtime prefs: `zen.window-sync.enabled=true`, `zen.window-sync.sync-only-pinned-tabs=false`):
  - Created two grouped tabs in window1, then `windows.create` opened window2.
  - `tabs.query({})` then returned 6 tabs across both windows: window1 had the two original tabs plus an extra hidden/empty/discarded `about:blank` tab (visible to extension after window creation); window2 had a new `about:blank`, a mirror of each grouped tab, and a Zen new-tab-like extra.
  - `tabGroups.query({})` returned two group records with the **same raw `id`** (`1798592500059003`) and identical title/color, one with `windowId:1` and one with `windowId:33`.
  - Mirrored tabs have **different WebExtension tab IDs** (window1 `id 3/4`, window2 `id 6/7`) but the same `groupId` and same internal `zen-workspace-id` attribute.
  - Disabling window sync (`zen.window-sync.enabled=false`) removed mirroring: new window had only its initial tab and no duplicate group record.
- Cross-window `tabs.move` under default window sync:
  - Calling `tabs.move(sourceGroupedTabId, {windowId:newWindow, index:0})` returned an array containing destination mirror tab `id:6`, `windowId:33`, `index:1`, not the source `id:3`.
  - After the call, source tab `id:3` remained in window1 (moved index within window1) and mirror `id:6` moved within window2; both became ungrouped (`groupId:-1`). Events were `onMoved` for both mirror tabs and `onUpdated` groupId changes in both windows; **no `onDetached`/`onAttached`** were emitted.
  - In sync-disabled mode the same operation returned source tab `id:3` in destination window and fired normal `onDetached` + `onAttached`.
- Mirror removal/group operation behavior:
  - Removing the mirrored tab in window2 emitted `onRemoved` for both the mirror and the original counterpart in window1; both disappeared and the group (with no remaining members in that test) disappeared.
  - `tabs.ungroup` on one member in window1 removed the mirrored member in window2 as well; group remained with remaining member.
  - `tabGroups.update(duplicateGroupId,{title:'Updated Group',color:'red'})` updated title on both windows but changed color on only one group record in the same run (`window1` red, `window2` blue); behavior is not a clean single-object identity and may be timing/sync-dependent. **[Verified experimentally in one run; underlying sync semantics need repeated verification before relying on them]**

### 3.4 Different profiles / same family / cross family / grace state

- **Same family, different profiles (Chromium/Chromium or Firefox/Firefox):** separate browser processes/profiles, separate extension contexts, separate cookie jars and native host connections. `tabs.move` cannot address the other profile's tabs/windows; raw numeric IDs may collide (especially Firefox small IDs). Native Messaging is per native host process/profile. **[Verified experimentally + confirmed by official documentation]**
- **Different families (Chromium ↔ Firefox/Zen):** no shared WebExtension API process/object model; a Chromium extension cannot call Firefox tabs APIs or vice versa. Only an external orchestrator (BloodyTabs core) could coordinate two independent local browser APIs by URL recreation. **[Confirmed by official documentation + inferred from current implementation]**
- **Chromium-based browsers with separate profiles:** same as same-family profiles; profiles are separate extension contexts. Browser family alone is not identity. **[Verified experimentally + confirmed by official documentation]**
- **Firefox and Zen instances:** each profile/process has its own shared Gecko extension instance and native host; Zen-specific workspace behavior is local to that Zen instance. Firefox and Zen cannot migrate tabs natively; each profile's `browser_id` is distinct. **[Verified experimentally + inferred from current implementation]**
- **Disconnected or in-grace browser instances:** both browsers' APIs are unavailable through their adapter when disconnected; BloodyTabs retains cached metadata during the M13 grace window (30 s default). A cached tab's URL/title/group can exist in `AppState`, but it is last-known state, not a live tab; source existence/closure cannot be verified and destination create cannot run until destination reconnects. Any future cross-instance operation must require both source and destination connected at preflight and during required steps; a stale cached source must not be closed based on cached state. **[Inferred from current implementation; cross-instance operation lifecycle still to be designed/tested]**

## 4. Capability / behavior comparison table

**[All entries verified experimentally on the listed versions unless marked otherwise. “✓” = observed supported, “✗” = observed unsupported/no access, “partial” = some cases only.]**

| Behavior / API | Chromium 159 | Firefox 162 | Zen 1.28b sync on (default) | Zen sync off |
| --- | --- | --- | --- | --- |
| `tabs.move` across windows in same profile | ✓; ID preserved; `onDetached`/`onAttached` | ✓; ID preserved; `onDetached`/`onAttached` | partial: returns mirror ID; source stays; both mirrors `onMoved`; no detach/attach | ✓ normal Firefox semantics |
| Pinned tab cross-window move | ✓ (but **unpinned**; `onUpdated pinned:false`) | ✓ when valid position (e.g. index 0); **silently returns `[]`** for invalid pinned index (`-1` behind unpinned) | likely follows Zen sync quirks; not exhaustively tested with pinned sync | ✓ same as Firefox |
| Grouped tab cross-window move | ✓ moves, **drops group** (`groupId:-1`); group removed if empty | ✓ moves, **drops group**; group remains with peer | ✓ effectively drops group on both mirrors; underlying group behavior sync-coupled | ✓ drops group |
| Tab with `openerTabId` cross-window move | ✓ moves; **opener cleared** | ✓ moves; **opener cleared** | not tested specifically | not tested specifically |
| Active tab cross-window move | ✓ moves inactive; source activates another; destination active unchanged | ✓ moves inactive; source activates another; destination active unchanged | not tested specifically | not tested specifically |
| Container/`cookieStoreId` on tab | ✗ no container property in Tab | ✓ property present; preserved on same-profile cross-window move; creation needs `cookies` permission + existing identity | same Gecko model (not tested) | same Gecko model (not tested) |
| `tabs.create` URL + window/index/active/pinned/opener | ✓ (rejects `discarded`; no title option) | ✓; supports `discarded:true` + `title`; opener only same window; `cookieStoreId` needs permissions | ✓ Gecko API; workspace query caveat | ✓ Gecko API |
| `tabs.create` group membership directly | ✗ no group property; must call `tabs.group` afterward | ✗ no group property; must call `tabs.group` afterward | partial: grouping mirrored workspace may affect mirrors | ✗ same as Firefox |
| `tabs.duplicate` | ✓ new ID/URL/title, active; not cross-instance | not tested; same-profile only by API | not tested | not tested |
| Cross-profile tab access/move | ✗ foreign IDs `No tab/window with id` | ✗ foreign IDs can collide; otherwise `Invalid tab ID` | ✗ profile/process scoped | ✗ |
| Cross-browser (Chromium↔Firefox) | ✗ no shared API/runtime | ✗ no shared API/runtime | ✗ | ✗ |
| `tabGroups.query` IDs unique per window in one profile | ✓ distinct IDs per group | ✓ distinct IDs per group | **same raw ID returned for mirrored group in both windows** | ✓ distinct IDs (normal) |
| `tabs.group` cross-window existing group ID | ✓ **moves tab into group's window** (not rejected by browser) | ✓ **moves tab into group's window** | likely sync-coupled; adapters reject before API | ✓ adapter rejects before API |
| `tabs.query({})` across workspaces | n/a (no workspaces) | returns all tabs (normal Firefox) | **only active workspace tabs** | **only active workspace tabs** (covered by query behavior, not sync) |
| Workspace ID exposed to extension | n/a | n/a | ✗ none (`browser` namespace no workspace API; Tab has no workspace field) | ✗ |
| `runtime.getBrowserInfo().zen` | n/a | `name:"Firefox"`, no `zen` field | ✓ `{version:"1.28b"}` | ✓ same |
| Tab/group IDs stable across restart | tab IDs session-unique; group IDs may be reused (MDN) | tab IDs session-integer; group IDs may be reused (MDN) | internal workspace UUID persisted in controlled restart; WebExtension tab/group IDs not guaranteed | same |

Official documentation basis:
- `tabs.move`: moves tabs in same browser context between normal windows; pinned/unpinned ordering invalid move returns empty array; tab IDs unique within a browser session. **[Confirmed by official documentation]**
- `tabs.create`: `active`, `index`, `openerTabId`, `pinned`, `url`, `windowId`; Firefox `discarded`, `title` (only with discarded), `cookieStoreId` requiring permissions; no group property; privileged URLs restricted. **[Confirmed by official documentation]**
- `tabGroups.TabGroup`: `id` unique ID (may be reused when restored), `windowId`, title/color/collapsed; no workspace property. **[Confirmed by official documentation]**
- Chromium profile/extension context isolation: `tabs.query` filters by extension profile; extension APIs are installed/managed at profile level; official Chromium source/guide supports profile-scoped behavior. **[Confirmed by official documentation]**

## 5. Which tab properties survive each transfer approach?

### 5.1 Property survival matrix

| Property / state | Native same-instance move (A) | URL-recreation copy (B/C) | Staged create+close-source (D) |
| --- | --- | --- | --- |
| Chromium/Firefox tab ID | Preserved within same instance; new cross-instance no | **New destination tab ID** (source remains) | **New destination tab ID**; source removed only after destination confirmed |
| URL | Preserved | Can load committed URL via `tabs.create` (subject to privileged URL/scheme restrictions, auth/cookies, server state); pending URL/back-forward history not preserved | Same as copy; cannot transfer POST state/history |
| Title | Preserved | Eventually from loaded page; Firefox can set initial title only with `discarded:true`; Chromium has no initial title create option | Same as copy |
| Pinned | Preserved only if valid; Chromium **unpins** across windows; Firefox preserves only valid pinned placement | Can request `pinned:true`; destination pinned ordering/position must be validated; Chromium creation supports pinned | Same as copy |
| Active/highlighted | Moved active becomes inactive; source picks another active; destination active unchanged | Can request `active:true` but that changes destination focus/active tab; default `active:false` avoids stealing focus; cannot preserve source active state directly | Same as copy; explicitly choose whether destination active |
| Discarded/sleeping | Within same window/browser move semantics; not applicable across instances | Firefox: can create `discarded:true` with title; Chromium: rejects `discarded` create property | Same as copy |
| Audible/muted/loading/attention/frozen | Not controllable by cross-instance recreation; transient/source state lost | Not preserved (no create properties; recreated tab loads fresh); current model only stores audible/loading transient | Same |
| Group membership | Within same window maybe; **cross-window move drops membership** | Not preserved; must explicitly group destination tab(s) via destination `tabs.group` and map group title/color/collapsed only if supported; group IDs are local/window-scoped and cannot be copied | Same; group failure is partial (tab exists ungrouped) |
| Opener/openerTabId | Cross-window move clears opener; opener only same window | Cannot set source opener (different instance); could optionally set destination opener only if a chosen destination tab exists and is same window; not equivalent | Same |
| Container/cookie store (`cookieStoreId`) | Same-profile Firefox move preserves; Chromium has no containers | Firefox only: requires `cookies` + `contextualIdentities` permissions and an existing matching identity in destination profile; unknown IDs fail; cannot guarantee same container across profiles; Chromium unsupported | Same; explicit opt-in/policy needed |
| Session history / back-forward / scroll / form / POST / page memory | Not preserved across instances; same-instance move may preserve browser session for moved tab (not tested across windows) | **Lost**; only URL reload; page session/auth may differ by profile/cookie jar | Same |
| Incognito/private state | Not transferable via cross-profile API; destination context must be chosen | New tab created in destination profile/window; cannot make normal tab incognito from extension without spanning/private access; no guarantee | Same |
| Favicon/lastAccessed/metrics | Recomputed/reported by destination; not preserved exactly | New tab gets new metadata/timestamp/favicon after load | Same |
| Native group metadata | Not applicable cross-instance | Only recreated if destination supports groups and user chooses to recreate; otherwise ungrouped | Same |
| Browser profile/web permissions/cookies/auth | Not transferable | Destination loads with destination profile's cookies/session/permissions; may be logged out or different identity | Same; security/privacy consideration |
| Zen workspace membership | Native move within Zen workspace model is sync-coupled (BUG-056) | No workspace API to select/create workspace membership; destination defaults to destination's active workspace/window; cannot reliably target another workspace | Same |

### 5.2 Design evaluation (A–E)

- **A — Native move only within owning browser instance:** **Keep.** This is what WebExtensions actually supports and what BloodyTabs already implements. Same-instance cross-window move is meaningful only for same profile/window set; browser quirks (Chromium unpins, invalid pinned ordering silent no-op, opener cleared, group dropped, Zen sync mirroring) must remain reflected by authoritative events/snapshots. No cross-instance auto transfer.
- **B — Cross-instance transfer by creating destination tab then closing source:** This is URL recreation plus deletion. It is technically implementable across two adapters but is **not equivalent to a native move** and has destructive failure modes (duplicate or loss). If offered, only as explicit staged transfer with confirmation and no automatic assumption of equivalence; higher risk than C.
- **C — Explicit copy-to-browser operation, retaining source:** **Recommended safe future feature.** User explicitly chooses “Copy tab to browser/window…”; source remains untouched; destination creates a new tab with URL and selected supported properties (`pinned`, destination window/index, maybe Firefox `discarded/title`, optional group recreation separated/confirm-dialog). Clearly labelled copy/recreate; preserves no session/opener/container/history; no destructive close. Can be implemented capability-gated without weakening identity or lifecycle safeguards.
- **D — Staged transfer with confirmation and rollback/compensation:** Potentially possible only after C, but still not native move: preflight both connected, create destination and confirm creation/properties, only then ask/confirm source closure; if source close fails, report duplicate and keep source (or only source known closed after authoritative event); if destination disappears after source close, cannot guarantee rollback. Should remain opt-in, explicitly “recreate and close source”, with clear warnings. Not recommended as default or part of M14 implementation.
- **E — No cross-instance transfer because semantics are too destructive/unreliable:** **Recommended for any command/action named Move/Transfer that implies identity preservation.** Preserve BUG-057 as limitation; keep same-instance move/reorder. If product wants cross-browser convenience, Design C copy is the honest bounded scope; avoid silent URL-recreation masquerading as move.

## 6. Zen workspace API findings

### 6.1 Standard WebExtension APIs in Zen 1.28b

**[Verified experimentally]**

- `browser` API keys include standard Firefox namespaces; no workspace/space/zen namespace. `runtime.getBrowserInfo().zen` is the only observed Zen-specific extension surface (used by current adapter to report `browser_family: "zen"`).
- `tabs.Tab` has no workspace ID property. `tabs.query({})` returns only tabs in the active workspace; inactive-workspace tabs can only be obtained if their numeric tab ID is already known (`tabs.get(id)`/events may still reference them). No documented API to enumerate inactive workspace tabs or map tab/group → workspace.
- `tabGroups.TabGroup` has `id`, `windowId`, `title`, `color`, `collapsed`; no workspace ID. `tabGroups.query({})` in sync mode returns duplicate records with same `id` for mirrored windows.
- `windows` API exposes window objects (normal windows) but no workspace identifier or workspace list.
- `contextualIdentities`/`cookies` are standard Firefox container APIs, not workspace APIs; they require extra permissions and do not identify Zen workspaces.
- User/extension impact from active-workspace-only query: external tab managers cannot enumerate inactive workspace tabs reliably; direct ID probing is an undocumented workaround and assumes IDs are small/dense. **[Verified experimentally; GitHub issues/discussion reports same behavior — external supporting note, not a substitute for our test.]**

### 6.2 Zen internal implementation observations (unstable; not suitable as a production dependency)

Installed Zen 1.28b source (inside `/opt/zen-browser-bin/browser/omni.ja`, BuildID/SourceStamp above; source files `modules/zen/ZenSpaceManager.mjs`, `ZenWindowSync.sys.mjs`, patched `ext-browser.js`, etc.) and Marionette chrome-context probes show:

- `window.gZenWorkspaces` (`nsZenWorkspaces` from `ZenSpaceManager.mjs`) maintains `_workspaceCache` of workspace objects with `uuid` (string in `{uuid}` format generated by `gZenUIManager.generateUuidv4()`), `name`, `icon`, `theme`, `containerTabId`; `getWorkspaces()`/`getWorkspaceFromId()`/`activeWorkspace`/`getWorkspacesForSessionStore()`.
- Tabs have DOM attribute `zen-workspace-id` set to workspace UUID; inactive workspace tabs exist in hidden `zen-workspace` DOM sections and `gZenWorkspaces.allStoredTabs`/`allTabGroups`; `gBrowser.tabs` and extension `tabs.query({})` are active-workspace-scoped/patched.
- `window.gZenWindowSync` (`ZenWindowSync.sys.mjs`, exported singleton `ZenWindowSync`) listens to `TabClose`/`TabOpen`/`TabMove`/`TabPinned`/`TabGroup*`/`TabSelect` etc. and replicates tab/group DOM items across synced windows using docshell swapping and matching DOM-generated IDs; source comments explicitly mention `tab.id` as WebExtension ID set before queued TabOpen and `tab.getAttribute("zen-workspace-id")` synchronization. It treats `zen-unsynced-window` specially and skips existing sync IDs during replication.
- Runtime probe observed internal DOM tab IDs (form `1798592...-uuid`) and group DOM IDs (form `1798592500059-3`) shared across mirrored windows for the same logical tab/group, while WebExtension IDs are assigned separately per native tab element (`tabTracker.getId(nativeTab)`), explaining why extension-visible tab IDs differ while group IDs/attributes match/diverge.
- Internal workspace UUID persisted across a controlled same-profile restart in our probe (workspace names/UUIDs matched; tab restoration was not established with the test's startup configuration). Persistence here is Zen session-store/internal behavior, not a public extension API guarantee. Workspace creation/deletion/move can change UUIDs/tab attributes through internal code not reachable by WebExtensions.
- `runtime.getBrowserInfo().zen` is provided by Zen's extension patch; there is no public workspace API in the installed 1.28b source/extension schema as observed.

**Classification:** internal source observations are **[Confirmed by installed Zen 1.28b source/runtime experiment]** for this exact build, but the interfaces are **unstable internal chrome APIs**, not supported WebExtension APIs; relying on them in production would violate the thin-adapter/browser-neutral architecture and could break across Zen versions. **[Inferred architectural constraint]**

### 6.3 Could `(browser_instance_id, workspace_id, window_id, group_id)` be built?

Required components:

- `browser_instance_id`: available via existing `browser_id` (Firefox/Zen profile-stable storage token) — reliable.
- `workspace_id`: **not exposed by Zen WebExtensions in 1.28b.** Internal UUID exists but only `gZenWorkspaces`/DOM attribute/session data; unavailable to a thin adapter. Unstable even if accessed via privileged internals.
- `window_id`: available through WebExtension window IDs; browser-scoped composite already exists. Note window IDs are local session integers and can collide across profiles (observed in Firefox), so they must remain browser-instance scoped.
- `group_id`: available as numeric tabGroups ID scoped to browser context; same raw ID can appear in multiple windows/workspace mirrors under Zen sync; not unique enough alone.
- Even if `workspace_id` were injected, two mirrored windows in the same workspace would still expose the same raw `group_id` and different WebExtension tab IDs; there is no public canonical/mirror identity or mapping from logical tab to mirror tabs. A tuple with both window and group distinguishes the two physical entries but does not tell which is canonical, which updates/removals are safe, or whether a command targeting one should affect both. A workspace-only logical group merging mirrors would need a defined mirror policy and stable logical tab/group IDs from Zen.
- Lifecycle questions unanswered by public APIs: workspace create/delete/rename, moving a tab/window between workspaces, window sync enable/disable at runtime, mirrored event deduplication, restart/session restore mapping, active-workspace switches. Observing internal code is insufficient to declare a stable contract.

**Conclusion:** Do not add a speculative `workspace_id` field to `Tab`/`NativeTabGroup` or protocol v1. It would be a source-of-truth lie for Chromium/Firefox, unpopulatable from Zen WebExtensions, and would not resolve canonical/mirror identity even if populated internally.

## 7. Root cause analysis of BUG-056

**[Verified experimentally + inferred from installed Zen 1.28b source/current BloodyTabs implementation]**

1. Zen's default full cross-window workspace sync (`ZenWindowSync`, merged in Zen 1.18 era; runtime `zen.window-sync.enabled=true`) replicates workspace tabs and tab-group DOM elements into all synced windows. Each replicated tab is a real separate `MozTabbrowserTab`/WebExtension native tab with its own numeric WebExtension `tab.id` (`tabTracker.getId(nativeTab)`), but sync keeps logical attributes/DOM identity aligned (internal tab ID/group ID/workspace attribute). 
2. Chromium/Firefox `tabGroups.query()` and `tabs.Tab.groupId` expose the same raw numeric group ID in each mirrored window; the browser's WebExtension model has no workspace or mirror-linking field. Thus `NativeTabGroup` records have same `(browser_id, local group id)` but different `window_id`.
3. Ephemeral/mirror events: tab removals/ungrouping can affect counterpart tabs; cross-window `tabs.move` can target/return the mirror counterpart and fire `onMoved` in both windows without normal detach/attach; group metadata updates may apply inconsistently across windows (observed title/color divergence in one run).
4. BloodyTabs' protocol currently scopes groups by `(browser_id, group_id)` for identity and carries `window_id` in metadata, but `tab_group_removed` and group commands carry only `group_id` (no workspace/canonical identity). Existing BUG-060 hardening stores duplicate window records and rejects ambiguous update/remove/add/rename/collapse/expand actions explicitly. That prevents wrong-target operations but cannot represent a single logical group or tell whether an operation should apply to one mirror or all.
5. Without a public workspace/mirror identity from Zen, any client-side resolution (dedupe by URL/title, pick first/last window, treat same group ID as canonical) would be heuristic and could hide real tabs, mis-target a window, or corrupt mirrored state. Current pass-through + ambiguity blocking is the honest safe behavior.

## 8. Whether BUG-056 can be fixed reliably

**No reliable fix in BloodyTabs with supported Zen 1.28b WebExtension APIs.** **[Verified experimentally + inferred from installed source/current architecture]**

- Workspace ID not exposed; no public API for inactive-workspace enumeration or canonical/mirror identity.
- Adding `(browser_instance_id, workspace_id, window_id, group_id)` would require upstream Zen API work and defined semantics for mirror groups/tabs, not just a field addition. Even with a workspace UUID, duplicate raw group IDs across windows in the same workspace remain ambiguous without canonical/mirror identity and operation policy.
- Depending on internal `gZenWorkspaces`/`gZenWindowSync` DOM/chrome APIs is explicitly unacceptable for stable production support (unstable internals, privileged access not available to normal extension code without unsupported hacks, breaks browser-neutral thin adapter boundary).
- **Recommended status:** keep BUG-056 open/experimental; keep current ambiguity blocking and exact-window duplicate storage; keep documents recommending `zen.window-sync.enabled=false` for deterministic per-window/native group behavior. Track upstream Zen requests for a workspace/mirror WebExtension API. Revisit only after an official API exposes stable workspace IDs, logical tab/group/mirror identity, and clear event/command semantics with real test coverage.
- A possible narrow mitigation (not a fix) is clearer UI wording/mitigation doc; do not silently deduplicate or disable workspace sync automatically.

## 9. Whether BUG-057 should remain a limitation or be addressed

**Recommendation: keep BUG-057 as a documented limitation for cross-instance move/reorder.** **[Inferred from experiments + architecture analysis]**

- Native cross-instance/profile/family tab move does not exist in WebExtension APIs; implementing “move” as URL recreation + source close would violate user expectations of identity/history/session preservation and introduce destructive partial-failure risk.
- Existing mixed-browser move/reorder skip behavior is explicit, selection-preserving, and prevents wrong-target mutation. Keep it.
- If cross-browser convenience is desired, scope a **separate future explicit Copy-to-browser capability** (Design C), not a change to `MoveSequence` or `Move` picker semantics. It must be capability-gated, destination browser/window explicit, source preserved, and honest about properties lost. BUG-057 can remain the historical move/reorder skip limitation; document the copy feature separately rather than repurposing BUG-057.

## 10. Recommended architecture

### 10.1 Immediate / M14 outcome

- No production implementation. Preserve all current safeguards and BUG-056/BUG-057 meanings.
- Keep `move_tab` and `move_tab_to_new_window` strictly same-instance; keep move picker window targets source-browser-scoped; keep mixed-selection skip reporting.
- Keep Zen duplicate-group ambiguity rejection and exact-window group storage; keep Zen experimental documentation and `zen.window-sync.enabled=false` guidance.
- Optionally add a short doc/UX clarification later that cross-instance move is not supported because WebExtensions are profile/process-scoped (documentation only, no behavior change).

### 10.2 Future safe feature: explicit Copy-to-browser (Design C, suggested next milestone only if prioritized)

- Core orchestrator (`core/copy.blood` or `TransferSequence`/`CopySequence`, separate from `MoveSequence`) owns an explicit copy operation from source browser/tab(s) to destination browser + destination window (existing windows first; optionally new window later if a capability is added).
- Preflight requires:
  - source browser connected and selected source tab exists, URL is known/non-empty (or explicit copy of new-tab state? reject if URL unavailable);
  - destination browser connected and supports new `tab_create`/copy-recreate capability;
  - explicit destination window selected; destination supports pinned/etc as advertised;
  - no silent action on disconnected/grace-cached source or destination; disconnected source target rejected with clear reason (cached URL is stale).
- Destination adapter executes a new capability-gated create-tab command with URL plus supported desired properties (`pinned`, destination `window_id`, optional `index`, `active:false` default, optional `discarded`/`title` only if capability, optional explicit `cookieStoreId` only with permission/identity policy—likely initially omit containers).
- Core waits for correlated command response containing created destination tab identity and/or authoritative `TabCreated` event; only confirms after browser-observed created tab. On success, source remains untouched; status explicitly says copied/recreated, not moved.
- Optional group copy is separate/explicit: create destination tab first, then user/destination chooses group (existing or create with title/color if destination capability); partial group failure leaves the copied tab open and reports partial result; never silently move source.
- Batch copy uses existing pending/batch caps/timeouts/selection retention (source marks remain; do not consume marks on copy success unless product explicitly chooses; likely retain selection), and has clear cap/pacing to avoid creating thousands of tabs without user confirmation.
- No cross-instance `ReplacedTabAlias` or global aliases. Destination created tab is a distinct scoped identity; optional temporary result mapping for status only, never auto-selection/close source.

### 10.3 Future staged transfer (Design D, lower priority / likely not default)

- If ever requested, separate command `copy_tab_and_close_source` with explicit warning that it recreates URL rather than moving native tab and can leave duplicate/unknown state on partial failure.
- Phase state machine: `Preflight` → `CreatingDestination` → `DestinationConfirmed` → `ClosingSource` → `Completed` / `FailedDestination` / `Partial`.
- Never dispatch source close before destination create response and at least one authoritative confirmation of created destination tab (and perhaps desired properties) are confirmed. If destination creation fails/times out, source stays untouched.
- If source close fails after destination success: leave destination open (unknown source state cannot be safely rolled back), report explicit duplicate/partial failure; user decides cleanup. Optional rollback close of destination only if destination still connected and source state unchanged? Safer not automatic; propose explicit user action.
- Disconnect during `CreatingDestination`: destination pending fails; source untouched; no retry loop without user confirmation.
- Disconnect during `ClosingSource`: destination remains; report source state unknown/duplicate risk; do not fabricate source closure.
- Disconnect/grace semantics use M13 lifecycle: both operations require connected; grace-cached source is not sufficient for close. Retirement clears pending transfer sequence for retired browser; destination disconnect fails pending copy; source disconnect fails pending close and leaves destination tab.
- This design remains not equivalent to native move; likely not worth implementing unless explicit user need after Design C.

### 10.4 Workspace identity future architecture (only if Zen upstream provides it)

- If Zen ships a supported extension API exposing stable workspace ID and logical tab/group/mirror identity:
  - Add optional additive fields (`workspace_id` on BrowserConnected/Tab/NativeTabGroup? or separate workspace list model) only with explicit capability flag (e.g. `workspace_identity`) and default omitted/absent for Chromium/Firefox.
  - Define identity semantics: browser-scoped workspace ID, browser/workspace-scoped logical group identity, canonical/mirror tab identity or mapping, event ordering/dedup, workspace create/delete/move/close behavior, restart/session restoration, and command semantics for mirrored objects.
  - Do not treat `(workspace_id, window_id, group_id)` as sufficient until mirror/canonical policy and command targeting are specified by upstream behavior. Consider whether commands need both logical group ID and target window/mirror or whether upstream API handles all mirrors atomically.
  - Keep protocol v1 compatibility/capability gating; add tests across sync on/off, workspace switches, mirrored events/removals/restarts. Until then, no field/model change.

## 11. Proposed data model and identity semantics

### 11.1 Current identity model (keep)

- Browser instance: `browser_id` opaque adapter identity, explicitly not family-derived.
- Tab reference: raw `tab_id` only when unambiguous in single browser; composite `browser_id|tab_id` for duplicate raw IDs/cross-browser selection; `find_tab_index_for_browser` always owner-scoped when browser context known.
- Window reference: adapter-scoped `window_id` (composite prefix) + browser ID; never raw numeric global ID.
- Native group record: `(browser_id, window_id, group_id)` exact-window identity; group commands currently carry browser-scoped group ID and core validates target/ambiguity.
- Pending operation: single owning `browser_id`, request ID, selection refs; per-owner confirmation; M13 lifecycle handles disconnect/retire.

### 11.2 Proposed copy model (future, not implemented)

```text
Capabilities:
  tab_create (or copy_recreate_capability) default false
  tab_create_pinned / tab_create_discarded_title maybe coarse capability or explicit flags
  tab_create_group? not in v1 initially

CreateTab command (routed to destination browser):
  url: str
  window_id: str (browser-scoped destination window; required initially)
  index: Option<u64>
  active: bool (default false)
  pinned: bool (optional)
  discarded: Option<bool> / title: Option<str> (only Firefox-like capability; separate flags)
  cookieStoreId: Option<str> (not initially; requires newer permissions/policy)

CommandResponse optional created result:
  created_tab_id: Option<str> (destination browser-scoped or raw with source browser known)
  created_window_id: Option<str>
  or authoritative TabCreated event matched by request correlation / URL? Prefer explicit response identity + event confirmation.

CopySequence (core future):
  id, source_browser_id, source_selection_ids, destination_browser_id,
  destination_window_id, desired_index, desired_pinned, desired_active,
  phase, pending_request_ids, created_tab_ids, status/error details
```

- Copy sequencing stays outside `MoveSequence` to avoid changing same-instance move semantics and mixed-selection skip behavior.
- Destination created tab IDs are new owner-scoped identities; no alias maps source ID to destination ID globally; optional transient status mapping only.
- Workspace fields: do not add any until upstream public source-of-truth exists; if ever added, keep browser-scoped opaque strings and mirror-aware identity per section 10.4.

## 12. Proposed protocol and capability changes, if any

**For M14: none.** No protocol version/field/message/capability added.

Future if Copy-to-browser is approved:

- Add new capability flag(s) default `false`, emitted only by adapters that can actually implement create/recreate; older adapters remain false; protocol version can remain v1 additive with capability gating consistent with M12 group additions, or consider a protocol version increment if a breaking contract is desired; document clearly. Because current strict validators reject unknown message types, core must never send new commands to old adapters (gate on capability).
- Add capability-gated `CreateTab` command and optional `CommandResponse` created-tab result (or separate response field); keep existing `MoveTab`/`MoveTabToNewWindow` unchanged; no overloading `move_tab` with destination browser.
- Optional property capabilities for pinned/active/discarded-title/group/container so core knows exactly what can be preserved before showing UI claims; never advertise unsupported.
- Protocol tests: validators for new fields/messages; old strict validator compatibility; `protocol_compat_smoke.py` Node validation; protocol docs update.
- Workspace protocol fields only if upstream supported API exists; new capability flag and additive optional fields; until then no workspace_id in wire model.

## 13. Pending-operation and failure-handling design (future copy/transfer)

- Preflight errors: disconnected/retired source or destination, unknown/empty URL, unsupported destination capability, invalid/closed destination window, ambiguous duplicate raw IDs not resolvable -> reject with explicit error/status; no outbound command.
- Copy command pending:
  - One pending create operation owned by destination browser with request ID; timeout 5 s default (maybe tunable for slow browser? copy should be light); disconnect -> fail pending; source unchanged.
  - Confirm only after destination command response + authoritative `TabCreated`/snapshot evidence (need request correlation fields; created result from response may identify destination tab; event confirms actual state). If event arrives before response, store observed candidate but only confirm once identity confirmed; mirrors/pending patterns similar existing restore/group confirmation.
  - Partial property failure (e.g. pinned/group update fails after tab created): destination tab remains open and real; report partial result with exact created tab/window identity; do not claim full copy; source untouched. Cleanup/close destination on failure only if identity known and safe; default keep destination visible (no silent disappearance) or offer explicit cleanup; decide in milestone design.
  - Duplicate URL/title tabs are allowed; create response/event IDs disambiguate; never match created tab by URL heuristics alone.
- Staged transfer (if ever):
  - `CopySequence` phases and pending ops: create destination first; source close only after explicit create confirmation and desired properties; one pending at a time or correlated request IDs; prefer fail-safe no automatic source close on any uncertainty.
  - Source close confirmation requires authoritative `TabClosed`/snapshot removal from source; if close command fails/timeouts/disconnects after source might have closed, report uncertain/duplicate and never claim success.
  - Destination disappears after source close -> destination absence event; report failure/partial; no rollback possible; selection/marks remove source only on confirmed close; destination selection not stolen unless user opted in.
  - Aliases: no global source→destination alias; use temporary sequence result; never map destination events/tab updates to source ID.
  - Disconnect/grace: M13 lifecycle retires pending sequence state; source/destination grace cached tabs cannot be used for close/create; destination reconnect does not auto-retry an in-flight copy without user action.
  - Batch cap: respect `MAX_PENDING_OPERATIONS` 256, bulk selection cap, explicit confirmation for large batches; paced sequential/limited parallel creates to avoid browser event storms; partial success per tab; retry only failed/uncreated tabs, not duplicates.

## 14. Security and data-loss considerations

- **Cross-profile data boundary:** copying a URL sends it to another browser/profile with different cookies, auth, extensions and network context; logging out/in or exposing sensitive URLs (tokens in query/fragment) is possible. Copy must be explicit, destination-visible, and never transfer cookies/session/local storage. Firefox containers are separate cookie stores and must not be silently switched; cross-profile container IDs are not portable.
- **URL schemes/privileged URLs:** `tabs.create` rejects privileged/forbidden schemes differently by browser (Firefox restrictions documented); copy must surface failures and not attempt to bypass via privileged scripts.
- **Wrong-target/potential data loss:** raw ID collisions across profiles (observed Firefox) make cross-instance raw IDs dangerous; keep composite scoping and never allow a destination adapter to accept a foreign source ID. Never send browser B tab/window/group IDs to adapter A. Validate destination window ownership in adapter before browser call.
- **Destructive auto-close:** removing source before destination is confirmed risks data loss; removing source after confirmed destination can still fail/leave duplicate; no silent retry that could close a different tab. Never reuse `ClosedTab`/restore assumptions across instances.
- **Duplicate/ambiguous raw IDs:** copy selection uses source scoped refs; destination created tab gets new owner-scoped ID; no global alias; destination adapter must not resolve source raw ID.
- **Browser quirks:** Chromium unpins on cross-window move and rejects `discarded` create; Firefox silently no-ops invalid pinned move and requires cookies permission/identity for containers; `tabs.group` can move tabs across windows into group's window (must keep BloodyTabs same-window validation). Never assume a browser API rejected cross-window/group operation just because docs imply ordering; verify authoritative events/results.
- **Zen/workspace:** internal `gZenWorkspaces`/DOM access is unavailable/unstable; do not scrape or rely on workspace UUIDs/DOM attributes in shipped adapter; mirrored removals can remove counterpart tabs and groups (data loss if heuristic editing); keep ambiguity blocking.

## 15. Required mock and real-browser tests (for future implementation; none added for M14)

### Mock/deterministic tests

- New capability false by default; copy command not emitted when destination capability false; clear unsupported status.
- Preflight rejection for disconnected source/destination, grace-cached source, unknown window, missing URL, ambiguous source refs.
- Destination create response + `TabCreated` ordering (event-before-response, response-before-event, duplicate event), destination timeout/failure/error source isolation.
- Partial property failure (create succeeds, pin/group update fails) reporting/selection/status; no source mutation on copy.
- Duplicate URL/title created tabs with distinct IDs; no URL-based correlation heuristics.
- Batch copy cap/partial failure/selection retention; copied destination IDs owner-scoped; no cross-instance global alias.
- Staged transfer failures (if implemented): destination fail leaves source; source close fail after destination success reports partial/duplicate; source/destination disconnect before/after each phase; reconnect/grace no auto retry; retirement cleans pending.
- Protocol validation for new messages/fields; old adapters reject unknown types if mistakenly addressed; capability gating.
- Existing BUG-056/060 ambiguity regression tests remain; no false dedupe.

### Real-browser tests (temporary profiles/HOME only, as existing harnesses)

- Chromium single profile: copy between two windows; preserve URL, pinned creation, index/active choices; verify `discarded` unsupported and group recreation partial path; no source change; events/IDs; multi-profile destinations.
- Chromium multi-profile: copy source profile A tab to destination profile B window; verify distinct browser IDs/scoped IDs, no foreign ID command, destination URL loads under B's session; target/reject closed window; pending/disconnect.
- Firefox single/multi-window: copy URL, pinned, optional discarded+title; container tests with/without cookies/contextualIdentities permissions, existing vs missing container; rejected privileged URL; group recreation separate; verify source untouched.
- Firefox multi-profile: destination container mapping mismatch/error, ID collision safety; two profiles concurrently.
- Zen: assert workspace ID unavailable via WebExtension; query active-workspace behavior; test sync on/off duplicate group IDs; confirm existing ambiguity blocking remains; ensure copy UI does not claim workspace preservation. If upstream Zen adds API, test workspace/restart/mirror semantics explicitly.
- Existing real-browser/PTY regression suites must remain passing; no changes to current behavior in M14.

## 16. Performance and resource implications

- **Copy-to-browser (Design C):** per-tab operation is a small protocol command/response + one destination tab creation/load; network/page load dominates browser resources, not BloodyTabs. Core must cap batch size (`MAX_PENDING_OPERATIONS` 256) and avoid creating hundreds of tabs atomically; sequential/paced or explicit limit avoids event bursts/UI load. No new persistent storage or polling; no impact on existing same-instance move/reorder or idle paths. **[Inferred from current architecture]**
- **Staged transfer (D):** adds a second command/close round trip and pending sequence state; failure paths more numerous; no meaningful CPU cost but higher complexity/data-loss risk. **[Inferred]**
- **Workspace identity (future):** if upstream API exposes workspace fields, snapshot/tab group payloads grow modestly per tab/group; filtering/maps need browser-scoped workspace key; no polling if event-driven; protocol validation/snapshot benchmarks must be extended. Not implementable now. **[Inferred]**
- M13 resource bounds (bridge connections/queues/frame limits) and disconnect/retirement lifecycle remain unaffected by M14 recommendations. **[Inferred from M13 implementation]**

## 17. Backward compatibility

- Existing protocol v1 and adapters remain unchanged in M14; Chromium/Firefox/Zen behavior and current tests remain untouched.
- Future copy capability must be additive and capability-gated (default false); older adapters never receive new messages. Existing same-instance `move_tab`/`move_tab_to_new_window`/group semantics unchanged.
- No workspace field/protocol change until Zen/upstream exposes reliable public API; Chromium/Firefox must not be affected by Zen-specific opt-in capability.
- Existing BUG-056 ambiguity safeguards and BUG-057 skip semantics preserved; existing mock/real harness profiles remain temporary only.
- Extension permission changes (e.g., `cookies`/`contextualIdentities`) must be minimal, explicit, separately justified, and require extension reload; not recommended as part of a first copy slice unless container copy is explicitly requested.

## 18. Explicit non-goals

- No native cross-profile/cross-process/cross-browser tab move (not provided by WebExtensions).
- No transfer of cookies, localStorage, session history, authentication state, page memory, form/POST state, or browser profile identity.
- No automatic source-tab closure or automatic retry/duplicate cleanup in default copy behavior.
- No heuristic Zen mirror deduplication, no reliance on internal `gZenWorkspaces`/DOM attributes in production, no workspace field added speculatively.
- No changes to BUG-056/BUG-057 historical meaning or silent closure of either.
- No implementation in M14; no protocol/version/change; no dependency additions; no unrelated refactoring.

## 19. Implementation milestones and dependencies (future, only if prioritized)

1. **M14 investigation (this):** review/approve report; decide whether explicit Copy-to-browser is desired and whether staged close-source is out of scope. **(Complete when report accepted.)**
2. **Upstream Zen dependency (for BUG-056 only):** file/track request for stable workspace/mirror WebExtension API; cannot schedule fix locally until available. Meanwhile keep mitigation/docs.
3. **Optional M15 Design-C prerequisite:** define new capability/command/response contract and identity/failure semantics; update protocol/core/mock tests; no UI yet.
4. **Optional M15 adapter copy slice:** Chromium/Firefox `tab_create` capability + browser tests; validate pinned/index/active/URL and explicit partial property failures; Firefox optional discarded/title (container copy later separately).
5. **Optional M15 TUI copy action:** explicit copy-to-browser picker/confirmation separate from Move, status wording “Copy/recreate”, pending/selection tests, mock/PTY + real PTY.
6. **Deferred Design D:** only after C is stable and user need is confirmed; explicit confirmation/warnings, failure semantics, tests; likely separate milestone.
7. **Deferred workspace identity:** only after upstream Zen public API; then additive protocol/capability/data model/events/tests across sync on/off, restart, workspace lifecycle; no speculative work before.

## 20. Unresolved questions and confidence levels

| Question / statement | Status / confidence |
| --- | --- |
| No native cross-profile/cross-family WebExtension tab move | **High** — verified experimentally on Chromium 159/Firefox 162 + official docs/source |
| Raw local IDs can collide across profiles and address wrong local tab/window | **High** — verified on two Firefox profiles (both tab 1/window 1); Chromium foreign IDs rejected in our test |
| URL recreation loses identity/history/session/opener/group and cannot be called equivalent move | **High** — confirmed by API docs + experiments; exact history/POST/session preservation inside `tabs.duplicate` not exhaustively tested |
| Chromium cross-window move unpins pinned tabs | **High** for Chromium 159 verified; **medium** whether all Chromium versions/OS behave identically — official docs only state ordering restriction, not unpin behavior; treat as observed version behavior and confirm on target builds |
| Firefox cross-window pinned move preserves pin only at valid pinned index; invalid index silently no-ops with `[]` | **High** — verified experimentally + MDN docs ordering note |
| Firefox container same-profile cross-window move preserves `cookieStoreId`; cross-profile requires matching identity/permissions | **High** same-profile verified; cross-profile matching policy/product need unverified |
| Zen 1.28b no workspace extension API; active-workspace-only `tabs.query` | **High** — verified extension key/API probe + official/source evidence; may change in future Zen |
| Zen workspace UUID persists across restart | **Medium-high** for controlled test same profile (verified once); internal session format, not public guarantee; full tab/workspace restore semantics unverified |
| Zen mirror/group operations (update/ungroup/remove) exact propagation/timing | **Medium** — verified specific cases; metadata update coloring was inconsistent in one run; need repeated cross-window tests before any reliance |
| `(browser, workspace, window, group)` sufficient for stable identity | **Low / rejected for now** — missing public workspace ID and canonical/mirror identity; needs upstream semantics |
| Cross-instance copy UX/confirmation design | **Unverified / product decision** needed (copy-only vs staged close-source; selection/active/group copy policy) |
| Session/history preservation via `tabs.duplicate` or sessions.restore across instances | **Unverified** — APIs are profile-local; no cross-profile restoration path observed/documented; not needed for recommendation |

## Appendix — Experiment method and evidence summary

- Temporary experiment extension and native-message collector lived under `/tmp/opencode/m14`; no repository files were modified. Each browser ran with temporary profile/HOME/extension installed temporarily (Chromium `--load-extension`; Firefox/Zen `Addon:Install` via Marionette), local HTTP test pages only, and was terminated after measurement.
- Temporary JSON result files (not committed) recorded API namespaces, tab/group/window objects, move/create/duplicate results and event sequences. Key raw observations quoted in sections 3–7 came from these runs.
- Installed Zen 1.28b source was inspected from `/opt/zen-browser-bin/browser/omni.ja` (`modules/zen/ZenSpaceManager.mjs`, `ZenWindowSync.sys.mjs`, patched `ext-browser.js`/`ext-tabs.js`) solely to understand root cause; internal APIs are explicitly not recommended as production dependencies.
- Existing repository tests/code were read without modification; no browser profile or user data outside temporary directories was touched.
