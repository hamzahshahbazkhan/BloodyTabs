'use strict';
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const adapterPath = process.argv[2];
if (!adapterPath) throw new Error('missing adapter path');
const isChromium = adapterPath.includes('/chromium/');
const src = fs.readFileSync(adapterPath, 'utf8');

function clone(value) { return JSON.parse(JSON.stringify(value)); }
function makeEvent() {
  const listeners = [];
  return {
    addListener(fn) { listeners.push(fn); },
    call(...args) { for (const fn of [...listeners]) fn(...args); },
  };
}
function makeStorage(map) {
  return {
    async get(key) {
      if (typeof key === 'string') return map.has(key) ? { [key]: clone(map.get(key)) } : {};
      return {};
    },
    async set(obj) { for (const [k, v] of Object.entries(obj)) map.set(k, clone(v)); },
  };
}
function makePort() {
  const sent = [];
  const msg = makeEvent();
  const disc = makeEvent();
  return {
    sent,
    onMessage: msg,
    onDisconnect: disc,
    postMessage(m) { sent.push(clone(m)); },
    disconnect() {},
    deliver(m) { msg.call(m); },
    fireDisconnect() { disc.call(); },
  };
}
function tab(id, windowId, index, title, extra = {}) {
  return Object.assign({
    id, windowId, index, title, url: `http://example.test/${title}`,
    domain: 'example.test', active: false, pinned: false, discarded: false,
    audible: false, status: 'complete', lastAccessed: 1700000000000 + id,
    groupId: -1,
  }, extra);
}
function makeMock() {
  const tabs = new Map([
    [1, tab(1, 1, 0, 'One', { active: true })],
    [2, tab(2, 1, 1, 'Two')],
  ]);
  const events = {
    onCreated: makeEvent(), onUpdated: makeEvent(), onRemoved: makeEvent(),
    onActivated: makeEvent(), onReplaced: makeEvent(), onMoved: makeEvent(),
    onAttached: makeEvent(), onDetached: makeEvent(),
  };
  const calls = { tabUpdate: [], windowUpdate: [], windowRemove: [], restore: [] };
  let focusedWindowId = 1;
  let recentlyClosed = [];
  let restoreTab = null;
  let restoreFocusWindow = null;
  const groupEvents = { onCreated: makeEvent(), onUpdated: makeEvent(), onRemoved: makeEvent(), onMoved: makeEvent() };
  let removeResolve = null;
  let moveMode = 'success-object';
  const moveCalls = [];
  let port = null;
  const runtime = {
    connectNative() { port = makePort(); return port; },
    onInstalled: makeEvent(), onStartup: makeEvent(), onSuspend: makeEvent(),
    lastError: null,
  };
  if (!isChromium) {
    runtime.getBrowserInfo = async () => ({ name: 'Firefox', version: '162.0.2' });
  }
  const tabsApi = {
    onCreated: events.onCreated, onUpdated: events.onUpdated, onRemoved: events.onRemoved,
    onActivated: events.onActivated, onReplaced: events.onReplaced,
    onMoved: events.onMoved, onAttached: events.onAttached, onDetached: events.onDetached,
    async query(q = {}) {
      let out = [...tabs.values()];
      if (q && typeof q.windowId === 'number') out = out.filter((t) => t.windowId === q.windowId);
      return out.map(clone);
    },
    async get(id) {
      if (!tabs.has(id)) throw new Error(`No tab with id ${id}`);
      return clone(tabs.get(id));
    },
    async update(id, props) {
      calls.tabUpdate.push({ id, props: clone(props) });
      if (!tabs.has(id)) throw new Error(`No tab with id ${id}`);
      Object.assign(tabs.get(id), props);
      return clone(tabs.get(id));
    },
    async remove(id) {
      return await new Promise((resolve, reject) => {
        removeResolve = () => {
          if (!tabs.has(id)) { reject(new Error(`No tab with id ${id}`)); return; }
          tabs.delete(id);
          resolve();
        };
      });
    },
    async discard(id) {
      if (!tabs.has(id)) throw new Error(`No tab with id ${id}`);
      tabs.get(id).discarded = true;
      return clone(tabs.get(id));
    },
    async reload() {},
    async move(id, props) {
      moveCalls.push({ id, props: clone(props) });
      if (moveMode === 'empty') return [];
      if (moveMode === 'object' || moveMode === 'success-object') {
        const moved = clone({ ...tabs.get(id), ...props });
        if (typeof props.windowId === 'number') {
          const destHasActive = [...tabs.values()].some((t) => t.id !== id && t.windowId === props.windowId && t.active === true);
          moved.windowId = props.windowId;
          if (destHasActive) moved.active = false;
        }
        if (typeof props.index === 'number') moved.index = props.index;
        tabs.set(id, clone(moved));
        return clone(moved);
      }
      if (moveMode === 'array') {
        const moved = clone({ ...tabs.get(id), ...props });
        if (typeof props.windowId === 'number') moved.windowId = props.windowId;
        if (typeof props.index === 'number') moved.index = props.index;
        tabs.set(id, clone(moved));
        return [clone(moved)];
      }
      if (moveMode === 'wrong-index') return clone({ ...tabs.get(id), ...props, index: props.index + 1 });
      if (moveMode === 'wrong-window') return clone({ ...tabs.get(id), ...props, windowId: props.windowId + 1 });
      throw new Error('unexpected move mode');
    },
    async group() { return 1; },
    async ungroup() {},
    async create() {},
  };
  const windows = {
    WINDOW_ID_NONE: -1,
    onFocusChanged: makeEvent(),
    async get(id) { return { id }; },
    async getAll() {
      const ids = [...new Set([...tabs.values()].map((t) => t.windowId))];
      return ids.map((id) => ({ id, type: 'normal' }));
    },
    async remove(id) {
      calls.windowRemove.push(id);
      for (const [key, value] of [...tabs.entries()]) {
        if (value.windowId === id) tabs.delete(key);
      }
      return true;
    },
    async getLastFocused() { return { id: focusedWindowId }; },
    async create(props = {}) {
      if (typeof props.tabId === 'number' && tabs.has(props.tabId)) {
        const moved = tabs.get(props.tabId);
        moved.windowId = 2;
        moved.index = 0;
        moved.pinned = false;
        moved.active = true;
        return { id: 2, tabs: [clone(moved)] };
      }
      return { id: 2 };
    },
    async update(id, props) {
      calls.windowUpdate.push({ id, props: clone(props) });
      if (props && props.focused === true) focusedWindowId = id;
      return { id, ...props };
    },
  };
  const sessions = {
    async getRecentlyClosed(options = {}) {
      const max = typeof options.maxResults === 'number' ? options.maxResults : recentlyClosed.length;
      return clone(recentlyClosed.slice(0, max));
    },
    async restore(sessionId) {
      calls.restore.push(sessionId);
      if (!restoreTab) throw new Error('No recently closed tab to restore');
      const restored = clone(restoreTab);
      tabs.set(restored.id, clone(restored));
      for (const t of tabs.values()) {
        if (t.windowId === restored.windowId) t.active = (t.id === restored.id);
      }
      if (typeof restoreFocusWindow === 'number') focusedWindowId = restoreFocusWindow;
      return { tab: clone(restored) };
    },
  };
  const mock = {
    browser: {
      storage: { local: makeStorage(new Map()), session: makeStorage(new Map()) },
      runtime,
      permissions: { async contains() { return true; } },
      alarms: { create() {}, clear: async () => true, onAlarm: makeEvent() },
      tabs: tabsApi,
      windows,
      sessions,
      tabGroups: {
        onCreated: groupEvents.onCreated, onUpdated: groupEvents.onUpdated,
        onRemoved: groupEvents.onRemoved, onMoved: groupEvents.onMoved,
        async query() { return []; },
        async get() { throw new Error('no group'); },
        async update() {},
      },
    },
    tabs,
    calls,
    events,
    queueRestore(tabObj, focusWindow) {
      recentlyClosed = [{ tab: Object.assign({ sessionId: `sid-${tabObj.id}` }, clone(tabObj)) }];
      restoreTab = clone(tabObj);
      restoreFocusWindow = focusWindow;
    },
    port() { return port; },
    resolveRemove() { assert(removeResolve, 'no pending remove'); removeResolve(); removeResolve = null; },
    setMoveMode(mode) { moveMode = mode; },
    moveCalls,
    runTimers() { const pending = (mock.timers || []).splice(0); for (const fn of pending) fn(); },
  };
  return mock;
}
let uuidCounter = 0;
function loadAdapter(mock) {
  const sandbox = {
    browser: mock.browser,
    chrome: mock.browser,
    console: { info() {}, warn() {}, log() {} },
    setTimeout(fn) { mock.timers = (mock.timers || []); mock.timers.push(fn); return mock.timers.length; },
    clearTimeout() {},
    URL,
    crypto: { randomUUID: () => `11111111-2222-4333-8444-${String(++uuidCounter).padStart(12, '0')}` },
    Promise, JSON, Object, Array, Set, Map, Number, Date, Math, RegExp, Error, String, Boolean,
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: adapterPath });
  return sandbox;
}
const flush = (ms = 30) => new Promise((resolve) => setTimeout(resolve, ms));

(async () => {
  // 1. A queued event from a disconnected connection must not leak onto the
  // replacement connection before its browser_connected frame.
  {
    const mock = makeMock();
    loadAdapter(mock);
    await flush();
    const p1 = mock.port();
    assert.strictEqual(p1.sent[0].payload.type, 'browser_connected');
    const browserId = p1.sent[0].payload.browser_id;
    p1.deliver({ version: 1, request_id: 7, payload: { type: 'close_tab', tab_id: `${browserId}:tab:1` } });
    await flush(10);
    // Browser event arrives while the slow close command is still in flight.
    mock.events.onUpdated.call(2, { title: 'Two changed' }, clone(mock.tabs.get(2)));
    await flush(10);
    p1.fireDisconnect();
    mock.runTimers();
    await flush(5);
    const p2 = mock.port();
    assert(p2 && p2 !== p1, 'adapter should reconnect with a new port');
    mock.resolveRemove();
    await flush(50);
    assert.strictEqual(p2.sent[0].payload.type, 'browser_connected',
      `stale event leaked before browser_connected: ${JSON.stringify(p2.sent)}`);
    assert(!p2.sent.some((m) => m.payload.type === 'tab_updated'),
      'stale event from old connection was delivered to replacement connection');
    // Normal events after reconnect still flow after browser_connected.
    mock.events.onUpdated.call(2, { title: 'Two after' }, clone(mock.tabs.get(2)));
    await flush(30);
    const updatedIndex = p2.sent.findIndex((m) => m.payload.type === 'tab_updated');
    assert(updatedIndex > 0, 'new connection event should be delivered after browser_connected');
  }

  // 2. tabs.move results are validated honestly on both browser APIs.
  {
    const mock = makeMock();
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    let rid = 100;
    async function moveCommand(mode) {
      mock.setMoveMode(mode);
      rid += 1;
      const requestId = rid;
      port.deliver({
        version: 1,
        request_id: requestId,
        payload: {
          type: 'move_tab',
          tab_id: `${browserId}:tab:2`,
          window_id: `${browserId}:win:1`,
          index: 0,
        },
      });
      await flush(40);
      return port.sent.filter((m) => m.request_id === requestId && m.payload.type === 'command_response').pop();
    }
    let response = await moveCommand('empty');
    assert(response && response.payload.ok === false, `empty move result must fail: ${JSON.stringify(response)}`);
    assert.strictEqual(response.error.code, 'command_failed');
    assert(response.error.message.includes('did not move'), response.error.message);
    response = await moveCommand('wrong-index');
    assert(response.payload.ok === false, `mismatched index must fail: ${JSON.stringify(response)}`);
    assert(response.error.message.includes('index'), response.error.message);
    response = await moveCommand('wrong-window');
    assert(response.payload.ok === false, `mismatched window must fail: ${JSON.stringify(response)}`);
    response = await moveCommand('object');
    assert(response.payload.ok === true, `object move result must succeed: ${JSON.stringify(response)}`);
    response = await moveCommand('array');
    assert(response.payload.ok === true, `array move result must succeed: ${JSON.stringify(response)}`);
    // The adapter passes the clamped destination index to the browser API and
    // must not accept a response for a different requested destination.
    assert(mock.moveCalls.every((call) => call.id === 2 && call.props.windowId === 1 && call.props.index === 0),
      JSON.stringify(mock.moveCalls));
  }

  // 3. Gecko windows.create({tabId}) can silently unpin a pinned tab without
  // a pinned-change event; the Gecko adapter must publish refreshed tab state.
  if (!isChromium) {
    const mock = makeMock();
    mock.tabs.get(1).pinned = true;
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    port.deliver({
      version: 1,
      request_id: 300,
      payload: { type: 'move_tab_to_new_window', tab_id: `${browserId}:tab:1` },
    });
    await flush(50);
    const response = port.sent.find((m) => m.request_id === 300 && m.payload.type === 'command_response');
    assert(response && response.payload.ok === true, JSON.stringify(response));
    const update = port.sent.find((m) =>
      m.payload.type === 'tab_updated'
      && m.payload.tab.id === `${browserId}:tab:1`
      && m.payload.tab.pinned === false
      && m.payload.tab.window_id === `${browserId}:win:2`);
    assert(update, `Gecko adapter did not reconcile silent unpin: ${JSON.stringify(port.sent)}`);
  }
  // 4. Transient negative tab indices (for example Chromium's -1 while a tab
  // is detached during a cross-window move) must not be emitted as invalid
  // protocol u64 index values.
  {
    const mock = makeMock();
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    const updated = clone(mock.tabs.get(2));
    updated.index = -1;
    updated.groupId = -1;
    mock.events.onUpdated.call(2, { groupId: -1 }, updated);
    await flush(30);
    const frame = port.sent.filter((m) =>
      m.payload.type === 'tab_updated' && m.payload.tab.id === `${browserId}:tab:2`).pop();
    assert(frame, 'expected tab_updated for groupId change while detached');
    assert.strictEqual(frame.payload.tab.index, null,
      `negative index leaked into protocol: ${JSON.stringify(frame)}`);
  }
  // 5. Restore corrects activation/focus stolen by sessions.restore while
  // returning authoritative restored metadata (and keeps pinned state).
  {
    const mock = makeMock();
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    mock.tabs.set(3, tab(3, 2, 0, 'Three', { active: true }));
    mock.queueRestore(tab(4, 1, 1, 'Restored Four', { active: true, pinned: true }), 2);
    port.deliver({ version: 1, request_id: 400, payload: { type: 'restore_closed_tab' } });
    await flush(100);
    const response = port.sent.find((m) => m.request_id === 400 && m.payload.type === 'command_response');
    assert(response && response.payload.ok === true, JSON.stringify(port.sent));
    assert.strictEqual(response.payload.restored.kind, 'tab');
    assert.deepStrictEqual(response.payload.restored.tab_ids, [`${browserId}:tab:4`]);
    assert.strictEqual(response.payload.restored.window_id, `${browserId}:win:1`, JSON.stringify({sent:port.sent.slice(-4), calls:mock.calls, tabs:[...mock.tabs.entries()]}));
    assert(mock.calls.tabUpdate.some((c) => c.id === 1 && c.props.active === true),
      `previous active tab was not reactivated: ${JSON.stringify(mock.calls.tabUpdate)}`);
    assert(mock.calls.windowUpdate.some((c) => c.id === 1 && c.props.focused === true),
      `previous focused window was not refocused: ${JSON.stringify(mock.calls.windowUpdate)}`);
    assert.strictEqual(mock.tabs.get(1).active, true);
    assert.strictEqual(mock.tabs.get(4).pinned, true);
    assert.strictEqual(mock.tabs.get(4).windowId, 1);
  }
  // 5b. A tab-shaped restore whose original window disappeared must not leave
  // an unnecessary new window when another normal window exists; relocate it
  // into the prior focused window at the original index/pin slot.
  {
    const mock = makeMock();
    mock.tabs.get(1).active = true;
    mock.tabs.get(2).active = false;
    mock.tabs.set(3, tab(3, 2, 0, 'Second Window', { active: true }));
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    mock.queueRestore(tab(4, 99, 1, 'Relocated Four', { active: true, pinned: false }), 99);
    port.deliver({ version: 1, request_id: 450, payload: { type: 'restore_closed_tab' } });
    await flush(120);
    const response = port.sent.find((m) => m.request_id === 450 && m.payload.type === 'command_response');
    assert(response && response.payload.ok === true, JSON.stringify(port.sent));
    assert.strictEqual(response.payload.restored.window_id, `${browserId}:win:1`);
    assert.strictEqual(mock.tabs.get(1).active, true);
    assert.strictEqual(mock.tabs.get(4).active, false);
    assert.strictEqual(mock.tabs.get(4).windowId, 1);
    assert.strictEqual(mock.tabs.get(4).index, 1);
    assert(mock.calls.windowRemove.includes(99), `empty restored window was not removed: ${JSON.stringify(mock.calls.windowRemove)}`);
    assert(mock.calls.windowUpdate.some((c) => c.id === 1 && c.props.focused === true));
  }
  // 6. focus_window confirms via getLastFocused and emits authoritative
  // window_focused for recent-window cycling consumers.
  {
    const mock = makeMock();
    loadAdapter(mock);
    await flush();
    const port = mock.port();
    const browserId = port.sent[0].payload.browser_id;
    port.deliver({
      version: 1,
      request_id: 500,
      payload: { type: 'focus_window', window_id: `${browserId}:win:2` },
    });
    await flush(60);
    const response = port.sent.find((m) => m.request_id === 500 && m.payload.type === 'command_response');
    assert(response && response.payload.ok === true, JSON.stringify(port.sent));
    const focusEvent = port.sent.find((m) => m.payload.type === 'window_focused'
      && m.payload.window_id === `${browserId}:win:2`);
    assert(focusEvent, `focus_window did not emit window_focused: ${JSON.stringify(port.sent)}`);
  }
  console.log(`adapter reliability mock (${isChromium ? 'chromium' : 'gecko'}): ok`);
})().catch((err) => { console.error(err); process.exit(1); });
