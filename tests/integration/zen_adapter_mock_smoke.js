'use strict';
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');
const srcPath = process.argv[2];
if (!srcPath) throw new Error('missing background.js path');
const src = fs.readFileSync(srcPath, 'utf8');
let uuidCounter = 0;

function clone(v) { return JSON.parse(JSON.stringify(v)); }
function makeEvent() {
  const listeners = [];
  return {
    addListener(fn) { listeners.push(fn); },
    call(...args) { for (const fn of [...listeners]) fn(...args); },
    listeners,
  };
}
function makeStorage(map) {
  return {
    async get(key) {
      if (typeof key === 'string') return map.has(key) ? { [key]: clone(map.get(key)) } : {};
      if (Array.isArray(key)) { const out={}; for (const k of key) if (map.has(k)) out[k]=clone(map.get(k)); return out; }
      return {};
    },
    async set(obj) { for (const [k,v] of Object.entries(obj)) map.set(k, clone(v)); },
  };
}
function makePort() {
  const sent = [];
  const msg = makeEvent();
  const disc = makeEvent();
  return {
    sent, onMessage: msg, onDisconnect: disc,
    postMessage(m) { sent.push(clone(m)); },
    disconnect() {},
    deliver(m) { msg.call(m); },
  };
}
function makeMock(options={}) {
  const storageLocal = options.storageLocal || new Map();
  const storageSession = options.storageSession || new Map();
  const tabs = options.tabs || new Map();
  let activeIds = new Set(options.activeIds || []);
  const groups = options.groups || new Map();
  let nextGroupId = options.nextGroupId || 100;
  let nextRestoreId = options.nextRestoreId || 500;
  let recentlyClosed = [];
  const calls = { group: [], ungroup: [], move: [], update: [], remove: [], createWindow: [], restore: [] };
  const events = {
    tabs: { onCreated: makeEvent(), onUpdated: makeEvent(), onRemoved: makeEvent(), onActivated: makeEvent(), onReplaced: makeEvent(), onMoved: makeEvent(), onAttached: makeEvent(), onDetached: makeEvent() },
    tabGroups: { onCreated: makeEvent(), onUpdated: makeEvent(), onRemoved: makeEvent(), onMoved: makeEvent() },
    windows: { onFocusChanged: makeEvent() },
  };
  const runtimeEvents = { onInstalled: makeEvent(), onStartup: makeEvent(), onSuspend: makeEvent() };
  const alarmEvent = makeEvent();
  let connectedPort = null;
  const browser = {
    storage: { local: makeStorage(storageLocal), session: makeStorage(storageSession) },
    runtime: {
      getBrowserInfo: async () => ({ name: 'Firefox', version: '162.0.2', zen: { version: '1.28b' } }),
      connectNative: () => { connectedPort = makePort(); return connectedPort; },
      onInstalled: runtimeEvents.onInstalled,
      onStartup: runtimeEvents.onStartup,
      onSuspend: runtimeEvents.onSuspend,
      lastError: null,
    },
    permissions: { contains: async () => true },
    alarms: { create(){}, clear: async()=>true, onAlarm: alarmEvent },
    tabs: {
      onCreated: events.tabs.onCreated, onUpdated: events.tabs.onUpdated, onRemoved: events.tabs.onRemoved,
      onActivated: events.tabs.onActivated, onReplaced: events.tabs.onReplaced, onMoved: events.tabs.onMoved,
      onAttached: events.tabs.onAttached, onDetached: events.tabs.onDetached,
      async query(q={}) {
        let out = [];
        for (const id of activeIds) { if (tabs.has(id)) out.push(clone(tabs.get(id))); }
        if (q && typeof q.windowId === 'number') out = out.filter(t => t.windowId === q.windowId);
        return out;
      },
      async get(id) { if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); return clone(tabs.get(id)); },
      async update(id, props) { calls.update.push({id, props}); if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); const t=tabs.get(id); Object.assign(t, props); return clone(t); },
      async move(id, props) { calls.move.push({id, props}); if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); const t=tabs.get(id); if (typeof props.index === 'number') t.index=props.index; if (typeof props.windowId === 'number') t.windowId=props.windowId; return [clone(t)]; },
      async remove(id) { calls.remove.push(id); if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); tabs.delete(id); activeIds.delete(id); },
      async discard(id) { if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); tabs.get(id).discarded=true; return clone(tabs.get(id)); },
      async reload() {},
      async group(props) { calls.group.push(clone(props)); let gid=props.groupId; if (typeof gid !== 'number') { gid=nextGroupId++; groups.set(gid, {id:gid,windowId:props.createProperties?.windowId ?? 1,title:'',color:'blue',collapsed:false}); } for (const id of props.tabIds||[]) { if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); tabs.get(id).groupId=gid; } return gid; },
      async ungroup(ids) { calls.ungroup.push([...ids]); for (const id of ids) { if (!tabs.has(id)) throw new Error(`Invalid tab ID: ${id}`); tabs.get(id).groupId=-1; } let still=false; for (const t of tabs.values()) if (ids.includes(t.groupId)) still=true; for (const [gid,g] of [...groups]) { const hasMember=[...tabs.values()].some(t=>t.groupId===gid); if (!hasMember) groups.delete(gid); } },
    },
    tabGroups: {
      onCreated: events.tabGroups.onCreated, onUpdated: events.tabGroups.onUpdated, onRemoved: events.tabGroups.onRemoved, onMoved: events.tabGroups.onMoved,
      async query() { return [...groups.values()].map(clone); },
      async get(id) { if (!groups.has(id)) throw new Error(`Invalid group ID: ${id}`); return clone(groups.get(id)); },
      async update(id, props) { if (!groups.has(id)) throw new Error(`Invalid group ID: ${id}`); Object.assign(groups.get(id), props); return clone(groups.get(id)); },
    },
    sessions: {
      async getRecentlyClosed(opts={}) { const max = opts.maxResults || recentlyClosed.length; return clone(recentlyClosed.slice(0, max)); },
      async restore(id) {
        calls.restore.push(id);
        const idx = recentlyClosed.findIndex(e => e.tab && e.tab.sessionId === id);
        if (idx < 0) throw new Error('no recently closed entry');
        const entry = recentlyClosed.splice(idx, 1)[0];
        const restored = clone(entry.tab);
        restored.id = nextRestoreId++;
        restored.windowId = 1;
        restored.index = typeof entry.tab.index === 'number' ? entry.tab.index : 1;
        restored.active = true;
        restored.discarded = false;
        for (const t of tabs.values()) { if (t.windowId === restored.windowId && t.id !== restored.id) t.active = false; }
        tabs.set(restored.id, restored);
        activeIds.add(restored.id);
        return { tab: clone(restored) };
      },
    },
    windows: {
      onFocusChanged: events.windows.onFocusChanged,
      WINDOW_ID_NONE: -1,
      async getAll() {
        const ids = [...new Set([...tabs.values()].map(t => t.windowId))];
        return ids.map(id => ({ id, type: 'normal' }));
      },
      async get(id) { if (![...tabs.values()].some(t=>t.windowId===id)) throw new Error(`Invalid window ID: ${id}`); return {id, type:'normal'}; },
      async create(props) { calls.createWindow.push(clone(props)); return { id: 33 }; },
      async update(id, props) { return {id, ...props}; },
      async remove(id) { for (const [k,t] of [...tabs]) if (t.windowId === id) tabs.delete(k); return true; },
    },
  };
  return { browser, storageLocal, storageSession, tabs, groups, calls, events, runtimeEvents, alarmEvent, setActive(ids){ activeIds=new Set(ids); }, setRecentlyClosed(entries){ recentlyClosed = clone(entries); }, getPort(){ return connectedPort; }, get activeIds(){ return activeIds; } };
}
function makeTab(id, windowId, index, title, extra={}) {
  return Object.assign({ id, windowId, index, title, url:`http://example.test/${title}`, domain:'example.test', active:false, pinned:false, discarded:false, audible:false, status:'complete', lastAccessed: 1700000000000 + id, groupId: -1 }, extra);
}
function loadBackground(mock) {
  const sandbox = {
    browser: mock.browser,
    console: { info(){}, warn(){}, log(){} },
    setTimeout, clearTimeout, URL, crypto: { randomUUID: () => '11111111-2222-4333-8444-' + String(++uuidCounter).padStart(12,'0') },
    Promise, JSON, Object, Array, Set, Map, Number, Date, Math, RegExp, Error, String, Boolean,
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(src + `\n;globalThis.__m15 = { sendSnapshot, handleCommand, getBrowserId, ensureTrackedTabsLoaded, collectGroupMemberTabs };`, sandbox, { filename: srcPath });
  return sandbox;
}
const flush = (ms=30) => new Promise(r => setTimeout(r, ms));
(async () => {
  // Scenario 1: snapshot merge tracks hidden Zen tabs; reconnect within same browser session keeps them; closed tab removed.
  const m = makeMock();
  m.tabs.set(1, makeTab(1,1,0,'WS1-A'));
  m.tabs.set(2, makeTab(2,1,1,'WS1-B'));
  m.setActive([1,2]);
  let sb = loadBackground(m);
  let port = m.getPort();
  assert(port, 'port connected');
  await flush();
  assert.strictEqual(port.sent[0].payload.type, 'browser_connected');
  const bid = port.sent[0].payload.browser_id;
  assert(bid.startsWith('zen-'), bid);
  port.deliver({version:1, request_id:1, payload:{type:'request_snapshot'}});
  await flush();
  let snap = port.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===1)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id).sort(), [`${bid}:tab:1`,`${bid}:tab:2`].sort());

  // Create hidden tab 3 in inactive workspace; event tracks it, then switch back active to 1,2.
  const hidden3 = makeTab(3,1,0,'WS2-A');
  m.tabs.set(3, hidden3);
  m.events.tabs.onCreated.call(hidden3);
  await flush();
  // request snapshot while active workspace only shows 1,2; tracked 3 must be included via tabs.get.
  port.deliver({version:1, request_id:2, payload:{type:'request_snapshot'}});
  await flush();
  snap = port.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===2)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id).sort(), [`${bid}:tab:1`,`${bid}:tab:2`,`${bid}:tab:3`].sort());
  assert.deepStrictEqual([...(m.storageSession.get('trackedTabIds')||[])].sort(), [1,2,3]);

  // Hidden tab closed while adapter was not notified (e.g. offline); snapshot verification drops it.
  m.tabs.delete(3);
  port.deliver({version:1, request_id:3, payload:{type:'request_snapshot'}});
  await flush();
  snap = port.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===3)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id).sort(), [`${bid}:tab:1`,`${bid}:tab:2`].sort());
  assert.deepStrictEqual([...(m.storageSession.get('trackedTabIds')||[])].sort(), [1,2]);

  // Explicit removal event untracks.
  m.tabs.delete(2); m.setActive([1]); m.events.tabs.onRemoved.call(2);
  await flush();
  port.deliver({version:1, request_id:4, payload:{type:'request_snapshot'}});
  await flush();
  snap = port.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===4)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id), [`${bid}:tab:1`]);
  assert.deepStrictEqual([...m.storageSession.get('trackedTabIds')], [1]);

  // Hidden tab re-added then background reload same browser session (same storage.session) retains browser_id and tracking.
  const hidden4 = makeTab(4,1,1,'WS2-B');
  m.tabs.set(4, hidden4); m.events.tabs.onCreated.call(hidden4); await flush();
  m.events.tabs.onRemoved.call(4); await flush();
  const hidden5 = makeTab(5,1,2,'WS2-C'); m.tabs.set(5, hidden5); m.events.tabs.onCreated.call(hidden5); await flush();
  const port1 = port;
  const sb2 = loadBackground(m);
  const port2 = m.getPort();
  assert.notStrictEqual(port2, port1);
  await flush();
  assert.strictEqual(port2.sent[0].payload.browser_id, bid, 'browser id stable within session/background reload');
  port2.deliver({version:1, request_id:5, payload:{type:'request_snapshot'}});
  await flush();
  snap = port2.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===5)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id).sort(), [`${bid}:tab:1`,`${bid}:tab:5`].sort());

  // Scenario 2: browser restart clears storage.session -> new browser_id and old hidden tracked tabs not included.
  m.storageSession.clear();
  const m2 = makeMock({ tabs: new Map([[1, makeTab(1,1,0,'Restart-1')]]), activeIds:[1] });
  const sb3 = loadBackground(m2); const port3 = m2.getPort(); await flush();
  const bid2 = port3.sent[0].payload.browser_id;
  assert(bid2.startsWith('zen-') && bid2 !== bid, 'new browser session has new browser_id');

  // Scenario 3: inactive workspace commands fail honestly and remove-group uses tracked members.
  const t1 = makeTab(1,1,0,'Active', {active:true});
  const t10 = makeTab(10,1,1,'Hidden', {groupId: 77});
  const t11 = makeTab(11,1,2,'Hidden2', {groupId: 77});
  const m3 = makeMock({ tabs: new Map([[1,t1],[10,t10],[11,t11]]), activeIds:[1], groups: new Map([[77,{id:77,windowId:1,title:'Hidden G',color:'blue',collapsed:false}]]) });
  const sb4 = loadBackground(m3); const port4 = m3.getPort(); await flush();
  const bid4 = port4.sent[0].payload.browser_id;
  // seed tracking via snapshot (hidden tabs aren't in active query initially -> need events like real browser when they were created/seen)
  m3.events.tabs.onCreated.call(t10); m3.events.tabs.onCreated.call(t11); await flush();
  // request snapshot to ensure tracked included
  port4.deliver({version:1, request_id:10, payload:{type:'request_snapshot'}}); await flush();
  snap = port4.sent.filter(x=>x.payload.type==='tab_snapshot' && x.request_id===10)[0];
  assert.deepStrictEqual(snap.payload.tabs.map(t=>t.id).sort(), [`${bid4}:tab:1`,`${bid4}:tab:10`,`${bid4}:tab:11`].sort());

  async function cmd(rid, payload) {
    port4.deliver({version:1, request_id:rid, payload});
    await flush(60);
    return port4.sent.filter(x=>x.request_id===rid && x.payload.type==='command_response').pop();
  }
  let r = await cmd(20, {type:'set_pinned', tab_id:`${bid4}:tab:10`, pinned:true});
  assert.strictEqual(r.payload.ok, false); assert.strictEqual(r.error.code, 'command_failed'); assert(r.error.message.includes('active Zen workspace'), r.error.message);
  r = await cmd(21, {type:'move_tab', tab_id:`${bid4}:tab:10`, window_id:`${bid4}:win:1`, index:0});
  assert.strictEqual(r.payload.ok, false); assert.strictEqual(r.error.code, 'command_failed');
  r = await cmd(22, {type:'move_tab_to_new_window', tab_id:`${bid4}:tab:10`});
  assert.strictEqual(r.payload.ok, false); assert.strictEqual(r.error.code, 'command_failed');
  r = await cmd(23, {type:'create_tab_group', tab_ids:[`${bid4}:tab:10`]});
  assert.strictEqual(r.payload.ok, false); assert.strictEqual(r.error.code, 'command_failed'); assert(r.error.message.includes('active Zen workspace'), r.error.message);
  r = await cmd(24, {type:'add_tabs_to_group', group_id:`${bid4}:grp:77`, tab_ids:[`${bid4}:tab:1`]});
  assert.strictEqual(r.payload.ok, false); assert.strictEqual(r.error.code, 'command_failed');
  assert.strictEqual(m3.calls.group.length, 0, 'unsafe browser group call was not invoked');
  // Single-window Zen restore remains available (verified real behavior) and
  // corrects background focus; multi-window restore is refused explicitly
  // because default Zen window sync can mirror/place restored tabs wrongly.
  assert.strictEqual(port4.sent[0].payload.capabilities.restore_closed, true, 'Zen advertises sessions restore');
  m3.setRecentlyClosed([{ tab: makeTab(40, 1, 1, 'Closed Zen Tab', { sessionId: 'z-close-1' }) }]);
  r = await cmd(27, {type:'restore_closed_tab'});
  assert.strictEqual(r.payload.ok, true, JSON.stringify(r));
  assert(r.payload.restored && r.payload.restored.kind === 'tab', JSON.stringify(r));
  assert.strictEqual(m3.calls.restore.length, 1, 'single-window Zen restore called sessions API');
  assert(m3.calls.update.some(c => c.id === 1 && c.props && c.props.active === true), 'prior active tab restored');
  // Add a second normal window; restore must now fail closed without calling sessions.
  m3.tabs.set(2, makeTab(2, 2, 0, 'Second Window', { active: true }));
  m3.calls.restore.length = 0;
  r = await cmd(28, {type:'restore_closed_tab'});
  assert.strictEqual(r.payload.ok, false, JSON.stringify(r));
  assert.strictEqual(r.error.code, 'unsupported_capability', JSON.stringify(r));
  assert(r.error.message.includes('single window') && r.error.message.includes('workspace'), r.error.message);
  assert.strictEqual(m3.calls.restore.length, 0, 'multi-window Zen restore must not call sessions API');
  // Remove the second window before continuing single-window group/close checks.
  m3.tabs.delete(2);
  r = await cmd(25, {type:'remove_tab_group', group_id:`${bid4}:grp:77`});
  assert.strictEqual(r.payload.ok, true, JSON.stringify(r));
  assert.deepStrictEqual(m3.calls.ungroup, [[10,11]], JSON.stringify(m3.calls.ungroup));
  assert.strictEqual(m3.groups.size, 0, 'group removed');

  // Inactive close still succeeds via tabs.remove.
  r = await cmd(26, {type:'close_tab', tab_id:`${bid4}:tab:10`});
  // tab10 was ungrouped and still exists (not actually closed yet in mock); close removes.
  assert.strictEqual(r.payload.ok, true);
  assert(m3.calls.remove.includes(10));

  console.log('mock zen adapter tests: ok');
})().catch(e => { console.error(e); process.exit(1); });
