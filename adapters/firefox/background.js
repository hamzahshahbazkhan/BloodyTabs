'use strict';

// Shared thin adapter for Firefox and Zen Browser (Gecko). The manifest is
// MV3 with background.scripts because Gecko 162 still rejects background.service_worker.
const browserApi = globalThis.browser || globalThis.chrome;

// Thin Chromium adapter for BloodyTabs. It only translates Chrome tab/window
// APIs to the versioned v1 protocol; all application logic stays in Blood.

const PROTOCOL_VERSION = 1;
const HOST_NAME = 'com.bloodytabs.host';
const RECONNECT_ALARM = 'bloodytabs-reconnect';
const RECONNECT_DELAY_MS = 1000;
const EXTENSION_VERSION = '0.2.0';
const ADAPTER_NAME = `bloodytabs-firefox-adapter/${EXTENSION_VERSION}`;
const BROWSER_NAME = 'Firefox';

let activeConnection = null;
let browserIdPromise = null;
let outputQueue = Promise.resolve();
let reconnectTimer = null;
let reconnectAlarmArmed = false;

let groupCapabilities = {
  membership: false,
  metadata: false,
  create: false,
  remove: false,
  add_tabs: false,
  remove_tabs: false,
  update_title: false,
  update_color: false,
  collapse: false,
  expand: false,
};
let groupCapabilitiesPromise = null;
let groupCapabilitiesResolved = false;
let restoreCapability = false;

function windowsCreateAvailable() {
  return typeof browserApi.windows !== 'undefined'
    && browserApi.windows !== null
    && typeof browserApi.windows.create === 'function';
}

function sessionsAvailable() {
  return typeof browserApi.sessions !== 'undefined'
    && browserApi.sessions !== null
    && typeof browserApi.sessions.getRecentlyClosed === 'function'
    && typeof browserApi.sessions.restore === 'function';
}

function hasListener(value, name) {
  return !!value && !!value[name] && typeof value[name].addListener === 'function';
}

async function detectGroupCapabilities() {
  const tabsApi = browserApi.tabs;
  const tabGroupsApi = browserApi.tabGroups;
  let permission = !!tabGroupsApi;
  if (browserApi.permissions && typeof browserApi.permissions.contains === 'function') {
    try {
      const granted = await browserApi.permissions.contains({ permissions: ['tabGroups'] });
      if (typeof granted === 'boolean') permission = granted;
    } catch (_) {
      // Fall back to API object presence when the permissions API is unavailable.
    }
  }
  const canGroup = !!tabsApi && typeof tabsApi.group === 'function';
  const canUngroup = !!tabsApi && typeof tabsApi.ungroup === 'function';
  let membership = false;
  if (tabsApi && typeof tabsApi.query === 'function') {
    try {
      const sample = await tabsApi.query({});
      if (Array.isArray(sample) && sample.length > 0) {
        membership = sample.some((tab) => tab
          && typeof tab.groupId === 'number'
          && Number.isSafeInteger(tab.groupId));
      } else {
        membership = canGroup || canUngroup;
      }
    } catch (_) {
      membership = canGroup || canUngroup;
    }
  } else {
    membership = canGroup || canUngroup;
  }
  const metadata = permission
    && !!tabGroupsApi
    && typeof tabGroupsApi.get === 'function'
    && typeof tabGroupsApi.query === 'function'
    && hasListener(tabGroupsApi, 'onCreated')
    && hasListener(tabGroupsApi, 'onUpdated')
    && hasListener(tabGroupsApi, 'onRemoved');
  const canUpdate = metadata && typeof tabGroupsApi.update === 'function';
  // Removing a group means ungrouping its members and requires metadata
  // discovery/events plus membership and tabs.ungroup. Never advertise it
  // when metadata capability is unavailable.
  const canRemoveGroup = metadata && canUngroup && membership;
  groupCapabilities = {
    membership,
    metadata,
    create: canGroup && membership,
    remove: canRemoveGroup,
    add_tabs: canGroup && membership,
    remove_tabs: canUngroup && membership,
    update_title: canUpdate,
    update_color: canUpdate,
    collapse: canUpdate,
    expand: canUpdate,
  };
  groupCapabilitiesResolved = true;
  return groupCapabilities;
}

async function refreshGroupCapabilities() {
  groupCapabilitiesPromise = detectGroupCapabilities();
  return await groupCapabilitiesPromise;
}

async function ensureGroupCapabilities() {
  if (groupCapabilitiesResolved) return groupCapabilities;
  if (!groupCapabilitiesPromise) groupCapabilitiesPromise = detectGroupCapabilities();
  await groupCapabilitiesPromise;
  return groupCapabilities;
}

function capabilities() {
  return {
    tab_events: true,
    tab_snapshot: true,
    activate_tab: true,
    close_tab: true,
    move_tab: true,
    move_tab_to_new_window: windowsCreateAvailable(),
    pin_tab: true,
    discard_tab: true,
    focus_window: true,
    restore_closed: restoreCapability,
    resource_metrics: false,
    host_metrics: false,
    favicon_metadata: true,
    last_accessed: true,
    tab_group_membership: groupCapabilities.membership,
    tab_group_metadata: groupCapabilities.metadata,
    tab_group_create: groupCapabilities.create,
    // Defense in depth: emitted remove capability always requires metadata.
    tab_group_remove: groupCapabilities.remove && groupCapabilities.metadata,
    tab_group_add_tabs: groupCapabilities.add_tabs,
    tab_group_remove_tabs: groupCapabilities.remove_tabs,
    tab_group_update_title: groupCapabilities.update_title,
    tab_group_update_color: groupCapabilities.update_color,
    tab_group_collapse: groupCapabilities.collapse,
    tab_group_expand: groupCapabilities.expand,
  };
}

let browserFamilyPromise = null;

async function getBrowserFamily() {
  if (!browserFamilyPromise) {
    browserFamilyPromise = (async () => {
      try {
        const info = await browserApi.runtime.getBrowserInfo();
        if (info && info.zen) return 'zen';
      } catch (_) {
        // Older Gecko builds may not expose getBrowserInfo.
      }
      return 'firefox';
    })();
  }
  return browserFamilyPromise;
}

async function getBrowserName() {
  return (await getBrowserFamily()) === 'zen' ? 'Zen Browser' : 'Firefox';
}

async function getBrowserId() {
  if (!browserIdPromise) {
    browserIdPromise = (async () => {
      const family = await getBrowserFamily();
      let token = null;
      let sessionStorage = null;
      try {
        sessionStorage = browserApi.storage && browserApi.storage.session
          ? browserApi.storage.session
          : null;
      } catch (_) {
        sessionStorage = null;
      }
      if (sessionStorage && typeof sessionStorage.get === 'function') {
        try {
          const stored = await sessionStorage.get('browserInstanceToken');
          if (stored && typeof stored.browserInstanceToken === 'string' && stored.browserInstanceToken.length > 0) {
            token = stored.browserInstanceToken;
          }
        } catch (_) {
          // Fall through to a fresh browser-session identity.
        }
      }
      if (!token) {
        token = typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
        if (sessionStorage && typeof sessionStorage.set === 'function') {
          try {
            await sessionStorage.set({ browserInstanceToken: token });
          } catch (_) {
            // Session storage can be unavailable in unusual host configurations.
          }
        }
      }
      return `${family}-${token}`;
    })();
  }
  return browserIdPromise;
}

const TRACKED_TABS_KEY = 'trackedTabIds';

let trackedTabIds = null;
let trackedTabsLoadPromise = null;
let trackedTabsPersistQueue = Promise.resolve();

function sessionStorageArea() {
  try {
    return browserApi.storage && browserApi.storage.session && typeof browserApi.storage.session.get === 'function'
      ? browserApi.storage.session
      : null;
  } catch (_) {
    return null;
  }
}

function ensureTrackedTabsLoaded() {
  if (!trackedTabsLoadPromise) {
    trackedTabsLoadPromise = (async () => {
      const ids = new Set();
      const area = sessionStorageArea();
      if (area && typeof area.get === 'function') {
        try {
          const stored = await area.get(TRACKED_TABS_KEY);
          const list = stored && Array.isArray(stored[TRACKED_TABS_KEY]) ? stored[TRACKED_TABS_KEY] : [];
          for (const id of list) {
            if (typeof id === 'number' && Number.isSafeInteger(id) && id >= 0) ids.add(id);
          }
        } catch (_) {
          // Fall back to the in-memory set only.
        }
      }
      trackedTabIds = ids;
      return ids;
    })();
  }
  return trackedTabsLoadPromise;
}

function persistTrackedTabs() {
  const snapshot = trackedTabIds ? Array.from(trackedTabIds) : [];
  const area = sessionStorageArea();
  if (!area || typeof area.set !== 'function') return Promise.resolve();
  trackedTabsPersistQueue = trackedTabsPersistQueue.then(async () => {
    try {
      await area.set({ [TRACKED_TABS_KEY]: snapshot });
    } catch (_) {
      // Tracking is an optimization for Zen; in-memory tracking still works.
    }
  });
  return trackedTabsPersistQueue;
}

async function trackTabId(localId) {
  if (typeof localId !== 'number' || !Number.isSafeInteger(localId) || localId < 0) return;
  if ((await getBrowserFamily()) !== 'zen') return;
  const ids = await ensureTrackedTabsLoaded();
  if (!ids.has(localId)) {
    ids.add(localId);
    await persistTrackedTabs();
  }
}

async function untrackTabId(localId) {
  if (typeof localId !== 'number' || !Number.isSafeInteger(localId) || localId < 0) return;
  if ((await getBrowserFamily()) !== 'zen') return;
  const ids = await ensureTrackedTabsLoaded();
  if (ids.delete(localId)) {
    await persistTrackedTabs();
  }
}

async function activeTabIdsForWindow(windowId) {
  let windowTabs;
  try {
    windowTabs = await browserApi.tabs.query({ windowId });
  } catch (_) {
    return null;
  }
  if (!Array.isArray(windowTabs)) return null;
  const ids = new Set();
  for (const tab of windowTabs) {
    if (tab && typeof tab.id === 'number' && Number.isSafeInteger(tab.id) && tab.id >= 0) {
      ids.add(tab.id);
    }
  }
  return ids;
}

async function rejectZenTabOutsideActiveWorkspace(conn, requestId, browserId, tab, action) {
  if ((await getBrowserFamily()) !== 'zen') return false;
  const activeIds = await activeTabIdsForWindow(tab.windowId);
  if (activeIds && activeIds.has(tab.id)) return false;
  await commandFailure(conn, requestId, commandError(
    'command_failed',
    `cannot ${action} outside the active Zen workspace; switch to its workspace first`,
    tabIdFor(browserId, tab.id),
  ));
  return true;
}

function tabIdFor(browserId, localTabId) {
  return `${browserId}:tab:${localTabId}`;
}

function windowIdFor(browserId, localWindowId) {
  return `${browserId}:win:${localWindowId}`;
}

function parseLocalId(browserId, value, kind) {
  if (typeof value !== 'string') return null;
  const prefix = `${browserId}:${kind}:`;
  if (!value.startsWith(prefix)) return null;
  const tail = value.slice(prefix.length);
  if (!/^\d+$/.test(tail)) return null;
  const parsed = Number(tail);
  return Number.isSafeInteger(parsed) ? parsed : null;
}

function domainFromUrl(url) {
  if (typeof url !== 'string' || url.length === 0) return null;
  try {
    const parsed = new URL(url);
    return parsed.host ? parsed.host : null;
  } catch (_) {
    return null;
  }
}

function booleanOrNull(value) {
  return typeof value === 'boolean' ? value : null;
}

function toProtocolTab(tab, browserId) {
  const favicon = typeof tab.favIconUrl === 'string' && tab.favIconUrl.length > 0
    ? { url: tab.favIconUrl, mime_type: null, width: null, height: null }
    : null;
  const loading = tab.status === 'loading' ? true : (tab.status === 'complete' ? false : null);
  const mapped = {
    id: tabIdFor(browserId, tab.id),
    browser_id: browserId,
    window_id: windowIdFor(browserId, tab.windowId),
    // Chromium/GECKO can report index -1 (TAB_INDEX_NONE) while a tab is
    // detached mid cross-window move. Protocol index is optional u64; null
    // means "no known index yet" and avoids emitting invalid negative indices.
    index: typeof tab.index === 'number' && Number.isSafeInteger(tab.index) && tab.index >= 0 ? tab.index : null,
    title: typeof tab.title === 'string' ? tab.title : null,
    url: typeof tab.url === 'string' ? tab.url : null,
    domain: domainFromUrl(tab.url),
    favicon,
    active: booleanOrNull(tab.active),
    pinned: booleanOrNull(tab.pinned),
    discarded: booleanOrNull(tab.discarded),
    audible: booleanOrNull(tab.audible),
    loading,
    last_accessed_ms: typeof tab.lastAccessed === 'number' && Number.isFinite(tab.lastAccessed) ? Math.trunc(tab.lastAccessed) : null,
    metrics: null,
  };
  if (groupCapabilities.membership
      && typeof tab.groupId === 'number'
      && Number.isSafeInteger(tab.groupId)
      && tab.groupId >= 0) {
    mapped.group_id = groupIdFor(browserId, tab.groupId);
  }
  return mapped;
}

function groupIdFor(browserId, localGroupId) {
  return `${browserId}:grp:${localGroupId}`;
}

function toProtocolGroup(group, browserId) {
  if (!group || typeof group !== 'object') return null;
  if (typeof group.id !== 'number' || !Number.isSafeInteger(group.id) || group.id < 0) return null;
  if (typeof group.windowId !== 'number' || !Number.isSafeInteger(group.windowId) || group.windowId < 0) return null;
  return {
    id: groupIdFor(browserId, group.id),
    browser_id: browserId,
    window_id: windowIdFor(browserId, group.windowId),
    title: typeof group.title === 'string' ? group.title : null,
    color: typeof group.color === 'string' && TAB_GROUP_COLORS.has(group.color) ? group.color : null,
    collapsed: typeof group.collapsed === 'boolean' ? group.collapsed : null,
  };
}

function postGroupCreated(conn, group, browserId) {
  const mapped = toProtocolGroup(group, browserId);
  if (!mapped) return false;
  const serialized = JSON.stringify(mapped);
  if (conn.removedGroups) conn.removedGroups.delete(mapped.id);
  if (conn.lastGroups && conn.lastGroups.get(mapped.id) === serialized) return false;
  if (conn.lastGroups) conn.lastGroups.set(mapped.id, serialized);
  return postEnvelope(conn, { type: 'tab_group_created', group: mapped });
}

function postGroupUpdated(conn, group, browserId) {
  const mapped = toProtocolGroup(group, browserId);
  if (!mapped) return false;
  if (conn.removedGroups && conn.removedGroups.has(mapped.id)) return false;
  const serialized = JSON.stringify(mapped);
  if (conn.lastGroups && conn.lastGroups.get(mapped.id) === serialized) return false;
  if (conn.lastGroups) conn.lastGroups.set(mapped.id, serialized);
  return postEnvelope(conn, { type: 'tab_group_updated', group: mapped });
}

function postGroupRemoved(conn, localGroupId, browserId) {
  const scoped = groupIdFor(browserId, localGroupId);
  if (conn.removedGroups) {
    if (conn.removedGroups.has(scoped)) return false;
    conn.removedGroups.add(scoped);
  }
  if (conn.lastGroups) conn.lastGroups.delete(scoped);
  return postEnvelope(conn, { type: 'tab_group_removed', group_id: scoped });
}

function isGroupedTab(tab) {
  return !!tab && typeof tab.groupId === 'number'
    && Number.isSafeInteger(tab.groupId) && tab.groupId >= 0;
}

async function collectGroupMemberTabs(localGroupId) {
  let all = await browserApi.tabs.query({});
  if (!Array.isArray(all)) all = [];
  let candidates = all.slice();
  if ((await getBrowserFamily()) === 'zen') {
    const activeIds = new Set();
    for (const tab of all) {
      if (tab && typeof tab.id === 'number') activeIds.add(tab.id);
    }
    const known = await ensureTrackedTabsLoaded();
    const missing = Array.from(known).filter((id) => !activeIds.has(id));
    if (missing.length > 0) {
      const fetched = await Promise.all(missing.map(async (id) => {
        try {
          return await browserApi.tabs.get(id);
        } catch (_) {
          return null;
        }
      }));
      for (const tab of fetched) {
        if (tab && typeof tab.id === 'number' && !activeIds.has(tab.id)) {
          activeIds.add(tab.id);
          candidates.push(tab);
        }
      }
    }
  }
  return candidates.filter((tab) => tab
    && typeof tab.id === 'number'
    && isGroupedTab(tab)
    && tab.groupId === localGroupId);
}

async function resolveGroup(browserId, scopedGroupId) {
  const localId = parseLocalId(browserId, scopedGroupId, 'grp');
  if (localId === null) {
    return { ok: false, localId: null, code: 'stale_group_id', message: 'group identifier is stale or unknown' };
  }
  if (groupCapabilities.metadata && browserApi.tabGroups
      && typeof browserApi.tabGroups.get === 'function') {
    try {
      const group = await browserApi.tabGroups.get(localId);
      if (!group) {
        return { ok: false, localId, code: 'stale_group_id', message: 'group no longer exists' };
      }
      return { ok: true, localId, group, windowId: group.windowId };
    } catch (_) {
      return { ok: false, localId, code: 'stale_group_id', message: 'group no longer exists' };
    }
  }
  if (!groupCapabilities.membership) {
    return { ok: false, localId, code: 'stale_group_id', message: 'group metadata is unavailable' };
  }
  let members;
  try {
    members = await collectGroupMemberTabs(localId);
  } catch (_) {
    return { ok: false, localId, code: 'command_failed', message: 'could not query group members' };
  }
  if (!Array.isArray(members) || members.length === 0) {
    return { ok: false, localId, code: 'stale_group_id', message: 'group no longer exists' };
  }
  let windowId = null;
  for (const tab of members) {
    if (typeof tab.windowId !== 'number') continue;
    if (windowId === null) windowId = tab.windowId;
    else if (windowId !== tab.windowId) {
      return { ok: false, localId, code: 'command_failed', message: 'group members span multiple windows' };
    }
  }
  if (windowId === null) {
    return { ok: false, localId, code: 'stale_group_id', message: 'group no longer exists' };
  }
  return { ok: true, localId, group: null, windowId };
}

async function resolveScopedTabs(browserId, scopedTabIds) {
  const localIds = [];
  for (const scoped of scopedTabIds) {
    const local = parseLocalId(browserId, scoped, 'tab');
    if (local === null) {
      return { ok: false, code: 'stale_tab_id', message: 'tab identifier is stale or unknown', tabId: scoped };
    }
    if (!localIds.includes(local)) localIds.push(local);
  }
  const resolved = [];
  for (const local of localIds) {
    const scoped = browserApi.tabs && tabIdFor(browserId, local);
    try {
      const tab = await browserApi.tabs.get(local);
      if (!tab) {
        return { ok: false, code: 'stale_tab_id', message: 'tab no longer exists', tabId: scoped };
      }
      resolved.push({ local, scoped, tab });
    } catch (_) {
      return { ok: false, code: 'stale_tab_id', message: 'tab no longer exists', tabId: scoped };
    }
  }
  return { ok: true, tabs: resolved };
}

async function revalidateTabsInWindow(browserId, localIds, windowId) {
  let windowTabs;
  try {
    windowTabs = await browserApi.tabs.query({ windowId });
  } catch (_) {
    return { ok: false, code: 'command_failed', message: 'could not verify tab windows' };
  }
  const present = new Set(Array.isArray(windowTabs)
    ? windowTabs.filter((tab) => tab && typeof tab.id === 'number').map((tab) => tab.id)
    : []);
  for (const local of localIds) {
    if (present.has(local)) continue;
    let current = null;
    try {
      current = await browserApi.tabs.get(local);
    } catch (_) {
      current = null;
    }
    if (current && typeof current.windowId === 'number' && current.windowId !== windowId) {
      return {
        ok: false,
        code: 'command_failed',
        message: 'cross-window grouping rejected: tab moved to another window',
        tabId: tabIdFor(browserId, local),
      };
    }
    if (current && (await getBrowserFamily()) === 'zen') {
      return {
        ok: false,
        code: 'command_failed',
        message: 'cannot group a tab outside the active Zen workspace; switch to its workspace first',
        tabId: tabIdFor(browserId, local),
      };
    }
    return {
      ok: false,
      code: 'stale_tab_id',
      message: 'tab no longer exists',
      tabId: tabIdFor(browserId, local),
    };
  }
  return { ok: true };
}

function mapGroupError(err, groupId = null, tabId = null) {
  const message = chromeErrorMessage(err);
  const lower = message.toLowerCase();
  let code = 'command_failed';
  if (/no group|group.*(?:not found|does not exist|no longer exists)|invalid group|unknown group|group id.*invalid/.test(lower)) {
    code = 'stale_group_id';
  } else if (/no tab|tab.*(?:not found|does not exist|was closed|has been closed)|invalid tab|unknown tab|tab id.*invalid/.test(lower)) {
    code = 'stale_tab_id';
  }
  return commandError(code, message, tabId, null, groupId);
}

function isNormalRestoreWindow(window) {
  return !!window
    && typeof window.id === 'number'
    && (typeof window.type !== 'string' || window.type === 'normal');
}

async function captureRestoreContext() {
  const context = { activeTabs: [], focusedWindowId: null, windowIds: [], fallbackWindowId: null };
  try {
    const tabs = await browserApi.tabs.query({});
    if (Array.isArray(tabs)) {
      for (const tab of tabs) {
        if (tab && tab.active === true && typeof tab.id === 'number' && typeof tab.windowId === 'number') {
          context.activeTabs.push({ tabId: tab.id, windowId: tab.windowId });
        }
      }
    }
  } catch (_) {
    // Best-effort context; restore still succeeds if pre-state is unavailable.
  }
  try {
    const windows = await browserApi.windows.getAll({ populate: false });
    if (Array.isArray(windows)) {
      for (const win of windows) {
        if (isNormalRestoreWindow(win)) context.windowIds.push(win.id);
      }
    }
  } catch (_) {
    try {
      const windows = await browserApi.windows.getAll();
      if (Array.isArray(windows)) {
        for (const win of windows) {
          if (isNormalRestoreWindow(win)) context.windowIds.push(win.id);
        }
      }
    } catch (_) {
      // Best-effort context.
    }
  }
  try {
    const focused = await browserApi.windows.getLastFocused();
    if (focused && typeof focused.id === 'number') {
      context.focusedWindowId = focused.id;
    }
  } catch (_) {
    // Focus API may be unavailable in unusual host configurations.
  }
  if (typeof context.focusedWindowId === 'number' && context.windowIds.includes(context.focusedWindowId)) {
    context.fallbackWindowId = context.focusedWindowId;
  } else if (context.windowIds.length > 0) {
    context.fallbackWindowId = context.windowIds[0];
  }
  return context;
}

async function relocateRestoredTabToExistingWindow(restored, entry, context) {
  // A tab-shaped session entry whose original window disappeared makes
  // Chromium/Firefox create a fresh window. When another normal window still
  // exists, move the restored tab into the previously focused window instead
  // of leaving an unnecessary window behind. Whole-window entries keep their
  // restored-window semantics.
  if (!restored || !restored.tab || !entry || !entry.tab || !context) return restored;
  const restoredId = restored.tab.id;
  const restoredWindow = restored.tab.windowId;
  if (typeof restoredId !== 'number' || typeof restoredWindow !== 'number') return restored;
  if (!Array.isArray(context.windowIds) || context.windowIds.length === 0) return restored;
  if (context.windowIds.includes(restoredWindow)) return restored;
  const fallbackWindow = context.fallbackWindowId;
  if (typeof fallbackWindow !== 'number' || !context.windowIds.includes(fallbackWindow)) return restored;
  try {
    let targetIndex = typeof entry.tab.index === 'number' ? entry.tab.index : null;
    try {
      const destinationTabs = await browserApi.tabs.query({ windowId: fallbackWindow });
      if (Array.isArray(destinationTabs)) {
        const pinnedCount = destinationTabs.filter((tab) => tab && tab.pinned === true).length;
        if (entry.tab.pinned === true) {
          targetIndex = pinnedCount;
        } else if (targetIndex === null) {
          targetIndex = destinationTabs.length;
        } else {
          targetIndex = Math.min(Math.max(targetIndex, pinnedCount), destinationTabs.length);
        }
      }
    } catch (_) {
      // Let the browser clamp the requested index when the query fails.
    }
    const moveProps = { windowId: fallbackWindow };
    if (targetIndex !== null) moveProps.index = targetIndex;
    await browserApi.tabs.move(restoredId, moveProps);
    try {
      const remaining = await browserApi.tabs.query({ windowId: restoredWindow });
      if (Array.isArray(remaining) && remaining.length === 0) {
        await browserApi.windows.remove(restoredWindow);
      }
    } catch (_) {
      // Window may already be gone or removal unsupported; relocation succeeded.
    }
    try {
      const moved = await browserApi.tabs.get(restoredId);
      if (moved && typeof moved.id === 'number') restored.tab = moved;
    } catch (_) {
      // Keep the original restored payload; browser events carry final state.
    }
  } catch (_) {
    // Relocation is best effort; the browser restore already succeeded.
  }
  return restored;
}

async function restoreBackgroundFocus(context) {
  if (!context) return;
  for (const entry of context.activeTabs) {
    try {
      const tab = await browserApi.tabs.get(entry.tabId);
      if (tab && tab.windowId === entry.windowId && tab.active !== true) {
        await browserApi.tabs.update(entry.tabId, { active: true });
      }
    } catch (_) {
      // The original active tab or window may have been closed meanwhile.
    }
  }
  if (typeof context.focusedWindowId === 'number') {
    try {
      // A second update handles browsers that refocus a newly restored window
      // asynchronously after the restore promise resolves.
      await browserApi.windows.update(context.focusedWindowId, { focused: true });
      await browserApi.windows.update(context.focusedWindowId, { focused: true });
    } catch (_) {
      // Previous focused window no longer exists; leave browser focus intact.
    }
  }
}

function restoreSessionId(entry) {
  if (!entry || typeof entry !== 'object') return null;
  if (entry.tab && typeof entry.tab.sessionId === 'string' && entry.tab.sessionId.length > 0) {
    return entry.tab.sessionId;
  }
  if (entry.window && typeof entry.window.sessionId === 'string' && entry.window.sessionId.length > 0) {
    return entry.window.sessionId;
  }
  return null;
}

async function restoreSummary(restored, browserId, fallbackKind) {
  let kind = fallbackKind;
  let windowId = null;
  const tabIds = [];
  if (restored && restored.window) {
    kind = 'window';
    const restoredWindow = restored.window;
    if (typeof restoredWindow.id === 'number') {
      windowId = windowIdFor(browserId, restoredWindow.id);
    }
    let tabs = Array.isArray(restoredWindow.tabs) ? restoredWindow.tabs : [];
    if (tabs.length === 0 && typeof restoredWindow.id === 'number') {
      try {
        const live = await browserApi.windows.get(restoredWindow.id, { populate: true });
        if (live && Array.isArray(live.tabs)) tabs = live.tabs;
      } catch (_) {
        // Keep the empty metadata; the restore itself succeeded.
      }
    }
    for (const tab of tabs) {
      if (tab && typeof tab.id === 'number') tabIds.push(tabIdFor(browserId, tab.id));
    }
  } else if (restored && restored.tab) {
    kind = 'tab';
    if (typeof restored.tab.id === 'number') {
      tabIds.push(tabIdFor(browserId, restored.tab.id));
    }
    if (typeof restored.tab.windowId === 'number') {
      windowId = windowIdFor(browserId, restored.tab.windowId);
    }
  }
  const summary = { kind, tab_ids: tabIds };
  if (windowId !== null) summary.window_id = windowId;
  return summary;
}

function postEnvelope(conn, payload, requestId = undefined, error = undefined) {
  if (!activeConnection || activeConnection !== conn) return false;
  const envelope = { version: PROTOCOL_VERSION, payload };
  if (requestId !== undefined && requestId !== null) envelope.request_id = requestId;
  conn.sequence += 1;
  envelope.sequence = conn.sequence;
  if (error !== undefined && error !== null) envelope.error = error;
  try {
    conn.port.postMessage(envelope);
    return true;
  } catch (_) {
    return false;
  }
}

function postErrorEnvelope(conn, requestId, code, message, field = null, tabId = null) {
  const error = { code, message };
  if (field) error.field = field;
  if (tabId) error.tab_id = tabId;
  return postEnvelope(conn, { type: 'error', error }, requestId);
}

function postCommandResponse(conn, requestId, ok, message = null, error = null, restored = null, tabGroupId = null) {
  const payload = { type: 'command_response', ok };
  if (message) payload.message = message;
  if (restored) payload.restored = restored;
  if (tabGroupId) payload.tab_group_id = tabGroupId;
  return postEnvelope(conn, payload, requestId, error);
}

function enqueue(task) {
  outputQueue = outputQueue.then(task).catch((err) => {
    const detail = err && typeof err.message === 'string' ? err.message : 'adapter task failed';
    console.warn(`BloodyTabs adapter: ${detail}`);
  });
  return outputQueue;
}

function clearReconnect() {
  if (reconnectTimer !== null) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (reconnectAlarmArmed) {
    reconnectAlarmArmed = false;
    try {
      browserApi.alarms.clear(RECONNECT_ALARM).catch(() => {});
    } catch (_) {
      // Alarm API unavailable in this context.
    }
  }
}

function scheduleReconnect() {
  if (reconnectTimer === null) {
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      ensureConnected();
    }, RECONNECT_DELAY_MS);
  }
  if (!reconnectAlarmArmed) {
    reconnectAlarmArmed = true;
    try {
      browserApi.alarms.create(RECONNECT_ALARM, { delayInMinutes: 0.5 });
    } catch (_) {
      // The timer above still retries while the service worker stays alive.
    }
  }
}

async function sendConnected(conn) {
  await refreshGroupCapabilities();
  const browserId = await getBrowserId();
  const family = await getBrowserFamily();
  const browserName = await getBrowserName();
  // Zen 1.28b with window sync enabled can mirror a restored tab into another
  // window and add placeholder tabs when more than one window exists. Keep
  // single-window restore available (verified) and enforce the multi-window
  // safety check in the restore handler where current window count is known.
  restoreCapability = sessionsAvailable();
  if (activeConnection !== conn) return;
  console.info(`BloodyTabs adapter ${EXTENSION_VERSION}: connected to host bridge (${family})`);
  postEnvelope(conn, {
    type: 'browser_connected',
    browser_id: browserId,
    browser_name: browserName,
    browser_family: family,
    adapter_name: ADAPTER_NAME,
    capabilities: capabilities(),
  });
}

async function sendSnapshot(conn, requestId = undefined) {
  await ensureGroupCapabilities();
  const browserId = await getBrowserId();
  const family = await getBrowserFamily();
  let tabs;
  try {
    tabs = await browserApi.tabs.query({});
  } catch (_) {
    if (requestId !== undefined) {
      postCommandResponse(conn, requestId, false, null, {
        code: 'command_failed',
        message: 'snapshot query failed',
      });
    } else {
      postErrorEnvelope(conn, undefined, 'command_failed', 'snapshot query failed');
    }
    return;
  }
  if (activeConnection !== conn) return;
  const mapped = [];
  const seenIds = new Set();
  const queryTabs = Array.isArray(tabs) ? tabs : [];
  for (const tab of queryTabs) {
    if (!tab || typeof tab.id !== 'number' || typeof tab.windowId !== 'number' || tab.windowId < 0) continue;
    if (seenIds.has(tab.id)) continue;
    seenIds.add(tab.id);
    mapped.push(toProtocolTab(tab, browserId));
  }
  if (family === 'zen') {
    const knownIds = await ensureTrackedTabsLoaded();
    let trackedChanged = false;
    for (const id of seenIds) {
      if (!knownIds.has(id)) {
        knownIds.add(id);
        trackedChanged = true;
      }
    }
    const missing = Array.from(knownIds).filter((id) => !seenIds.has(id));
    if (missing.length > 0) {
      const fetched = await Promise.all(missing.map(async (id) => {
        try {
          const tab = await browserApi.tabs.get(id);
          if (tab && typeof tab.id === 'number' && typeof tab.windowId === 'number' && tab.windowId >= 0) {
            return { id, tab };
          }
          return { id, tab: null };
        } catch (_) {
          return { id, tab: null };
        }
      }));
      for (const item of fetched) {
        if (item.tab && !seenIds.has(item.id)) {
          seenIds.add(item.id);
          mapped.push(toProtocolTab(item.tab, browserId));
        } else if (!item.tab) {
          if (knownIds.delete(item.id)) trackedChanged = true;
        }
      }
    }
    if (trackedChanged) await persistTrackedTabs();
    if (activeConnection !== conn) return;
  }
  const payload = { type: 'tab_snapshot', tabs: mapped };
  if (groupCapabilities.metadata) {
    try {
      const groups = await browserApi.tabGroups.query({});
      if (Array.isArray(groups)) {
        const mappedGroups = [];
        for (const group of groups) {
          const mappedGroup = toProtocolGroup(group, browserId);
          if (mappedGroup) mappedGroups.push(mappedGroup);
        }
        payload.groups = mappedGroups;
        if (conn.lastGroups) {
          const incoming = new Set(mappedGroups.map((group) => group.id));
          for (const oldId of conn.lastGroups.keys()) {
            if (!incoming.has(oldId) && conn.removedGroups) conn.removedGroups.add(oldId);
          }
          conn.lastGroups.clear();
          for (const group of mappedGroups) {
            conn.lastGroups.set(group.id, JSON.stringify(group));
            if (conn.removedGroups) conn.removedGroups.delete(group.id);
          }
        }
      }
    } catch (err) {
      console.warn(`BloodyTabs adapter: group metadata query failed: ${chromeErrorMessage(err)}`);
    }
  }
  postEnvelope(conn, payload, requestId);
}

function connectNative() {
  if (activeConnection) return;
  let port;
  try {
    port = browserApi.runtime.connectNative(HOST_NAME);
  } catch (_) {
    scheduleReconnect();
    return;
  }
  const conn = { port, sequence: 0, lastGroups: new Map(), removedGroups: new Set() };
  activeConnection = conn;
  clearReconnect();
  port.onMessage.addListener((message) => {
    enqueue(() => handleNativeMessage(conn, message));
  });
  port.onDisconnect.addListener(() => {
    void browserApi.runtime.lastError;
    if (activeConnection === conn) activeConnection = null;
    scheduleReconnect();
  });
  enqueue(() => sendConnected(conn));
}

function ensureConnected() {
  if (!activeConnection) connectNative();
}

function withConnection(task) {
  ensureConnected();
  const conn = activeConnection;
  if (!conn) return;
  enqueue(async () => {
    // A queued event belongs to the connection that observed it. If that
    // connection was replaced before this task runs, drop the stale event;
    // the replacement connection's fresh snapshot is authoritative.
    if (activeConnection !== conn) return;
    await task(conn);
  });
}

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isNonNegativeInt(value) {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

const APP_MESSAGE_TYPES = new Set([
  'client_hello',
  'request_capabilities',
  'request_snapshot',
  'activate_tab',
  'close_tab',
  'move_tab',
  'move_tab_to_new_window',
  'restore_closed_tab',
  'set_pinned',
  'set_discarded',
  'focus_window',
  'set_metrics_sampling',
  'create_tab_group',
  'update_tab_group',
  'remove_tab_group',
  'add_tabs_to_group',
  'remove_tabs_from_group',
  'error',
]);

const ERROR_CODES = new Set([
  'invalid_message',
  'invalid_json',
  'unsupported_protocol_version',
  'missing_field',
  'unknown_message_type',
  'disconnected',
  'request_timeout',
  'command_failed',
  'stale_tab_id',
  'stale_group_id',
  'unsupported_capability',
  'internal_error',
]);

const TAB_GROUP_COLORS = new Set([
  'grey',
  'blue',
  'red',
  'yellow',
  'green',
  'pink',
  'purple',
  'cyan',
  'orange',
]);

const ENVELOPE_FIELDS = new Set(['version', 'payload', 'request_id', 'sequence', 'error']);
const ERROR_FIELDS = new Set(['code', 'message', 'tab_id', 'group_id', 'field']);
const ALLOWED_PAYLOAD_FIELDS = new Map([
  ['client_hello', new Set(['type', 'client_name', 'client_version'])],
  ['request_capabilities', new Set(['type'])],
  ['request_snapshot', new Set(['type'])],
  ['activate_tab', new Set(['type', 'tab_id'])],
  ['close_tab', new Set(['type', 'tab_id'])],
  ['move_tab', new Set(['type', 'tab_id', 'window_id', 'index'])],
  ['move_tab_to_new_window', new Set(['type', 'tab_id'])],
  ['restore_closed_tab', new Set(['type'])],
  ['set_pinned', new Set(['type', 'tab_id', 'pinned'])],
  ['set_discarded', new Set(['type', 'tab_id', 'discarded'])],
  ['focus_window', new Set(['type', 'window_id'])],
  ['set_metrics_sampling', new Set(['type', 'enabled'])],
  ['create_tab_group', new Set(['type', 'tab_ids', 'title', 'color', 'collapsed'])],
  ['update_tab_group', new Set(['type', 'group_id', 'title', 'color', 'collapsed'])],
  ['remove_tab_group', new Set(['type', 'group_id'])],
  ['add_tabs_to_group', new Set(['type', 'group_id', 'tab_ids'])],
  ['remove_tabs_from_group', new Set(['type', 'tab_ids'])],
  ['error', new Set(['type', 'error'])],
]);

function invalid(code, message, field = null) {
  return { ok: false, code, message, field };
}

function rejectUnknownFields(value, allowed, prefix) {
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) {
      const field = prefix ? `${prefix}.${key}` : key;
      return invalid('invalid_message', `unknown field '${key}'`, field);
    }
  }
  return null;
}

function validateProtocolError(error, prefix) {
  if (!isPlainObject(error)) {
    return invalid('invalid_message', 'invalid error payload', prefix);
  }
  const unknown = rejectUnknownFields(error, ERROR_FIELDS, prefix);
  if (unknown) return unknown;
  if (typeof error.code !== 'string' || !ERROR_CODES.has(error.code)) {
    return invalid('invalid_message', 'invalid error code', `${prefix}.code`);
  }
  if (typeof error.message !== 'string') {
    return invalid('invalid_message', 'invalid error payload', `${prefix}.message`);
  }
  if (error.tab_id !== undefined && error.tab_id !== null
      && (typeof error.tab_id !== 'string' || error.tab_id.length === 0)) {
    return invalid('invalid_message', 'invalid error tab_id', `${prefix}.tab_id`);
  }
  if (error.group_id !== undefined && error.group_id !== null
      && (typeof error.group_id !== 'string' || error.group_id.length === 0)) {
    return invalid('invalid_message', 'invalid error group_id', `${prefix}.group_id`);
  }
  if (error.field !== undefined && error.field !== null && typeof error.field !== 'string') {
    return invalid('invalid_message', 'invalid error field', `${prefix}.field`);
  }
  return null;
}

function validateRequiredId(value, field) {
  if (value === undefined) {
    return { error: invalid('missing_field', 'required field is missing', field) };
  }
  if (typeof value !== 'string' || value.length === 0) {
    return { error: invalid('invalid_message', `${field} must be a non-empty string`, field) };
  }
  return null;
}

function validateRequiredBool(value, field) {
  if (value === undefined) {
    return { error: invalid('missing_field', 'required field is missing', field) };
  }
  if (typeof value !== 'boolean') {
    return { error: invalid('invalid_message', `${field} must be a boolean`, field) };
  }
  return null;
}

function validateRequiredIndex(value, field) {
  if (value === undefined) {
    return { error: invalid('missing_field', 'required field is missing', field) };
  }
  if (!isNonNegativeInt(value)) {
    return { error: invalid('invalid_message', `${field} must be a non-negative integer`, field) };
  }
  return null;
}

function validateRequiredTabIds(value) {
  if (value === undefined) {
    return { error: invalid('missing_field', 'required field is missing', 'tab_ids') };
  }
  if (!Array.isArray(value) || value.length === 0) {
    return { error: invalid('invalid_message', 'tab_ids must contain at least one tab', 'tab_ids') };
  }
  for (const tabId of value) {
    if (typeof tabId !== 'string' || tabId.length === 0) {
      return { error: invalid('invalid_message', 'tab_ids must contain non-empty strings', 'tab_ids') };
    }
  }
  return null;
}

function validateOptionalGroupFields(payload, requireAny) {
  const hasTitle = payload.title !== undefined && payload.title !== null;
  const hasColor = payload.color !== undefined && payload.color !== null;
  const hasCollapsed = payload.collapsed !== undefined && payload.collapsed !== null;
  if (requireAny && !hasTitle && !hasColor && !hasCollapsed) {
    return invalid('invalid_message', 'at least one group update field is required', 'payload');
  }
  if (hasTitle && typeof payload.title !== 'string') {
    return invalid('invalid_message', 'title must be a string', 'title');
  }
  if (hasColor && (typeof payload.color !== 'string' || !TAB_GROUP_COLORS.has(payload.color))) {
    return invalid('invalid_message', 'invalid group color', 'color');
  }
  if (hasCollapsed && typeof payload.collapsed !== 'boolean') {
    return invalid('invalid_message', 'collapsed must be a boolean', 'collapsed');
  }
  return null;
}

function validateIncoming(message) {
  if (!isPlainObject(message)) {
    return invalid('invalid_message', 'message must be a JSON object');
  }
  const unknownEnvelope = rejectUnknownFields(message, ENVELOPE_FIELDS, '');
  if (unknownEnvelope) return unknownEnvelope;
  if (message.version === undefined) {
    return invalid('missing_field', 'required field is missing', 'version');
  }
  if (!isNonNegativeInt(message.version)) {
    return invalid('invalid_message', 'version must be a non-negative integer', 'version');
  }
  if (message.version !== PROTOCOL_VERSION) {
    return invalid('unsupported_protocol_version', 'unsupported protocol version', 'version');
  }
  if (message.request_id !== undefined && !isNonNegativeInt(message.request_id)) {
    return invalid('invalid_message', 'request_id must be a non-negative integer', 'request_id');
  }
  if (message.sequence !== undefined && message.sequence !== null && !isNonNegativeInt(message.sequence)) {
    return invalid('invalid_message', 'sequence must be a non-negative integer', 'sequence');
  }
  if (message.error !== undefined && message.error !== null) {
    const errorIssue = validateProtocolError(message.error, 'error');
    if (errorIssue) return errorIssue;
  }
  if (message.payload === undefined) {
    return invalid('missing_field', 'required field is missing', 'payload');
  }
  if (!isPlainObject(message.payload)) {
    return invalid('invalid_message', 'payload must be a JSON object', 'payload');
  }
  const payload = message.payload;
  if (payload.type === undefined) {
    return invalid('missing_field', 'required field is missing', 'payload.type');
  }
  if (typeof payload.type !== 'string') {
    return invalid('invalid_message', 'payload.type must be a string', 'payload.type');
  }
  const type = payload.type;
  if (!APP_MESSAGE_TYPES.has(type)) {
    const shown = type.length > 80 ? `${type.slice(0, 80)}…` : type;
    return invalid('unknown_message_type', `unknown payload type '${shown}'`, 'payload.type');
  }
  const unknownPayload = rejectUnknownFields(payload, ALLOWED_PAYLOAD_FIELDS.get(type), 'payload');
  if (unknownPayload) return unknownPayload;
  if (type === 'error') {
    const errorIssue = validateProtocolError(payload.error, 'payload.error');
    if (errorIssue) return errorIssue;
    return { ok: true, type };
  }
  if (type === 'client_hello') {
    const nameIssue = validateRequiredId(payload.client_name, 'client_name');
    if (nameIssue) return nameIssue.error;
    const versionIssue = validateRequiredId(payload.client_version, 'client_version');
    if (versionIssue) return versionIssue.error;
    return { ok: true, type };
  }

  const requiresRequest = type !== 'client_hello';
  if (requiresRequest) {
    if (message.request_id === undefined || message.request_id === null) {
      return invalid('missing_field', 'required field is missing', 'request_id');
    }
    if (!isNonNegativeInt(message.request_id)) {
      return invalid('invalid_message', 'request_id must be a non-negative integer', 'request_id');
    }
  }
  if (type === 'request_capabilities' || type === 'request_snapshot') {
    return { ok: true, type };
  }
  if (type === 'set_metrics_sampling') {
    const boolIssue = validateRequiredBool(payload.enabled, 'enabled');
    if (boolIssue) return boolIssue.error;
    return { ok: true, type };
  }
  if (type === 'activate_tab' || type === 'close_tab') {
    const idIssue = validateRequiredId(payload.tab_id, 'tab_id');
    if (idIssue) return idIssue.error;
    return { ok: true, type };
  }
  if (type === 'move_tab') {
    const tabIssue = validateRequiredId(payload.tab_id, 'tab_id');
    if (tabIssue) return tabIssue.error;
    const windowIssue = validateRequiredId(payload.window_id, 'window_id');
    if (windowIssue) return windowIssue.error;
    const indexIssue = validateRequiredIndex(payload.index, 'index');
    if (indexIssue) return indexIssue.error;
    return { ok: true, type };
  }
  if (type === 'move_tab_to_new_window') {
    const idIssue = validateRequiredId(payload.tab_id, 'tab_id');
    if (idIssue) return idIssue.error;
    return { ok: true, type };
  }
  if (type === 'restore_closed_tab') {
    return { ok: true, type };
  }
  if (type === 'set_pinned') {
    const idIssue = validateRequiredId(payload.tab_id, 'tab_id');
    if (idIssue) return idIssue.error;
    const boolIssue = validateRequiredBool(payload.pinned, 'pinned');
    if (boolIssue) return boolIssue.error;
    return { ok: true, type };
  }
  if (type === 'set_discarded') {
    const idIssue = validateRequiredId(payload.tab_id, 'tab_id');
    if (idIssue) return idIssue.error;
    const boolIssue = validateRequiredBool(payload.discarded, 'discarded');
    if (boolIssue) return boolIssue.error;
    return { ok: true, type };
  }
  if (type === 'focus_window') {
    const idIssue = validateRequiredId(payload.window_id, 'window_id');
    if (idIssue) return idIssue.error;
    return { ok: true, type };
  }
  if (type === 'create_tab_group') {
    const tabIssue = validateRequiredTabIds(payload.tab_ids);
    if (tabIssue) return tabIssue.error;
    const fieldsIssue = validateOptionalGroupFields(payload, false);
    if (fieldsIssue) return fieldsIssue;
    return { ok: true, type };
  }
  if (type === 'update_tab_group') {
    const idIssue = validateRequiredId(payload.group_id, 'group_id');
    if (idIssue) return idIssue.error;
    const fieldsIssue = validateOptionalGroupFields(payload, true);
    if (fieldsIssue) return fieldsIssue;
    return { ok: true, type };
  }
  if (type === 'remove_tab_group') {
    const idIssue = validateRequiredId(payload.group_id, 'group_id');
    if (idIssue) return idIssue.error;
    return { ok: true, type };
  }
  if (type === 'add_tabs_to_group') {
    const idIssue = validateRequiredId(payload.group_id, 'group_id');
    if (idIssue) return idIssue.error;
    const tabIssue = validateRequiredTabIds(payload.tab_ids);
    if (tabIssue) return tabIssue.error;
    return { ok: true, type };
  }
  if (type === 'remove_tabs_from_group') {
    const tabIssue = validateRequiredTabIds(payload.tab_ids);
    if (tabIssue) return tabIssue.error;
    return { ok: true, type };
  }
  return invalid('invalid_message', 'invalid message');
}

function chromeErrorMessage(err) {
  if (err && typeof err.message === 'string' && err.message.length > 0) {
    return err.message;
  }
  return 'browser command failed';
}

async function resolveTab(browserId, tabId) {
  const localId = parseLocalId(browserId, tabId, 'tab');
  if (localId === null) return { ok: false, code: 'stale_tab_id', message: 'tab identifier is stale or unknown' };
  try {
    const tab = await browserApi.tabs.get(localId);
    if (!tab) return { ok: false, code: 'stale_tab_id', message: 'tab no longer exists' };
    return { ok: true, localId, tab };
  } catch (_) {
    return { ok: false, code: 'stale_tab_id', message: 'tab no longer exists' };
  }
}

// Activating a tab wakes normal background-discarded tabs as a side effect,
// but Chromium does not reload a discarded tab that is already active/focused
// because both tabs.update({active:true}) and windows.update({focused:true})
// are no-ops. If the tab is still discarded after activation/focus, reload it
// explicitly so `w` works for externally/browser-discarded active tabs too.
async function activateAndWakeTab(localId, windowId) {
  const updated = await browserApi.tabs.update(localId, { active: true });
  if (!updated) {
    const error = new Error('tab no longer exists');
    error.code = 'stale_tab_id';
    throw error;
  }
  await browserApi.windows.update(windowId, { focused: true });
  let current = null;
  try {
    current = await browserApi.tabs.get(localId);
  } catch (_) {
    const error = new Error('tab no longer exists');
    error.code = 'stale_tab_id';
    throw error;
  }
  if (current && current.discarded === true) {
    await browserApi.tabs.reload(localId);
  }
}

function movedTabsFromResult(result) {
  if (Array.isArray(result)) return result;
  if (result && typeof result === 'object' && typeof result.id === 'number') return [result];
  return [];
}

async function validateMoveResult(conn, requestId, tabId, result, localWindow, expectedIndex) {
  const moved = movedTabsFromResult(result);
  if (moved.length === 0) {
    await commandFailure(conn, requestId, commandError(
      'command_failed',
      'browser did not move tab',
      tabId,
    ));
    return false;
  }
  for (const tab of moved) {
    if (tab && typeof tab.windowId === 'number' && tab.windowId !== localWindow) {
      await commandFailure(conn, requestId, commandError(
        'command_failed',
        'browser moved tab to an unexpected window',
        tabId,
      ));
      return false;
    }
    if (tab && typeof tab.index === 'number' && tab.index !== expectedIndex) {
      await commandFailure(conn, requestId, commandError(
        'command_failed',
        `browser placed tab at index ${tab.index} instead of ${expectedIndex}`,
        tabId,
      ));
      return false;
    }
  }
  return true;
}

function commandError(code, message, tabId = null, field = null, groupId = null) {
  const error = { code, message };
  if (tabId) error.tab_id = tabId;
  if (groupId) error.group_id = groupId;
  if (field) error.field = field;
  return error;
}

async function commandFailure(conn, requestId, error) {
  postCommandResponse(conn, requestId, false, null, error);
}

async function handleCreateTabGroup(conn, browserId, payload, requestId) {
  await ensureGroupCapabilities();
  if (!groupCapabilities.create || !groupCapabilities.membership) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'creating native tab groups is not supported by this browser',
    ));
    return;
  }
  const title = payload.title !== undefined && payload.title !== null ? payload.title : null;
  const color = payload.color !== undefined && payload.color !== null ? payload.color : null;
  const collapsed = payload.collapsed !== undefined && payload.collapsed !== null ? payload.collapsed : null;
  if (title !== null && (!groupCapabilities.metadata || !groupCapabilities.update_title)) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'native group titles are not supported by this browser', null, 'title'));
    return;
  }
  if (color !== null && (!groupCapabilities.metadata || !groupCapabilities.update_color)) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'native group colors are not supported by this browser', null, 'color'));
    return;
  }
  if (collapsed !== null && (!groupCapabilities.metadata
      || (collapsed ? !groupCapabilities.collapse : !groupCapabilities.expand))) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      collapsed ? 'collapsing native groups is not supported by this browser'
        : 'expanding native groups is not supported by this browser',
      null,
      'collapsed'));
    return;
  }
  const resolved = await resolveScopedTabs(browserId, payload.tab_ids);
  if (!resolved.ok) {
    await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, resolved.tabId));
    return;
  }
  const localIds = resolved.tabs.map((entry) => entry.local);
  const windowId = resolved.tabs[0].tab.windowId;
  if (typeof windowId !== 'number') {
    await commandFailure(conn, requestId, commandError(
      'command_failed', 'could not determine tab window', resolved.tabs[0].scoped));
    return;
  }
  for (const entry of resolved.tabs) {
    if (entry.tab.windowId !== windowId) {
      await commandFailure(conn, requestId, commandError(
        'command_failed',
        'cross-window grouping rejected: move tabs into one window first',
        entry.scoped,
      ));
      return;
    }
  }
  const revalidated = await revalidateTabsInWindow(browserId, localIds, windowId);
  if (!revalidated.ok) {
    await commandFailure(conn, requestId, commandError(
      revalidated.code, revalidated.message, revalidated.tabId));
    return;
  }
  let createdLocalId = null;
  try {
    const created = await browserApi.tabs.group({
      tabIds: localIds,
      createProperties: { windowId },
    });
    if (typeof created !== 'number' || !Number.isSafeInteger(created) || created < 0) {
      await commandFailure(conn, requestId, commandError(
        'command_failed', 'browser did not return a created group identifier'));
      return;
    }
    createdLocalId = created;
  } catch (err) {
    const message = chromeErrorMessage(err);
    const lower = message.toLowerCase();
    let code = 'command_failed';
    if (/no tab|tab.*(?:not found|does not exist|closed)|invalid tab/.test(lower)) code = 'stale_tab_id';
    else if (/group.*(?:not found|does not exist|invalid)|no group/.test(lower)) code = 'stale_group_id';
    await commandFailure(conn, requestId, commandError(code, message));
    return;
  }
  const scopedGroupId = groupIdFor(browserId, createdLocalId);
  const updateProps = {};
  if (title !== null) updateProps.title = title;
  if (color !== null) updateProps.color = color;
  if (collapsed !== null) updateProps.collapsed = collapsed;
  if (Object.keys(updateProps).length > 0) {
    try {
      await browserApi.tabGroups.update(createdLocalId, updateProps);
    } catch (err) {
      await commandFailure(conn, requestId, mapGroupError(err, scopedGroupId));
      return;
    }
  }
  postCommandResponse(conn, requestId, true, null, null, null, scopedGroupId);
}

async function handleUpdateTabGroup(conn, browserId, payload, requestId) {
  await ensureGroupCapabilities();
  if (!groupCapabilities.metadata || (!groupCapabilities.update_title
      && !groupCapabilities.update_color && !groupCapabilities.collapse && !groupCapabilities.expand)) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'updating native group metadata is not supported by this browser',
      null, null, payload.group_id));
    return;
  }
  const hasTitle = payload.title !== undefined && payload.title !== null;
  const hasColor = payload.color !== undefined && payload.color !== null;
  const hasCollapsed = payload.collapsed !== undefined && payload.collapsed !== null;
  if (hasTitle && !groupCapabilities.update_title) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'native group titles are not supported by this browser',
      null, 'title', payload.group_id));
    return;
  }
  if (hasColor && !groupCapabilities.update_color) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'native group colors are not supported by this browser',
      null, 'color', payload.group_id));
    return;
  }
  if (hasCollapsed && payload.collapsed && !groupCapabilities.collapse) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'collapsing native groups is not supported by this browser',
      null, 'collapsed', payload.group_id));
    return;
  }
  if (hasCollapsed && !payload.collapsed && !groupCapabilities.expand) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability', 'expanding native groups is not supported by this browser',
      null, 'collapsed', payload.group_id));
    return;
  }
  const resolved = await resolveGroup(browserId, payload.group_id);
  if (!resolved.ok) {
    await commandFailure(conn, requestId, commandError(
      resolved.code, resolved.message, null, null, payload.group_id));
    return;
  }
  const props = {};
  if (hasTitle) props.title = payload.title;
  if (hasColor) props.color = payload.color;
  if (hasCollapsed) props.collapsed = payload.collapsed;
  try {
    await browserApi.tabGroups.update(resolved.localId, props);
  } catch (err) {
    await commandFailure(conn, requestId, mapGroupError(err, payload.group_id));
    return;
  }
  postCommandResponse(conn, requestId, true);
}

async function handleRemoveTabGroup(conn, browserId, payload, requestId) {
  await ensureGroupCapabilities();
  if (!groupCapabilities.remove || !groupCapabilities.metadata || !groupCapabilities.membership) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'removing native tab groups is not supported by this browser',
      null, null, payload.group_id));
    return;
  }
  const resolved = await resolveGroup(browserId, payload.group_id);
  if (!resolved.ok) {
    await commandFailure(conn, requestId, commandError(
      resolved.code, resolved.message, null, null, payload.group_id));
    return;
  }
  const localGroupId = resolved.localId;
  let lastError = null;
  let ungroupAttempted = false;
  for (let attempt = 0; attempt < 4; attempt++) {
    let members;
    try {
      members = await collectGroupMemberTabs(localGroupId);
    } catch (err) {
      await commandFailure(conn, requestId, mapGroupError(err, payload.group_id));
      return;
    }
    if (!Array.isArray(members) || members.length === 0) {
      if (!ungroupAttempted && (await getBrowserFamily()) === 'zen') {
        let groupExists = false;
        try {
          const group = await browserApi.tabGroups.get(localGroupId);
          groupExists = !!group;
        } catch (_) {
          groupExists = false;
        }
        if (groupExists) {
          await commandFailure(conn, requestId, commandError(
            'command_failed',
            'group has no member tabs accessible in the active Zen workspace',
            null,
            null,
            payload.group_id,
          ));
          return;
        }
      }
      // No live member tabs remain. Chromium/Gecko may delete the group
      // metadata asynchronously (Zen can lag behind the tab ungroup events),
      // so acknowledge the command and let authoritative group/tab events
      // confirm the final state without inventing a removal event.
      postCommandResponse(conn, requestId, true);
      return;
    }
    let ungroupError = null;
    try {
      await browserApi.tabs.ungroup(members.map((tab) => tab.id));
      ungroupAttempted = true;
    } catch (err) {
      ungroupError = err;
      lastError = err;
    }
    if (ungroupError) {
      let remaining = [];
      try {
        remaining = await collectGroupMemberTabs(localGroupId);
      } catch (_) {
        remaining = [];
      }
      if (!Array.isArray(remaining) || remaining.length === 0) {
        let groupExists = false;
        try {
          const group = await browserApi.tabGroups.get(localGroupId);
          groupExists = !!group;
        } catch (_) {
          groupExists = false;
        }
        if (!groupExists) {
          postCommandResponse(conn, requestId, true);
          return;
        }
      }
      continue;
    }
    lastError = null;
  }
  if (lastError) {
    await commandFailure(conn, requestId, mapGroupError(lastError, payload.group_id));
    return;
  }
  await commandFailure(conn, requestId, commandError(
    'command_failed',
    'group still has member tabs after ungrouping',
    null, null, payload.group_id));
}

async function handleAddTabsToGroup(conn, browserId, payload, requestId) {
  await ensureGroupCapabilities();
  if (!groupCapabilities.add_tabs || !groupCapabilities.membership) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'adding tabs to native groups is not supported by this browser',
      null, null, payload.group_id));
    return;
  }
  const resolvedGroup = await resolveGroup(browserId, payload.group_id);
  if (!resolvedGroup.ok) {
    await commandFailure(conn, requestId, commandError(
      resolvedGroup.code, resolvedGroup.message, null, null, payload.group_id));
    return;
  }
  const resolvedTabs = await resolveScopedTabs(browserId, payload.tab_ids);
  if (!resolvedTabs.ok) {
    await commandFailure(conn, requestId, commandError(
      resolvedTabs.code, resolvedTabs.message, resolvedTabs.tabId, null, payload.group_id));
    return;
  }
  const groupWindow = resolvedGroup.windowId;
  if (typeof groupWindow !== 'number') {
    await commandFailure(conn, requestId, commandError(
      'command_failed', 'could not determine target group window',
      null, null, payload.group_id));
    return;
  }
  for (const entry of resolvedTabs.tabs) {
    if (entry.tab.windowId !== groupWindow) {
      await commandFailure(conn, requestId, commandError(
        'command_failed',
        'cross-window grouping rejected: move tabs into the group window first',
        entry.scoped,
        null,
        payload.group_id));
      return;
    }
  }
  if ((await getBrowserFamily()) === 'zen') {
    const activeIds = await activeTabIdsForWindow(groupWindow);
    if (!activeIds) {
      await commandFailure(conn, requestId, commandError(
        'command_failed', 'could not verify the active Zen workspace tabs',
        null, null, payload.group_id));
      return;
    }
    for (const entry of resolvedTabs.tabs) {
      if (!activeIds.has(entry.local)) {
        await commandFailure(conn, requestId, commandError(
          'command_failed',
          'cannot group a tab outside the active Zen workspace; switch to its workspace first',
          entry.scoped,
          null,
          payload.group_id));
        return;
      }
    }
    const members = await collectGroupMemberTabs(resolvedGroup.localId);
    if (members.length === 0) {
      await commandFailure(conn, requestId, commandError(
        'command_failed',
        'target group has no tabs in the active Zen workspace',
        null, null, payload.group_id));
      return;
    }
    for (const member of members) {
      if (!activeIds.has(member.id)) {
        await commandFailure(conn, requestId, commandError(
          'command_failed',
          'cannot modify a tab group that spans outside the active Zen workspace',
          null, null, payload.group_id));
        return;
      }
    }
  }
  const localIds = resolvedTabs.tabs
    .filter((entry) => entry.tab.groupId !== resolvedGroup.localId)
    .map((entry) => entry.local);
  if (localIds.length > 0) {
    const groupCheck = await resolveGroup(browserId, payload.group_id);
    if (!groupCheck.ok) {
      await commandFailure(conn, requestId, commandError(
        groupCheck.code, groupCheck.message, null, null, payload.group_id));
      return;
    }
    const revalidated = await revalidateTabsInWindow(browserId, resolvedTabs.tabs.map((entry) => entry.local), groupWindow);
    if (!revalidated.ok) {
      await commandFailure(conn, requestId, commandError(
        revalidated.code, revalidated.message, revalidated.tabId, null, payload.group_id));
      return;
    }
    try {
      const result = await browserApi.tabs.group({ groupId: resolvedGroup.localId, tabIds: localIds });
      if (typeof result !== 'number' || result !== resolvedGroup.localId) {
        // Some implementations return the group id; tolerate valid group ids.
        if (typeof result === 'number' && Number.isSafeInteger(result) && result >= 0 && result !== resolvedGroup.localId) {
          await commandFailure(conn, requestId, commandError(
            'command_failed',
            'browser placed tabs into an unexpected group',
            null, null, payload.group_id));
          return;
        }
      }
    } catch (err) {
      await commandFailure(conn, requestId, mapGroupError(err, payload.group_id));
      return;
    }
  } else {
    const revalidated = await revalidateTabsInWindow(browserId, resolvedTabs.tabs.map((entry) => entry.local), groupWindow);
    if (!revalidated.ok) {
      await commandFailure(conn, requestId, commandError(
        revalidated.code, revalidated.message, revalidated.tabId, null, payload.group_id));
      return;
    }
  }
  postCommandResponse(conn, requestId, true);
}

async function handleRemoveTabsFromGroup(conn, browserId, payload, requestId) {
  await ensureGroupCapabilities();
  if (!groupCapabilities.remove_tabs || !groupCapabilities.membership) {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'removing tabs from native groups is not supported by this browser'));
    return;
  }
  const resolved = await resolveScopedTabs(browserId, payload.tab_ids);
  if (!resolved.ok) {
    await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, resolved.tabId));
    return;
  }
  let remaining = resolved.tabs
    .filter((entry) => isGroupedTab(entry.tab))
    .map((entry) => ({ local: entry.local, scoped: entry.scoped }));
  if (remaining.length === 0) {
    postCommandResponse(conn, requestId, true);
    return;
  }
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      await browserApi.tabs.ungroup(remaining.map((entry) => entry.local));
      postCommandResponse(conn, requestId, true);
      return;
    } catch (err) {
      const next = [];
      let missing = null;
      for (const entry of remaining) {
        try {
          const tab = await browserApi.tabs.get(entry.local);
          if (isGroupedTab(tab)) next.push(entry);
        } catch (_) {
          if (!missing) missing = entry.scoped;
        }
      }
      if (next.length === 0) {
        if (missing) {
          await commandFailure(conn, requestId, commandError(
            'stale_tab_id', 'tab no longer exists', missing));
        } else {
          postCommandResponse(conn, requestId, true);
        }
        return;
      }
      if (attempt === 1) {
        await commandFailure(conn, requestId, mapGroupError(err));
        return;
      }
      remaining = next;
    }
  }
}

async function handleCommand(conn, type, payload, requestId) {
  const browserId = await getBrowserId();
  if (type === 'request_capabilities') {
    await refreshGroupCapabilities();
    postEnvelope(conn, { type: 'capabilities_report', capabilities: capabilities() }, requestId);
    return;
  }
  if (type === 'request_snapshot') {
    await sendSnapshot(conn, requestId);
    return;
  }
  if (type === 'set_metrics_sampling') {
    await commandFailure(conn, requestId, commandError(
      'unsupported_capability',
      'host resource metrics sampling is handled by the native host',
    ));
    return;
  }
  if (type === 'activate_tab') {
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    try {
      await activateAndWakeTab(resolved.localId, resolved.tab.windowId);
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = err && err.code === 'stale_tab_id'
        ? 'stale_tab_id'
        : (/no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed');
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'close_tab') {
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    try {
      await browserApi.tabs.remove(resolved.localId);
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = /no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed';
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'move_tab') {
    const localWindow = parseLocalId(browserId, payload.window_id, 'win');
    if (localWindow === null) {
      await commandFailure(conn, requestId, commandError('stale_tab_id', 'window identifier is stale or unknown', payload.tab_id, 'window_id'));
      return;
    }
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    if (await rejectZenTabOutsideActiveWorkspace(conn, requestId, browserId, resolved.tab, 'move a tab')) {
      return;
    }
    try {
      const destinationWindow = await browserApi.windows.get(localWindow);
      if (!destinationWindow) {
        await commandFailure(conn, requestId, commandError('command_failed', 'destination window no longer exists', payload.tab_id, 'window_id'));
        return;
      }
      const destinationTabs = await browserApi.tabs.query({ windowId: localWindow });
      const maxIndex = localWindow === resolved.tab.windowId
        ? Math.max(0, destinationTabs.length - 1)
        : destinationTabs.length;
      const clampedIndex = Math.min(payload.index, maxIndex);
      const moved = await browserApi.tabs.move(resolved.localId, { windowId: localWindow, index: clampedIndex });
      if (!(await validateMoveResult(conn, requestId, payload.tab_id, moved, localWindow, clampedIndex))) {
        return;
      }
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = /no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed';
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'move_tab_to_new_window') {
    if (!windowsCreateAvailable()) {
      await commandFailure(conn, requestId, commandError(
        'unsupported_capability',
        'browserApi.windows.create is unavailable',
        payload.tab_id,
      ));
      return;
    }
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    if (await rejectZenTabOutsideActiveWorkspace(conn, requestId, browserId, resolved.tab, 'move a tab to a new window')) {
      return;
    }
    try {
      const created = await browserApi.windows.create({ tabId: resolved.localId });
      if (!created || typeof created.id !== 'number') {
        await commandFailure(conn, requestId, commandError('command_failed', 'could not create a new window', payload.tab_id));
        return;
      }
      // Gecko's windows.create({tabId}) can move a pinned tab to the new
      // window and silently unpin it without emitting pinned/group update
      // events (verified Firefox 162 / Zen 1.28b). Publish a fresh full tab
      // record from the browser state so core does not keep stale pinned /
      // window data until a later snapshot.
      let movedTab = null;
      try {
        movedTab = await browserApi.tabs.get(resolved.localId);
      } catch (_) {
        movedTab = null;
      }
      postCommandResponse(conn, requestId, true);
      if (movedTab && typeof movedTab.id === 'number' && typeof movedTab.windowId === 'number' && movedTab.windowId >= 0) {
        postEnvelope(conn, { type: 'tab_updated', tab: toProtocolTab(movedTab, browserId) });
      }
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = /no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed';
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'restore_closed_tab') {
    if (await getBrowserFamily() === 'zen') {
      let normalWindowCount = 0;
      try {
        const windows = await browserApi.windows.getAll({ populate: false });
        if (Array.isArray(windows)) {
          normalWindowCount = windows.filter(isNormalRestoreWindow).length;
        }
      } catch (_) {
        normalWindowCount = 2; // Fail closed when window count cannot be verified.
      }
      if (normalWindowCount > 1) {
        await commandFailure(conn, requestId, commandError(
          'unsupported_capability',
          'Zen restore is limited to a single window because workspace/window sync can mirror restored tabs across windows and add placeholders; disable zen.window-sync.enabled or use browser-side undo',
        ));
        return;
      }
    }
    if (!sessionsAvailable()) {
      await commandFailure(conn, requestId, commandError(
        'unsupported_capability',
        'browserApi.sessions API is unavailable; reload the extension and verify the sessions permission',
      ));
      return;
    }
    try {
      const restoreContext = await captureRestoreContext();
      const recentlyClosed = await browserApi.sessions.getRecentlyClosed({ maxResults: 1 });
      if (!Array.isArray(recentlyClosed) || recentlyClosed.length === 0) {
        await commandFailure(conn, requestId, commandError('command_failed', 'No recently closed tab or window to restore'));
        return;
      }
      const entry = recentlyClosed[0];
      const fallbackKind = entry && entry.window ? 'window' : 'tab';
      const sessionId = restoreSessionId(entry);
      const restored = sessionId !== null
        ? await browserApi.sessions.restore(sessionId)
        : await browserApi.sessions.restore();
      if (!restored) {
        await commandFailure(conn, requestId, commandError('command_failed', 'No recently closed tab or window to restore'));
        return;
      }
      await relocateRestoredTabToExistingWindow(restored, entry, restoreContext);
      const restoredMeta = await restoreSummary(restored, browserId, fallbackKind);
      await restoreBackgroundFocus(restoreContext);
      postCommandResponse(conn, requestId, true, null, null, restoredMeta);
    } catch (err) {
      await commandFailure(conn, requestId, commandError('command_failed', chromeErrorMessage(err)));
    }
    return;
  }
  if (type === 'set_pinned') {
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    if (await rejectZenTabOutsideActiveWorkspace(conn, requestId, browserId, resolved.tab, 'pin a tab')) {
      return;
    }
    try {
      const updated = await browserApi.tabs.update(resolved.localId, { pinned: payload.pinned });
      if (!updated) {
        await commandFailure(conn, requestId, commandError('stale_tab_id', 'tab no longer exists', payload.tab_id));
        return;
      }
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = /no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed';
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'set_discarded') {
    const resolved = await resolveTab(browserId, payload.tab_id);
    if (!resolved.ok) {
      await commandFailure(conn, requestId, commandError(resolved.code, resolved.message, payload.tab_id));
      return;
    }
    try {
      if (payload.discarded) {
        if (resolved.tab.active || resolved.tab.audible || resolved.tab.status === 'loading') {
          await commandFailure(conn, requestId, commandError(
            'command_failed',
            'tab cannot be discarded while active, audible, or loading',
            payload.tab_id,
          ));
          return;
        }
        if (resolved.tab.discarded) {
          await commandFailure(conn, requestId, commandError('command_failed', 'tab is already discarded', payload.tab_id));
          return;
        }
        let discardedTab = null;
        try {
          discardedTab = await browserApi.tabs.discard(resolved.localId);
        } catch (discardErr) {
          await commandFailure(conn, requestId, commandError('command_failed', 'discard failed: ' + chromeErrorMessage(discardErr), payload.tab_id));
          return;
        }
        let after = discardedTab;
        if (!after || after.discarded !== true) {
          try {
            const checked = await browserApi.tabs.get(resolved.localId);
            if (checked && checked.discarded === true) after = checked;
          } catch (_) {
            // Chrome can replace the tab id on discard; match the replacement below.
          }
        }
        if (!after || after.discarded !== true) {
          try {
            const all = await browserApi.tabs.query({ windowId: resolved.tab.windowId });
            const replacement = all.find((candidate) =>
              candidate
              && candidate.discarded === true
              && candidate.index === resolved.tab.index
              && candidate.url === resolved.tab.url
            );
            if (replacement) after = replacement;
          } catch (_) {
            // Fall through to the explicit failure below.
          }
        }
        if (!after || after.discarded !== true) {
          await commandFailure(conn, requestId, commandError('command_failed', 'tab could not be discarded', payload.tab_id));
          return;
        }
      } else {
        // Firefox/Zen `tabs.reload` wakes a discarded tab in the background
        // without activating it or focusing its window (verified by
        // tests/integration/operation_capability_probe.py). The reload still
        // loads in the tab's original window and emits discarded/status events.
        await browserApi.tabs.reload(resolved.localId);
      }
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      const message = chromeErrorMessage(err);
      const code = /no tab|not found|invalid tab/i.test(message) ? 'stale_tab_id' : 'command_failed';
      await commandFailure(conn, requestId, commandError(code, message, payload.tab_id));
    }
    return;
  }
  if (type === 'focus_window') {
    const localWindow = parseLocalId(browserId, payload.window_id, 'win');
    if (localWindow === null) {
      await commandFailure(conn, requestId, commandError('stale_tab_id', 'window identifier is stale or unknown', null, 'window_id'));
      return;
    }
    try {
      const focused = await browserApi.windows.update(localWindow, { focused: true });
      if (!focused) {
        await commandFailure(conn, requestId, commandError('command_failed', 'window no longer exists', null, 'window_id'));
        return;
      }
      // Confirm the focus change through the authoritative getLastFocused
      // query before emitting the focus event (headless environments may
      // acknowledge windows.update without changing focus).
      let focusConfirmed = true;
      try {
        const current = await browserApi.windows.getLastFocused();
        focusConfirmed = !!current && current.id === localWindow;
      } catch (_) {
        focusConfirmed = false;
      }
      if (!focusConfirmed) {
        await commandFailure(conn, requestId, commandError(
          'command_failed',
          'window focus could not be confirmed by the browser',
          null,
          'window_id',
        ));
        return;
      }
      postCommandResponse(conn, requestId, true);
      postEnvelope(conn, { type: 'window_focused', window_id: payload.window_id });
    } catch (err) {
      await commandFailure(conn, requestId, commandError('command_failed', chromeErrorMessage(err), null, 'window_id'));
    }
    return;
  }
  if (type === 'create_tab_group') {
    await handleCreateTabGroup(conn, browserId, payload, requestId);
    return;
  }
  if (type === 'update_tab_group') {
    await handleUpdateTabGroup(conn, browserId, payload, requestId);
    return;
  }
  if (type === 'remove_tab_group') {
    await handleRemoveTabGroup(conn, browserId, payload, requestId);
    return;
  }
  if (type === 'add_tabs_to_group') {
    await handleAddTabsToGroup(conn, browserId, payload, requestId);
    return;
  }
  if (type === 'remove_tabs_from_group') {
    await handleRemoveTabsFromGroup(conn, browserId, payload, requestId);
    return;
  }
  await commandFailure(conn, requestId, commandError('unknown_message_type', 'unknown command'));
}

async function handleNativeMessage(conn, message) {
  if (activeConnection !== conn) return;
  const validation = validateIncoming(message);
  if (!validation.ok) {
    const attemptedType = isPlainObject(message) && isPlainObject(message.payload)
      && typeof message.payload.type === 'string'
      ? ` type=${message.payload.type.slice(0, 80)}`
      : '';
    console.warn(`BloodyTabs adapter: rejected ${validation.code}${validation.field ? ' (' + validation.field + ')' : ''}${attemptedType}: ${validation.message}`);
    const requestId = isPlainObject(message) && isNonNegativeInt(message.request_id)
      ? message.request_id
      : undefined;
    postErrorEnvelope(conn, requestId, validation.code, validation.message, validation.field);
    return;
  }
  const payload = message.payload;
  const type = validation.type;
  if (type === 'error') {
    console.warn(`BloodyTabs adapter: host reported ${payload.error.code}`);
    return;
  }
  if (type === 'client_hello') {
    await sendSnapshot(conn);
    return;
  }
  await handleCommand(conn, type, payload, message.request_id);
}

function registerTabEvents() {
  browserApi.tabs.onCreated.addListener((tab) => {
    if (!tab || typeof tab.id !== 'number' || tab.id < 0 || typeof tab.windowId !== 'number' || tab.windowId < 0) return;
    void trackTabId(tab.id);
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, { type: 'tab_created', tab: toProtocolTab(tab, browserId) });
    });
  });

  browserApi.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
    if (!tab || typeof tab.id !== 'number' || tab.id < 0 || typeof tab.windowId !== 'number' || tab.windowId < 0) return;
    void trackTabId(tab.id);
    const change = changeInfo || {};
    const pinnedChanged = Object.prototype.hasOwnProperty.call(change, 'pinned');
    const discardedChanged = Object.prototype.hasOwnProperty.call(change, 'discarded');
    const otherKeys = ['title', 'url', 'favIconUrl', 'status', 'audible', 'active', 'lastAccessed', 'groupId'];
    const otherChanged = otherKeys.some((key) => Object.prototype.hasOwnProperty.call(change, key));
    if (!pinnedChanged && !discardedChanged && !otherChanged) return;
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      const tabKey = tabIdFor(browserId, tab.id);
      if (pinnedChanged) {
        postEnvelope(conn, { type: 'tab_pinned', tab_id: tabKey, pinned: tab.pinned === true });
      }
      if (discardedChanged) {
        postEnvelope(conn, { type: 'tab_discarded', tab_id: tabKey, discarded: tab.discarded === true });
      }
      if (otherChanged || (!pinnedChanged && !discardedChanged)) {
        postEnvelope(conn, { type: 'tab_updated', tab: toProtocolTab(tab, browserId) });
      }
    });
  });

  browserApi.tabs.onRemoved.addListener((tabId) => {
    if (typeof tabId !== 'number' || !Number.isSafeInteger(tabId) || tabId < 0) return;
    void untrackTabId(tabId);
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, { type: 'tab_closed', tab_id: tabIdFor(browserId, tabId) });
    });
  });

  browserApi.tabs.onActivated.addListener((activeInfo) => {
    if (!activeInfo || typeof activeInfo.tabId !== 'number' || activeInfo.tabId < 0
        || typeof activeInfo.windowId !== 'number' || activeInfo.windowId < 0) return;
    void trackTabId(activeInfo.tabId);
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, {
        type: 'tab_activated',
        tab_id: tabIdFor(browserId, activeInfo.tabId),
        window_id: windowIdFor(browserId, activeInfo.windowId),
      });
    });
  });

  browserApi.tabs.onReplaced.addListener((addedTabId, removedTabId) => {
    if (typeof addedTabId !== 'number' || addedTabId < 0
        || typeof removedTabId !== 'number' || removedTabId < 0) return;
    void (async () => {
      await untrackTabId(removedTabId);
      await trackTabId(addedTabId);
    })();
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, {
        type: 'tab_replaced',
        old_tab_id: tabIdFor(browserId, removedTabId),
        new_tab_id: tabIdFor(browserId, addedTabId),
      });
    });
  });

  browserApi.tabs.onMoved.addListener((tabId, moveInfo) => {
    if (typeof tabId !== 'number' || tabId < 0
        || !moveInfo || typeof moveInfo.windowId !== 'number' || typeof moveInfo.toIndex !== 'number') return;
    void trackTabId(tabId);
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, {
        type: 'tab_moved',
        tab_id: tabIdFor(browserId, tabId),
        window_id: windowIdFor(browserId, moveInfo.windowId),
        index: moveInfo.toIndex,
      });
    });
  });

  browserApi.tabs.onAttached.addListener((tabId, attachInfo) => {
    if (typeof tabId !== 'number' || tabId < 0
        || !attachInfo || typeof attachInfo.newWindowId !== 'number' || typeof attachInfo.newPosition !== 'number') return;
    void trackTabId(tabId);
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, {
        type: 'tab_moved',
        tab_id: tabIdFor(browserId, tabId),
        window_id: windowIdFor(browserId, attachInfo.newWindowId),
        index: attachInfo.newPosition,
      });
    });
  });

  browserApi.windows.onFocusChanged.addListener((windowId) => {
    if (typeof windowId !== 'number' || windowId === browserApi.windows.WINDOW_ID_NONE) return;
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, {
        type: 'window_focused',
        window_id: windowIdFor(browserId, windowId),
      });
    });
  });

  const tabGroupsApi = browserApi.tabGroups;
  if (tabGroupsApi && typeof tabGroupsApi === 'object') {
    if (tabGroupsApi.onCreated && typeof tabGroupsApi.onCreated.addListener === 'function') {
      tabGroupsApi.onCreated.addListener((group) => {
        if (!group || typeof group.id !== 'number' || !Number.isSafeInteger(group.id) || group.id < 0) return;
        withConnection(async (conn) => {
          await ensureGroupCapabilities();
          if (!groupCapabilities.metadata) return;
          const browserId = await getBrowserId();
          postGroupCreated(conn, group, browserId);
        });
      });
    }
    if (tabGroupsApi.onUpdated && typeof tabGroupsApi.onUpdated.addListener === 'function') {
      tabGroupsApi.onUpdated.addListener((group) => {
        if (!group || typeof group.id !== 'number' || !Number.isSafeInteger(group.id) || group.id < 0) return;
        withConnection(async (conn) => {
          await ensureGroupCapabilities();
          if (!groupCapabilities.metadata) return;
          const browserId = await getBrowserId();
          postGroupUpdated(conn, group, browserId);
        });
      });
    }
    if (tabGroupsApi.onRemoved && typeof tabGroupsApi.onRemoved.addListener === 'function') {
      tabGroupsApi.onRemoved.addListener((removed) => {
        const groupId = typeof removed === 'number'
          ? removed
          : (removed && typeof removed === 'object' && typeof removed.id === 'number' ? removed.id : null);
        if (groupId === null || !Number.isSafeInteger(groupId) || groupId < 0) return;
        withConnection(async (conn) => {
          await ensureGroupCapabilities();
          if (!groupCapabilities.metadata) return;
          const browserId = await getBrowserId();
          postGroupRemoved(conn, groupId, browserId);
        });
      });
    }
  }
}

registerTabEvents();

browserApi.runtime.onInstalled.addListener(() => {
  ensureConnected();
});

browserApi.runtime.onStartup.addListener(() => {
  ensureConnected();
});

if (browserApi.alarms && browserApi.alarms.onAlarm && typeof browserApi.alarms.onAlarm.addListener === 'function') {
  browserApi.alarms.onAlarm.addListener((alarm) => {
    if (alarm && alarm.name === RECONNECT_ALARM) {
      reconnectAlarmArmed = false;
      ensureConnected();
      if (!activeConnection) scheduleReconnect();
    }
  });
}

if (browserApi.runtime.onSuspend && typeof browserApi.runtime.onSuspend.addListener === 'function') {
  browserApi.runtime.onSuspend.addListener(() => {
    if (activeConnection) {
      try {
        activeConnection.port.disconnect();
      } catch (_) {
        // Port already gone.
      }
      activeConnection = null;
    }
  });
}

ensureConnected();
