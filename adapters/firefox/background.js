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
const EXTENSION_VERSION = '0.1.0';
const ADAPTER_NAME = `bloodytabs-firefox-adapter/${EXTENSION_VERSION}`;
const BROWSER_NAME = 'Firefox';

let activeConnection = null;
let browserIdPromise = null;
let outputQueue = Promise.resolve();
let reconnectTimer = null;
let reconnectAlarmArmed = false;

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
    restore_closed: sessionsAvailable(),
    resource_metrics: false,
    host_metrics: false,
    favicon_metadata: true,
    last_accessed: true,
    tab_group_membership: false,
    tab_group_metadata: false,
    tab_group_create: false,
    tab_group_remove: false,
    tab_group_add_tabs: false,
    tab_group_remove_tabs: false,
    tab_group_update_title: false,
    tab_group_update_color: false,
    tab_group_collapse: false,
    tab_group_expand: false,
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
      try {
        const stored = await browserApi.storage.local.get('browserInstanceToken');
        if (stored && typeof stored.browserInstanceToken === 'string' && stored.browserInstanceToken.length > 0) {
          token = stored.browserInstanceToken;
        }
      } catch (_) {
        // Fall through to a fresh profile-scoped identity.
      }
      if (!token) {
        token = typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
        try {
          await browserApi.storage.local.set({ browserInstanceToken: token });
        } catch (_) {
          // Local storage can be unavailable in unusual host configurations.
        }
      }
      return `${family}-${token}`;
    })();
  }
  return browserIdPromise;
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
  return {
    id: tabIdFor(browserId, tab.id),
    browser_id: browserId,
    window_id: windowIdFor(browserId, tab.windowId),
    index: typeof tab.index === 'number' ? tab.index : null,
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

function postCommandResponse(conn, requestId, ok, message = null, error = null, restored = null) {
  const payload = { type: 'command_response', ok };
  if (message) payload.message = message;
  if (restored) payload.restored = restored;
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
  const browserId = await getBrowserId();
  const family = await getBrowserFamily();
  const browserName = await getBrowserName();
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
  const browserId = await getBrowserId();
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
  for (const tab of tabs) {
    if (!tab || typeof tab.id !== 'number' || typeof tab.windowId !== 'number' || tab.windowId < 0) continue;
    mapped.push(toProtocolTab(tab, browserId));
  }
  postEnvelope(conn, { type: 'tab_snapshot', tabs: mapped }, requestId);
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
  const conn = { port, sequence: 0 };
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
  enqueue(async () => {
    const conn = activeConnection;
    if (!conn) return;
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
  if (error.tab_id !== undefined && error.tab_id !== null && typeof error.tab_id !== 'string') {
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
  if (!isPlainObject(message.payload)) {
    return invalid('missing_field', 'required field is missing', 'payload');
  }
  const payload = message.payload;
  if (typeof payload.type !== 'string') {
    return invalid('missing_field', 'required field is missing', 'payload.type');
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
    if (typeof payload.client_name !== 'string' || payload.client_name.length === 0) {
      return invalid('missing_field', 'required field is missing', 'client_name');
    }
    if (typeof payload.client_version !== 'string' || payload.client_version.length === 0) {
      return invalid('missing_field', 'required field is missing', 'client_version');
    }
    return { ok: true, type };
  }

  const requiresRequest = type !== 'client_hello';
  if (requiresRequest && !isNonNegativeInt(message.request_id)) {
    return invalid('missing_field', 'required field is missing', 'request_id');
  }
  if (type === 'request_capabilities' || type === 'request_snapshot') {
    return { ok: true, type };
  }
  if (type === 'set_metrics_sampling') {
    if (typeof payload.enabled !== 'boolean') {
      return invalid('missing_field', 'required field is missing', 'enabled');
    }
    return { ok: true, type };
  }
  if (type === 'activate_tab' || type === 'close_tab') {
    if (typeof payload.tab_id !== 'string' || payload.tab_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'tab_id');
    }
    return { ok: true, type };
  }
  if (type === 'move_tab') {
    if (typeof payload.tab_id !== 'string' || payload.tab_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'tab_id');
    }
    if (typeof payload.window_id !== 'string' || payload.window_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'window_id');
    }
    if (!isNonNegativeInt(payload.index)) {
      return invalid('missing_field', 'required field is missing', 'index');
    }
    return { ok: true, type };
  }
  if (type === 'move_tab_to_new_window') {
    if (typeof payload.tab_id !== 'string' || payload.tab_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'tab_id');
    }
    return { ok: true, type };
  }
  if (type === 'restore_closed_tab') {
    return { ok: true, type };
  }
  if (type === 'set_pinned') {
    if (typeof payload.tab_id !== 'string' || payload.tab_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'tab_id');
    }
    if (typeof payload.pinned !== 'boolean') {
      return invalid('missing_field', 'required field is missing', 'pinned');
    }
    return { ok: true, type };
  }
  if (type === 'set_discarded') {
    if (typeof payload.tab_id !== 'string' || payload.tab_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'tab_id');
    }
    if (typeof payload.discarded !== 'boolean') {
      return invalid('missing_field', 'required field is missing', 'discarded');
    }
    return { ok: true, type };
  }
  if (type === 'focus_window') {
    if (typeof payload.window_id !== 'string' || payload.window_id.length === 0) {
      return invalid('missing_field', 'required field is missing', 'window_id');
    }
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

function commandError(code, message, tabId = null, field = null) {
  const error = { code, message };
  if (tabId) error.tab_id = tabId;
  if (field) error.field = field;
  return error;
}

async function commandFailure(conn, requestId, error) {
  postCommandResponse(conn, requestId, false, null, error);
}

async function handleCommand(conn, type, payload, requestId) {
  const browserId = await getBrowserId();
  if (type === 'request_capabilities') {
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
      await browserApi.tabs.move(resolved.localId, { windowId: localWindow, index: clampedIndex });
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
    try {
      const created = await browserApi.windows.create({ tabId: resolved.localId });
      if (!created || typeof created.id !== 'number') {
        await commandFailure(conn, requestId, commandError('command_failed', 'could not create a new window', payload.tab_id));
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
  if (type === 'restore_closed_tab') {
    if (!sessionsAvailable()) {
      await commandFailure(conn, requestId, commandError(
        'unsupported_capability',
        'browserApi.sessions API is unavailable; reload the extension and verify the sessions permission',
      ));
      return;
    }
    try {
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
      const restoredMeta = await restoreSummary(restored, browserId, fallbackKind);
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
        // Chromium exposes no separate background-undiscard API; activating,
        // focusing and, if still discarded (already active/focused), reloading
        // wakes discarded contents reliably.
        await activateAndWakeTab(resolved.localId, resolved.tab.windowId);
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
      postCommandResponse(conn, requestId, true);
    } catch (err) {
      await commandFailure(conn, requestId, commandError('command_failed', chromeErrorMessage(err), null, 'window_id'));
    }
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
    if (!tab || typeof tab.id !== 'number' || typeof tab.windowId !== 'number' || tab.windowId < 0) return;
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, { type: 'tab_created', tab: toProtocolTab(tab, browserId) });
    });
  });

  browserApi.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
    if (!tab || typeof tab.id !== 'number' || typeof tab.windowId !== 'number' || tab.windowId < 0) return;
    const change = changeInfo || {};
    const pinnedChanged = Object.prototype.hasOwnProperty.call(change, 'pinned');
    const discardedChanged = Object.prototype.hasOwnProperty.call(change, 'discarded');
    const otherKeys = ['title', 'url', 'favIconUrl', 'status', 'audible', 'active', 'lastAccessed'];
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
    withConnection(async (conn) => {
      const browserId = await getBrowserId();
      postEnvelope(conn, { type: 'tab_closed', tab_id: tabIdFor(browserId, tabId) });
    });
  });

  browserApi.tabs.onActivated.addListener((activeInfo) => {
    if (!activeInfo || typeof activeInfo.tabId !== 'number' || typeof activeInfo.windowId !== 'number') return;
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
    if (typeof addedTabId !== 'number' || typeof removedTabId !== 'number') return;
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
    if (!moveInfo || typeof moveInfo.windowId !== 'number' || typeof moveInfo.toIndex !== 'number') return;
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
    if (!attachInfo || typeof attachInfo.newWindowId !== 'number' || typeof attachInfo.newPosition !== 'number') return;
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
