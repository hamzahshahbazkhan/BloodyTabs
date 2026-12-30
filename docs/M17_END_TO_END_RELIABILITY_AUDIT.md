# M17 — End-to-End Reliability and Adversarial State Testing

**Milestone:** M17 reliability audit and adversarial regression coverage
**Status:** Complete — confirmed defects fixed; deterministic, stress, transport and real-browser validation recorded
**Baseline:** M16 `142d552` (fixes `80e181d`, tests `4a98c80`); M15 `8ecb433`/`8d0e04f`; M14 `86f021b`/`94ab2ca`; M13 `6ecd20b`
**Date:** 2026-12-30
**Repository:** `/home/friday/Projects/BloodyTabs`

Evidence labels used in this report:

- **[Verified experimentally]** — observed on an installed browser using isolated temporary profiles/HOME directories and the repository adapter/native host.
- **[Observed version-specific]** — observed on the recorded build; other builds may change.
- **[Inferred from current implementation]** — consequence of audited code/tests.
- **[Unverified / requires further research]** — not established by this audit.

All experiments used temporary browser profiles/HOME directories and temporary
extension installs under `/tmp/opencode` or `tempfile.mkdtemp`; no personal
browser profile or user data was touched. `.gitattributes` and lowercase
`bugs.md` were left untouched/unstaged. Protocol v1 was not changed.

## 1. Executive summary

M17 tested whether BloodyTabs stays correct when multiple subsystems interact
under sustained, randomized and adversarial conditions. The existing Blood test
and integration infrastructure already supported deterministic MockTransport
testing, a Node VM adapter harness, protocol/framing tests, PTY bridge tests
and real Chromium/Firefox/Zen harnesses, so M17 extended those layers rather
than introducing a new runner or dependency.

**Five confirmed production/reliability defects (BUG-075..079) were reproduced
and fixed:**

1. **BUG-075:** Source-attributed snapshots accepted wrong-owner records in
   single-browser sessions and accepted duplicate composite `(browser_id,id)`
   tab identities.
2. **BUG-076:** Frames from unknown, disconnected (in grace), or retired browser
   sources could create/mutate tabs, groups and snapshots.
3. **BUG-077:** Replacement aliases and deferred closure/discard caches could
   capture a raw tab ID reused by a new tab; a late close could close the wrong
   (replacement) tab, and a stale deferred closure could close a legitimate
   replacement instead of renaming it.
4. **BUG-078:** Existing raw selection/mark/visual/move/confirm/overlay
   references were not pinned to their owning browser when a duplicate raw ID
   appeared in another browser instance, allowing later removal of the owner to
   redirect them to an unrelated tab.
5. **BUG-079:** Tab replacement (`TabReplaced`) did not remap open Native Group
   overlay target IDs, so confirming a group create/add action after ID
   replacement failed against the dead old ID.

**No BUG-056, BUG-057 or BUG-065 limitation was closed; no protocol/schema,
dependency, feature, UI, workspace-ID or cross-browser transfer change was
made.** The fixes are narrow core state-integrity guards in
`core/events.blood` and `core/state.blood`, with deterministic regression tests
in a new adversarial suite, two seeded model state machines, an M17 stress
benchmark, a transport/resource PTY stress harness, and new real-browser
lifecycle/multi-profile smokes.

Test volume was not treated as correctness by itself: every randomized/mixed
run asserts independent invariants (composite identity uniqueness, browser
ownership, window/index consistency, selection resolution, pending/batch/group
ownership, bounded caches), and seeded tests use a simple independent tab/group
model plus deterministic replay. Full results are in §16.

## 2. Baseline and environment

| Component | Version / identity |
| --- | --- |
| M16 baseline | `142d552` docs (fixes `80e181d`, tests `4a98c80`) |
| M15 baseline | `8ecb433` / `8d0e04f` |
| M14 baseline | `86f021b` / `94ab2ca` |
| M13 baseline | `6ecd20b` |
| Chromium | `159.0.8154.112` (Linux x86-64, headless, temporary profile) |
| Firefox | Mozilla Firefox `162.0.2`, build `20261221130345` (Linux x86-64, headless) |
| Zen Browser | `1.28b`, Gecko `162.0.2`, build `20261222114315` (Linux x86-64, headless) |
| OS / toolchain | Arch Linux x86-64; Blood toolchain `0.0.23`; Python 3 stdlib harnesses; Node for adapter VM mocks |
| Binaries | repository `bloodytabs` and `bloodytabs-host` built from M17 tree |

Before M17, M16 fixes BUG-070..074 and 390 uncached Blood tests were accepted,
with protocol v1 and M13/M14/M15 lifecycle/snapshot/Zen semantics preserved.
M17 built on those guarantees and re-ran the relevant existing integrations.

## 3. System invariants

The following invariants were defined from the actual implementation and
checked independently in deterministic, randomized and stress tests.

### A. Browser-instance ownership
- A tab belongs to exactly one browser instance; a raw tab ID is never
  sufficient globally. Composite `(browser_id, tab_id)` identity is unique in
  source-attributed state; duplicate raw IDs across instances are legal only
  when scoped.
- Window/group identity is scoped to its browser instance; composite group
  identity is `(browser_id, group_id)` with per-window records where duplicate
  raw IDs are legitimately represented (Zen mirroring).
- A known source must be connected for mutating events/snapshots; unknown,
  disconnected/grace, or retired sources cannot mutate state.
- Retiring one instance removes only that instance's tabs/groups/pending/
  selection/caches; other instances and duplicate raw IDs remain untouched.

### B. Tab state
- No duplicate composite tab identity in reconciled state.
- Tab indices are non-negative and unique within each browser/window
  representation under event churn; snapshots preserve browser-reported state.
- Rows/cache lengths match tabs; window tab/pinned counts sum to actual tabs.
- Removed tabs are no longer resolvable/actionable; valid tabs are not removed
  by unrelated/stale events; a live tab ID cannot be captured by an old alias
  or deferred ledger; replacement aliases resolve only dead replaced IDs.

### C. Native groups
- Group records are browser-scoped; duplicate raw IDs across windows stay
  distinct records and are treated as ambiguous for unsafe operations.
- Group metadata capability and membership capability remain independent.
- Membership references are retained honestly as orphaned/unknown state when
  metadata is unavailable; removal clears records without closing tabs.
- Removal tombstones are bounded (1024), suppress delayed updates, and clear on
  a legitimate new group create/reuse.

### D. Pending operations
- Each pending operation has a unique request id and owning browser; responses
  and authoritative events from another browser/instance cannot confirm it.
- Success requires correlated response plus authoritative state/event (where
  applicable); false success is not accepted.
- Failed, timed-out, disconnected or retired operations are removed
  deterministically; late responses/late events are ignored or remain inert.
- Partial bulk failures preserve retryable selection/marks; completion cleanup
  consumes only successful target references and leaves unrelated operations.

### E. Selection and views
- Marked/selected/visual references resolve to current tabs; when duplicate raw
  IDs appear, existing references become composite/scoped before any tab can
  disappear and redirect them to another instance.
- Visual selection preserves stable IDs across sort/reorder/replacement/filter
  according to documented semantics; replacing/removing tabs prunes only the
  affected references.
- Domain Tree / Native Groups caches and selected/return keys remain consistent
  with authoritative state; overlays restore valid selection or fail/clear
  honestly.

### F. Lifecycle
- Disconnect grace preserves cached state until a deterministic deadline;
  duplicate disconnects do not extend it; reconnect before/at deadline cancels
  retirement; reconnect after retirement starts fresh state.
- One browser instance cannot be retired twice destructively; old/retired
  connection events cannot mutate replacement/new-session state.
- Retirement clears all owned state and no unrelated state; repeated
  restart/reload cycles keep counts bounded.

### G. Transport
- Bridge connections are capped (default 16, range 2–64), outgoing queues are
  byte-bounded (default 2 MiB, range 4 KiB–64 MiB), incoming frames capped at
  16 MiB, outgoing native frames at 1 MiB.
- Partial writes/WouldBlock retain unsent bytes; malformed/truncated/invalid-
  UTF-8/zero-length/oversized frames close only that peer; slow/overflow peers
  do not starve healthy peers; shutdown preserves replacement socket paths and
  clears owned queues; no busy polling.

## 4. Test architecture

M17 uses existing layering and adds four focused tiers:

1. **Fast deterministic adversarial tests** —
   `tests/unit/reliability_adversarial_tests.blood` (14 scenario tests) covering
   source/owner validation, duplicate identity, alias/deferred reuse,
   ambiguity-scoped selection/visual refs, group tombstone/reuse, duplicate-ID
   pending isolation, mixed-browser disconnect batches, timeout races,
   capability changes, retirement source rejection, and group overlay remap.
2. **Seeded model state-machine tests** —
   `tests/unit/reliability_state_machine_tests.blood`: two independent simple
   models (tab lifecycle/index/ownership; group metadata/membership) driven by
   a deterministic LCG PRNG, with invariant checks after every operation, plus
   a seeded mixed MockTransport operation load that must settle pending work.
3. **Stress benchmarks** — `tests/bench/reliability_stress_tests.blood`
   (`@tag("bench")`) measures 1000-tab churn, 5000-tab multi-browser state,
   100-cycle connection churn, 2000-op group model and 10,000-op model replay,
   printing `BENCH m17_stress ...` timings.
4. **Transport/resource fault injection** —
   `tests/integration/reliability_transport_stress.py` (CI-safe PTY bridge
   worker test with 200 connect/close churn cycles and 18 malformed peers while
   a healthy peer stays serviceable; measures `/proc` fds/threads/RSS) plus
   existing framing/bridge-queue/native-host tests.
5. **Real-browser lifecycles/chaos** — existing Chromium/Firefox/Zen smokes plus
   new `chromium_lifecycle_smoke.py` (service-worker target restart + browser
   restart) and `gecko_multi_profile_smoke.py firefox|zen` (two temporary
   profiles sharing one bridge socket, conflict-free session IDs, live tabs,
   drop/reconnect).

All deterministic tests use virtual time (`state.now_ms`, `tick_operations`,
`tick_browser_lifecycle`) and no real sleeps. Stress tests are tagged `bench`
and can be skipped with `blood test --skip-tag bench`; ordinary full `blood
test` still runs them.

## 5. Deterministic adversarial scenarios

The 14 new scenario tests (all pass) and the specific assertions they verify:

| Scenario | Verified outcome |
| --- | --- |
| Single-browser wrong-owner snapshot | rejected with error; old tab preserved; no other-instance tab inserted |
| Duplicate composite snapshot identity | rejected without mutation; unique invariant holds |
| Replacement alias with live reused raw ID | live lookup wins; update/close target new tab, not replacement |
| Stale deferred closure + create + replace reuse | deferral cleared on create; replace renames new tab, does not close it |
| Duplicate raw ID appears after selection/mark | refs become composite; removing owner does not move mark/selection to other browser |
| Visual range ambiguity scoping | visual anchor/range scoped; owner tab removal leaves unrelated browser tab unselected |
| Group tombstone/delayed update/reused ID | delayed update dropped after removal; reused ID clears tombstone; duplicate create idempotent |
| Duplicate raw ID pending isolation | B event/response cannot confirm A pending; own event+response completes only A |
| Mixed-browser batch disconnect | only affected browser pending fails; batch survives; B success consumes only B mark, status reports 1 of 2 failed |
| Source rejection after retirement/unknown | late TabCreated/snapshot/GroupCreated rejected; genuine reconnect works afterward |
| Disconnected grace source mutation | tab create/update/snapshot rejected before reconnect; reconnect snapshot accepted |
| Timeout race | response+event at deadline before tick succeeds; tick-first timeout ignores late response and preserves mark |
| Capability loss during pending group update | success response alone cannot confirm removed metadata; authoritative update still reconciles |
| Native group overlay replacement | overlay `tab_ids` remaps to replacement ID; confirm dispatches `CreateTabGroup` for replacement |

Existing tests already covered related scenarios (event-before/after response,
duplicate events/responses, group create ordering, stale IDs, partial failure,
visual retry, lifecycle grace, restore confirmation); they were rerun and
remain passing.

## 6. Randomized state-machine methodology

Two simple independent models in `reliability_state_machine_tests.blood`:

- **Tab model:** stores `(browser_id, id, window_id, index, title, pinned,
  discarded, group_id)` per tab. Generated operations create, update, move,
  pin, discard, replace ID, close, snapshot-refresh, vary search/sort/selection
  and marks. The model applies straightforward list/peer-index rules; any
  divergence from core state fails the test. Initial space has two browser
  instances with shared raw IDs, multiple windows, duplicate IDs and groups.
- **Group model:** stores browser-scoped/window-group records and per-tab
  `group_id`; generated create/update/remove/membership/snapshot/idempotent
  events must match core records exactly. Duplicate raw group IDs across windows
  and browsers are intentionally generated.

Each operation validates all system invariants above and exact model state
after applying the same event (no model code calls core implementation helpers
for expected values). A separate seeded mixed operation load drives
`MockTransport` through marks, moves, pins, discards, restore, filters, sorts
and activation, settling pending/batches/sequences and checking invariants and
status after every iteration.

## 7. Seed and replay mechanism

- Deterministic LCG: `seed = (seed * 1103515245 + 12345) % 2147483648`; derived
  selection/operation values are deterministic bit shifts modulo small fixed
  ranges.
- Fixed seed/runs:
  - Tab model: seeds `17` (100 ops), `29` (150), `137` (150), `555` (200),
    `9001` (400) — 1000 unit-model operations.
  - Group model: seeds `41` (100), `77` (150), `313` (200), `2048` (300) — 750
    unit-model operations.
  - Mixed MockTransport operations: fixed seed `424242`, 160 iterations.
  - Stress: 1000-tab/1000-event churn seed `123456`; 5000-tab multi-browser
    seed `998877` (200 events); connection churn 100 cycles; group model seed
    `314159` (2000 ops); long model replay seed `271828` (10,000 ops).
- Replay: every seed is fixed in the test source; each unit seed is its own
  named test (`M17 seeded tab model seed 17 100 ops ...`, etc.), so a failure
  identifies the exact seed/operation count. `blood test -k "M17"` reruns the
  complete deterministic suite; `blood test --release -k "reliability stress"
  --show-output` replays the exact stress seed/event order and prints
  `BENCH m17_stress ...` measurements. The operation generator is deterministic
  and side-effect free, so rerunning the same seed reproduces the exact
  operation trace; deterministic core tests use no real-time sleeps.

## 8. Long-running stress results

Release run `blood test --release -k "reliability stress" --show-output` on the
M17 tree (shared-host timing; values are measured, not thresholds):

`BENCH m17_stress tab1000_snapshot_us=1056 tab1000_churn_1000_us=360244 multi5000_snapshot_us=12345 multi5000_events_200_us=319268 connection_churn_100_us=660 group_model_2000_us=19440 model_10000_us=996051`

Interpretation:
- 1000-tab snapshot ingest ~1.06 ms; 1000 mixed churn events (update/move/pin/
  discard/close/create/snapshot/search) ~360 ms including invariant checks; no
  identity/index/window drift.
- 5000-tab two-browser state (duplicate raw IDs, 20 windows each, 40 native
  group records, 2500 tabs per browser) snapshot ~12.3 ms; 200 mixed events
  ~319 ms; state remained exactly 5000 tabs with unique composite identity and
  valid counts.
- 100 same-ID reconnect/retirement cycles ~0.66 ms; instance/tab counts stayed
  bounded at one browser/one tab after each cycle.
- 2000 group operations with the independent model ~19 ms; 10,000 seeded model
  operations with full checks ~996 ms.
- The long-running stress suite is `@tag("bench")`; see §16 for run status.

## 9. Transport/resource-bound results

CI-safe checks and newly executed transport stress:

- Existing `native framing` tests cover partial one-byte reads, multiple frames,
  zero/oversized lengths rejected before payload allocation, invalid UTF-8,
  invalid JSON, outgoing 1 MiB limit and 16 MiB incoming limit.
- Existing bridge queue unit tests cover exact byte boundary, overflow without
  mutation, partial writes, WouldBlock/zero-send retention, compaction recovery,
  cleanup and slow-vs-healthy peer isolation; bridge configuration clamps and
  connection-limit boundary tests pass.
- Existing `native_host_pipe_smoke.py`, `transport_resilience_smoke.py`,
  `browser_lifecycle_smoke.py`, `bridge_limits_smoke.py` and
  `multi_browser_worker_smoke.py` passed (see §16).
- New `reliability_transport_stress.py` measured (real PTY worker, queue cap
  4096 B, connection cap 16, grace 1000 ms):

`TRANSPORT_STRESS churn_200_ms=3.25 malformed_18_ms=2008.61 fds_start=14 fds_steady=15 fds_churn=15 fds_final=15 threads_start=3 threads_steady=3 threads_churn=3 threads_final=3 rss_kb_start=5060 rss_kb_steady=5156 rss_kb_churn=5276 rss_kb_final=5280`

  - 200 rapid unnamed connect/close cycles: 3.25 ms total; fd/thread counts
    returned to steady state (no leak); healthy peer update worked.
  - 18 malformed peers across zero-length, invalid UTF-8, oversized declared
    length, truncated frame, malformed JSON and validly framed invalid envelope
    cases: each only affected that peer; healthy peer/title updates and
    `LINK connected` remained serviceable each round; no fd/thread growth.
  - RSS changed by ~124 KB across churn/malformed UI messages (terminal screen/
    renderer history), not monotonic fd/thread growth; bounds assertions
    (`fds <= steady+2`, `threads <= steady+2`) passed.

## 10. Real-browser chaos experiments

All use isolated temporary profiles/HOME; no everyday profiles touched.

- **Chromium 159.0.8154.112:** `chromium_lifecycle_smoke.py` exercised real
  service-worker target restart (CDP `/json/close`, woken by a new tab event):
  adapter reconnected with the same `browser_id` and sent a fresh snapshot
  containing existing tabs. Real browser process restart on the same profile:
  adapter produced a new `browser_id` and a fresh snapshot with no old tabs.
  Repeated `chromium_lifecycle_smoke.py`, `chromium_move_reliability_smoke.py`,
  `stabilization_chromium_smoke.py`, `native_group_chromium_smoke.py` and
  `multi_chromium_profiles_smoke.py` twice (see §16) covered two profiles
  simultaneously, rapid create/close/move, group membership during operations,
  discard/wake, host/TUI reconnect, host-side extension events and stale-ID
  isolation.
- **Firefox 162.0.2:** `gecko_multi_profile_smoke.py firefox` launched two real
  temporary profiles concurrently against one shared bridge socket; both
  connected with distinct `firefox-*` session IDs, emitted live tab create/
  update events for both profiles, and both reconnected after socket drop with
  fresh snapshots/same session IDs. Repeated `gecko_move_reliability_smoke.py`
  (pinned invalid no-op, pinned new-window silent unpin, valid pinned cross-
  window move), `native_group_gecko_smoke.py` (group create/update/remove/add/
  remove memberships, intermediate updates, cross-window rejection, member
  closure, reconnect) and `gecko_adapter_smoke.py` exercised real Firefox move
  and group lifecycle paths. A temporary extension `AddonManager.reload()`
  experiment [verified experimentally] showed Gecko re-registers the temporary
  addon and rotates the browser-session ID to a new instance with fresh
  snapshot; this is recorded as a Gecko temporary-addon reload behavior
  limitation, not a production fix.
- **Zen 1.28b:** `gecko_multi_profile_smoke.py zen` verified two concurrent
  Zen profiles; `zen_workspace_smoke.py` verified multiple workspaces,
  workspace switches, inactive-workspace snapshot retention, previously
  observed inactive tabs, safe/unsafe operation guards, group update/removal,
  active operations, and browser restart session-identity rotation.
  `gecko_move_reliability_smoke.py zen` verified pinned-boundary honesty and
  new-window unpin refresh; `native_group_gecko_smoke.py zen` reproduced
  window-sync mirroring/BUG-056 and group capability paths. No undocumented
  Zen APIs were used by production code; test setup uses existing harness
  workspace creation only.
- **Not fully automated (honest limitation):** Chromium extension-file reload
  through `chrome://extensions` was not automated (service-worker stop/restart
  was tested instead); Firefox/Zen full temporary-addon reload was exercised
  manually via AddonManager and rotates identity as noted; browser UI crash
  recovery beyond process termination was not forced. These remain documented
  limitations rather than claimed passes.

## 11. Performance and memory measurements

No speculative optimization was made; hot-path measurements and baselines
were re-run on the M17 tree.

- `blood test --release -k "performance audit" --show-output`: **21/21
  benchmark tests passed**. Representative current values:
  - 5000-tab snapshot/event/reconciliation and selection lookup remain in
    sub-millisecond/low-millisecond ranges consistent with M13 reference values:
    e.g. lookup ~22–30 ns, move-picker open ~3–7 µs, event application ~1 µs,
    audit windows 5000 tabs rows ~2.9–3.3 ms, draw ~240–424 µs with mixed/long
    title profiles, fuzzy search ~0.3–2.4 ms depending profile, sort ~1.5–3.9
    ms; 10,000-tab sorting ~2.4–5.5 ms; no O(n²) growth pattern observed in
    the measured scales (100/1000/5000/10000).
  - M13 documented reference (shared-host variance applies): 1000-tab snapshot
    / event 250 µs / 1 µs; 5000-tab move picker open / switch+render 4 / 337 µs;
    current M17 5000-tab move picker open ~3–4 µs and similar render values,
    with normal shared-host variance noted.
- `performance_baseline.py`: startup 12.4 ms; idle CPU 0.00%, idle RSS 5.04 MB;
  input-to-render avg 2.00 ms / p95 2.99 ms / max 3.18 ms.
- `performance_memory_audit.py`: fresh-process RSS 5.01/5.20 (100 tabs),
  5.04/6.49 (1000), 5.01/12.32 (5000), 5.02/19.91 MB (10000); 5-cycle
  1000-tab reconnect RSS plateaued at 17.34 MB by cycle 3–4 (no continuing
  growth), recover ~15 ms.
- `performance_audit.py`: 5 startup runs 4.02–4.96 ms first frame; 10-second
  idle soak CPU 0.00%, RSS stable 5.00 MB, threads 3, fds 9, output 0 bytes;
  2638 ms rapid-interaction stress RSS +0.05 MB, fds 9→9, threads 3→3,
  post-stress responsive ~1.11 ms.
- M17 core fixes add bounded invariant scans only on refresh when ambiguous IDs
  exist (and snapshot duplicate/owner validation when source is known), plus
  bounded alias/deferred cleanup; no new per-event allocation for single-browser
  non-ambiguous paths and no retained state growth. All cache bounds remain
  enforced.

## 12. Confirmed defects

1. **BUG-075 (P1, fixed):** Source-attributed snapshots accepted wrong-owner
   records in single-browser sessions and duplicate composite tab identities.
2. **BUG-076 (P1, fixed):** Events/snapshots from unknown, disconnected/grace
   or retired sources could mutate state.
3. **BUG-077 (P1, fixed):** Replacement aliases and deferred reconciliation
   ledgers captured raw IDs reused by new tabs, potentially closing/mutating
   the wrong tab.
4. **BUG-078 (P1, fixed):** Selection/marks/visual/overlay refs were not scoped
   when duplicate raw IDs appeared later, enabling cross-instance migration.
5. **BUG-079 (P2, fixed):** Tab replacement did not remap Native Group overlay
   target tab IDs.

No new defect was confirmed in transport framing/queue code or adapters during
M17; existing M16 move/lifecycle fixes and M13/M15 guarantees remain intact.

## 13. Root causes

- **Snapshot/source validation** ran owner checks only in the multi-browser
  targeted branch and had no duplicate composite identity guard; per-handler
  source checks only checked tab/group payload ownership, not whether the
  source instance existed/was connected. Legacy untargeted fixture snapshots
  without a connection source retain first-occurrence duplicate compatibility,
  so the guard is scoped to source-attributed input.
- **Reuse caches** (replacement aliases, deferred closures/discards) assumed
  monotonically fresh browser IDs. When a raw ID was reused by a new tab,
  alias resolution looked up the alias before considering the live tab, and
  create/snapshot paths did not invalidate stale ledger entries.
- **Ambiguity scoping** was only applied when new selection refs were created;
  existing raw references were not normalized when the ambiguity set expanded
  from one browser to multiple browsers, so references silently changed owner
  after the original tab disappeared.
- **Replacement remapping** updated most overlays/pending/selection fields but
  missed `state.group_overlay.tab_ids`.

## 14. Fixes implemented

Narrow production changes in `core/events.blood` and `core/state.blood`:

1. `TabSnapshot` owner validation applies whenever a connection source is
   known (tabs and groups), and source-attributed snapshots reject duplicate
   composite `(browser_id,id)` identities with `invalid_message` before state
   mutation (`snapshot_has_duplicate_tab_identity`).
2. Central `apply_envelope_inner` source guard rejects mutating events/snapshots
   unless the source is a known, currently connected browser instance
   (`BrowserConnected`, `Disconnected`, `Error` and app-control/response frames
   retain explicit semantics; invalid frames record `invalid_message`).
3. `resolve_tab_alias_for` treats a live tab ID as authoritative before alias
   resolution; `TabCreated` clears deferred closure/discard entries and stale
   replacement aliases for the newly live raw ID; snapshots prune aliases whose
   old ID is live.
4. `refresh_rows` normalizes existing selection/mark/visual/move/confirm/
   pending/batch/sequence/group-overlay/domain-tree/native-group references to
   composite `browser_id|tab_id` when their raw ID becomes ambiguous.
5. `remap_tab_references` now also remaps `state.group_overlay.tab_ids` on
   `TabReplaced`.

No protocol schema/version/capability change, no new dependencies, no UI or
feature work.

## 15. Regression coverage

- **New deterministic Blood tests:** 14 tests in
  `tests/unit/reliability_adversarial_tests.blood`; 3 tests in
  `tests/unit/reliability_state_machine_tests.blood` (tab model, group model,
  mixed MockTransport operation load).
- **New stress benchmark:** `tests/bench/reliability_stress_tests.blood`
  (`@tag("bench")`) with 1000-tab churn, 5000-tab multi-browser state,
  connection churn, 2000-op group model and 10,000-op model replay.
- **New transport stress:** `tests/integration/reliability_transport_stress.py`
  (CI-safe PTY bridge worker malformed peers/churn/fd/thread/RSS).
- **New real-browser smokes:** `tests/integration/chromium_lifecycle_smoke.py`,
  `tests/integration/gecko_multi_profile_smoke.py`.
- **Existing regression suites rerun:** all M13–M16 unit/mock/protocol tests,
  transport/host/bridge/lifecycle smokes, Chromium/Firefox/Zen adapter/native-
  group/workspace/move reliability/stabilization/metrics/timestamp/PTY smokes,
  and M17 benchmark/perf audits.

## 16. Test execution results

### Blood core checks (newly executed on final M17 tree)
- `blood check` — passed.
- `blood lint` — 0 findings.
- `BLOOD_NO_VERDICT_CACHE=1 blood test` — **415 passed, 0 failed, 0 skipped/refused** (all 415 executed uncached; elapsed 27.5 s on this host).
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host` — passed.
- `blood test --release -k "performance audit" --show-output` — 21 picked,
  21 executed, 21 passed.
- `blood test --release -k "reliability stress" --show-output` — 1 picked,
  1 executed, 1 passed.

### CI-safe / transport / mock PTY suites (newly executed)
All passed: `protocol_compat_smoke.py`, `native_host_pipe_smoke.py`,
`transport_resilience_smoke.py`, `multi_browser_worker_smoke.py`,
`browser_lifecycle_smoke.py`, `bridge_limits_smoke.py`,
`startup_reconnect_smoke.py`, `adapter_reliability_mock_smoke.py`,
`zen_adapter_mock_smoke.py`, `reliability_transport_stress.py`, and all mock
PTY suites (`tui_mock_pty_smoke.py`, `tui_domain_tree_mock_pty_smoke.py`,
`tui_native_groups_mock_pty_smoke.py`,
`tui_native_groups_bridge_pty_smoke.py`, `tui_navigation_mock_pty_smoke.py`,
`tui_window_sections_mock_pty_smoke.py`, `tui_move_picker_mock_pty_smoke.py`).

### Real browser integrations (newly executed; high-risk repeated)
All newly executed on the final M17 tree and passed:

- **Chromium repeated chaos rounds (2/2 rounds):**
  - `chromium_lifecycle_smoke.py` — real service-worker target restart
    (same `browser_id` + fresh snapshot) and real browser process restart
    (new `browser_id`, new snapshot without old tabs).
  - `chromium_move_reliability_smoke.py` — clamped/no-op pinned-boundary
    rejection, grouped cross-window valid frames, out-of-range clamped success.
  - `stabilization_chromium_smoke.py` — active protection, discard/replacement,
    pin/discard/wake, reorder, new window, undo tab/window metadata.
  - `native_group_chromium_smoke.py` — all group commands, event ordering,
    closure, reconnect, permission-less fallback, multi-profile isolation.
  - `multi_chromium_profiles_smoke.py` — two real Chromium profiles against one
    multi TUI with distinct instance ownership/filtering.
- **Chromium remaining single-pass integrations:** `chromium_adapter_smoke.py`,
  `external_discard_wake_chromium_smoke.py`,
  `sort_timestamps_chromium_smoke.py`, `chromium_metrics_smoke.py`,
  `native_group_performance_smoke.py`, and TUI PTY suites
  (`tui_chromium_pty_smoke.py`, `tui_search_sort_chromium_pty_smoke.py`,
  `tui_operations_chromium_pty_smoke.py`,
  `tui_stabilization_chromium_pty_smoke.py`,
  `tui_multitab_chromium_pty_smoke.py`,
  `tui_domain_tree_chromium_pty_smoke.py`,
  `tui_metrics_chromium_pty_smoke.py`,
  `tui_native_groups_chromium_pty_smoke.py`).
- **Firefox/Zen repeated chaos rounds (2/2 rounds):**
  - `gecko_multi_profile_smoke.py firefox` and `zen` — two concurrent real
    profiles per round sharing one bridge socket; distinct session IDs, live
    tab events, host drop/reconnect with same IDs + fresh snapshots.
  - `gecko_move_reliability_smoke.py firefox` and `zen` — silent Gecko move
    no-op rejection, new-window silent unpin reconciliation, valid Firefox
    pinned cross-window move.
  - `native_group_gecko_smoke.py firefox` and `zen` — group commands/event
    ordering/intermediate convergence/cross-window rejection/member closure/
    reconnect/permission-less; Zen window-sync mirroring reproduced (BUG-056).
  - `zen_workspace_smoke.py` — workspace switching, inactive snapshot
    retention, safe/unsafe guards, group update/removal, browser restart with
    fresh session ID/no old snapshot tabs.
- **Gecko remaining single-pass integrations:** `gecko_adapter_smoke.py
  firefox`, `gecko_adapter_smoke.py zen`,
  `tui_native_groups_gecko_pty_smoke.py firefox` and `zen` (full-permission,
  permission-less and PTY smoke paths).

### Test counts and seeds
- Blood test definitions: 415 total definitions = 383 fast unit/protocol/mock tests + 32 bench/performance tests (including the M17 stress benchmark).
- New M17 Blood tests: 14 adversarial + 10 state-machine/mixed-load = 24 unit
  tests; 1 stress benchmark (`@tag("bench")`); plus 3 new integration scripts
  (transport PTY stress, Chromium lifecycle smoke, Gecko multi-profile smoke).
- Deterministic randomized model operations: 1000 tab-model + 750 group-model
  unit ops (5+4 fixed seeds), 160 mixed MockTransport iterations (seed 424242),
  10,000 selected stress model ops (seed 271828), 2,000 stress group ops
  (seed 314159).

## 17. Existing limitations

- **BUG-056 (open):** Zen default window-sync mirroring remains experimental;
  duplicate raw group IDs across synced windows and mirror move behavior are
  unchanged. Recommend `zen.window-sync.enabled=false` for deterministic
  per-window behavior.
- **BUG-057 (documented):** cross-instance move/reorder skips tabs owned by
  other browsers explicitly; no transfer/copy added.
- **BUG-065 (open):** Zen active-workspace `tabs.query` still cannot enumerate
  never-observed inactive-workspace tabs and exposes no public workspace ID;
  M15 tracking mitigation remains, no internal Zen API used.
- Legacy M13/M14/M15/M16 limitations remain: concurrent unrelated New Window
  correlation, unknown pre-replacement `tab_updated`, legacy restore metadata
  fallback, Chromium `sessions` tab-group vs window shape, platform focus/
  metrics/installer limitations.
- **M17-specific limitations:**
  - Legacy untargeted snapshots with duplicate raw IDs (no connection source)
    retain first-occurrence compatibility for existing fixtures; source-
    attributed browser frames enforce unique composite identity.
  - Full Gecko temporary-addon reload (`AddonManager.reload`) resets the
    temporary extension registration/storage session and produces a new
    `browser_id`/fresh instance; same-session background-port reconnect and
    browser restart identity rotation are verified, but persistent-extension
    update semantics were not automated.
  - Chromium extension-file reload via `chrome://extensions` was not automated
    (service-worker target restart was); browser process crash recovery beyond
    clean/forced restart was not separately exercised.
  - Transport slow-reader/queue-overflow integration remains covered by the
    existing bounded bridge-limit smoke and unit queue tests; M17 added
    malformed-peer/fd/thread/RSS stress rather than duplicating every bounded
    queue mock at PTY scale.
  - Bug replay prints fixed seed/step test contexts; a single rerun command
    reproduces the deterministic sequence exactly, but there is no custom
    trace-dump CLI beyond `--show-output`.

## 18. BUGS.md changes

Added **BUG-075 through BUG-079** with severity, affected component,
description, deterministic reproduction, M17 fix, regression tests and status
`fixed — Milestone 17`. All existing BUG-001..074 entries were preserved,
including BUG-056/057/065 open/documented statuses; no existing bug was closed
or reclassified.

## 19. Explicit non-goals

- No product features, protocol v1 schema change, new dependency, UI change,
  cross-browser transfer/copy, workspace navigation/IDs, undocumented Zen APIs,
  command palette or configurable keybindings.
- No speculative abstraction/optimization; no weakening of validation/resource
  limits; no forcing Chromium/Firefox/Zen identical move pinning or lifecycle
  semantics.
- No claim of unexecuted browser chaos/reload scenarios; limitations are
  recorded explicitly in §10/§17.
- No personal browser profile or user file modification.

## 20. Recommended next milestone

1. **M18 — sustained soak + fault-injection automation:** extend headless
   real-browser runs to longer randomized UI/adapter operation soak, automate
   persisted-extension reload/update behavior across Chromium/Firefox (not just
   service-worker/temporary reload), and add an injectable transport fault proxy
   for real multi-profile connections (short writes, resets, delayed frames).
2. Keep M17 fast/stress tiers in CI: `blood test --skip-tag bench` for quick
   regression, full `blood test` and release stress before milestones, plus
   `reliability_transport_stress.py` and repeated real-browser smokes.
3. Preserve the independent model/seed discipline; add seeds/steps to any new
   failure diagnostics or trace format if evolving the harness.
4. Revisit Zen workspace/window-sync and BUG-056/065 only if upstream exposes
   supported APIs; do not add speculative workspace IDs.
5. Track any future performance regression with existing benchmark baselines
   before optimizing; current M17 measurements show no regression in measured
   hot paths.
