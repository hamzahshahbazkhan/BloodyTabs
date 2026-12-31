# BloodyTabs Search, Sorting, and Navigation

Milestone 5 turns the tab list into a fast, keyboard-first fuzzy finder. All
search parsing, ranking, filtering, sorting, and navigation state live in the
Blood core (`core/search.blood`, `core/state.blood`, `ui/app.blood`); browser adapters are
not involved in search or visual sorting.

## Search fields and matching

Press `/` to enter the bottom **Search** command bar (or edit an active
filter). The command bar uses sentence-case labels, semantic accent roles for
the active input/caret and right-aligned whole-hint packing with priority:
editable query/caret, live singular/plural match count (`1 match`,
`4 matches`), `Enter Focus first`, `Tab Actions`, then secondary hints where
width permits. Narrow layouts drop whole hints and the budget below 40 columns
switches to a compact `/` prompt with the numeric match count. Typing filters
immediately; Up/Down (and `j`/`k` when not typing) navigate results. Backspace
deletes one query character; Backspace on an empty active search editor exits
search and restores the previous interaction/cursor state without closing
modals or clearing a persistent browser filter.

Carets remain visible for long queries; the query window scrolls horizontally
around the caret using terminal-cell widths and UTF-8 grapheme boundaries
(`next_grapheme`/`prev_grapheme`), so CJK wide cells and combining sequences are
never split. Ordinary typing still inserts printable characters including
uppercase `S`. The first Enter in Search (including result `Actions` mode)
commits the filter and **focuses** the top-ranked visible TUI result in Flat,
Domain Tree or Native Groups without activating a browser tab or toggling a
tree/group node; the persistent filter stays active. This applies even when the
previously selected tab still matches the edited query. The persistent
sentence-case **Filter** command bar and visible cursor communicate this
transition; no redundant `Search result focused` status is emitted. In
hierarchical views the matching leaf tab row is focused, never a
browser/window/domain/group parent. An empty query preserves the current
selection; zero-result Enter reports `No tab selected` without selecting a
hidden result or dispatching a browser operation. Explicit activation is the
documented second Enter in the normal list/tree/native view
(type → Enter focus → Enter activate/open). Esc clears active visual/marks
before the query/editor (priority modal → visual → marks → filter → view/quit),
restoring the selected tab ID when the query clears. `Tab` enters the distinct
**result actions mode** described below. Selection is always associated with
stable tab IDs, never row indices.

Plain terms fuzzy-match case-insensitively across:

- Tab title
- Full URL
- Domain
- Browser name and browser identifier
- Window identifier (full and short id)
- Status text (`active`, `idle`, `sleeping`, `audible`, `loading`, `unknown`)

Multiple plain terms are ANDed: every term must match somewhere, and scores
are summed. Multi-word partial input therefore works like `git pr` matching
`GitHub Pull Requests`.

Matching quality tiers are strictly ordered:

1. Exact match (`100000`)
2. Prefix match (`70000`)
3. Consecutive substring match (`45000`, with word-boundary and early-position bonuses)
4. Ordered subsequence match (`25000`, with compactness and word-start bonuses)
5. No match

Field weights keep ranking predictable:

| Field | Weight |
| --- | ---: |
| Title | 25 |
| Domain | 6 |
| URL | 4 |
| Status | 3 |
| Browser | 2 |
| Window | 2 |

A title match therefore ranks above an incidental URL match, while an exact
domain match is useful without displacing title matches. URL matching accepts
exact, prefix, and consecutive substring matches but not loose ordered
subsequences, avoiding false positives from boilerplate such as
`data:text/html` while still matching real URLs. Results with equal scores use
the active sort mode as a deterministic tie-breaker, then browser order.
Lowercase search fields are cached in `TabRow` on tab refresh so typing does not
re-normalize every tab's title/URL/domain on every keystroke, and the matcher
performs no regex compilation or per-tab string allocations.

## Search operators

Operators are case-insensitive and combine with plain fuzzy terms and each
other using AND:

| Operator | Meaning |
| --- | --- |
| `is:pinned` | Pinned tabs only |
| `is:active` | Active tabs only |
| `is:idle` | Reliably inactive, awake, non-audible, non-loading tabs only (see definition below) |
| `is:discarded` (alias `is:sleeping`) | Discarded/sleeping tabs only |
| `is:audible` | Audible tabs only |
| `is:loading` | Loading tabs only |
| `is:grouped` | Tabs with authoritative native group membership (`Tab.group_id` present) |
| `is:ungrouped` | Tabs with authoritative ungrouped membership; unknown membership matches neither |
| `group:<text>` | Available native group metadata (title substring, `untitled`, or color label) |
| `domain:github.com` | Domain contains the given text |
| `window:2` | Short window id or full window id matches |

Examples:

```text
github is:pinned
domain:github.com
window:2
is:discarded
is:idle is:pinned
ghpr
```

`group:` matches available native group metadata only: case-insensitive group
title substring, `untitled` for a known empty title, and canonical color names
(for example `group:purple`). Orphan membership or metadata-unavailable groups
do not match; metadata is never fabricated. Unknown membership (an adapter that
does not report group membership) matches neither `is:grouped` nor
`is:ungrouped`. Group filters combine as AND terms with existing text, domain,
window, status, and `is:` filters and preserve existing fuzzy scoring and sort
tie-breaking.

**`is:idle` definition:** idle is defined only from reliable browser-reported
tab state: `active == Some(false)` and not discarded/sleeping, not audible, and
not loading. Missing/unknown `active` state is not idle; discarded/sleeping,
audible, loading and active tabs are excluded. A recently-used inactive tab is
still idle — `last_accessed_ms` is not treated as an idle-duration threshold and
missing timestamps do not block idle. Browser disconnect/lifecycle is a separate
connection concept: cached tab flags keep their last authoritative values and
disconnection does not manufacture idle. `is:idle` composes with every other
operator/text term and applies identically in Flat, Domain Tree and Native
Groups; authoritative status events rebuild active searches immediately.

Unknown `is:` values and missing operator values produce an inline
`Invalid filter` state with zero results instead of crashing or silently
ignoring the filter. The parser exposes structured classifications: missing
values display `Missing value for <operator>`; unknown `is:` values display
`Unknown filter “<token>”`. When a typed `is:` value is an unambiguous prefix
of exactly one supported value, the UI shows a single correction such as
`is:pin` → `Try is:pinned`; ambiguous prefixes (for example `is:a`) never invent
a suggestion. The search input remains usable while the error is displayed and
invalid/zero-result action mode blocks stale operation dispatch. Empty-result
presentation distinguishes no matching tabs, invalid filters, browser-filter
empties, connected browsers with no tabs, disconnected cached tabs, and waiting
for a browser connection. Tokens that do not start with a supported operator
are plain fuzzy text (including URLs and punctuation such as `c++` or
`std::vec`).

## Search result action mode

While Search is active, `Tab` toggles focus from the query editor to result
actions without leaving Search or activating a tab. The active row changes
from `Search` to `Actions` and the bottom command bar itself communicates the
mode and actions (`Space Mark`, `x Close`, `s Sleep`, `m Move`, `Tab Edit`,
plus wider hints); no duplicate `Search actions · ...` status message is
written. The query stays visible and live as operations complete; operation
keys never append characters to the query.

- Navigation/selection: `j`/`k`, arrows, `gg`/`G`, Home/End, PageUp/PageDown,
  `Space` independent marks and `v` visual range all use the existing stable-ID
  selection machinery. Actions operate on effective marks/visual selection, or
  the selected result when none is selected.
- Actions: `x` close (bulk confirmation), `p` pin/unpin, `s` sleeps awake
  eligible tabs, or wakes sleeping tabs in the background when all eligible
  selected tabs are sleeping; `m` opens the move overlay, `u`/`U` restore
  closed tab/window in Flat, and `n`/`b`
  sort/browser-filter remain available;
  Domain Tree/Native Groups also retain their normal target fallback and group
  actions. Existing capability, ownership, pending, partial-failure, retry and
  selection-consumption rules are unchanged. Non-activation actions never send
  `.ActivateTab`; active/already-discarded discard guards still reject with
  explicit status rather than bypassing safety.
- Enter keeps the focus-only contract: it commits/focuses the top-ranked
  visible result and retains the filter without activating a browser tab or
  toggling a Tree/Native group; explicit activation is the separate Enter in
  the normal view after Search closes. Successful actions clear completed
  selection/marks and return to base mode while keeping the persistent filter.
  Tab returns to Search editing. Esc priority is active visual range → active
  marks → return to Search editing/query clear; the command bar shows the
  actual next Escape action without duplicate status feedback. Nested modals
  (Help, Move, close confirmation, Native group overlays) consume their own
  keys first and return to action mode when dismissed. If the last result
  disappears or the query is invalid/empty, stale result operations are
  blocked rather than dispatched against an old selection.
- Discoverability lives in Help (`Tab` row in Flat/Tree/Native Help), the
  `Actions` command bar and contextual hints. Bulk wake of multiple eligible
  discarded tabs now reloads them in one background batch without
  activation/focus change; already-awake tabs are skipped explicitly. Move
  targets from Flat include same-window native groups and `+ New Group`;
  mixed-window/cross-browser/ambiguous/pending targets are not offered.

**Match-highlighting limitation:** the existing matcher scores cached lowercase
`TabRow` fields and exposes numeric scores only; it does not currently retain
reliable source-mapped match positions. Search therefore preserves the existing
matching/ranking correctness and does not add a second fuzzy highlighter or
fabricate highlight spans for normalized/operator/fuzzy matches. Adding
highlighting later requires extending the single matcher to return verified
source spans only.

## Sorting modes and Sort picker

`n` cycles per view without changing physical tab order:
Flat: `manual → name A-Z → name Z-A → domain → recent ↓ → oldest ↑ → pinned → active → manual`;
Domain Tree: `count ↓ → name A-Z → name Z-A → recent ↓ → oldest ↑ → pinned → active → manual`;
Native Groups omits the Flat-only `domain` mode and tree-only `count ↓` mode.

Uppercase `N` opens the centered **Sort tabs** picker in normal Flat, Domain
Tree or Native Groups browsing contexts (including with marks/visual selection
and persistent filters). Opening highlights the currently applied mode; separate
markers show highlighted (`▸`) and applied (`✓`) states. The picker uses
`sort_mode_supported_for_view()` as its single availability authority:

| View | Picker options (in order) |
| --- | --- |
| Flat | Manual order, Name A–Z, Name Z–A, Domain, Recently used, Oldest first, Pinned first, Active first |
| Domain Tree | Manual order, Tab count, Name A–Z, Name Z–A, Recently used, Oldest first, Pinned first, Active first |
| Native Groups | Manual order, Name A–Z, Name Z–A, Recently used, Oldest first, Pinned first, Active first |

`j`/`k` and arrows move the highlight, Home/End jump, PageUp/PageDown move by
the visible picker page, Enter applies the highlighted sort once and closes,
and Escape cancels without changing order/selection. Picker navigation only
updates its minimal highlight state: it never sorts/rebuilds the tab list,
copies the tab collection, or dispatches browser commands before Enter. Short
terminals scroll options internally with a compact `Enter Apply · Esc Back` or
`Enter·Esc` footer and stay inside terminal bounds down to `20×4`. Resource
Monitor keeps its dedicated `m`/`c`/`t` process sorting and never opens this
picker; uppercase `S` remains editable text in Search editing and native-group
title dialogs.

Switching views normalizes an unsupported active mode immediately to `manual`
(for example Tree `count ↓` → Flat/Native, or Flat `domain` → Tree/Native) and
rebuilds view ordering; modes supported by both views are preserved. Returning
to the previous view keeps the normalized result rather than restoring a stale
unsupported mode. The context bar sort label always matches applied ordering.
Applying a sort preserves browser-scoped selected tab identity, marks, visual
range, active filter/query, browser filter and hierarchy expansion state.

| Mode | Ordering |
| --- | --- |
| Manual | Browser snapshot order; browser tab order is never mutated |
| Name A-Z / Z-A | Case-insensitive title order |
| Domain | Domain ascending (missing domains last), then title, then manual index |
| Recent (`recent ↓`) | Newest → oldest by `last_accessed_ms` (last access/activation time); missing timestamps last |
| Oldest (`oldest ↑`) | Oldest → newest by `last_accessed_ms`; missing timestamps last |
| Pinned | Pinned tabs first, then manual order |
| Active | Active tabs first, then manual order |
| Count (`count ↓`) | Domain Tree group ordering by descendant tab count descending (tabs inside groups use manual order) |

Every mode uses physical manual order (window order then browser tab index, then
arrival order) as its final deterministic tie-breaker. Equal timestamps
therefore follow deterministic physical manual order, and `Some(0)` is a valid
oldest timestamp distinct from missing (`None`); missing timestamps sort last in
both chronological directions and never become zero or a fabricated time.
Repeated sort changes rebuild from the current tab model with no retained
stale ordering state. Selection and multi-selection remain bound to stable tab
IDs and survive every sort change; visual ranges and independent Space marks
remain intact. When a query has fuzzy text terms, fuzzy score is the primary
order and the selected sort mode breaks equal-score ties.

### Timestamp semantics and origin

- Chronological modes sort `Tab.last_accessed_ms`, an optional browser-supplied
  last-access timestamp. In Chromium it is mapped from
  `chrome.tabs.Tab.lastAccessed`; in the mock adapter it is deterministic
  fixture/event metadata. It is **not** a creation timestamp.
- Chromium updates `lastAccessed` in authoritative snapshots (including after
  activation, creation, window movement, discard replacement, restore and
  reconnect) and in `tab_updated` events when the browser provides it.
  `tab_activated` itself carries only tab/window IDs, so Blood preserves the
  last known timestamp on that event instead of inventing the current time.
  The adapter does not add extra browser calls solely to refresh sorting data;
  the next authoritative `tab_updated` or snapshot reconciles the timestamp.
- Chromium's extension API does not expose a reliable tab creation timestamp;
  no separate creation-time sort mode is added, and no local observation time
  is substituted for one.
- Restored tabs use the timestamp supplied by the adapter: Chromium returns a
  fresh browser `lastAccessed` in snapshots/events, while the mock restore path
  preserves the closed tab's captured synthetic metadata (including missing).
- Pinned tabs: chronological modes order all visible tabs by timestamp exactly
  like the existing Recent mode; pinned state does not form a separate section
  in these modes (only the Pinned sort mode groups pinned tabs first). Sorting
  is view-only and never changes pinned flags or physical browser order.
  Separate window section headers are described below.

## Domain Tree Mode interaction

Domain Tree Mode (`2`) reuses the existing query syntax, fuzzy scoring, filters
and sort modes without adding new query operators. Filtering is applied to tabs
through the same visible result set; domain parents stay visible only when they
have matching tabs, and group rows show `visible of total tabs` when the filter
hides some tabs. Existing `domain:`/plain-text/URL matching searches the full
host (including subdomains), while Tree Mode displays the browser-scoped
registrable domain as the folder and keeps the full host on leaf rows. `n`
cycles Tree sort modes for expanded tabs and group ordering (and `N` opens the
same sort picker for those supported options): `count ↓`,
name A-Z/Z-A, recent, oldest, pinned, active and manual. Domain groups sort by
the selected mode (name asc/desc, tab count descending, latest/earliest
activity, pinned/active descendant counts, then deterministic domain-category/
key tie-breakers). Native Groups keeps browser/window/group hierarchy order
deterministic while child tabs follow the shared visible/sort order and its
cycle omits Flat-only domain and tree-only count modes, while `N` opens the
filtered picker for its seven supported options. Sorting is view-only,
physical browser order is never mutated, and cached aggregate fields keep
large-tab sorting fast. See `docs/DOMAIN_TREE.md` for complete tree semantics.

## Window sections and visual hierarchy

- The flat tab list renders a compact one-line header before each contiguous
  run of tabs from one browser window, for example
  `▌ WINDOW 1 ACTIVE 8 tabs 2 pinned`. Headers are decorative and never
  selectable; the tab model remains the source of truth.
- **Global sorting is preserved.** Manual order naturally produces contiguous
  window sections because physical order is window-first. Name, Domain,
  Recent/Oldest, Pinned and Active modes keep their existing global meaning
  and never reorder tabs merely to group windows. If a window interleaves into
  multiple runs under a global sort, subsequent runs show `continued` rather
  than pretending to be a fresh full section. No tabs are reordered, duplicated
  or hidden by section headers.
- Window titles are not exposed by the v1 protocol or Chromium's extension tab
  model; headers use the stable browser-supplied short window identifier
  fallback (`WINDOW 12`, etc.) and never invent a title or assume sequential
  IDs. With multiple browser instances the fallback is browser-qualified
  (`WINDOW chr1:12`, `WINDOW ffx2:12`) so colliding raw window IDs stay
  distinct; single-browser sessions keep the legacy `WINDOW 12` label. No
  extra browser window polling or snapshots are added.
- Counts show total tabs in the window when unfiltered (`3 tabs` / `1 tab`) and
  `visible of total tabs` when search/filtering hides tabs (`1 of 3 tabs`).
  Optional pinned count shows when that window has pinned tabs. A window with
  no visible tabs produces no header.
- The active window is marked with text `ACTIVE` (not color alone) using the
  browser `window_focused` state when available, falling back to the window
  containing the active tab. `window_focused`, activation, tab creation,
  closure, cross-window movement, replacement, snapshot reconciliation and
  reconnect update headers from existing protocol events.
- Headers consume real display lines in the body viewport. `j`/`k`, arrows,
  `gg`/`G`, Home/End and visual ranges move between tabs only; PageUp/PageDown
  step by rendered display lines (tabs plus headers, with overlap) so page
  movement matches the usable viewport. Scroll centering keeps the selected tab
  visible; tiny terminals may scroll a header off-screen rather than hiding the
  selected tab.
- Window section metadata (`WindowSection` runs, labels/counts and a compact
  display-line index) is cached in `AppState` and rebuilt only when visible
  tabs/filter/sort/window membership change. Rendering walks only the visible
  display slice rather than rescanning all tabs per row or per frame.

## Move picker

- Pressing `m` opens the destination picker for the effective selection
  (visual range, Space marks or current tab). Existing destination windows and
  `New Window` use the same aligned row layout, selection marker, row height
  and spacing: stable `WINDOW <short id>` label (never a fabricated title),
  optional `ACTIVE` marker, cached tab count and pinned count. `New Window` has
  a distinct stable identity, stays last, and is shown only when the connected
  adapter advertises `move_tab_to_new_window`; already-selected destinations
  (the source window) are not offered. In Flat mode, a uniform
  same-browser/same-window selection also offers same-window native groups
  (`GROUP <title>` with count/pinned metadata) and `+ New Group` when
  `tab_group_membership` plus `tab_group_add_tabs`/`tab_group_create` are
  supported. Groups with pending mutations, ambiguous IDs across windows (Zen),
  missing required metadata or already containing the whole selection are
  omitted; mixed-window/cross-browser selections offer only window/New Window
  targets (no cross-browser mixing). Labels are browser-qualified in
  multi-browser mode (`WINDOW chr1:12`, `FROM WINDOW chr1:12`, `GROUP [chr1]
  Work`); single-browser labels remain `WINDOW 12`/`GROUP Work`. Narrow
  terminals drop secondary columns while keeping labels, selection and `New
  Window` readable.
- Header/source context names the source window and selected tab count, with
  `ACTIVE` when the source is the active window. Existing targets come from
  cached `window_order`/window metadata rather than scanning all tabs per
  keypress; row rendering walks only the visible picker slice. Opening and
  bulk initiation resolve stable selected IDs once; navigation and destination
  switching perform no tab/window cache rebuilds or browser I/O.
- `j`/`k`, arrows, `gg`/`G`, Home/End and PageUp/PageDown navigate picker rows;
  PageUp/PageDown use the picker viewport with overlap. Enter confirms once,
  Esc cancels without changing selection, and `q` retains its quit behavior;
  picker keys never leak to underlying list actions. Rapid repeated Enter cannot
  dispatch twice because the picker closes on confirm and in-flight pending state
  guards duplicate sequences.
- While the picker is open, browser focus, pin, tab move/creation/closure and
  snapshot events refresh target labels/counts/active markers while preserving
  the selected destination's stable identity. If the selected destination
  disappears, the picker explicitly warns and selects the nearest surviving
  real destination (or `New Window` when no real destination remains); if no
  destination exists it cancels. It never silently retargets Enter. Tabs
  already in the chosen destination are skipped and reported instead of sent.
- Single and bulk window moves execute sequentially through the existing
  `MoveSequence` flow: stable IDs preserve physical relative order, moving to
  a new window creates it once and appends the remaining tabs, partial/total
  failures preserve failed selections per the selection lifecycle, disconnect
  and late responses are handled safely, and reports show moved/skipped/failed
  counts. Bulk moves are sequential, not falsely atomic.
- Native-group destinations reuse existing single-batch
  `add_tabs_to_group`/`create_tab_group` pending operations with authoritative
  membership events; no optimistic membership is shown, failed batches preserve
  retryable selection, and cancellation preserves marks/query. Group destinations
  refresh on group metadata/membership events and fall back explicitly (with a
  warning) if a selected group disappears; zero protocol changes were needed.

## Navigation and presentation

- `j`/Down and `k`/Up move exactly one visible row in the current filtered
  and sorted result set; boundaries clamp without moving onto hidden or
  nonexistent rows. `gg`/Home jump to the first visible result and `G`/End to
  the last; a pending `g` prefix is cancelled by Esc or any other key.
- PageUp/PageDown move approximately one viewport with overlap. The list
  viewport is derived from the current terminal layout (including hidden
  header/summary/status/footer rows), so page movement tracks variable terminal
  heights and small layouts. Page navigation extends/shrinks visual ranges like
  line movement and never leaves the visible result set.
- Navigation performs no sorting or fuzzy filtering and uses cached visible
  indices/stable tab IDs; ordinary cursor movement is O(1) and visual range
  updates/counts avoid rescanning every tab or rebuilding selection structures
  per render.
- When the selected tab is filtered out, selection moves to the top-ranked
  result rather than an arbitrary stale slot, while remembering the pre-filter
  tab ID. Clearing the query (Esc, Backspace-empty editor exit or editing back
  to empty) restores that tab as the cursor target if it still exists and no
  persistent browser filter remains. Explicit result movement, activation or
  clicking commits the chosen result; replacement/closure remaps or clears the
  remembered ID safely.
- When the selected tab disappears (for example closed during search), the
  selection moves to the neighboring result at the same slot. Sorting while
  filtered keeps the selected tab ID stable and never changes browser order.
- `Esc` follows the deterministic priority: modal/dialog or active search
  editor → active visual range → independent Space marks → persistent
  search/filter query → return from current view/mode → application quit.
  Cancelling visual preserves marks; clearing marks leaves the current view and
  persistent query/filter intact; clearing the query never clears the browser
  filter. In Flat this means visual → marks → query → quit; in Domain Tree and
  Native Groups it clears visual → marks → query while staying in the view,
  then leaves for Flat and only then quits. Overlays (help, move picker, bulk
  close confirmation, Native group overlays, action mode) consume their own
  keys before normal tab actions and never clear unrelated selection; the move
  picker supports `j`/`k`, arrows, `gg`/`G`, Home/End and picker-viewport
  PageUp/PageDown without touching the list cursor or selection.
- The summary shows `TABS N of M tabs`, the active `SORT` mode, window count,
  selection count, source, and link state.
- Rows show cursor (`▸`), marker, pinned `★`, index, title, domain (wide),
  window short id (very wide), available-only memory/CPU columns, and status.
  Window headers add a left `▌` marker, stable window label, optional `ACTIVE`
  text, tab count, `continued` marker and pinned count. Selection uses one
  marked/unmarked marker: `●` for marked tabs (Space mark or visual range) and
  blank for unmarked; parent rows show `●` when any descendant is marked. One
  visual pass marks the range and another pass over a marked range unmarks it.
  The marker remains readable without color. No fake metrics or window titles
  are displayed.

## Visual range, marks and multi-tab actions

- `v` enters visual mode at the current tab and shows `VISUAL` in the header.
  `j`/`k`/arrows extend or shrink the range from the stable-ID anchor;
  `gg`/`G`/Home/End/PageUp/PageDown extend the range predictably without
  exiting visual mode; `v` exits while retaining the selected IDs as marks,
  and `Esc` cancels the visual session while preserving pre-existing Space
  marks. `vv` with no movement keeps only the current tab plus prior Space
  marks.
- Visual selection is stored by stable tab ID, not visible row slot. Sorting,
  filtering, tab replacement and browser index updates never silently drop or
  retarget selected IDs, including IDs temporarily hidden by the current
  filter. If an anchor or selected tab disappears externally, remaining IDs
  stay selected and the anchor moves to the cursor or first surviving selected
  tab; if every selected ID disappears, visual mode exits with a warning.
  Domain Tree implements the same stable-ID visual range over visible tab leaf
  rows (including collapsed-parent `●` markers and shared x/p/s/m action
  dispatch), while group actions cover all group tabs only when no explicit
  marks/visual selection exists; see `docs/DOMAIN_TREE.md`.
- Visual actions work directly on the selected range: `x` close (confirmation
  for multiple tabs), `p` pin/unpin, `s` discard eligible tabs, `m` move,
  `u` undo, and `J`/`K` reorder. Space marks and visual range combine into one
  effective selection without changing the distinction in the UI.
- Selection lifecycle is consumption-based and stable-ID keyed: selection
  stays visible during confirmation and pending browser work, cancellation
  never executes or clears it, and only IDs successfully acted upon are
  removed when the operation completes. Full success exits visual mode to the
  base list; partial success consumes successful IDs and exits visual mode
  while preserving failed/skipped selections as independent marks; total
  failure preserves the retryable/inspectable selection (including visual mode).
  Unrelated marks are not blindly cleared, restore exits the active visual
  session without consuming independent Space marks, replaced tab IDs remap
  both selection and pending consumed-ID tracking, and duplicate confirmation
  keys cannot redispatch an operation.
- Bulk close/pin/discard keep existing safety guards and report aggregate
  success/failure/skip counts. Bulk move sends selected stable IDs in physical
  source order to an existing window or, through one `move_tab_to_new_window`
  followed by append moves, into a single newly created window. Bulk reorder
  moves the selection in place while preserving relative order and never
  crosses the pinned/unpinned boundary. Sequences run one pending browser
  command at a time and wait for authoritative browser events; partial
  failures, disappeared destinations and externally closed/moved tabs are
  reported without false success or duplicate dispatch.

## Resource monitoring view and sorting

- Press `4` in normal mode to toggle the dedicated `RESOURCE MONITOR` view.
  It shows browser process-tree CPU/memory totals, process count, freshness
  (`LIVE`/`STALE`/`WAITING`/`DISCONNECTED`/`UNSUPPORTED`), and a process table.
  `m`, `c`, and `t` sort the process table by memory descending, CPU descending,
  or PID ascending. Missing or stale values sort after fresh values; ties use
  PID. Process CPU/memory rows are marked as shared; browser-wide metrics are
  never labeled as per-tab values.
- Per-tab CPU/memory remains unavailable on Chromium (no reliable tab↔renderer
  attribution), so tab row resource columns stay `—`/`N/A` and no per-tab
  resource sort or search operator is offered. Existing tab search/sort/navigation
  and selection behavior are unchanged.
- The dashboard stops host sampling when left, works at narrow/wide terminal
  sizes, and updates once per second for age/freshness display only while open.

## Performance benchmark

The current repeatable search/sort/event/render baseline, commands and measured
results live in `docs/PERFORMANCE.md`. Run:

```sh
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "move picker opening" --show-output
```

## Native Groups view integration

Native Groups Mode (`3`) reuses the same search plan, `TabRow` group membership/
metadata caches, visible tab ordering and sort modes as the flat list. The
derived hierarchy displays only tabs matched by the active query/filter and the
current browser filter; group/member counts show `visible of total` while
filtered, and hidden selections are restored when the filter clears unless the
user explicitly moves/commits while filtered. `is:grouped`, `is:ungrouped` and
`group:<text>` apply without change; metadata-unavailable groups intentionally do
not match `group:` because no title/color metadata exists to match. Pressing
Enter in Native Groups search commits the filtered selection and focuses the
selected tab/non-tab row without activating a browser tab or toggling a group;
explicit activation/toggle remains the separate Enter in the normal Native
view. Group operations, marks (`Space`),
visual selection (`v`), `x/p/s/m` and pending/selection lifecycle remain bound
to stable tab/group keys across search, sort and event updates.
