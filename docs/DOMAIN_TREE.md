# Domain Tree and Group Operations

Milestone 10 adds Domain Tree Mode as a separate keyboard-driven view. The
existing flat tab list remains the default and retains its search, sort,
selection, visual mode and operation behavior.

## Design summary

- **Grouping:** tabs are grouped by browser-scoped normalized domain identity.
  Domain nodes are folders; tabs are leaves. Groups are derived from the
  authoritative tab list and never mutate or replace it.
- **Normalization:** `domain/domain.blood` uses the standard library WHATWG URL
  parser (`std.url`) for case/IDNA normalization and extracts a host from
  `tab.url`, with a validated `tab.domain` fallback for snapshots whose URL is
  missing or invalid.
- **Registrable domain:** web hosts group by eTLD+1 where practical. A compact
  built-in multi-label suffix table covers common public/private suffixes
  (`co.uk`, `com.au`, `co.jp`, `github.io`, `pages.dev`, etc.); other hosts use
  the deterministic last-two-label fallback. A full Public Suffix List is not
  bundled as a new dependency, so uncommon multi-label suffixes fall back to the
  last two labels. This limitation is explicit.
- **Special hosts:**
  - `localhost` and `*.localhost` group under the explicit `localhost` node.
  - IPv4 and IPv6 literals group under a canonical IP node (`127.0.0.1`,
    `[::1]`); ports and URL schemes are not part of the group key.
  - Non-HTTP(S) schemes (`file:`, `about:`, `chrome:`, `data:`, etc.) group
    under an explicit scheme node (e.g. `file:`).
  - Missing or invalid URLs with no usable domain fall back to one explicit
    `(no domain)` group per browser.
- **Browser scoping:** node identity includes `browser_id`, so identical domains
  in different browser instances never merge. This prepares for Milestone 11
  while keeping current Chromium/mock behavior unchanged.
- **Windows and subdomains:** tabs from multiple windows with the same
  registrable domain share one domain group. Subdomain hosts remain visible on
  each leaf row (for example `docs.example.com` under `example.com`), while the
  group key is the registrable domain.
- **Hierarchy and identity:** M20 Phase 2 uses indentation-only hierarchy (no
  continuous connector lines) with group rows at the domain boundary and
  indented leaf tabs; in multi-browser sessions the domain group carries its
  `[chrN]` browser badge and leaves use raw cached titles without repeated
  `[chrN]` prefixes. Group rows are bold headers with subtle raised background
  when unselected, ASCII `-`/`+` expanded/collapsed markers distinct from the
  `▸` selection cursor, and visible/total tab counts plus compact metadata
  (`ACTIVE`, pinned count, sleeping count). Leaf rows retain pin and display
  status (`Active`, `Idle`, `Sleeping`, `Audible`, `Loading`) plus one
  marked/unmarked marker (`●` when marked, blank unmarked; Help explains
  mark/visual/cursor/fold legend; survives `NO_COLOR`). Parent rows show `●`
  when any descendant is marked, staying on the right side of the group row so
  hierarchy columns do not shift. One visual pass marks the range; another pass
  over a marked range unmarks it. `Space` on a domain group toggles
  all descendant tabs (select all without duplicates, or deselect only those
  descendants); unrelated marks are preserved. CJK/emoji/combining browser
  text is measured by terminal cell width for responsive layout.
- **Default collapse and filtering:** all domain groups start collapsed for
  the session; `h/l`/`Enter` change local expansion, `H`/`L` collapse/expand
  all groups. Active search/filter auto-reveals matching domain descendants
  without mutating the manual expansion set; clearing the filter restores the
  prior per-group expansion and stable selection/cursor where it still exists.
  Collapsed groups retain descendant mark/visual counts; hidden filtered marks
  remain reported in selection summaries. Expansion never dispatches browser
  operations or changes marks/query.

## Data model and cache

`core/domain_tree.blood` defines the derived cache in `AppState`:

- `DomainGroup`: stable browser-scoped group ID, key, label, kind, all tab
  indices, visible tab indices, total/visible/pinned/discarded/active counts,
  marked/visual descendant counts and cached count/meta text.
- `DomainTreeNode`: flattened visible row reference (`Group` or `Tab`) with
  depth, group index, tab index and cached `branch` bits (retained layout
  metadata; Phase 2 rendering is indentation-only and uses no connector glyphs).
- `DomainTreeCache`: dirty flag, groups, flattened nodes, per-tab group mapping,
  manual `expanded` group-key set (default empty), stable selected node key,
  filter-return key, visible group count/label and a rebuild counter for
  tests/benchmarks.

The tree is rebuilt lazily when dirty and only while Tree Mode is active.
`refresh_rows` marks structural/domain changes dirty; search/sort changes rebuild
visible tree membership while active; domain changes mark the cache dirty;
same-domain URL/title changes do not. Pin, discard and active-flag events update
the affected group counts/text in place without rebuilding groups. Expand and
collapse splice only the affected group's leaf nodes; navigation and selected
row maintenance operate on cached node references. Rendering walks only the
visible viewport slice.

Search and sort reuse the existing flat search plan/scoring and sort modes:
tree filtering is derived from `state.visible`, so domain names remain
searchable through existing domain/URL matching and syntax stays unchanged.
Empty parent groups disappear from filtered results; group counts show
`visible of total tabs` while filtered. Group ordering follows the selected
tree sort: `count ↓` sorts by descendant tab count descending; name A-Z/Z-A
orders domain keys; recent/oldest use latest/earliest captured browser access
timestamps; pinned/active sort by descendant counts; manual/domain keep the
deterministic category (registrable, localhost, IP, scheme, unknown) → key →
browser → id base order. Tabs inside each expanded group follow the current
sort/search order (manual fallback for count). Entering Tree normalizes a
Flat-only `domain` sort to `manual`; leaving Tree for Flat/Native normalizes
Tree-only `count ↓` to `manual` (shared modes stay active), so the displayed
sort always matches applied ordering.

## Keyboard model

| Key | Behavior in Domain Tree Mode |
| --- | --- |
| `j` / `k` or Down / Up | Move between visible tree nodes |
| `h` / Left | Collapse selected group (updates manual preference), or move from a leaf to its parent domain |
| `l` / Right | Expand selected group (updates manual preference), or move from an expanded group to its first leaf |
| `H` | Collapse all domain groups for the session (filter auto-reveal still applies while filtering) |
| `L` | Expand all domain groups for the session |
| `Enter` | Normal view: toggle selected domain group; activate selected tab leaf. In Search: focus the result without activation/toggle; separate Enter activates after Search closes |
| `gg` / `G` or Home / End | First / last visible tree node |
| `PageUp` / `PageDown` | Move one tree viewport with overlap |
| `Ctrl+Tab` / `]` | Activate next older recently used tab across browser instances (`Ctrl+Shift+Tab` / `[` reverse; brackets fallback in legacy terminals) |
| `/` | Existing search/filter editor; filters domains and tabs together; `Tab` enters search result action mode (`ACTIONS`) |
| `n` | Cycle tree sort and group order: `count ↓`/name A-Z/Z-A/recent ↓/oldest ↑/pinned/active/manual |
| `x` | Close explicit marks/visual tabs, otherwise all tabs in selected domain group (confirmation for multiple tabs) |
| `p` | Pin/unpin explicit marks/visual tabs, otherwise all tabs in selected domain group |
| `s` | Discard eligible explicit marks/visual tabs, otherwise all tabs in selected domain group (ineligible tabs skipped) |
| `m` | Move explicit marks/visual tabs, otherwise all tabs in selected domain group, through the existing move picker |
| `Space` | On a group: mark all descendant tabs (deduped) or unmark all descendant tabs only; on a leaf: toggle that tab's mark (`●` marked / blank unmarked) |
| `v` | Start/end visual range over visible tab leaf rows using the same `●` mark; repeat pass over a marked range unmarks it; `Esc` cancels visual and preserves pre-existing marks |
| `w` | Wake eligible discarded tab(s) in the background (non-activating reload); bulk selected/group wake supported, awake tabs skipped |
| `u` / `U` | `u` undo last close batch through bounded shared restore history; `U` restore browser recently-closed stack directly |
| `Esc` | Priority: active modal → visual range → independent marks → search/filter query → return to Flat Mode |
| `t` | Toggle between Tree Mode and Flat Mode |
| `?` | Tree-specific help overlay |
| `q` | Quit |

Mode switching preserves Flat Mode selection, Space marks, visual selection
state and search query. Entering Tree Mode from Flat is disabled while a Flat
visual mode is active; inside Tree Mode, `v` starts a Tree visual range over
visible tab leaf nodes with the same stable-ID/selection lifecycle. Marks and
visual sets are shared with Flat/Native and remain independent of the tree node
cursor; marking a leaf and moving the cursor does not silently retarget actions
to the newly selected node. Tree selection is keyed by stable group or tab ID
and survives events/filtering where possible; a hidden selection is restored
when the filter clears. Manual expansion is in-memory session state only (no
config/persistence yet); filter auto-reveal derives visibility on rebuild and
never overwrites that manual set.

Search result action mode (`Tab` while searching) uses the same Tree target
selection (`Space`/`v`/`x p s m w` dispatch as actions rather than query text)
and keeps the query active while operations are pending; successful completion
clears consumed selection/marks and returns to base mode. First Enter in Tree
Search/ACTIONS commits/focuses the result without toggling a group or
activating a tab; explicit Enter remains separate after Search closes.

## Group operations and safety

Actions delegate to the existing operation systems (`dispatch_close_tabs`,
`dispatch_pin_tabs`, `dispatch_discard_tabs`, `open_move_overlay_for_ids`,
`dispatch_restore_closed` and `MoveSequence`). There is no separate bulk
engine.

- **Explicit selection precedence:** when any Space mark or visual range is
  active, `x`/`p`/`s`/`m`/`w` operate on that effective stable-ID selection
  (union of marks and visual range, composite `browser|tab` refs for ambiguous
  duplicate raw IDs) instead of the selected domain group/leaf. When no
  effective selection exists they retain the original selected-node/group
  fallback behavior.
- Group/node fallback actions cover **all tabs in the selected domain group**,
  even when a filter hides some leaves; the group row shows visible/total counts
  and filtered selection summary exposes hidden selected counts. Clearing a
  filter never silently drops marks/visual selections.
- Closing multiple tabs opens the existing confirmation overlay listing the
  batch count; a selected domain group with no explicit marks/visual selection
  is confirmed with explicit `domain <label>` scope (multi-browser labels carry
  the browser badge) and body `Only these tabs close; others stay open.`.
  Confirmation cancellation preserves the selection and query.
- Pending, capability, ownership, partial-failure and retry semantics are the
  shared operation semantics: successful target IDs are consumed only on
  authoritative completion, skipped/failed IDs remain selected for retry or
  inspection, and pending events never target a different browser/raw ID.
- Discarded tab wake uses the verified background `set_discarded
  {discarded:false}` reload path: adapters reload eligible discarded tabs in
  place without activation or focus change; authoritative `tab_discarded`
  confirmation clears pending state. Bulk wake sends one background batch,
  skipping already-awake/active tabs while preserving unrelated marks.
- `u` restores the last closed tab/bulk/group batch through the shared restore
  history (with `U` direct browser-stack fallback); marks/visual selection are
  preserved on failure and consumed per existing restore lifecycle.
- Pin target follows existing bulk semantics (`bulk_pin_target`): pin all when
  any tab is unpinned, otherwise unpin all.
- Discard skips active/audible/loading/already-discarded tabs and reports
  aggregate skipped counts.
- Move reuses the existing picker and sequential move confirmation, preserving
  pinned boundaries, stale-destination handling, physical ordering and partial
  failure semantics.
- The 256-pending-operation cap is honored through the shared batch code; work
  beyond the cap is counted as skipped and reported, never silently dropped.
- Pending responses/events, disconnect/reconnect, external closure/replacement,
  and selection consumption follow the existing operation lifecycle.

## Testing and performance

- Unit/parser/tree tests: `tests/unit/domain_tree_tests.blood` cover
  normalization, edge hosts, grouping, browser/window identity, navigation,
  rendering, search/filtering/sorting, incremental invalidation, group
  operations, pending-cap skips and randomized state-transition invariants;
  `tests/unit/hierarchy_clarity_tests.blood` covers indentation/fold helper
  matrices, Domain Tree indentation-only hierarchy, right-side marker stability,
  collapse/expand/filter selection restore and responsive sizes;
  `tests/unit/m20_phase1_interaction_tests.blood` covers M20 Phase 1 Tree
  visual ranges/marks, composite duplicate-ID action ownership, filtered/
  collapsed scope, move/discard/wake/undo and partial-failure retention;
  `tests/unit/m20_phase2_layout_hierarchy_tests.blood` covers default-collapsed
  groups, manual expansion, filter auto-reveal/restore, H/L, selection/ACTIONS
  isolation and no-dispatch expansion; `tests/unit/m20_phase3_operations_tests.blood`
  and `tests/integration/tui_m20_phase3_operations_pty_smoke.py` cover domain
  close-confirmation scope, background wake and operation consistency.
- Mock/real integration: `tests/integration/tui_domain_tree_mock_pty_smoke.py`,
  `tests/integration/tui_hierarchy_clarity_pty_smoke.py` (multi-browser
  deterministic bridge PTY covering indentation-only hierarchy/fold markers/
  responsive sizes alongside Native Groups/Flat/Resource),
  `tests/integration/tui_m20_phase1_interaction_pty_smoke.py` (M20 Phase 1
  Tree visual/cross-browser duplicate-ID pin/escape priority coverage),
  `tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py` (Phase 2
  default collapse/filter restore/ACTIONS/identity/roster),
  `tests/integration/tui_m20_phase3_operations_pty_smoke.py` (Phase 3 operation
  scope/background wake/group move) and
  `tests/integration/tui_domain_tree_chromium_pty_smoke.py`.
- Benchmarks: `tests/bench/domain_tree_bench_tests.blood` measure cold/warm
  construction, incremental pin update, filter rebuild, navigation, group
  toggle and viewport rendering at 100–10,000 tabs; actual results are recorded
  in `docs/PERFORMANCE.md`; the M20 Phase 2 comparison is in
  `docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md` §10.4.

## Known limitations

- The suffix table is curated rather than the full Public Suffix List; uncommon
  multi-label public suffixes may use the last-two-label fallback.
- Domain grouping ignores port and preserves browser identity; it is not a
  full-origin/Punycode-display UI (IDNA hosts display in canonical ASCII form).
- No persistence of expansion/collapse or selection across process restarts;
  M20 Phase 2 changed the default to collapsed groups with session-only `H`/`L`
  and manual expansion state, and did not add configuration/persistence
  (M21 config plans persist explicit collapse defaults).
- Native browser tab groups are a separate Milestone 12 feature and are not
  modeled by the Domain Tree.
