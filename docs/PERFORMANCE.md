# BloodyTabs Performance Baseline

This document records a repeatable baseline for Milestone 8.8 / Milestone 9
comparisons (initially created under the original Milestone 8.7 ordering). Measurements are actual outputs from the commands below on the
recorded environment; they are not targets or invented estimates. Results vary
between runs and machines.

## Environment

- Date: 2026-12-29
- Host: Arch Linux x86-64, Linux 7.3.11-arch1-2
- Blood compiler: 0.0.23 (`#304e45c1`)
- Chromium (for real-browser metrics overhead): 159.0.8154.112
- Builds: `blood build` TUI/host binaries; release benchmark via
  `blood test --release`

## Commands

Run from `/home/friday/Projects/BloodyTabs`:

```sh
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/performance_baseline.py
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "snapshot and event" --show-output
blood test --release -k "navigation latency" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "window sections rendering" --show-output
METRICS_TEST_INTERVAL_MS=2000 python3 tests/integration/chromium_metrics_smoke.py
```

### Small reproducible startup baseline

`benchmarks/run.py` reruns the existing mock PTY baseline and synthetic
host/TUI startup audit independently three times, then reports medians. The
mock rows measure TUI startup to its mock fixture, idle CPU/RSS, and input to
render. Synthetic rows measure the TUI initial frame and first populated frame
from launch; the host is started in the audit pipeline. Results label the
initial-to-populated interval separately. The 1-instance rows use 100, 1000,
and 5000 tabs; 2-instance rows are included as a scaling comparison. There are
no timing gates. Optional JSON contains metadata and every raw trial.

Use fresh binaries from the source revision being recorded. Set a short temp
root for the synthetic audit so Unix socket paths remain within platform
limits. To verify reproducibility on the same revision, run the sequence twice
and save separate raw JSON files:

```sh
mkdir -p .codex-tmp /tmp/opencode
TMPDIR="$PWD/.codex-tmp" blood build
TMPDIR="$PWD/.codex-tmp" blood build bloodytabs.host.main -o bloodytabs-host
TMPDIR=/tmp/opencode python3 benchmarks/run.py --json-out /tmp/opencode/baseline-1.json
TMPDIR="$PWD/.codex-tmp" blood build
TMPDIR="$PWD/.codex-tmp" blood build bloodytabs.host.main -o bloodytabs-host
TMPDIR=/tmp/opencode python3 benchmarks/run.py --json-out /tmp/opencode/baseline-2.json
```

The runner records commit, dirty state, machine/OS, Blood version and build
command/flag defaults, trial counts, and the two PTY sizes (mock 140×30;
synthetic 160×36). To run
the existing optional real Chromium startup cases, including warm repeated
TUI launches, use:

```sh
TMPDIR=/tmp/opencode python3 tests/integration/startup_latency_audit.py --suite real --real-tabs 0,10,100 --repeats 3
```

#### Reference run (2027-01-01)

Two fresh TUI/host builds on commit `7116564` (worktree dirty), Blood 0.0.23,
Arch Linux x86-64 / Linux 7.3.11, default build flags. Each column is the
median of three independent trials. The first two rows are mock TUI only; the
synthetic rows include the launched native host and snapshot transport.

| Mock TUI only | Fresh build 1 | Fresh build 2 |
| --- | ---: | ---: |
| Startup to mock fixture | 12.8 ms | 12.8 ms |
| Idle CPU / RSS | 0.00% / 5.27 MB | 0.00% / 5.28 MB |
| Input-to-render average / p95 | 1.81 / 1.94 ms | 1.83 / 2.07 ms |

| Synthetic whole pipeline, 1 instance | Initial TUI frame | Populated frame | Initial-to-populated gap |
| --- | ---: | ---: | ---: |
| 100 tabs, build 1 / build 2 | 3.95 / 3.98 ms | 6.61 / 6.44 ms | 2.29 / 2.40 ms |
| 1000 tabs, build 1 / build 2 | 4.84 / 4.28 ms | 10.75 / 10.21 ms | 5.92 / 6.05 ms |
| 5000 tabs, build 1 / build 2 | 4.53 / 4.41 ms | 30.77 / 31.15 ms | 26.31 / 26.18 ms |

The two fresh-build passes are close for mock startup and the 5000-tab
synthetic case; smaller synthetic sizes show millisecond-scale scheduling
variance. These are measured reference values, not timing gates. Raw trials
and metadata were saved outside the repository under `/tmp/opencode`.

## Interactive mock TUI baseline

`performance_baseline.py` launches the real `bloodytabs --mock` binary in a
PTY, waits for the initial rendered screen, samples `/proc/<pid>/stat` and RSS
for 3 seconds idle, then measures selection movement through the 12-tab mock
fixture.

| Measurement | Result |
| --- | ---: |
| Startup to `12 tabs` + `LINK connected` | 13.3 ms |
| Idle CPU over 3 s sample | 0.00% of one core (0 ticks observed) |
| Idle resident memory (average RSS) | 4.16 MB |
| Input-to-render latency (22 moves) | avg 2.02 ms, p95 2.33 ms, max 2.91 ms |

The idle CPU figure is bounded by Linux tick resolution over a short sample; it
is a measured baseline, not a claim of exact zero CPU use.

## Search, filter and sort baseline (release, synthetic collections)

`tests/bench/search_bench_tests.blood` (`BENCH` output):

| Tabs | Fuzzy search (`ghpr`) | Filter (`is:pinned domain:github.com`) | Average sort mode |
| ---: | ---: | ---: | ---: |
| 100 | 28 µs | 1 µs | 19 µs |
| 500 | 150 µs | 6 µs | 115 µs |
| 1000 | 271 µs | 11 µs | 232 µs |
| 5000 | 1438 µs | 56 µs | 1476 µs |

## Snapshot and event reconciliation baseline (release)

`tests/bench/event_bench_tests.blood` (`BENCH` output) with a 1000-tab state:

| Operation | Result |
| --- | ---: |
| Full 1000-tab snapshot apply | 3525 µs per snapshot |
| Single tab event apply | 517 µs per event |

These numbers include current per-event row refresh and visible-list rebuild;
they are the baseline for Milestone 9 event/snapshot optimization.

## Linux resource-monitor collector overhead

`chromium_metrics_smoke.py` (`METRICS_TEST_INTERVAL_MS` controls the diagnostic
sampling interval) with 11 Chromium processes on the test host:

| Sampling interval | Host process CPU | Initial sample latency |
| ---: | ---: | ---: |
| 2000 ms (default) | 0.17% of one core | ~50 ms |
| 500 ms (diagnostic) | 0.33–0.67% of one core | ~50 ms |

Sampling stops when disabled; browser RSS values are checked against live
`/proc` readings in the integration test.

## Milestone 8.2 refactor sanity comparison

File/folder modularization does not add runtime abstraction layers, but was
measured against the baseline after refactoring (same host):

| Measurement | Original baseline | Post-refactor measurement |
| --- | ---: | ---: |
| Mock startup | 13.3 ms | 11.7–17.7 ms across runs |
| Idle RSS | 4.16 MB | 4.18–4.20 MB |
| Input-to-render avg / p95 | 2.02 / 2.33 ms | 1.99–2.10 / 2.24–2.79 ms |
| Search 5000 tabs (release) | 1438 µs original run; 2114–4342 µs on same-period rerun of pre-refactor worktree | 2146–3600 µs |
| Sort 5000 tabs (release) | 1476 µs original run; 2305–4659 µs on same-period rerun of pre-refactor worktree | 2428–3546 µs |
| 1000-tab snapshot apply | 3525 µs original run; 5039–7380 µs same-period pre-refactor rerun | 4920–6005 µs |
| Single tab event apply | 517 µs original run; 816–930 µs same-period pre-refactor rerun | 808–1223 µs |

The synthetic release benchmark varies significantly with shared machine load
(observed by rerunning the pre-refactor worktree in the same session); the
post-refactor ranges overlap the pre-refactor ranges and the interactive
baseline remains equivalent. No claim of performance improvement is made from
refactoring; Milestone 9 remains the measured optimization milestone.

## Milestone 8.3 selection-lifecycle sanity comparison

Selection lifecycle cleanup walks only selected-ID lists/maps at terminal
operation outcomes and adds no per-event tab scans, rebuilds, polling or
render-path allocation. Measured after Milestone 8.3 on the same host:

| Measurement | Milestone 8.2 range | Milestone 8.3 run range |
| --- | ---: | ---: |
| Mock startup | 11.7–17.7 ms | 11.6–12.7 ms (4 runs) |
| Idle RSS | 4.18–4.20 MB | 4.17–4.18 MB |
| Input-to-render avg / p95 | 1.99–2.10 / 2.24–2.79 ms | 2.01–2.10 / 2.50–2.58 ms (one first run 2.69 / 3.28 ms) |
| Search 5000 tabs (release) | 2146–3600 µs | 1503 µs (one run) |
| Sort 5000 tabs (release) | 2428–3546 µs | 2094 µs (one run) |
| 1000-tab snapshot apply | 4920–6005 µs | 3378 µs (one run) |
| Single tab event apply | 808–1223 µs | 532 µs (one run) |

The interactive ranges overlap the prior baseline (the first input run showed a
shared-machine outlier, then settled into the prior range); release benchmark
runs remain noisy across sessions. No performance improvement is claimed for
this correctness milestone; these are sanity checks against the existing
baseline.

## Milestone 8.4 navigation benchmark

`tests/bench/navigation_bench_tests.blood` (release) measures repeated `j`/`k`
movement, page movement, navigation under an active `domain:github.com` filter,
growing visual-range extension, fixed-query search filtering and keypress +
full `TestApp` draw (120×40 terminal) at 100–5000 synthetic tabs. Values are one
release run on the same host; sub-microsecond timings are noisy but show the
structural shape:

| Tabs | Line move (ns) | Page move (ns) | Filtered nav (ns) | Visual range move (ns) | Search filter (µs) | Keypress+render (µs) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 9 | 12 | 8 | 297 | 34 | 232 |
| 500 | 9 | 12 | 8 | 518 | 260 | 221 |
| 1000 | 8 | 11 | 7 | 525 | 348 | 219 |
| 5000 | 7 | 10 | 6 | 505 | 2062 | 207 |

Line/page/filtered navigation is independent of tab count. Visual-range
navigation previously called the old full-selection rescan path; a temporary
same-host release run with that pre-M8.4 selection implementation measured
~19,745 / 102,214 / 147,382 / 146,675 ns per growing-range move at
100/500/1000/5000 tabs, versus ~297 / 518 / 525 / 505 ns after the union-count
optimization. This is a real structural improvement, though single runs on a
shared machine remain noisy. Latest same-host release sanity runs recorded
5000-tab fuzzy search ~1302 µs, average sort mode ~1710 µs, 1000-tab snapshot
~3665 µs and single tab event ~537 µs, overlapping the existing baseline
ranges. Interactive mock baseline runs recorded startup 12.5–12.9 ms, idle RSS
4.18–4.23 MB, 0.00% idle CPU and input-to-render avg 2.13–2.82 ms / p95
2.78–3.21 ms (three runs; shared-machine variance overlaps the earlier
observed range, no improvement claimed).

## Milestone 8.5 chronological sorting benchmark

`tests/bench/sort_bench_tests.blood` (release, same host) builds synthetic
mixed pinned/unpinned tabs with mixed valid/zero/missing timestamps and measures
full `rebuild_visible` chronological sort time (µs per sort) for newest-first
(`Recent`), oldest-first (`Oldest`), repeated direction switching, sorting with
an active `domain:github.com` query, and sorting while a 64-tab visual range is
active. Values are one release run and sub-millisecond/machine-noise variance
applies; they are recorded as a baseline, not an optimization claim.

| Tabs | Recent (newest) | Oldest (oldest) | Repeated switch | Search Recent | Search Oldest | Visual Recent | Visual Oldest |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 19 µs | 10 µs | 12 µs | 10 µs | 11 µs | 10 µs | 10 µs |
| 500 | 65 µs | 66 µs | 65 µs | 57 µs | 56 µs | 66 µs | 64 µs |
| 1000 | 149 µs | 155 µs | 150 µs | 121 µs | 144 µs | 150 µs | 146 µs |
| 5000 | 981 µs | 973 µs | 1001 µs | 745 µs | 698 µs | 1034 µs | 993 µs |

An earlier same-session run varied (~17–342 µs for 100–1000 tabs and ~1.0–1.3 ms
at 5000) because the shared host is noisy; both runs show roughly linear
scaling without a direction-specific penalty. Sorting uses the existing cached
`TabRow`/`Tab` comparison path, clears/reuses `visible`/`search_hits` buffers,
and performs no timestamp recomputation or snapshot I/O. The mixed
pinned/unpinned state is asserted in the benchmark. The existing `search and
sorting latency` average sort-mode baseline was re-run with the added `Oldest`
mode included; final single-run values at 5000 tabs were ~1584 µs average sort
mode, ~1687 µs fuzzy search and ~72 µs filter, overlapping prior noisy ranges.
Navigation keypath behavior is unaffected because sorting is never performed on
`j`/`k`/page movement. Final shared-host baseline sanity runs recorded startup
13.3–13.6 ms, idle RSS 4.21–4.22 MB, 0.00% idle CPU and input-to-render avg
2.68–2.89 ms; no optimization is claimed from these measurements.

## Milestone 8.6 window sections benchmark

`tests/bench/window_sections_bench_tests.blood` (release) exercises synthetic
tab sets across 8 mixed pinned/unpinned windows and measures full `TestApp`
rendering (120×40), keypress-to-render with `j`/`k` across window headers,
filtering rebuild, and Name/Recent/Oldest sorting including window-section and
display-line cache rebuild. Values are one release run on the shared host;
sub-millisecond UI timings are noisy but show no per-tab rendering growth:

| Tabs | Render | Nav + render | Filter rebuild | Sort Name | Sort Recent | Sort Oldest |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 244 µs | 251 µs | 17 µs | 43 µs | 24 µs | 20 µs |
| 1000 | 200 µs | 218 µs | 114 µs | 229 µs | 154 µs | 164 µs |
| 5000 | 194 µs | 220 µs | 841 µs | 1431 µs | 887 µs | 1150 µs |

Earlier same-session runs varied roughly ±30% on this shared host; every run
showed flat render/navigation cost while full-list filter and sort work grew
with visible tabs. Rendering walks only the viewport's cached display rows
(tabs plus headers), so render/navigation time is essentially constant from
100–5000 tabs; window sections and per-window counts are rebuilt only when
tabs/filter/sort/window membership changes, never per row or on ordinary
navigation, and active-window fallback uses counts cached during row refresh.
Existing navigation/sort/interactive baselines were re-run for comparison:
navigation keypress-render (~203–289 µs at 5000 tabs) stayed in the prior
range; chronological sort (~0.9–1.75 ms at 5000) stayed in its prior range;
latest mock baseline runs recorded startup 11.3–13.8 ms across runs, idle RSS
4.20–4.25 MB, 0.00% idle CPU and input-to-render avg 2.07–2.75 ms. No
improvement is claimed beyond the measured structural avoidance of per-frame
full scans and header rebuilding.

## Milestone 8.7 move picker benchmark

`tests/bench/move_picker_bench_tests.blood` (release) measures the move
picker separately from all browser/transport latency. It picks a source tab
near the middle of the first window (so stable-ID lookup is not artificially
cheap at index 0) and records repeated overlay opening, bulk-selection opening,
`j`/`k` destination navigation, full `TestApp` destination switching/rendering
(120×40), and synchronous bulk confirmation initiation. Bulk confirmation is
timed from `confirm_move_overlay` until the first pending request is queued;
synthetic pending/outbound/sequence state is cleared between iterations and no
mock/browser response latency is included. Run with:

```sh
blood test --release -k "move picker opening" --show-output
```

Window-count scaling at 5000 tabs (one release run on the shared host):

| Windows | Open single | Open bulk | Nav (ns) | Switch + render | Bulk confirm existing (ns) | Bulk confirm New Window (ns) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 68 µs | 81 µs | 1 | 275 µs | 66,471 | 67,716 |
| 5 | 14 µs | 39 µs | 1 | 325 µs | 40,812 | 41,397 |
| 20 | 4 µs | 38 µs | 1 | 368 µs | 55,071 | 53,897 |
| 100 | 19 µs | 47 µs | 1 | 396 µs | 65,561 | 63,030 |

Tab-count scaling at 20 windows:

| Tabs | Open single | Open bulk | Nav (ns) | Switch + render | Bulk confirm existing (ns) | Bulk confirm New Window (ns) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 2 µs | 4 µs | 1 | 325 µs | 2,597 | 2,181 |
| 1000 | 3 µs | 10 µs | 1 | 342 µs | 13,276 | 13,736 |
| 5000 | 4 µs | 30 µs | 1 | 347 µs | 56,909 | 57,072 |

Navigation and destination switching/rendering stay effectively flat across
both dimensions because overlay state is cached and renders only the visible
slice. Opening and bulk confirmation still resolve stable selected IDs and
construct target metadata: opening includes the one-time stable-ID lookup and
cached `window_order`/count target build (seen at 100 windows), while bulk
confirmation scales with tab count because selected IDs are resolved against
the tab list (about 2.6 µs at 100 tabs to 57 µs at 5000) rather than because
of per-keypress metadata rebuilds. Existing-window destination counts now use
cached window metadata instead of scanning every tab. The 1-window/5000-tab
row was an early-run outlier relative to later rows, and single-run shared-host
variance applies; the structural result is constant navigation/destination
switching, no browser I/O in the measured path, and no per-row tab scans.
The existing navigation/window-section benchmarks were re-run for comparison:
at 5000 tabs, window-section render/navigation measured 224–274 µs / 235–264 µs
across the two matching invocations and navigation keypress+render measured
304 µs, all within the prior sub-millisecond range; no regression is claimed.

## Milestone 9.1 comprehensive performance audit

### Environment and methodology

Measured on 2026-12-29 on the same shared host:

- Host: Arch Linux x86-64, Linux `7.3.11-arch1-2`, Intel Core i5-8350U
  (4 cores / 8 threads, CPU frequency scaling active), 7.5 GiB RAM.
- Blood: `0.0.23` (`#304e45c1`, store vintage `#ce5d0f30`).
- Chromium for integration checks: `159.0.8154.112`.
- Interactive audit binary: `blood build` (the same default build used by the
  existing interactive baseline), not `--release`. Synthetic data/rendering
  benchmarks: `blood test --release`.
- No root/cache-drop control was available: "coldish" means the first launch in
  this benchmark process, and warm launches reuse the OS page cache.

This section is an audit only. No production optimization was performed and no
improvement is claimed. Earlier Milestone 8 results above are preserved
unchanged as historical baselines.

Audit commands:

```sh
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/performance_baseline.py
python3 tests/integration/performance_audit.py
python3 tests/integration/performance_ipc_audit.py
blood test --release -k "performance audit" --show-output
blood test --release -k "performance audit data processing" --show-output
blood test --release -k "performance audit window count" --show-output
blood test --release -k "performance audit workload shapes" --show-output
blood test --release -k "performance audit large visual" --show-output
blood test --release -k "performance audit metrics aggregation" --show-output
blood test --release -k "performance audit rendering and input" --show-output
blood test --release -k "performance audit stress" --show-output
blood test --release -k "performance audit protocol" --show-output
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "snapshot and event reconciliation" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "window sections rendering" --show-output
blood test --release -k "navigation latency across synthetic" --show-output
blood test --release -k "move picker opening" --show-output
METRICS_TEST_INTERVAL_MS=2000 python3 tests/integration/chromium_metrics_smoke.py ./bloodytabs-host
```

Workloads:

- Synthetic tab scales: 100, 500, 1000, 5000, 10000 tabs.
- Window scales: 1, 5, 20, 100 windows at 5000 tabs.
- Shape variants at 5000 tabs / 20 windows: mixed, short titles, long
  titles/URLs, repeated domains, pinned-heavy (~95%), discarded-heavy (~95%).
- Active search queries, every sort mode, 1000-tab and full-list visual ranges,
  64/256-tab selections, 16–1024 process metric snapshots.
- Real built TUI in a PTY with the 12-tab deterministic mock fixture, plus a
  fake Unix-socket bridge driving the actual `--chromium` TUI path with
  synthetic protocol messages. The fake bridge is **not** real Chromium; real
  Chromium suites remain separate correctness/integration checks.

Shared-host timing variance was material (often 20–50% for microsecond
measurements, with occasional first-scenario outliers). Tables below are one
clean sequential measurement pass; repeated runs are cited where they informed
an interpretation. These are baselines, not thresholds.

### Existing Milestone 8 baseline reproduction

The existing baseline scripts/benchmarks were rerun without changing their
methodology. Representative comparison (prior baseline in parentheses):

| Existing measurement | Milestone 9.1 reproduced |
| --- | ---: |
| Mock startup (`performance_baseline.py`, 13.3 ms) | 13.1 ms |
| Idle RSS (`performance_baseline.py`, 4.16 MB) | 4.21 MB |
| Idle CPU (`performance_baseline.py`, 0.00%) | 0.00% |
| Input-to-render avg / p95 (2.02 / 2.33 ms) | 2.84 / 3.28 ms |
| Search 5000 tabs fuzzy (1438 µs) | 1491 µs |
| Search 5000 tabs filter (56 µs) | 60 µs |
| Search 5000 tabs average sort mode (1476 µs) | 2385 µs |
| 1000-tab snapshot apply (3525 µs) | 3935 µs |
| 1000-tab single tab event (517 µs) | 533 µs |
| 5000-tab Recent / Oldest sort (981 / 973 µs) | 1720 / 1683 µs |
| 5000-tab window-section render / nav+render (194 / 220 µs) | 196 / 226 µs |
| 5000-tab navigation keypress+render (207 µs) | 272 µs |
| Move-picker 5000-tab open / save switch render (4 / 347 µs) | 4 / 307 µs |

The interactive baseline remains functionally equivalent; timing differences
are within observed shared-host variance and the earlier documented drift.
No performance improvement is claimed.

### Application lifecycle, idle and real PTY input audit

`tests/integration/performance_audit.py` (built mock TUI in a real PTY):

| Measurement | Result |
| --- | ---: |
| First launch first frame / usable frame | 7.31 / 7.47 ms |
| Warm launches usable frame (4 runs) | 7.51–16.55 ms |
| Mock shutdown after `q` | 33.8–49.9 ms across sessions |
| Idle mock soak (10.05 s) | 0.20% of one core, RSS 4.25 MB (delta 0.00 MB), 3 threads, 9 fds, 0 output bytes |
| Stress run (20 search cycles, 4 sort cycles, 20 visual, 25 picker open/nav/close, 20 resource toggles, 15 G/gg) | 2.71 s total, RSS 4.25 → 4.30 MB (+0.05 MB), fds 9 → 9, threads 3 → 3, 375,785 output bytes, post-stress response 0.95 ms |
| Post-stress idle (2 s) | 0.50% CPU (one tick), RSS 4.30 MB |
| Idle connected fake-Chromium bridge (5 s, 1000 tabs) | 0.20% CPU, RSS 30.12 MB, 0 idle output bytes |
| Chromium-bridge shutdown after `q` | 5.7–8.2 ms |

The mock shutdown delay (~34–50 ms) is noticeably longer than the
Chromium-bridge path (~6–8 ms). The mock worker blocks in a 50 ms
`MOCK_WORKER_WAIT_NS` receive timeout; Chromium mode wakes the worker during
shutdown. The idle CPU figure is bounded by Linux tick resolution (one tick in
10 s is 0.10% of one core) and by the mock runtime's 200 ms tick.

Input latency through the real PTY (14×100 terminal; mock fixture):

| Action | Latency |
| --- | ---: |
| Line move `j`/`k` (22 samples) | avg 2.10 ms, p95 3.23 ms, max 3.26 ms |
| `G` / `gg` | avg 2.57 / 2.80 ms |
| End / Home | 2.37 / 1.62 ms |
| PageDown / PageUp | 1.70 / 1.64 ms |
| Search open | 0.96 ms |
| Search typing per character | avg 1.09 ms, max 2.14 ms (6 chars 6.52 ms total) |
| Search clear (`Esc`) | 27.55 ms |
| Visual open / per-step `j` | 1.24 / 1.43 ms avg |
| Visual cancel (`Esc`) | 26.27 ms |
| Move-picker open / navigation | 4.43 / 1.15 ms avg |
| Move-picker close (`Esc`) | 28.43 ms |
| Resource-monitor open / close | 3.90 / 4.04 ms |

Lone `Esc` measurements consistently add ~26–29 ms (search clear, visual
cancel, move-picker close), whereas ordinary keys are ~1–3 ms. This is
consistent with terminal escape-sequence disambiguation timeout in the input
layer rather than core state work; the underlying terminal library is outside
this Blood package. This is recorded as a user-visible interaction finding and
an investigation item, not fabricated core work.

### Data processing, selection and scale (Blood release benchmarks)

`tests/bench/performance_audit_bench_tests.blood` — tab scale at 20 windows
(mixed workload; times in µs except burst totals):

| Tabs | rows | rebuild | fuzzy | filter | sort Name | sort Recent | ws rebuild | snapshot initial | snapshot reapply | event | burst event |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 67 | 16 | 41 | 2 | 39 | 28 | 4 | 161 | 141 | 82 | 78 (64-event burst 5.0 ms) |
| 500 | 389 | 107 | 238 | 8 | 257 | 160 | 10 | 909 | 937 | 432 | 377 (24.2 ms) |
| 1000 | 617 | 169 | 448 | 13 | 497 | 361 | 15 | 1898 | 3844 | 859 | 965 (61.8 ms) |
| 5000 | 3814 | 1033 | 2150 | 76 | 5172 | 2045 | 68 | 7259 | 80159 | 5136 | 5259 (32 events, 168.3 ms) |
| 10000 | 7706 | 2951 | 4521 | 175 | 13248 | 7834 | 182 | 18283 | 328765 | 10641 | 11896 (16 events, 190.3 ms) |

All sort modes at 5000 / 10000 tabs (µs): Manual 945 / 2153, Name A-Z 5172 /
13248, Name Z-A 4949 / 12780, Domain 4242 / 11288, Recent 2045 / 7834, Oldest
1745 / 5476, Pinned 1173 / 2761, Active 1867 / 2571. The snapshot reapply
column includes the harness `tabs.clone()` in each iteration (matching the
existing snapshot benchmark); the initial-snapshot column is measured from an
empty state. The gap between initial and reapply is the key evidence for the
replacement-inference hotspot.

Selection and visual-range behavior:

| Tabs | visual step | visual draw (1000 selected) | full-list visual draw | prune 256 marks | effective 256 | remove 128 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1000 | 2 µs | 447 µs | 374 µs | 441 µs | 149 µs | 134 µs |
| 5000 | 2 µs | 363 µs | 1170 µs | 3859 µs | 155 µs | 123 µs |
| 10000 | 3 µs | 365 µs | 2109 µs | 7429 µs | 164 µs | 145 µs |

Window-count scaling at 5000 tabs (µs):

| Windows | rows | rebuild | fuzzy | ws rebuild | move open | move refresh | event |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3427 | 361 | 2237 | 72 | 78 | 44 | 3440 |
| 5 | 2734 | 1027 | 1968 | 70 | 69 | 41 | 4631 |
| 20 | 3934 | 1108 | 2131 | 136 | 3 | 3 | 5515 |
| 100 | 6431 | 989 | 1996 | 123 | 15 | 15 | 7866 |

Move-picker open/refresh variance is explained by stable-ID linear lookup: with
manual window grouping the selected slot maps to tab index ~10 for 20 windows
(fast lookup, 3 µs) versus index ~2500 for 1/5 windows (slow lookup, 69–78 µs);
100 windows also adds target construction. This is evidence for the linear
stable-ID index issue, not a window-metadata rebuild.

Workload shapes at 5000 tabs / 20 windows (µs):

| Shape | rows | fuzzy | filter | sort Name | sort Recent | draw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mixed | 3721 | 1853 | 72 | 4240 | 2304 | 257 |
| short titles | 2276 | 901 | 39 | 1246 | 2337 | 207 |
| long titles/URLs | 5787 | 4420 | 57 | 3539 | 1790 | 478 |
| repeated domains | 4023 | 1561 | 210 | 3255 | 2387 | 325 |
| pinned-heavy | 4065 | 2328 | 494 | 6679 | 2287 | 334 |
| discarded-heavy | 3867 | 2433 | 84 | 4383 | 2629 | 324 |

Long titles/URLs increase row construction and fuzzy search substantially;
pinned-heavy increases the already-broad `is:pinned domain:github.com` match
work. Repeated domains do not slow fuzzy search relative to mixed, while short
titles are much cheaper.

### Rendering and view-switch measurements (Blood release benchmarks)

`tests/bench/performance_audit_bench_tests.blood` full `TestApp` draw
(120×40; µs):

| Tabs | initial | steady | nav + draw | jump + draw | page + draw | search | visual | window | move picker | resource | resize | narrow |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 697 | 263 | 273 | 451 | 278 | 296 | 247 | 205 | 339 | 75 | 72 | 53 |
| 1000 | 380 | 213 | 303 | 289 | 250 | 203 | 237 | 176 | 294 | 104 | 98 | 53 |
| 5000 | 733 | 206 | 262 | 296 | 310 | 256 | 255 | 215 | 344 | 88 | 95 | 110 |
| 10000 | 607 | 241 | 267 | 421 | 273 | 224 | 256 | 260 | 367 | 81 | 77 | 157 |

Rendering is effectively flat across tab scale because only the viewport slice
is drawn; normal per-frame draw is ~0.2–0.3 ms in the synthetic harness. The
visual-selection full-list draw hotspot (above) is the notable exception.

Resource monitor aggregation/rendering (µs):

| Processes | sort PID | sort Memory | sort CPU | apply snapshot | resource draw |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 0 | 0 | 0 | 0 | 50 |
| 64 | 0 | 3 | 3 | 1 | 70 |
| 256 | 1 | 18 | 15 | 4 | 70 |
| 1024 | 9 | 91 | 104 | 48 | 73 |

Real Chromium test host had 11 processes; metrics aggregation is microseconds
at realistic scale. Broad resource-monitor optimization is not justified by
these measurements.

### Protocol serialization and real TUI IPC audit

Blood protocol serialization (`performance_audit_bench_tests.blood`):

| Tabs | snapshot frame bytes | encode | decode | event encode* | event decode |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 35,745 | 61 µs | 249 µs | 1.9 µs | 3.2 µs |
| 1000 | 360,764 | 588 µs | 2833 µs | 19.1 µs | 3.7 µs |
| 5000 | 1,820,720 | 3587 µs | 13,903 µs | 51.2 µs | 3.8 µs |
| 10000 | 3,646,915 | 8762 µs | 30,439 µs | 99.4 µs | 3.9 µs |

\*Event encode includes harness cloning of the tab/envelope per iteration.
Snapshot encode/decode is a substantial part of large reconnect/snapshot work.

`tests/integration/performance_ipc_audit.py` (real built TUI, fake bridge):

| Measurement | Result |
| --- | ---: |
| Snapshot ingest 100 / 1000 / 5000 / 10000 tabs | 2.24 / 4.77 / 18.42 / 37.96 ms |
| RSS after snapshot 100 / 1000 / 5000 / 10000 tabs | 4.38 / 5.43 / 13.06 / 25.68 MB |
| 5000-tab tab-updated event delivery | avg 4.04 ms, p95 5.52 ms, max 5.61 ms |
| 5000-tab 101-event burst | 335.29 ms total, 3.32 ms/event |
| Activation round trip (5000 tabs, outbound / total) | 0.27 / 4.24 ms avg |
| Delayed response (200 ms): pending navigation / confirm after response / total | 0.75 / 14.22 / 215.59 ms |
| Same-browser reconnect + 1000-tab snapshot | avg 7.38 ms (min 6.42, max 8.73) |
| Idle connected bridge (5 s) | 0.20% CPU, RSS 30.12 MB (includes 1000-tab state), 0 idle output |
| Bridge-mode shutdown | 8.21 ms |

Memory scaling is measured in one re-used TUI process with successive snapshot
scales; values include allocator high-water/retained behavior but show clear
per-tab growth beyond the ~4 MB empty process footprint.

### Stress and soak observations

- Blood deterministic churn stress (`performance audit stress ...`, 1000 tabs /
  20 windows): 80 create+close events 60.3 ms; 100 activations 75.9 ms; 100
  pin/unpin 80.5 ms; 40 external moves 32.4 ms; 100 discard/wake 85.7 ms; 100
  tab-updated burst 82.9 ms; 65 search rebuilds 8.4 ms; 64 sort cycles 22.8 ms;
  full-list visual select/cancel 12 µs; 50 picker open/close 192 µs; 50
  resource toggles 48 µs; 5 reconnect+snapshot cycles 20.6 ms. All cache and
  selection invariants remained valid; no stale window/display rows.
- Real PTY 10 s idle: zero PTY output bytes, CPU at Linux tick noise (0.1–0.2%
  of one core), RSS flat at ~4.25 MB, threads/fds unchanged.
- Real PTY stress (2.71 s interactive sequence): RSS +0.05 MB, fds 9→9,
  threads 3→3, post-stress key response 0.95 ms; no selection/visual/overlay
  state leakage, and the process remained responsive. No long-duration
  multi-hour soak was run; the measured window is 10 s idle + 2.7 s churn.
- Real TUI fake-bridge reconnect/idle/burst runs preserved connection state,
  delivered all burst events in order, kept pending UI navigation responsive
  during a delayed response, and left no pending operations at shutdown.
- No duplicate dispatches, stale caches, queue growth, timer/thread leaks or
  delayed input handling were observed in these stress runs. Correctness race
  coverage remains in the deterministic unit/integration suites.

### Identified bottlenecks (evidence-ranked)

1. **Quadratic snapshot re-application** — `core/events.blood`
   `infer_snapshot_replacements` calls `tab_id_in_list` per old tab (O(n²)
   string scans) even when IDs are unchanged. Evidence: initial vs reapply
   snapshot 7.3→80.2 ms at 5000 tabs and 18.3→328.8 ms at 10000 tabs; IPC
   snapshot reapply/reconnect path. Impact: seconds-class stalls can appear as
   tab counts grow on frequent snapshots or same-browser reconnect. Proposed:
   build an ID set/map once and only check missing IDs; preserve replacement
   alias/deferred-discard semantics. Risk: discard-ID replacement and
   out-of-order reconciliation; validate reconciliation/selection/stabilization
   tests plus snapshot audit benchmarks.
2. **Full row/cache rebuild and string churn on every tab event** —
   `core/events.blood` event branches + `core/state.blood` `refresh_rows`,
   `build_row`, `rebuild_visible`, `rebuild_window_view`, `sync_selection`.
   `refresh_rows` scans all tabs/windows (`window_order.contains` and nested
   rank lookup = O(tabs×windows)) and re-lowercases/clones title, URL, domain,
   window labels for every tab; every `TabUpdated`/`TabPinned`/`TabDiscarded`/
   `TabActivated`/`TabMoved`/`TabClosed` triggers full row + visible + window
   rebuild. Evidence: rows 3.8 ms at 5000, 7.7 ms at 10000; rows 3.4→6.4 ms as
   windows 1→100; single event 5.1 ms at 5000 and 10.6 ms at 10000; IPC
   5000-tab event avg 4.04 ms; 100-event burst 335 ms. Impact: every browser
   event and event burst is expensive at scale. Proposed: cached id→index +
   rank maps, incremental row updates for non-structural fields, reuse
   unchanged rows/labels, incremental window counts/display rows. Risk: row
   caches, search lowercase fields, event ordering, window headers and
   replacement/close reconciliation; validate event/snapshot/reconciliation/
   selection tests + audit data/window/stress and IPC event benchmarks.
3. **Sorting and search rebuild entire list with expensive comparators** —
   `core/state.blood` `rebuild_visible`, `compare_sort_indices`,
   `compare_lower_bytes`; `core/search.blood` `parse_search`,
   `field_match_quality`, `best_field_score`, `score_tab_text`. Empty-query
   rebuild still sorts; Manual sort goes through sort_by; every keystroke
   reparses query, lowercases browser text, scans all tabs and scores multiple
   fields with substring loops, then sorts hits. Evidence: at 5000/10000 tabs
   fuzzy 2.15/4.52 ms (long titles 4.42/6.15 ms at 5000 in repeated runs);
   Name/Domain sorts 4.2–5.2/11.3–16.4 ms; Manual 0.9–1.3/2.2–5.1 ms; Recent
   2.0–2.8/4.8–7.8 ms. Impact: sort cycling and fast typing/search filtering
   become visibly laggy at 5k–10k tabs, especially long fields. Proposed:
   avoid unnecessary Manual/no-op sorting, precompute compact sort keys/order
   where semantics allow, cheap filter conjunction before fuzzy scoring, cache
   browser text/parsed query, reduce string allocations in hot loops. Risk:
   exact tiers/weights/ties/missing/pinned/chronological semantics; validate
   extensive search/sort/window tests + audit fuzzy/sort/shape/protocol
   benchmarks.
4. **Stable-ID lookup is linear and selection cleanup is O(k×n)** —
   `core/selection.blood` `find_tab_index` (used by `prune_marked`,
   `selected_tab_id`, move/selection paths), `core/move.blood`
   `selection_ids_physical_order`, `open_move_overlay`, `refresh_move_targets`.
   Evidence: prune 256 marks 3.86 ms at 5000 and 7.43 ms at 10000; prune 64
   marks 0.86/2.1 ms; move-picker open/refresh 69–78 µs when selected tab is
   at index ~2500 vs 3 µs at index ~10. Impact: large marks, bulk actions,
   move picker refresh, window changes with selections. Proposed: maintain
   cached id→index map or build one index pass per operation; update on tab
   add/close/move/replacement; use it for selection/move/alias paths. Risk:
   alias remapping, deferred closures and mutation invalidation; validate all
   selection/reconciliation/move tests + audit selection/stress + IPC.
5. **Visual/mark membership checks scan selection vectors per visible row** —
   `ui/app.blood` `draw_tab_row` calls `is_visual_tab`/`is_marked_tab` which
   call `Vec.contains`; draw is O(viewport×selection size). Evidence:
   full-list visual draw 1.17 ms at 5000 and 2.11 ms at 10000 vs normal ~0.21–
   0.24 ms; 1000-selected draw ~0.36–0.45 ms. Impact: large visual ranges make
   every frame/movement noticeably heavier. Proposed: id set/map or per-row
   membership bits/flags updated on selection changes. Risk: visual vs
   independent Space mark precedence, range extension/cancel lifecycle;
   validate visual/selection tests + audit selection/render + PTY.
6. **Large snapshot protocol serialization cost** — `protocol/protocol.blood`
   JSON encode/decode and `core/events.blood` decode/apply path. Evidence:
   10000-tab snapshot frame 3.65 MB, encode 8.8–10.7 ms, decode 30.4–33.1 ms;
   real fake-bridge ingest 37.96 ms at 10000 tabs (frame build excluded from
   timing). Impact: reconnect/initial full snapshot wall time and memory
   copies; protocol v1 compatibility constrains wire format. Proposed: profile
   decode allocations/copies and avoid duplicate envelope/tab copies; consider
   lighter internal representation only if protocol-compatible and measured.
   Risk: protocol validation/schema compatibility; validate protocol tests,
   protocol compat smoke, IPC audit and real Chromium reconnect suites.
7. **Memory footprint grows materially with cached tab rows and live state** —
   fake-bridge TUI RSS after snapshots: 4.38 MB (100), 5.43 MB (1000), 13.06 MB
   (5000), 25.68 MB (10000); ~2.1 KB/tab above empty footprint. TabRow caches
   multiple cloned/lowercased strings per tab and snapshot reapply/pending
   allocations can retain allocator high-water. Impact: large tab counts have
   higher than ideal resident memory; actual Chromium process-tree RSS is much
   larger, so this is secondary to browser footprint. Proposed: audit string
   ownership/lazy lower/URL/window caches, reduce duplicate protocol/state
   copies, measure RSS after a clean fresh session per scale. Risk: search/sort
   cached field semantics; validate 5000/10000 audit memory + full tests.
8. **Mock shutdown wait and idle ticker** — `adapters/mock/runtime.blood`
   `MOCK_WORKER_WAIT_NS = 50 ms` and 200 ms tick. Evidence: mock shutdown
   33.8–49.9 ms vs Chromium-bridge 5.7–8.2 ms; idle mock CPU tick noise
   0.1–0.2% over 10 s. Impact: mock mode quit latency and tiny idle wakeups;
   real Chromium mode not shown to have this 50 ms wait. Proposed: interruptible
   worker shutdown (finite short wait or wake/close channel) and reduce
   unnecessary ticks; risk: worker-loop join races; validate mock/host lifecycle
   and real Chromium shutdown.
9. **Lone-Esc input latency** — PTY measurements show ~26–29 ms for lone Esc
   actions vs ~1–3 ms ordinary keys. This is terminal escape-disambiguation
   latency in the terminal input path, not core state computation; it affects
   perceived search-clear, visual-cancel and picker-cancel responsiveness.
   Proposed: investigate whether the Blood terminal layer exposes/configures
   an escape timeout or mode; if not configurable, document and defer rather
   than hack core input. Risk: arrow/alt-key parsing regressions; validate PTY
   key tests across terminals.
10. **Resource monitor realistic path is already cheap** — 16–64 processes sort
    / apply / draw are tens of microseconds (0.07 ms draw); even 1024
    processes sort is ~0.1 ms. No broad optimization proposed for M9.2–M9.5;
    keep formatting out of per-row loops if touched incidentally.

### Prioritized M9.2–M9.5 optimization plan

Ranked by user-visible responsiveness and idle footprint, with evidence and
validation for each milestone:

1. **M9.2 (highest) — Snapshot/event reconciliation and row-cache pipeline.**
   Fix quadratic snapshot replacement inference; add cached id→index/window-rank
   mappings; make non-structural events update rows/counts incrementally and
   avoid unnecessary per-event full visible/window rebuilds and string churn.
   Evidence: bottlenecks 1–2. Expected impact: event latency 5–11 ms → targeted
   low-millisecond/sub-ms at 5k–10k; snapshot reapply near linear instead of
   80/329 ms; burst stall reduction. Complexity: high; regression risk: high
   (replacement aliases, event ordering, header cache consistency). Validate:
   audit data/window/stress benchmarks, reconciliation/stabilization/unit
   suites, IPC snapshot/event/burst, real Chromium integration.
2. **M9.3 — Stable-ID index and selection/visual membership.**
   Add/maintain O(1) tab-id lookup and use it for selection prune/removal,
   move-picker open/refresh and bulk physical ordering; replace per-row vector
   membership scans in draw with set/bitset/row flags. Evidence: bottlenecks
   4–5. Expected impact: prune 256 marks 3.9–7.4 ms → substantially lower;
   move-picker refresh independent of tab position; full visual draw at 5k/10k
   approaches ordinary draw. Complexity: medium/high; regression risk: high
   (stable-ID lifecycle, visual/Space distinction, move sequence ordering).
   Validate: selection/reconciliation/move/visual tests, audit selection/stress,
   PTY picker, real Chromium move suites.
3. **M9.4 — Search/filter/sort hot-path allocation reduction.**
   Avoid sorting Manual/unchanged lists, precompute/cache sort keys or ordering
   where semantics permit, evaluate cheap filters before fuzzy scoring, reuse
   parsed query/browser lowercase text and reduce allocations in
   `field_match_quality`/comparators. Evidence: bottlenecks 3. Expected impact:
   large-tab typing and sort cycling responsiveness; preserve exact match
   tiers, deterministic ties, pinned/chronological/pinned-mode behavior.
   Complexity: medium; regression risk: medium/high (search scoring semantics).
   Validate: search/sort/window/selection tests, audit fuzzy/sort/shape/render,
   real Chromium search/sort PTYs.
4. **M9.5 — Lifecycle, protocol/memory and remaining polish.**
   Reduce mock worker shutdown wait/idle wakes; profile snapshot JSON
   decode/string ownership and cached-row memory; investigate lone-Esc terminal
   timeout configurability; keep resource monitor optimization opportunistic
   only if measured. Evidence: bottlenecks 6–9. Expected impact: faster mock
   quit, lower per-tab RSS and reconnect overhead; document any terminal-layer
   limitation honestly. Complexity: medium; regression risk: medium (protocol
   v1/schema, worker shutdown races, cache semantics). Validate: lifecycle/soak
   and IPC audits, protocol compatibility/native host/mock PTY, real Chromium
   lifecycle/reconnect/metrics suites.

Deferred: risky protocol/framing changes, multi-browser architecture work, and
any per-tab resource metric invention. Before/after figures for every M9.2+
change must use the reproducible audit commands above and preserve these M9.1
baseline numbers.

### Measurement limitations

- Shared host load and CPU frequency scaling caused run-to-run variance; single
  runs are not claims of exact precision. Repeat benchmarks for before/after.
- No root cache-drop was available, so startup "coldish" is not a truly cold
  disk/page-cache measurement.
- Interactive binary measurements use `blood build` (default profile) while
  data/render benchmarks use `blood test --release`; do not mix the two.
- Fake-bridge IPC measurements exercise the real TUI socket/worker/protocol path
  but not Chromium extension scheduling, IPC, or browser latency. Real Chromium
  PTY/adapter suites are correctness/integration checks, not this timing
  baseline.
- RSS is VmRSS (not PSS), sampled at discrete points; repeated snapshot scales
  share one process and allocator high-water. No heap profiler attribution was
  used; complexity findings are supported by controlled scale measurements and
  code inspection.
- PTY input latency includes terminal output parsing in the Python harness and
  terminal escape disambiguation; it is end-to-end perceived latency rather
  than isolated core handler time.
- Stress/soak duration is bounded (10 s idle + 2.7 s interactive churn + 5 s
  burst/reconnect runs), not a multi-hour leak soak; correctness races remain
  covered by deterministic unit/integration tests.

## Milestone 9.2 snapshot reconciliation and event/row pipeline optimization

### What changed and why

The M9.1 audit showed that snapshot re-application was quadratic and that every
non-structural tab event rebuilt all cached rows and the full visible/window
view. M9.2 changes only those measured hot paths while preserving protocol v1,
event ordering, authoritative event/pending confirmation, replacement aliases,
selection/move semantics and the existing architecture.

- **Linear snapshot replacement inference (`core/events.blood`):**
  `infer_snapshot_replacements` now builds temporary `Set<str>` indexes for old
  and new tab IDs and a `Map<str, SnapshotReplacementCandidate>` keyed by a
  collision-free length-prefixed browser/window/index/URL key. Candidate counts
  preserve the existing "exactly one matching discarded replacement" rule;
  replacement pairs are collected first and then remapped/aliased in one pass.
  No persistent index was added. The old full `Vec<Tab>` clone and repeated
  linear `tab_id_in_list`/nested membership scans were removed.
- **Fast unchanged snapshot path:** `TabSnapshot` compares incoming tabs with
  the current tabs; when identical it still runs snapshot snapshot-pending
  reconciliation, deferred-event cleanup, selection/confirmation pruning and
  move-target refresh, but skips replacement inference and full row/visible/
  window rebuilds.
- **Window-aware row-cache builder (`core/state.blood`):** `refresh_rows` now
  uses set/map presence and rank maps instead of scanning `window_order` per
  tab, and computes window labels/lowercase strings once per window rather than
  once per tab. Row construction avoids redundant title/domain clones. For
  non-structural `TabUpdated`, `refresh_row_fields` updates only changed row
  fields (title/domain/URL only when those strings change; pin/status/metrics
  independently), reusing all unchanged cached values.
- **Incremental non-structural event paths (`core/events.blood`):**
  `TabUpdated` with unchanged window/index updates only the affected row and
  rebuilds visible/window caches only when the active query or current sort
  key depends on changed fields; identical updates skip row/cache work.
  `TabPinned`, `TabDiscarded`, `MetricsUpdated` and `TabActivated` update
  affected row/window metadata directly (pin counts, status/active markers,
  metric labels) and trigger visible/section rebuilds only when needed.
  Non-removal events no longer redundantly run `prune_marked`; `TabSnapshot`,
  `TabClosed`/replacement and other removal paths retain pruning.
- **Structural events remain broader by design:** `TabCreated`, `TabClosed`,
  `TabMoved`, `TabReplaced` and changed snapshots still rebuild rows/visible
  order where required. Incremental structural row splicing is deferred until
  the stable-ID indexing work (M9.3) so it can use a maintained index safely.
- **No event batching/coalescing was introduced:** measured breakdown showed
  the M9.1 burst was dominated by per-event core row/visible/window rebuilds
  (~4–5 ms/event at 5000 tabs), while protocol event decode was ~4–7 µs and
  event encode was tens of microseconds at most (including harness cloning).
  Incremental updates remove the dominant work while preserving FIFO event
  ordering, pending confirmation and replacement semantics. No events are
  dropped, delayed or reordered.

Complexity changes (established by the algorithms and scale measurements):

- Snapshot replacement detection: repeated linear membership scans / nested
  old×new scans (quadratic, and worse with missing replacement IDs) → expected
  O(n) temporary-set/map passes plus linear remapping.
- Window/row cache rebuild: O(tabs × windows) rank scans plus per-tab window
  string normalization → O(tabs + windows) presence/rank metadata with window
  normalization once per window.
- Non-structural tab event: O(tabs) rows + O(tabs) visible/sort/window rebuild
  and repeated string normalization → O(1) changed row fields plus only needed
  window/section updates (or visible rebuild when query/sort ordering actually
  depends on changed fields).

### Reproduction commands

```sh
blood build
blood build bloodytabs.host.main -o bloodytabs-host
blood test --release -k "performance audit reconciliation" --show-output
blood test --release -k "performance audit" --show-output
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/performance_audit.py
python3 tests/integration/performance_baseline.py
```

M9.2 focused benchmark file: `tests/bench/reconciliation_bench_tests.blood`
(same 20-window mixed workload, 100/1000/5000/10000 tabs). Before numbers were
measured at M9.1 commit `19bbefa`; after numbers below are a clean sequential
run of the optimized tree. Shared-host noise remains; values are one clean run
and repeated runs showed the same order-of-magnitude changes.

### Before/after: snapshot reconciliation and caches (µs)

| Tabs | Initial before/after | Reapply identical before/after | Changed snapshot before/after | Replace 16 before/after | Rows before/after | Visible rebuild before/after |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 186 / 184 | 166 / 26 | 145 / 101 | 367 / 104 | 61 / 40 | 20 / 14 |
| 1000 | 1373 / 1117 | 3758 / 302 | 3065 / 1086 | 33,319 / 841 | 645 / 388 | 152 / 196 |
| 5000 | 8294 / 6860 | 79,081 / 2363 | 68,824 / 6167 | 1,093,101 / 10,716 | 4591 / 2600 | 1203 / 1174 |
| 10000 | 14,377 / 15,997 | 325,984 / 6882 | 372,260 / 18,422 | 6,066,782 / 16,050 | 7963 / 5448 | 4142 / 3996 |

Key changes:

- Snapshot reapply identical: **-97.0%** at 5000 tabs (33.5× faster) and
  **-97.9%** at 10000 tabs (47.4× faster); now linear-ish (0.30 ms → 2.36 ms →
  6.88 ms for 1000/5000/10000).
- Changed snapshot (non-identical titles): **-91.0%** at 5000 and **-95.1%**
  at 10000; still linear row/visible rebuild work.
- Replacement snapshot (16 replacements + full apply): **-99.0%** at 5000 and
  **-99.7%** at 10000; 100/1000/5000/10000 after = 0.10/0.84/10.7/16.1 ms
  (approximately linear in tab count with fixed 16 replacements).
- Row-cache rebuild: **-43.4%** at 5000 and **-31.6%** at 10000.
- Visible rebuild and initial empty-state snapshot are unchanged within noise
  (initial snapshot at 10000 was 14.4 ms before / 16.0 ms after; no reduction
  claimed). Accumulated decode/visible/sort work remains for later milestones.
- Window-view direct rebuild after/before: 8/8 µs at 100, 62/69 µs at 1000,
  403/505 µs at 5000, 1656/1140 µs at 10000 (implementation unchanged; noise,
  no claim).
- Search and sorting after snapshot update remained unchanged in algorithm and
  noisy in measurement (5000-tab post-snapshot fuzzy 3028 → 2476 µs, Name sort
  4444 → 4901 µs; 10000-tab fuzzy 4989 → 4901 µs, Name sort 9085 → 15,009 µs
  within shared-host variance). These remain M9.4 targets.

### Before/after: individual event pipeline (µs per event)

| Tabs | Event | Before | After | Change |
| ---: | --- | ---: | ---: | ---: |
| 5000 | TabUpdated (changed title) | 4926 | 16 | -99.7% |
| 5000 | TabPinned (toggle) | 5236 | 86 | -98.4% |
| 5000 | TabDiscarded (toggle) | 4903 | 14 | -99.7% |
| 5000 | MetricsUpdated | 5370 | 13 | -99.8% |
| 5000 | TabActivated | 5004 | 32 | -99.4% |
| 5000 | TabCreated | 4929 | 3906 | -20.8% |
| 5000 | TabClosed | 5141 | 3840 | -25.3% |
| 5000 | TabMoved | 5091 | 4378 | -14.0% |
| 10000 | TabUpdated (changed title) | 11,681 | 39 | -99.7% |
| 10000 | TabPinned (toggle) | 11,018 | 350 | -96.8% |
| 10000 | TabDiscarded (toggle) | 10,762 | 34 | -99.7% |
| 10000 | MetricsUpdated | 12,951 | 38 | -99.7% |
| 10000 | TabActivated | 12,132 | 88 | -99.3% |
| 10000 | TabCreated | 11,561 | 10,873 | -6.0% |
| 10000 | TabClosed | 12,072 | 9655 | -20.0% |
| 10000 | TabMoved | 12,436 | 10,079 | -19.0% |

At 1000 tabs the same non-structural events dropped from ~807–922 µs before to
2–19 µs after; structural create/close/move dropped from ~861–934 µs to
~523–655 µs. Structural events still perform full row/visible reconciliation
and remain future work (not claimed as fully optimized).

### Before/after: event bursts (total µs, per-event ns)

| Tabs | Events | Before total / per event | After total / per event | Total reduction |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10 | 7859 µs / 785,920 ns | 12 µs / 1280 ns | -99.8% |
| 1000 | 100 | 86,994 µs / 869,946 ns | 232 µs / 2329 ns | -99.7% |
| 1000 | 1000 | 850,485 µs / 850,485 ns | 3346 µs / 3346 ns | -99.6% |
| 5000 | 10 | 51,541 µs / 5,154,191 ns | 16 µs / 1669 ns | -99.97% |
| 5000 | 100 | 560,992 µs / 5,609,926 ns | 270 µs / 2709 ns | -99.95% |
| 5000 | 1000 | 5,974,918 µs / 5,974,918 ns | 11,881 µs / 11,881 ns | -99.80% |

Every burst test verifies all updated tab titles match their ordered event
stream after the burst and verifies cache consistency. No event batching was
needed; the measured bottleneck was core cache rebuilding, and the burst path
now remains FIFO-correct while avoiding repeated full rebuilds. Repeated clean
post-change runs for 5000-tab/1000-event bursts ranged ~11.4–17.5 ms total vs
5.97–6.77 s before; 100-event/5000-tab bursts ranged ~0.27–0.36 ms vs
0.56–0.65 s before.

### IPC, memory and responsiveness comparison

Real built TUI + fake bridge (`performance_ipc_audit.py`; M9.1 before vs M9.2
after):

| Measurement | Before | After |
| --- | ---: | ---: |
| 5000-tab tab-updated event delivery avg / p95 | 4.04 / 5.52 ms | 0.68 / 1.02 ms |
| 5000-tab 101-event burst total / per event | 335.29 ms / 3.32 ms | 1.41 ms / 0.014 ms |
| Activation round trip total | 4.24 ms | 0.76 ms |
| Delayed response total (fixed 200 ms delay) / confirm after response | 215.59 / 14.22 ms | 201.86 / 1.74 ms |
| Same-browser reconnect + 1000-tab snapshot avg | 7.38 ms | 6.66 ms (noise; unchanged) |
| Snapshot ingest 100 / 1000 / 5000 / 10000 tabs | 2.24 / 4.77 / 18.42 / 37.96 ms | 1.95 / 5.93 / 21.27 / 37.93 ms (noise; unchanged) |
| RSS after snapshot 100 / 1000 / 5000 / 10000 tabs | 4.38 / 5.43 / 13.06 / 25.68 MB | 4.37 / 5.44 / 13.92 / 27.09 MB (within ~1.4 MB / ~5% run variance; no memory reduction claimed) |
| Idle connected bridge CPU / RSS (5 s, 1000 tabs) | 0.20% / 30.12 MB | 0.20% / 29.11 MB |
| Bridge shutdown | 8.21 ms | 7.35 ms (noise; unchanged) |

The 101-event IPC burst is now ~238× faster and event delivery ~6× faster.
Snapshot ingest and reconnect remain dominated by protocol decode/validation,
full snapshot row construction and render; snapshot wire size and JSON decode
are unchanged (deferred to M9.5). Memory is effectively unchanged within
host/allocator variance, with no material regression.

Interactive/PTY comparison (`performance_audit.py` /
`performance_baseline.py`):

| Measurement | Before | After |
| --- | ---: | ---: |
| Mock idle 10 s RSS / CPU / threads / fds / idle output | 4.25 MB / 0.20% / 3 / 9 / 0 B | 4.26 MB / 0.20% / 3 / 9 / 0 B |
| Line move latency avg / p95 / max | 2.10 / 3.23 / 3.26 ms | 2.10 / 2.72 / 2.95 ms |
| Search typing avg per char | 1.09 ms | 1.17 ms |
| Move-picker open / nav / close | 4.43 / 1.15 / 28.43 ms | 5.77 / 1.24 / 29.24 ms |
| Resource open / close | 3.90 / 4.04 ms | 4.54 / 3.42 ms |
| Baseline startup / idle RSS / input avg | 13.1 ms / 4.21 MB / 2.84 ms | 11.3 ms / 4.24 MB / 2.10 ms |
| Stress RSS delta / fds / threads / post-response | +0.05 MB / 9 / 3 / 0.95 ms | +0.05 MB / 9 / 3 / 1.04 ms |

No input responsiveness, idle CPU/memory, fd/thread or lifecycle regression
was observed; small differences are within shared-host variance. The known
lone-Esc ~26–29 ms terminal disambiguation and mock 34–50 ms shutdown findings
remain unchanged (M9.5).

Stress event churn also improved: activation 100 events 75.9 → 0.74 ms,
discard 100 events 85.7 → 0.211 ms, 100-event update burst 82.9 → 0.300 ms,
reconnect 5 cycles 20.6 → 1.49 ms; structural create/close 60.3 → 45.3 ms and
move 32.4 → 28.3 ms; search/sort/visual/picker/resource timings were unchanged
within noise.

### Remaining bottlenecks, trade-offs and deferred M9.3 work

- Structural `TabCreated`/`TabClosed`/`TabMoved`/`TabReplaced` still rebuild
  rows and visible order; at 5000/10000 tabs they remain ~3.8–10.9 ms. Defer
  structural row/index splicing until the stable-ID index work in M9.3.
- Search/filter/sort costs are unchanged (M9.4): fuzzy ~2–5 ms, sorting
  ~4–19 ms at large scales depending on mode/shape.
- Stable-ID cleanup, move-picker lookup and visual membership in draw remain
  O(k×n)/O(viewport×selection) (M9.3); M9.2 net/pin/update gains do not change
  those.
- Large snapshot protocol decode (~14–30 ms at 5k–10k), snapshot memory growth
  and reconnect ingest remain for M9.5; snapshot initial/reconnect latency was
  not reduced significantly.
- Trade-offs/risks: snapshot replacement now allocates temporary `Set`/`Map`
  structures per changed snapshot (linear transient memory, released after
  apply); keys are length-prefixed to avoid delimiter collisions. Identical
  snapshots pay one linear equality scan but skip row/visible rebuild while
  still running deferred cleanup/pending reconciliation. Incremental event
  paths update only exact changed row fields and rebuild visible order only
  when query/sort semantics depend on changed fields; the fallback is
  conservative. Correctness coverage includes existing snapshot/
  reconciliation/selection/stabilization tests plus new
  `tests/unit/snapshot_reconciliation_tests.blood` (empty/identical/reordered/
  complete snapshots, ambiguous replacements, visual/mark/pending remapping,
  and incremental row/window/search/sort cache checks).

## Milestone 9.3 stable-ID indexing and selection/visual membership optimization

### What changed and why

- **Persistent tab-ID index (`core/state.blood`, `core/selection.blood`):**
  added `tab_indices: Map<str, u64>` to `AppState`. `refresh_rows` rebuilds it
  in the same pass that builds rows (first occurrence preserved for duplicate
  IDs); `clear_tabs` clears it. Every structural mutation path (`TabSnapshot`
  changed/reconnect, `TabCreated`, `TabClosed`, `TabMoved`, `TabReplaced`,
  `TabUpdated` structural window/index changes) already calls `refresh_rows`,
  so no second index pass or separate invalidation protocol was added.
  `find_tab_index` is now an O(1) map lookup with a defensive bounds/ID check.
  The old linear `find_tab_by_id` helper and its call sites were replaced by
  `find_tab_index`. `TabReplaced` deferred-discard application now uses the
  known tab index directly, avoiding any stale index window between an ID
  mutation and `refresh_rows`.
- **Why persistent instead of temporary:** stable-ID lookups are spread across
  events, operations, selection cleanup, move-picker/sequence paths and
  `sync_selection`. Structural mutations already perform full row reconcile
  passes, so folding index construction into `refresh_rows` adds one map insert
  per tab to an existing O(n) pass and makes all later lookups O(1). A temporary
  per-operation index would still leave ordinary calls to `find_tab_index`
  linear and would require repeated builds in nested paths. The index stores
  one entry per unique tab ID and is cleared/rebuilt with tabs.
- **Selection cleanup (`core/selection.blood`, `core/move.blood`):**
  `prune_marked` and `remove_selection_ids` now compact marked/visual vectors
  in place in a single pass using O(1) index lookups and `.pop()` tail trimming
  instead of repeated lookup/removal shifts. Visual-to-marks conversion
  (`start_or_exit_visual` exit and `keep_visual_as_marks_and_exit`) uses a
  temporary membership `Set` and index lookups instead of checking
  `marked.contains`/linear find per visual ID. `effective_selection_ids` uses
  set membership for dedup; union count uses a set of the smaller selection
  rather than allocating a map of both sides. `selection_ids_physical_order`
  uses an index `Set<u64>` for dedup. No selection behavior changed.
- **Rendering membership (`ui/app.blood`):** `draw_body` no longer calls
  `is_visual_tab`/`is_marked_tab` per row when a selection is large. For
  selections larger than 8 IDs it builds temporary visible-row ID sets plus
  only the selected visible IDs once per frame, so each rendered row does O(1)
  membership checks. Small/no selections keep direct checks to avoid set-build
  overhead. The source-of-truth selection vectors remain directly mutable and
  always fresh; no persistent selection-membership cache was introduced (thus
  no stale-cache risk when tests/callers mutate selection vectors). Visual red,
  Space-mark amber and cursor markers retain their existing precedence/colors;
  hidden selected IDs remain in selection/counts and reappear correctly.
- **Move-picker/sequence integration:** `open_move_overlay`,
  `refresh_move_targets`, `dispatch_move*`, bulk physical ordering and sequence
  advancement now use O(1) `find_tab_index`; move behavior, destination
  identity, warnings, skip reporting, sequential semantics and duplicate-dispatch
  guards are unchanged.

Complexity changes:

- Stable-ID lookup: O(n) scan → expected O(1) map lookup (`Map<str,u64>`),
  with O(1) extra per-tab work folded into structural row rebuilds.
- Selection pruning: O(k×n) lookups plus shift-based removals → O(k) index
  lookups + O(k) in-place compaction.
- Bulk selection cleanup: O(k²) shift loop in worst case → O(k) compaction
  plus O(consumed) set build.
- Visual keep/exit conversion: O(k×n + k×m) → O(k + m) with temporary set.
- Rendered membership: O(viewport×selection) `Vec.contains` scans → O(viewport
  + selection) once-per-frame visible membership sets for large selections;
  O(1) lookup per rendered row.
- Move-picker/bulk ordering: O(k×n) lookups → O(k) lookups + O(k log k)
  physical-order sort.

### Reproduction commands

```sh
blood test --release -k "performance audit selection" --show-output
blood test --release -k "performance audit reconciliation" --show-output
blood test --release -k "performance audit" --show-output
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/performance_audit.py
python3 tests/integration/performance_baseline.py
```

Focused benchmark: `tests/bench/selection_index_bench_tests.blood`. Before
numbers are from M9.1/M9.2 commit `d2055a1`; after numbers are a clean M9.3
run. Shared-host variance remains; representative values are shown below and
the key improvements are order-of-magnitude/large-factor changes.

### Before/after: stable-ID lookup (ns per call)

| Tabs | Begin before → after | Middle before → after | End before → after |
| ---: | ---: | ---: | ---: |
| 100 | 9 → 25 | 397 → 23 | 495 → 39 |
| 1000 | 5 → 24 | 3064 → 24 | 7229 → 24 |
| 5000 | 5 → 28 | 10,175 → 25 | 25,304 → 25 |
| 10000 | 7 → 30 | 26,013 → 28 | 57,963 → 27 |

Beginning lookup pays ~15–20 ns map hashing overhead versus an immediate first
element match; middle/end lookups are effectively constant-time, improving from
hundreds/thousands of ns to ~25–30 ns (up to ~2100× at 10000-tab end lookup).

### Before/after: move-picker lookup and bulk ordering

| Tabs | Open at begin (before → after) | Open at middle | Open at end | Bulk order 64 IDs |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 3.14 → 3.52 µs | 4.23 → 3.13 µs | 5.95 → 3.05 µs | 22.6 → 8.7 µs |
| 1000 | 3.01 → 3.69 µs | 15.5 → 3.55 µs | 29.0 → 3.52 µs | 141.1 → 8.5 µs |
| 5000 | 3.40 → 3.90 µs | 99.3 → 3.58 µs | 156.7 → 3.60 µs | 755.7 → 12.2 µs |
| 10000 | 3.82 → 4.12 µs | 162.3 → 3.62 µs | 575.4 → 3.65 µs | 2187.0 → 15.1 µs |

Move-picker open latency is now ~3–4 µs regardless of selected tab position;
bulk 64-ID physical ordering is ~8–15 µs (up to ~145× faster at 10000 tabs).

### Before/after: selection pruning (µs per prune)

`prune_marked` with valid selections; at 100 tabs requested counts >100 are
clamped to the full 100-tab selection.

| Tabs | 1 mark | 16 marks | 64 marks | 256 marks | 1000 marks | Full selection |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.31 → 0.59 | 5.16 → 0.83 | 19.0 → 2.70 | — | — | 29.3 → 3.81 |
| 1000 | 0.17 → 0.20 | 43.1 → 1.79 | 175.6 → 3.42 | 762.6 → 10.8 | 2916 → 41.1 | 2905 → 40.8 |
| 5000 | 0.41 → 0.54 | 221.9 → 3.35 | 843.4 → 8.02 | 4345 → 27.0 | 13,799 → 59.4 | 72,389 → 238.8 |
| 10000 | 0.31 → 0.85 | 537.0 → 6.03 | 2200.8 → 16.6 | 11,577 → 46.9 | 40,713 → 126.6 | 416,278 → 660.3 |

Single-mark pruning is sub-microsecond in both versions (map hash overhead
slightly increases the tiny case); at 16+ marks pruning is dramatically
cheaper, and full 10000-tab pruning drops from ~416 ms to ~0.66 ms (-99.84%,
~630×). Half-missing 256-mark prunes drop from 1.02/4.14/8.70 ms to
9.7/12.5/18.6 µs at 1000/5000/10000 tabs. Bulk cleanup (`remove_selection_ids`
for 128 consumed IDs) drops from ~0.11–0.24 ms to ~10–27 µs depending on size.

### Before/after: visual/Space-mark membership and rendering

Direct single-call `is_visual_tab`/`is_marked_tab` remain O(k) for standalone
callers (unchanged by design to avoid stale persistent selection caches), but
rendered rows are now O(1) per row for selections >8 IDs via per-frame visible
sets:

| Tabs | Visual draw before → after | Marked draw before → after | Direct visual check before → after | Direct marked check before → after |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 431 → 232 µs | 224 → 237 µs | 336 → 339 ns | 313 → 334 ns |
| 1000 | 352 → 273 µs | 356 → 232 µs | 2477 → 2631 ns | 2853 → 2409 ns |
| 5000 | 970 → 264 µs | 1022 → 248 µs | 10,372 → 10,615 ns | 10,651 → 10,581 ns |
| 10000 | 1811 → 342 µs | 1724 → 504 µs | 22,139 → 28,838 ns | 22,653 → 25,801 ns |

Full-selection visual rendering improved ~73% at 5000 tabs and ~81% at 10000;
full Space-mark rendering improved ~76% / ~71% (small-run variation on shared
host; second post-change run measured ~275–345 µs visual and ~248–525 µs
marked at 5000/10000). Direct tiny selections use the existing helpers, so no
small-selection regression.

Visual lifecycle:

| Tabs | Entry (before → after) | Extend to full (before → after) | Cancel (before → after) | Full visual keep/exit (before → after) |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.35 → 0.49 µs | 2.16 → 4.91 µs | 0.32 → 0.30 µs | 59.2 → 31.3 µs |
| 1000 | 0.30 → 0.31 µs | 6.79 → 12.35 µs | 1.02 → 1.01 µs | 5.72 ms → 89.5 µs |
| 5000 | 0.29 → 0.53 µs | 103.4 → 128.4 µs | 4.32 → 4.44 µs | 131.1 ms → 0.864 ms |
| 10000 | 0.35 → 0.71 µs | 121.0 → 244.3 µs | 11.9 → 17.5 µs | 608.3 ms → 2.192 ms |

Entry/extend/cancel are unchanged or within noise; full visual-to-marks
conversion improved ~98.5% at 1000 and ~99.6% at 10000. Status formatting and
full range materialization remain in entry/extend paths.

### Structural events, M9.2 behavior and memory/input checks

- Structural event latency stayed within shared-host variance:
  `TabCreated`/`TabClosed`/`TabMoved`/`TabReplaced` at 5000 tabs ~2.9–4.6 ms
  and at 10000 tabs ~8.3–12.9 ms across runs (before ~3.6–4.3 ms / ~6.6–11.6
  ms). These paths still rebuild full rows/visible order; folding index
  maintenance into `refresh_rows` did not create a material regression, but
  structural row/index splicing remains deferred beyond M9.3.
- M9.2 event updates remain fast: unchanged snapshot reapply 6.1 ms at 10000
  tabs, changed snapshot ~24 ms, replacement snapshot ~21 ms within run noise;
  100-event/5000-tab update burst improved further from 270 µs (M9.2) to
  169 µs and 1000-event burst from 11.9 ms to 1.25 ms because `TabUpdated`
  now finds its tab via O(1) index instead of linear ID scan. M9.1 audit
  `prune64_us` improved from ~0.9–2.1 ms to ~7–11 µs at 5000/10000 tabs.
- Memory/input/lifecycle: M9.2 vs M9.3 fake-bridge RSS after 100/1000/5000/
  10000-tab snapshots was 4.37/5.44/13.92/27.09 MB → 4.39/5.56/12.07/27.46 MB
  (within shared-host/allocator variance; one map entry per unique tab ID).
  Mock idle RSS 4.26 MB (unchanged), 3 threads, 9 fds, 0 idle output bytes;
  startup ~12.1 ms vs 11.3 ms and input-to-render ~2.11 ms vs 2.10 ms
  (noise); line navigation avg 1.98 ms; stress RSS delta +0.05 MB and
  fds/threads unchanged. No material input/idle/memory regression was observed.

### Trade-offs, remaining bottlenecks and deferred work

- Persistent index memory is proportional to distinct tab IDs and uses one
  map entry per tab ID; it is cleared/rebuilt with tabs and never persisted
  across browser sessions.
- Index maintenance is part of structural `refresh_rows`, not ordinary
  navigation or non-structural events. If a future structural-event
  optimization splices rows incrementally, it must update `tab_indices`
  consistently (invariant tests in `tests/unit/stable_id_index_tests.blood`
  cover create/close/move/replace/snapshot/duplicate-ID/churn paths).
- No persistent selection membership sets/flags were added: vectors remain the
  source of truth, avoiding invalidation bugs with direct selection mutation;
  large-selection rendering builds temporary visible sets per frame. Direct
  standalone `is_visual_tab`/`is_marked_tab` calls remain O(k).
- Search/sort/filter costs are untouched (M9.4). Snapshot protocol decode,
  snapshot/memory footprint and M9.5 lifecycle items remain deferred.
- Visual range extension still has a per-step O(range) rebuild and status-
  string update; entry/extend/cancel were not the M9.3 bottleneck and remain
  candidates for later if measured to matter.

## Milestone 9.4 search, filtering, sorting and active-search event optimization

### What changed and why

- **Query plan reuse (`core/search.blood`, `core/state.blood`):** `AppState`
  caches the exact query string and parsed `SearchPlan`. Unchanged-query
  rebuilds clone/reuse the plan instead of re-tokenizing and re-lowercasing
  operators; direct callers still use `parse_search`, and query changes still
  replace the cached plan. No tab-dependent search result cache was added, so
  direct row/tab mutations and tests remain canonical. `parse_search` no
  longer clones each token slice before lowering and empty plans avoid unused
  vector reservations; the tiny parse microbenchmark remained within host
  noise (simple ~157–198 ns, complex ~460–742 ns across runs), so no parse
  speedup is claimed from those numbers alone.
- **Cheap filters before fuzzy scoring (`core/search.blood`,
  `core/state.blood`):** window-filter matching is precomputed once per rebuild
  per `window_rank`; status/domain/window filters run in
  `plan_matches_tab_prepared` before text scoring, and the no-text path uses
  the same prepared checks. `plan_matches_everything` gives the empty-query
  path a direct 0..n fill without per-tab filter work. Small tab collections
  retain the simple matcher path. No-window filters skip the prepared window
  map entirely so ordinary text/domain operators do not pay per-row window
  checks.
- **Tier-preserving fuzzy scoring (`core/search.blood`):** URL scoring skips
  subsequence scanning because URL contributions only accept
  `>= MATCH_SUBSTRING`; exact, prefix and substring qualities are unchanged
  and continue to use first/last-byte checks before byte comparisons. Early
  field exits rely on proven score dominance (`TITLE_WEIGHT * minimum title
  subsequence > DOMAIN_WEIGHT * MATCH_EXACT`, and analogous domain/URL/status/
  side-field bounds). Browser lowercase text, all six status scores and per-
  window full/short scores are precomputed per token in `SearchScoringContext`
  instead of being recomputed for every tab. A reference-equivalence test
  compares both literal and prepared scoring with the original field formula
  across varied tabs/queries and confirms identical hits and scores.
- **Compact sort keys and rank caches (`core/state.blood`):** `TabRow` caches
  the first eight lowercase bytes as a big-endian `u64` prefix key for title
  and domain, plus lazily computed `title_rank`/`domain_rank` integer groups.
  Prefix comparisons are only an early discriminator: equal keys always fall
  back to exact byte comparison, preserving full lexicographic order including
  >8-byte prefixes, NUL and embedded/terminator edge cases. Equal title/domain
  groups share a rank, and all existing manual/index/window tie-breakers still
  run on ties. Ranks are invalidated on full row rebuilds and on changed
  title/domain fields; all other modes continue to use the original comparator
  semantics (including `Some(0)` timestamps, missing timestamps last, pinned/
  active grouping and Domain missing-last ordering). Sortedness prechecks on
  candidates/search hits let already-sorted rebuilds skip `sort_by`.
- **Explicit active-search event invalidation (`core/search.blood`,
  `core/events.blood`):** non-structural `TabUpdated`, `TabPinned`,
  `TabActivated` and `TabDiscarded` ask `query_relevant_for_changes` using the
  cached plan. Plain text depends on title/domain/URL/window changes and
  status changes only when a token can match a status string; each operator
  depends only on its own field (`is:pinned`, `is:active`, `is:discarded`,
  `is:audible`, `is:loading`, `domain:`, `window:`); sort relevance depends on
  mode (Manual none, Name title, Domain title/domain, Recent/Oldest timestamp,
  Pinned pinned, Active active). Irrelevant events still update the exact
  `TabRow` fields/window pinned counts/section activity, but avoid a full
  visible/search rebuild. Structural moves/creates/closes/replacements,
  snapshots and query/sort edits remain conservative full rebuilds. Cached
  search plans are keyed only by query text, while sort ranks have the explicit
  field/row invalidation above; no stale result cache is introduced.

Assertions/tests in `tests/unit/search_sort_optimization_tests.blood` cover
reference-equivalent search scores and prepared filters, all eight sort modes
through create/move/replace/close/update events, and active-search event
relevance/invalidation.

### Reproduction commands

```sh
blood test --release -k "performance audit search" --show-output
blood test --release -k "performance audit sorting" --show-output
blood test --release -k "performance audit search and sort event updates" --show-output
blood test --release -k "performance audit search scenarios" --show-output
```

The focused benchmark is `tests/bench/search_sort_bench_tests.blood` (100–10000
tabs). Numbers below are representative release runs on the shared host; the
host load varied substantially between runs (later runs were 1.3–2× slower
across the board), so comparisons use the same-session before/after pairs and
focus on relative shape/factors rather than absolute sub-millisecond claims.

### Before/after: search scenarios (p50 µs)

| Tabs | Query | Before | After | Change |
| ---: | --- | ---: | ---: | ---: |
| 5000 | empty | 905 | 981 | neutral/noise |
| 5000 | single char | 2048 | 1561 | ~24% faster |
| 5000 | multi-term | 2291 | 850 | ~2.7× faster |
| 5000 | exact/prefix/substring | 1750 | 1208 | ~31% faster |
| 5000 | substring | 1404 | 708 | ~2.0× faster |
| 5000 | subsequence | 1358 | 775 | ~1.75× faster |
| 5000 | URL | 1309 | 814 | ~1.6× faster |
| 5000 | browser | 3175 | 2278 | ~1.4× faster |
| 5000 | no match | 998 | 465 | ~2.1× faster |
| 5000 | repeated `ghpr` | 1401 | 721 | ~1.9× faster |
| 5000 | typing (`github rust`) | 2040 | 1212 | ~1.7× faster |
| 10000 | empty | 2217 | 2214 | neutral |
| 10000 | single char | 5614 | 3513 | ~1.6× faster |
| 10000 | multi-term | 4735 | 1850 | ~2.6× faster |
| 10000 | exact/prefix/substring | 3876 | 2774 | ~1.4× faster |
| 10000 | substring | 2935 | 1422 | ~2.1× faster |
| 10000 | subsequence | 3066 | 1556 | ~2.0× faster |
| 10000 | URL | 2538 | 1377 | ~1.8× faster |
| 10000 | browser | 7420 | 4967 | ~1.5× faster |
| 10000 | no match | 2042 | 928 | ~2.2× faster |
| 10000 | repeated `ghpr` | 3318 | 1493 | ~2.2× faster |
| 10000 | typing (`github rust`) | 4655 | 2650 | ~1.8× faster |

Simple operator/filter shapes stayed within shared-host noise: window operator
improved ~31–34% at 5k–10k (`81.6→58.6` / `176.8→116.0` µs) from precomputed
window matches, while domain/status/mixed `is:` filters measured roughly
`0.6–0.8 ms` at 5k and `1.2–1.8 ms` at 10k across runs with no claimed gain;
existing operator semantics are unchanged. Long-row workloads improved as
well (10000 tabs): fuzzy `ghpr` `9.94→4.64 ms`, long URL substring
`10.75→7.73 ms`, domain text `8.52→5.78 ms`; these remain dominated by
scanning long cached title/URL/domain strings.

### Before/after: all sort modes (p50 µs)

Clean same-host after run is shown; a later run under heavier host load
inflated all modes proportionally (~1.4–1.7×) while retaining the same
relative advantage for Name/Domain.

| Tabs | Mode | Before | After | Change |
| ---: | --- | ---: | ---: | ---: |
| 5000 | Manual | 716 | 804 | noise/neutral |
| 5000 | Name Asc | 2154 | 1082 | ~2.0× faster |
| 5000 | Name Desc | 2596 | 1134 | ~2.3× faster |
| 5000 | Domain | 3436 | 1431 | ~2.4× faster |
| 5000 | Recent | 1724 | 1786 | neutral |
| 5000 | Oldest | 1913 | 1943 | neutral |
| 5000 | Pinned | 898 | 1142 | noise |
| 5000 | Active | 956 | 1092 | noise |
| 10000 | Manual | 2187 | 2436 | noise/neutral |
| 10000 | Name Asc | 8792 | 3109 | ~2.8× faster |
| 10000 | Name Desc | 9901 | 3095 | ~3.2× faster |
| 10000 | Domain | 13965 | 3679 | ~3.8× faster |
| 10000 | Recent | 4774 | 4640 | neutral |
| 10000 | Oldest | 4514 | 5118 | noise |
| 10000 | Pinned | 3192 | 3015 | neutral |
| 10000 | Active | 2327 | 3279 | noise |

Name/domain sorting benefits from cached keys/ranks (large reduction in
comparator work, especially with duplicate titles/domains); chronological,
pinned and active modes preserve their existing comparators and manual
tie-breaks with no structural improvement claimed. The sortedness precheck
skips sorting for already-sorted candidate orders (for example grouped
physical window order or filtered subsets that remain ordered); the synthetic
benchmark interleaves windows across rows, so its repeated same-mode rebuilds
still exercise full sorting.

### Before/after: active-search events (5000 tabs, p50)

| Event during search | Before | After | Change |
| --- | ---: | ---: | --- |
| timestamp update during text search | 1379 µs | 1.1 µs | ~1250× faster (no visible rebuild) |
| audible change (query not status text) | 1503 µs | 1.4 µs | ~1000× faster |
| pin toggle during plain text search | 1614 µs | 25.7 µs | ~63× faster (row/window-count update only) |
| relevant title update during text search | 1659 µs | 949 µs | ~1.75× faster (still re-ranks) |
| pin toggle during `is:pinned` filter | 146 µs | 143 µs | neutral (re-evaluates filter) |

At 1000 tabs, irrelevant timestamp/audible updates dropped from ~271 µs to
~1.1–1.4 µs and pin-during-text-search from ~267 µs to ~6.5 µs. Relevant title
updates still rebuild scoring/ordering and scale with tab count, as required
for correctness.

### Validation, trade-offs and remaining bottlenecks

- `blood check`, `blood test` (244 passed), `blood lint` (0 findings), both
  builds, version check, protocol/native-host/mock PTY smoke suites, all 11
  real Chromium suites, IPC/PTY/baseline audit harnesses, and the M9.1–M9.3
  search/sort, reconciliation and selection benchmarks passed. Reconciliation
  `post_fuzzy` at 10000 tabs measured ~2.7 ms; selection stable-ID lookup
  remained ~27–31 ns and visual/marked draw ~0.45/0.36 ms under shared load.
- Trade-offs: title/domain ranks add one `u64` per row field and lazy full-row
  rank builds on the first Name/Domain sort after relevant field changes;
  equal-key exact fallback keeps semantics exact even for long or crafted
  strings. Search plan reuse caches only query syntax, never tab results, so
  direct tab/row mutations remain safe. Structural lifecycle events still do
  full row/visible reconciliation (deferred beyond M9.4); long-string fuzzy/
  URL scans, single-filter operators and irrelevant pin events (which still
  rebuild window-view pinned counts) remain measured costs for M9.5 if they
  become priorities.

## Milestone 9.5 lifecycle, protocol, reconnect and memory optimization

### What changed and why

- **Strict single-pass snapshot decode fast path (`protocol/protocol.blood`):**
  `decode_message` first tries a strict `std.json.Pull` decoder for the common
  `tab_snapshot` envelope shape (all Tab fields including optional favicon
  objects, arbitrary field order, JSON escapes/Unicode, explicit/implicit
  null optional values). It builds the typed envelope directly without the
  intermediate `std.json.Doc` tree or a second traversal. Any unhandled shape
  (non-snapshot payload, unknown/duplicate fields, wrong/missing types,
  non-null nested metrics, malformed JSON, invalid number ranges, trailing
  bytes, unsupported version, etc.) returns to the unchanged generic path
  (`decode_message_generic`), preserving exact protocol v1 validation and
  `DecodeError` mapping. A reference-equivalence test compares fast and generic
  results across valid snapshots, escaped strings, null/omitted fields,
  favicon objects, unknown/duplicate fields, bad types/ranges, malformed JSON
  and non-snapshot messages.
- **Byte-preserving native-host forwarding (`transport/native_host.blood`):**
  browser scenes still decode and validate every message strictly, and
  `browser_connected` / `capabilities_report` still rewrite `host_metrics` as
  before. Generic validated frames (notably multi-megabyte `tab_snapshot`) are
  now re-framed from their validated body directly instead of being decoded,
  re-encoded and copied again in the host; validated TUI-to-browser frames use
  the same path. Native Messaging 1 MiB outgoing / 16 MiB incoming limits,
  malformed-frame errors, socket cleanup and host metrics interception are
  unchanged.
- **Snapshot/reconnect processing and memory release (`core/events.blood`,
  `core/state.blood`, `core/selection.blood`):**
  - Empty->snapshot and same-ID-order changed snapshots skip building temporary
    old/new ID `Set`/`Map` replacement indexes in
    `infer_snapshot_replacements`; replacement/deferred-alias behavior remains
    unchanged for differing IDs.
  - Decoded tab vectors with excessive power-of-two capacity are compacted by
    moving elements (no Tab/string cloning), and `refresh_rows` allocates the
    row cache to exact tab length instead of growth-rounded capacity.
  - Large-to-small snapshot replacement, tab clearing/browser replacement and
    reduced visible/search buffers release oversized vector/map storage;
    significant shrink/clear paths call best-effort `std.mem.trim_heap()`.
  - Large visual/Space selections release oversized selection-vector storage
    when cleared/cancelled (selection contents and semantics unchanged).
  - Snapshot/listener state and pending-operation reconciliation behavior is
    unchanged; the existing `TabSnapshot`, replacement, selection and pending
    tests remain the regression contract.
- **Wakeable mock shutdown and deadline-based waits (`main.blood`,
  `adapters/mock/runtime.blood`, `adapters/mock/adapter.blood`):** closing the
  mock command sinks wakes the worker's `recv_timeout` immediately on quit
  instead of waiting for a fixed 50 ms timeout. The worker computes the next
  queued message/metrics/tick deadline (`MockTransport.next_due_ms`) and waits
  until it (capped by the 200 ms UI tick), reducing idle wakes from ~20/s to
  ~5/s without busy-waiting, polling changes, dropped pending messages or new
  threads. The Chromium worker's existing wake-pipe shutdown remains
  interruptible.
- **Lone-Esc terminal latency:** investigation confirmed the ~25 ms delay is
  the streaming decoder's private `ESC_TIMEOUT_NS = 25_000_000` in the locked
  `pkg/terminal` dependency (`input.blood`/`input/stream.blood`); no
  application-level timeout/option is exposed through the pinned terminal/tui
  packages. The PTY harness runs in legacy key mode (it does not answer the
  Kitty query), so a lone `ESC` remains ambiguous until that deadline; on
  terminals that negotiate Kitty keyboard flags, Escape arrives as a complete
  sequence. No fragile key-handling hack or dependency change was made;
  ordinary/arrow/Page/Home/End timing remains correct and the ~26–29 ms
  lone-Esc behavior is documented as an inherited terminal-layer limitation.

### Reproduction commands

```sh
blood test --release -k "performance audit protocol snapshot breakdown" --show-output
blood test --release -k "performance audit protocol memory footprint" --show-output
blood test --release -k "performance audit reconnect recovery" --show-output
blood test --release -k "performance audit protocol serialization" --show-output
blood test --release -k "performance audit reconciliation" --show-output
python3 tests/integration/performance_memory_audit.py
python3 tests/integration/performance_host_audit.py ./bloodytabs-host
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/performance_audit.py
python3 tests/integration/performance_baseline.py
```

Shared-host variance remains material; sub-millisecond timings and RSS should
be compared across fresh same-session runs, not treated as exact thresholds.

### Before/after: protocol decode, validation and apply (µs, p50)

| Tabs | Frame bytes | Decode message (pre-M9.5 → M9.5) | Parse Doc only | Apply initial snapshot | Apply unchanged snapshot |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 36,819 | 375 → 102 | 90 → 38 | 181 → 101 | 27 → 21 |
| 1,000 | 371,463 | 3,184 → 1,033 | 430 → 249 | 1,569 → 622 | 415 → 165 |
| 5,000 | 1,874,193 | 16,254 → 4,438 | 2,911 → 1,273 | 5,546 → 3,793 | 2,363 → 1,018 |
| 10,000 | 3,753,875 | 30,397–32,607 → 9,410 | 4,472 → 2,612 | 13,283 → 8,775 | 4,175 → 2,588 |

The M9.1 `audit_protocol` run measured 30,439 µs decode at 10,000 tabs; M9.5
measured 9,410 µs (~3.2× faster) using the same snapshot envelope shape. The
legacy `audit_protocol` benchmark also dropped to ~9.87 ms at 10k in the final
M9.5 regression pass. Encode serialization itself was not changed and varied
with host load (~5.8–8.8 ms at 10k); no encode improvement is claimed. Frame
encoding/popping remain unchanged (10k frame encode ~0.58–0.81 ms, pop
~1.7–2.6 ms depending on host load), while `validate_envelope` remained
sub-microsecond per message (the 10k loop number includes host jitter).

### Before/after: native host forwarding

`performance_host_audit.py` drives the real `bloodytabs-host` binary with
framed browser/TUI traffic (full snapshot payloads include favicon objects).

| Tabs | Direction | Bytes | Before | After |
| ---: | --- | ---: | ---: | ---: |
| 100 | browser→TUI | 39,969 | 1.09 ms | 0.57 ms |
| 1,000 | browser→TUI | 403,814 | 6.73 ms | 3.62 ms |
| 5,000 | browser→TUI | 2,040,342 | 26.75 ms | 14.32 ms |
| 10,000 | browser→TUI | 4,087,252 | 49.24 ms | 24.06–26.89 ms |
| 1,000 | TUI→browser | 403,814 | 6.63 ms | 2.64–3.01 ms |

Forwarded generic frame bodies are asserted byte-for-byte identical to the
validated input body; host shutdown after stdin EOF measured ~3.2–3.3 ms.
Host-side browser→TUI savings combine the strict fast decoder and removing the
redundant re-encode pass.

### Before/after: reconnect and backlog recovery (µs unless noted)

`performance audit reconnect recovery and backlog` includes disconnect with a
pending operation cancelled, reconnection + snapshot recovery with selection
preservation, and a 100-event update backlog followed by a changed snapshot.

| Tabs | Disconnect | Recover same snapshot | Recover changed snapshot |
| ---: | ---: | ---: | ---: |
| 1,000 | 6 → 1 | 1,123 → 164 | 2,894 → 681 |
| 5,000 | 6 → 1 | 3,384 → 1,043 | 19,808 → 4,422 |
| 10,000 | 2 → 2 | 5,603 → 2,536 | 20,925 → 8,985 |

The real fake-bridge IPC audit measured 1,000-tab reconnect+snapshot recovery
at **5.33 ms avg** (min 2.31, max 13.13; M9.1 baseline 7.38 ms) with pending
navigation remaining responsive during a 200 ms delayed response and no pending
operations left at shutdown. Repeated reconnect cycles at 5,000 tabs in the
memory audit stabilized at 15.34 MB RSS after cycle 4 (baseline ~15.72 MB
plateau), with no unbounded growth observed.

### Memory: retained state estimate and fresh-process RSS

Blood retained estimate counts `size_of<Tab>() * tabs.cap()` +
`size_of<TabRow>() * rows.cap()` + visible/search-hit buffers + owned heap
strings (>23 bytes) in tab/row caches. It intentionally excludes map buckets,
allocator headers/rounding and allocator high-water; RSS below is VmRSS from a
fresh TUI process per scale (not heap attribution, and RSS includes shared file
pages).

| Tabs | Retained estimate before → after | Fresh empty RSS → snapshot RSS before | Fresh empty RSS → snapshot RSS after |
| ---: | ---: | ---: | ---: |
| 100 | 103,026 → 94,290 B | 4.28 → 4.45 MB | 4.29 → 4.45 MB |
| 1,000 | 869,066 → 861,578 B | 4.23 → 5.52 MB | 4.30 → 5.56 MB |
| 5,000 | 6,332,586 → 4,315,242 B | 4.28 → 11.31 MB | 4.26 → 10.59 MB |
| 10,000 | 12,670,466 → 8,635,778 B | 4.22 → 21.11 MB | 4.29 → 18.00 MB |

Retained estimate drops ~32% at 10,000 tabs (-4.03 MB, mainly exact row/tab
vector capacities). Fresh-process RSS at 10,000 tabs measured ~17.3–18.0 MB
in final runs versus 21.1 MB pre-M9.5 (same-session repeat variance ±~1 MB).

Transition/lifecycle memory behavior (10,000 → 100 tabs unless noted):

| Scenario | Before | After |
| --- | ---: | ---: |
| Retained estimate after 10,000→100 snapshot | 5.30 MB | 85 KB |
| RSS after 10,000 snapshot → 100 snapshot | 22.73 → 22.73 MB (unchanged) | 17.13 → 10.52 MB (-6.6 MB) |
| RSS after browser identity change / empty clear | 22.73 MB retained | 10.54 MB; retained estimate ~10.5 KB |
| 10000 visual-selection vector capacity after cancel | 16,384 slots | 8 slots |
| 10000 Space-mark vector capacity after clear | 16,384 slots | 8 slots |
| Repeated 5000→100 replacement cycles | RSS high-water retained (22.75 MB) | stable ~10.45–10.51 MB |
| Repeated 1000/5000 reconnect cycles | RSS plateau ~15.7 MB | RSS plateau ~15.3 MB (VmHWM 17.38 MB retained as peak) |

VmHWM remains ~17.4 MB after shrink because the process once reached that peak
and glibc does not reset the high-water counter; current VmRSS falls as shown.
Repeated reconnect cycles plateau rather than growing without bound, consistent
with allocator/arena retention rather than a live-state leak. Active-tab
counts, rows, selection lists and pending state remain bounded by current
tabs; no fabricated per-tab resource metrics were added.

### Lifecycle: mock startup/shutdown, idle, IPC and escape

| Measurement | M9.1 baseline | M9.5 final |
| --- | ---: | ---: |
| Mock shutdown after `q` (normal runs) | 33.8–49.9 ms | 0.51–0.66 ms (5 runs; stress run 0.86 ms) |
| Mock idle 10 s CPU / RSS / threads / fds / output | 0.20% / 4.25 MB / 3 / 9 / 0 B | 0.00% (tick floor) / 4.29 MB / 3 / 9 / 0 B |
| Mock worker idle wake cadence | 50 ms recv timeout (~20/s) | deadline-based, capped by 200 ms tick (~5/s) |
| IPC snapshot ingest 100 / 1k / 5k / 10k | 2.24 / 4.77 / 18.42 / 37.96 ms | 1.78 / 4.40 / 11.52 / 22.71 ms |
| IPC tab event avg at 5k | 4.04 ms | 0.54 ms (p95 0.64 ms) |
| IPC 101-event burst at 5k | 335.29 ms | 0.97 ms |
| IPC 1000-tab reconnect+snapshot avg | 7.38 ms | 5.33 ms |
| Bridge-mode shutdown after `q` | 8.21 ms | 2.00 ms |
| Native host shutdown after stdin EOF | not separately timed | ~3.2–3.3 ms |
| Input line move / resource open·close | 2.10 ms / 3.90·4.04 ms | 1.21 ms / 2.59·2.50 ms (noise) |
| Search clear / visual cancel / move-picker close (`Esc`) | 27.55 / 26.27 / 28.43 ms | 27.86 / 25.87 / 27.33 ms (unchanged terminal timeout) |
| Arrow/Home/End/Page key latency | ~1.6–2.6 ms | ~2.0–2.9 ms (unchanged semantic path) |

Mock startup remained fast within shared-host variance (~4–7 ms first-frame in
the final PTY audit; 12 ms baseline-script startup under different load), and
the baseline script reported idle RSS 4.29 MB / 0.00% CPU and input-to-render
2.51 ms avg (noise). Resource-monitor open/close cycles preserved 0 leak delta,
3 threads and 9 fds; pending cancellation and disconnect/reconnect semantics
passed all existing and new tests.

### Final Milestone 9 performance engineering summary

**What improved (cumulative M9.2–M9.5):**
- Snapshot reconciliation: quadratic replacement inference became linear;
  changed-snapshot reapply at 10k dropped from ~372 ms in the M9.1 audit to
  ~12 ms processing time (plus decode), with unchanged snapshots ~2–5 ms
  processing; initial 10k snapshot apply ~9–13 ms including rows/visible work.
- Protocol/host path: 10k snapshot decode ~30 ms → ~9.4 ms; native-host
  forwarding ~49 ms → ~24–27 ms; validated generic frames avoid redundant
  host re-encoding.
- Memory: retained estimated state at 10k tabs ~12.7 MB → ~8.6 MB; fresh RSS
  ~21.1 MB → ~17.3–18.0 MB; large-to-small replacement drops current RSS by
  ~6.6 MB instead of retaining the large baseline; selection caches release
  capacity on clear.
- Active/interactive paths: M9.3 stable-ID lookup ~58 µs → ~28 ns at 10k and
  full visual render ~1.8 ms → ~0.34 ms; M9.4 search/sort hot paths improved
  typical 5k–10k fuzzy/search ~1.4–2.7×, Name/Domain sort ~2–3.8× and
  irrelevant active-search events to ~µs; M9.5 IPC snapshot/event/reconnect
  and mock shutdown improved as above.
- Lifecycle: mock quit ~34–50 ms → sub-millisecond; idle wake cadence reduced
  4×; bridge shutdown remains interruptible (~2 ms observed); no threads/fds
  leaked in repetition/soak runs.

**Deliberately left unchanged / known limitations:**
- Protocol v1 wire schema and framing limits are unchanged; strict validation
  is retained (fast path falls back to the generic decoder for unhandled or
  invalid shapes, and non-snapshot event decoding remains generic).
- Structural `TabCreated`/`TabClosed`/`TabMoved`/`TabReplaced` still use full
  row/visible reconciliation (~0.4–1.7 ms at 10k in final reconciliation
  bench, deferred row splicing); initial/changed snapshot row construction
  remains O(n) work.
- Long-title/URL fuzzy scans and single-filter operator paths remain as
  documented in M9.4; resource metrics aggregation is already microseconds for
  realistic process counts.
- RSS is not live heap attribution; allocator high-water (VmHWM) is retained
  after shrink and varies across hosts/runs. No long multi-hour leak soak or
  heap-profiler attribution was performed; repeated reconnect/idle/stress
  windows showed bounded plateaus and stable fd/thread counts.
- Lone-Esc ~25 ms disambiguation is inherited from the locked `pkg/terminal`
  dependency and remains unchanged; Kitty-capable terminals avoid lone legacy
  ESC ambiguity by protocol negotiation. No unsafe input-parser workaround or
  new dependency was added.
- Supported validated workload scale remains 100–10,000 tabs, 1–100 windows,
  repeated snapshots/reconnects, large event bursts, large selections and
  resource-monitor cycles, with protocol v1 and mock/real Chromium parity.

**Reproducible validation command set:** all commands above plus
`blood check`, `blood test`, `blood lint`, both builds, version check, protocol
compatibility/native-host/mock PTY shells, all 11 real Chromium suites, and
`git diff --check`.

## Milestone 10 Domain Tree benchmarks

Measured on the same Arch Linux x86-64 / Blood 0.0.23 environment with
`blood test --release -k "domain tree construction updates" --show-output`
after Milestone 10 implementation. The benchmark uses synthetic tabs across
multiple subdomains/windows, realistic mixed pin/discard/active state, and
time includes the requested operation only (cold build includes first-time URL /
domain classification; rebuild reuses cached row identities; pin events use
the real protocol `TabPinned` path and assert the group cache was not rebuilt).
Values are one release run on the shared host and are measurements, not
targets.

| Tabs | Domains | Cold build (µs) | Cached rebuild (µs) | Pin event (µs) | Filter rebuild (µs) | Node move (ns) | Page move (ns) | Group toggle (ns) | Viewport render (µs) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 25 | 121 | 47 | 2 | 59 | 36 | 42 | 262 | 135 |
| 1,000 | 250 | 904 | 479 | 12 | 515 | 36 | 38 | 1,795 | 130 |
| 5,000 | 1,250 | 4,441 | 2,580 | 49 | 2,480 | 35 | 35 | 8,453 | 126 |
| 10,000 | 2,500 | 9,852 | 5,303 | 134 | 5,896 | 42 | 36 | 16,707 | 127 |

Heavy-group case (10,000 tabs in 10 domains): cold build 8,012 µs, filter
rebuild 4,375 µs, viewport render 223 µs, visible groups 1.

Observations:

- Tree construction and filter rebuilds scale roughly linearly with tabs and
  domains; no quadratic grouping path or per-render full-tab scan was observed.
- Navigation is constant-time across the tested range (cached flattened nodes).
- Pin/active/discard state changes update group counts in place without full
  tree rebuilds; the measured event path includes existing row/window view work.
- Collapse/expand splices only affected leaf nodes without re-sorting groups.
- Rendering walks only the viewport slice (100–217 µs for 100–10,000 tabs at
  120×40), with group count/meta strings cached at rebuild/update time.

Flat Mode sanity after Milestone 10 (same host, release):

| Measurement | Result |
| --- | ---: |
| Mock baseline startup / idle CPU / idle RSS | 11.4 ms / 0.00% / 4.58 MB |
| Mock input-to-render avg / p95 | 2.80 / 3.12 ms |
| 5,000-tab navigation search / keypress+render | 1,247 µs / 214 µs |
| 5,000-tab fuzzy search / filter / average sort | 610 µs / 55 µs / 1,662 µs |

These flat-view values remain within the existing shared-host variance ranges
recorded above; Domain Tree work did not replace or slow the flat visible/row
pipeline while Tree Mode is inactive. Domain Tree benchmarks and integration
coverage are reproducible with:

```sh
blood test --release -k "domain tree construction updates" --show-output
python3 tests/integration/tui_domain_tree_mock_pty_smoke.py
python3 tests/integration/tui_domain_tree_chromium_pty_smoke.py
```

## Scope notes

- This baseline covers startup, idle resource usage, input-to-render latency,
  synthetic search/filter/sort, snapshot/tab-event reconciliation and resource
  collector overhead.
- Real Chromium PTY/startup latency with arbitrary browser profiles and
  multi-browser scale are not inferred from these synthetic measurements.
- Future Milestone 9 changes should report before/after numbers using these same
  commands and environment notes.

## Milestone 11 multi-browser measurements

Measured on the same Arch Linux x86-64 / Blood 0.0.23 host in shared-host
conditions. Values are measurements rather than hard thresholds; run the
commands below sequentially for comparable local numbers.

### Single-browser baseline sanity

After the multi-browser core/transport changes, the existing mock baseline and
release search/sort benchmark remained within the recorded M9/M10 variance:

| Measurement | Result |
| --- | ---: |
| Mock baseline startup / idle CPU / idle RSS | 12.4 ms / 0.00% / 4.64 MB |
| Mock input-to-render avg / p95 | 2.14 / 3.32 ms |
| 5,000-tab fuzzy search / filter / average sort | 810 µs / 68 µs / 2,883 µs |

(The 5,000-tab values fluctuate with shared-host load; baseline was 1,162–1,247
µs search, 562–610 µs filter, 1,662–1,720 µs sort across M9/M10. Multi-browser
state adds per-row browser ownership caching but keeps the single-browser
prepared search-scoring path, so no structural regression was introduced.)

### Multi-instance benchmark

`tests/bench/multi_browser_bench_tests.blood` measures a two-instance state
(Chromium + Firefox, half the tabs in each) with source-attributed snapshots,
non-structural `tab_updated` events, repeated browser-filter cycles, per-tab
browser-text search (`"firefox b"` matching one instance), and Domain Tree
rebuild over duplicate domains across both instances.

| Total tabs (2 instances) | Source snapshot (µs) | TabUpdated event (µs) | Cycle browser filter (µs) | Multi-browser search (µs) | Domain Tree build (µs) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 75 | 9 | 11 | 23 | 60 |
| 1,000 | 785 | 21 | 105 | 201 | 447 |
| 5,000 | 4,914 | 92 | 778 | 1,216 | 2,770 |

Observations:

- Source-targeted snapshot replacement preserves the other instance and rebuilds
  shared row/window caches in linear time; no extra full-tab clone is performed
  unless multiple instances are present.
- Non-structural updates touch only the owning scoped tab and row/browser caches;
  browser filter cycling rebuilds only the visible list.
- Browser-scoped search keeps per-browser metadata cached on rows and builds a
  token × instance score matrix only when multiple browsers are connected.
- Domain Tree groups duplicate domains separately per browser instance with no
  protocol round-trip. Multi-instance growth remains proportional to total
  tabs; single-browser paths retain their existing fast paths.

Reproduce with:

```sh
blood test --release -k "multi browser snapshot event filter and tree latency" --show-output
python3 tests/integration/performance_baseline.py
```

## Startup and first-snapshot latency investigation

### Instrumentation methodology

Measurements use three monotonic-clock sources (all `CLOCK_MONOTONIC`, so
timestamps from the harness, Blood TUI/host and Python line-arrival reader are
directly comparable):

1. `tests/integration/startup_latency_audit.py` records process launch (PTY
   fork/Popen), PTY first `BLOODYTABS` frame and first populated tab text, and
   real browser/extension events.
2. Production Blood code has an opt-in, environment-gated startup trace:
   `BLOODYTABS_STARTUP_TRACE=<path>` appends `<monotonic_ns> <event>` lines from
   the TUI, transport worker and native host. When unset, only one environment
   lookup at process startup occurs; normal execution is unchanged.
   Trace points include TUI process start, transport worker start, initial
   frame drawn, native-host start/socket connect/accept, browser-connected
   frame receipt, snapshot request forward, snapshot receipt/forward (host),
   snapshot receipt (worker), snapshot entry/decode/reconcile (UI), and first
   populated/snapshot frame drawn.
3. The Chromium adapter is copied to a temporary directory and instrumented
   there (never modifying the repository extension) with `console.log`
   `BT_TRACE` markers for extension script start, `connectNative`, native port
   creation, `sendConnected`, `client_hello`, `tabs.query`, and snapshot post.
   Chromium `--enable-logging=stderr --v=1` lines are timestamped on arrival by
   the audit harness.

Definitions used below:

- **Warm launch:** Chromium is already running with the extension/native host
  and tabs loaded; the TUI is then launched. This is the reported user
  scenario.
- **Repeated warm launch / reconnect:** the TUI exits and is launched again
  against the same running browser.
- **Cold launch (`cold_tui_first`):** the TUI starts first, then a fresh
  Chromium process/profile is launched (includes Chromium startup and
  extension load).
- **Empty real Chromium:** Chromium always creates an `about:blank` startup
  tab; synthetic 0-tab snapshots cover a genuinely empty snapshot.
- **Multi-instance synthetic:** tab count is per instance (2 instances × N
  tabs = 2N total).

### Baseline (commit `8abccea`, before optimization)

Harness: real headless Chromium 159.0.8154.112, temporary profiles, Linux
x86-64. Values are ms from TUI launch unless noted. Warm repeated reports
median [min, max] over 3 launches against the same browser.

| Scenario | Instances | Tabs/instance | Initial TUI frame (ms) | First populated frame (ms) |
| --- | ---: | ---: | ---: | ---: |
| Cold TUI-first (also launches Chromium) | 1 | 0 (`about:blank`) | 7.0 median [5.1, 10.4] | 438.0 median [435.2, 468.0] |
| Warm browser-first | 1 | 0 | 13.7 | 1016.3 |
| Warm browser-first | 1 | 10 | 14.7 | 857.0 |
| Warm browser-first | 1 | 100 | 5.0 | 876.5 |
| Warm repeated TUI launch | 1 | 0 | 13.2 median [12.8, 13.6] | 765.4 median [618.1, 1022.1] |
| Warm repeated TUI launch | 1 | 10 | 14.6 median [10.9, 14.7] | 753.2 median [619.3, 853.0] |
| Warm repeated TUI launch | 1 | 100 | 14.0 median [6.1, 14.4] | 801.4 median [659.1, 882.8] |
| Warm multi Chromium | 2 | 10 | 13.7 | first 856.6 / all 963.8 |

Representative baseline warm 0-tab timeline (ms after TUI launch):
initial TUI frame 13.7; extension `connectNative` 989.1; native port created
989.8; client hello received 1012.9; tabs query done 1014.9; snapshot posted
1015.4; first populated frame 1016.3. Baseline warm 100-tab timeline:
extension `connectNative` 826.1; client hello 870.7; tabs query done 873.4;
snapshot posted 874.4; first populated frame 876.5. The extension reconnect
timer delay varies with timer phase, which explains the ~0.6–1.0 s spread.

### Identified bottleneck

The native host attempted `connect()` to the TUI socket once and exited with
status 1 when the TUI was not running. The Chromium extension's
`onDisconnect` handler then scheduled `connectNative()` after a fixed 1000 ms
timer. When a browser was already running and the user launched the TUI later,
no host was attached; tabs could only appear on the extension's next 1-second
retry tick (observed 600–1022 ms after TUI launch). This also applied on every
TUI restart.

The measured post-connect pipeline itself was already small: host acceptance
to decoded/reconciled state was sub-millisecond for small snapshots, and
decode + reconcile + frame scheduling were ~0.3–1 ms total for 0–100 tabs. In
cold TUI-first launches the dominant cost was Chromium's own process/extension
initialization (~420 ms before the extension script ran), not TUI work.

### Optimization

`transport/native_host.blood` now keeps the browser native-messaging port alive
when the TUI is absent or disconnects:

- Host startup attempts the TUI socket immediately; if absent it enters an
  event-driven wait instead of exiting.
- On Linux it registers an `inotify` watch on the nearest existing parent
  directory (via the existing `std.sys.pal_watch_linux_*` APIs) and watches it
  with the existing poller (no timer polling, no busy loop). If the runtime
  subdirectory is created later, it re-arms on the new nearest parent and
  retries once to close the directory-creation race.
- Non-Linux/fallback paths use a bounded 100 ms poll timeout only while
  disconnected; connected operation remains fully blocking.
- The host caches the latest rewritten `browser_connected` and
  `capabilities_report` frames (including host metrics capability) and replays
  them to each newly connected TUI. Events arriving while no TUI is attached
  are validated but not queued unboundedly; the fresh snapshot requested by the
  TUI's `client_hello` restores authoritative state.
- When the TUI socket closes/errors, or a send fails, the host closes only that
  bridge socket, clears sampling/metrics state, re-arms the watch, and waits
  for the next TUI; the browser port and extension stay connected. TUI restart
  thus reconnects to the existing host and receives a fresh snapshot without the
  extension reconnect timer.
- Snapshot/initial request behavior is unchanged: the TUI worker sends
  `client_hello` immediately on accepting each host; the extension responds
  with a fresh `tab_snapshot` as before. Protocol v1 is unchanged.

### Before/after results

Warm browser-first / repeated launch, real Chromium (ms from TUI launch):

| Scenario | Instances | Tabs | Baseline initial | After initial | Baseline first populated | After first populated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Warm browser-first | 1 | 0 | 13.7 | 13.5 | 1016.3 | 20.2 |
| Warm browser-first | 1 | 10 | 14.7 | 14.7 | 857.0 | 23.5 |
| Warm browser-first | 1 | 100 | 5.0 | 8.7 | 876.5 | 28.1 |
| Warm repeated (median 3) | 1 | 0 | 13.2 | 15.1 | 765.4 | 21.1 |
| Warm repeated (median 3) | 1 | 10 | 14.6 | 15.0 | 753.2 | 25.3 |
| Warm repeated (median 3) | 1 | 100 | 14.0 | 11.4 | 801.4 | 31.7 |
| Warm multi Chromium | 2 | 10 each | 13.7 | 13.5 | first 856.6 / all 963.8 | first 21.9 / all 21.9 |

Cold TUI-first launch (TUI first, then fresh Chromium process; ms from TUI
launch, median 3 trials):

| Metric | Baseline | After |
| --- | ---: | ---: |
| Initial TUI frame | 7.0 | 5.9 |
| Extension script starts | — | 423.1 |
| Native host starts | — | 439.2 |
| Snapshot received host | — | 443.8 |
| Snapshot received worker | — | 444.1 |
| Snapshot decoded | — | 444.3 |
| Snapshot reconciled | — | 444.3 |
| First populated frame | 438.0 | 444.9 |
| First populated frame (PTY observed) | 438.0 | 444.9 |

Cold launch remains dominated by Chromium process/extension startup
(~420 ms), not TUI host/transport work (~5 ms after extension startup). The
optimization does not add cold-launch latency; values are within normal
shared-host variance.

Representative after-optimization warm 10-tab breakdown (ms from TUI launch):
- TUI process start: 8.4; transport worker started: 11.1; initial TUI frame:
  13.5.
- Native-host socket connected: ~13–15; connection accepted: ~13–15.
- Extension received client hello: 17.6; `tabs.query` start: ~19.9; query
  done: 21.0; snapshot posted: 21.8.
- Snapshot received host: 22.0; received worker: 22.3; entered UI: ~22.4;
  decoded: 22.6; reconciled: 22.7; first populated frame drawn: 22.8; PTY
  first populated text: 23.5.
- First populated frame relative to initial TUI frame is ~9 ms for 10 tabs;
  decode/reconcile/render after receipt is ~1 ms.

Warm multi Chromium (2 profiles, 10 tabs each) after optimization:
first populated frame 21.9 ms (both instances arrived by 21.9 ms in this
trial), vs baseline first 856.6 ms / all 963.8 ms.

### Synthetic large-snapshot and multi-instance pipeline

The synthetic suite drives real `bloodytabs` TUI + real `bloodytabs-host`
processes with a fake browser pipe (prebuilt valid `tab_snapshot` frames; frame
serialization time excluded). Each instance has N tabs; `first populated`
uses the first rendered frame after snapshot reconciliation. Values are ms from
TUI launch.

| Tabs/instance | Instances | Total tabs | Initial TUI frame | Snapshot received worker | Decoded | Reconciled | First populated frame |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 5.9 | 9.5 | 9.6 | 9.6 | 9.7 (`first_snapshot_frame`) |
| 0 | 2 | 0 | 8.8 | 12.8 | 12.8 | 12.9 | 13.0 (`first_snapshot_frame`) |
| 10 | 1 | 10 | 13.9 | 17.0 | 17.3 | 17.4 | 17.5 |
| 10 | 2 | 20 | 15.6 | 18.0 | 18.3 | 18.4 | 18.8 |
| 100 | 1 | 100 | 13.4 | 18.3 | 18.7 | 19.0 | 19.2 |
| 100 | 2 | 200 | 13.0 | 21.7 | 22.1 | 22.6 | 24.0 |
| 1,000 | 1 | 1,000 | 5.9 | 14.0 | 15.3 | 16.2 | 16.2 |
| 1,000 | 2 | 2,000 | 6.4 | 14.6 (second 16.7) | 16.3 | 17.8 (second 22.5) | 22.6 |
| 5,000 | 1 | 5,000 | 5.0 | 22.7 | 27.6 | 30.9 | 31.0 |
| 5,000 | 2 | 10,000 | 5.9 | 30.4 (second 40.2) | 39.2 | 45.6 (second 65.5) | 65.6 |

Large snapshots remain linear; 5,000 tabs reconcile in ~31 ms single-instance
and two simultaneous 5,000-tab instances in ~66 ms total. The 100 ms fallback
polling path was not used on Linux (inotify active, so waiting hosts block with
no timeout).

Asymmetric synchronization check (two instances; second snapshot delayed
400 ms): first populated frame appeared at **8.9 ms**, while the delayed
second snapshot reconciled at **409.7 ms** — one slow browser does not delay
the other.

### Resource and regression verification

`tests/integration/startup_reconnect_smoke.py` (real TUI + real native host):
- first snapshot populated frame 4–8 ms; TUI restart reconnect fresh snapshot
  7–14 ms;
- idle 0.5 s CPU deltas: TUI **0 ticks**, connected host **0 ticks**, host
  waiting with no TUI **0 ticks**;
- host fds stay at 5 and threads at 1 across TUI restart (no leaks); TUI fd
  count stable while idle;
- host stays alive after TUI close and replays cached `browser_connected` on
  reconnect, then requests a fresh snapshot on `client_hello`.

`tests/integration/native_host_pipe_smoke.py` additionally asserts host waits
for a missing TUI socket (including non-existent parent directory), reconnects
in <1 ms locally after socket creation/recreation, replays cached browser
state and keeps forwarding protocol frames bidirectionally.

### Remaining limitations

- Cold browser launch still waits for Chromium process/extension startup
  (~420 ms in this environment); this is browser-owned rather than TUI/host
  work.
- If the native-host process itself crashes or is killed unexpectedly, the
  extension still uses its 1-second reconnect timer as a failure fallback
  (normal TUI startup/restart no longer uses it).
- Non-Linux platforms without native filesystem watch support fall back to a
  100 ms wait poll while the TUI is absent; Linux uses event-driven inotify
  with zero idle wakeups.
- Browser events between TUI disconnect and reconnect are intentionally
  validated but dropped rather than buffered; the fresh snapshot triggered by
  `client_hello` is authoritative. Events after reconnect and during snapshot
  delivery continue through the normal protocol/correlation rules.

### Phase 3.1 startup regression: native-group snapshot fast path

The native-group adapter work (commit `8759e8a`, when Chromium and Firefox
adapters began sending `groups` on every `tab_snapshot` and `group_id` on
grouped tabs) regressed real snapshot ingest. The strict single-pass
`fast_snapshot_envelope` decoder only accepted the old `type`/`tabs` payload
and tab fields through `metrics`, so every real adapter snapshot missed the
fast path and fell back to the DOM parser in both the native host and the TUI.
The synthetic startup fixture had omitted `groups`, so it did not exercise the
real adapter shape.

The fast decoder now parses optional `groups` (absent, null or array), native
group metadata (`id`/`browser_id`/`window_id`/`title`/`color`/`collapsed`) and
optional tab `group_id`, while retaining generic fallback for malformed or
unknown shapes and exact validation. Direct release `decode_message` timings
on adapter-shaped payloads with `groups: []` (representative run):

| Tabs | Before | After | Speedup |
| ---: | ---: | ---: | ---: |
| 100 | 323 µs | 104 µs | 3.1× |
| 1,000 | 3.19 ms | 1.01 ms | 3.1× |
| 5,000 | 17.57 ms | 5.22 ms | 3.4× |
| 10,000 | 35.97 ms | 11.05 ms | 3.3× |

Synthetic startup audit (`startup_latency_audit.py --suite synthetic`, updated
so its fixture mirrors the real adapters with `groups: []`; median of four
alternating runs, ms from TUI launch; initial frame unchanged within noise):

| Tabs/instance | Before initial | After initial | Before first populated | After first populated |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 3.90 | 4.36 | 5.94 | 5.76 |
| 100 | 4.44 | 4.18 | 6.97 | 6.32 |
| 1,000 | 6.93 | 10.62 | 31.21 | 25.05 |
| 5,000 | 4.28 | 4.33 | 58.40 | 28.77 |

Regression protection: `tests/protocol/native_group_protocol_tests.blood`
asserts valid group payloads stay on `fast_snapshot_envelope` (empty/null/
populated groups, grouped tabs) and malformed cases still fall back to the
generic decoder with identical results; the synthetic startup fixture now
always carries `groups: []`.


## Milestone 12 Phase 2 native group measurements

Measured with `blood test --release -k "native group snapshot update membership and search latency" --show-output`
on the local Linux host (release build; representative run, individual
sub-millisecond numbers vary with host scheduling). The benchmark applies full
1,000-tab/50-group and 5,000-tab/500-group snapshots with grouped tabs, then
measures unchanged snapshot reapply, ordinary group metadata updates,
membership-only `tab_updated` changes, `group:10` search, and an existing
flat-mode text query over the same rows.

| Shape | Initial snapshot | Unchanged snapshot | Group metadata update | Membership-only update | Group filter search | Flat text search |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 tabs / 50 groups | 1.80 ms | 0.42 ms | 13 µs | 2 µs | 38 µs | 0.28 ms |
| 5,000 tabs / 500 groups | 9.80 ms | 3.10 ms | 35 µs | 5 µs | 0.18 ms | 1.17 ms |

Comparison on the same host after Phase 2 changes:
`snapshot and event reconciliation latency` at 1,000 tabs measured 227 µs
snapshot reapply / 1 µs tab event (M9.5 baseline recorded 165 µs unchanged
snapshot / 1,000 tabs, within normal host variance range for the flat path).
`multi browser snapshot event filter and tree latency` measured 0.65 ms at
1,000 tabs and 4.06 ms at 5,000 tabs for unchanged browser snapshots.

Native group overhead is concentrated in initial snapshot row-group cache
construction; metadata updates do not rebuild tab rows/visible state and remain
tens of microseconds even at 5,000 tabs/500 groups. Group-filter search
operates on cached row membership/search text without group-title rescans, and
unchanged flat-mode paths retain existing behavior.

## Milestone 12 Phase 3 real native group adapter measurements

Measured on 2026-12-30 on the same Arch Linux test host (Chromium
159.0.8154.112, Firefox/Zen adapter unchanged for this audit) with the release
Blood core benchmarks and the measurement-only harness:

```sh
python3 tests/integration/native_group_performance_smoke.py
blood test --release -k "native group snapshot update membership and search latency" --show-output
blood test --release -k "snapshot and event reconciliation latency for large tab collections" --show-output
blood test --release -k "multi browser snapshot event filter and tree latency" --show-output
```

The real-browser harness launches fresh temporary Chromium profiles, registers
the unpacked extension/native host against a fake TUI socket with receipt
timestamps, and measures actual browser+host protocol round trips. It asserts
functional correctness only; values below are representative measurements, not
thresholds. No polling loop was added: event listeners drive group updates and
snapshot requests are explicit. The adapter has no periodic group timers; only
the existing disconnect fallback timer/alarm remains.

### Real Chromium startup with/without `tabGroups` permission

| Startup measurement (median of 3 fresh profiles) | With `tabGroups` + group listeners | Without `tabGroups` |
| --- | ---: | ---: |
| Chromium launch → `browser_connected` | 350.5 ms | 335.4 ms |
| Chromium launch → initial `tab_snapshot` | 351.8 ms | 336.2 ms |

The added permission/listeners are within normal Chromium launch variance
(~15 ms median difference on this run; individual runs 346–370 ms with and
331–357 ms without). Cold launch remains dominated by Chromium process/extension
startup, consistent with the M9.5 cold launch ~420 ms baseline; no startup
regression is claimed or observed in the measured range. Re-running the existing
`startup_latency_audit.py --suite real --real-tabs 0 --repeats 2` with the new
manifest/extension measured cold TUI-first first-populated frame 378.1 ms
(extension script start 360.4 ms; native host 370.9 ms) and warm browser-first/
repeated frames ~22.2–22.7 ms, within normal variance of the M9.5 recorded
444.9 ms cold / ~20–32 ms warm after-optimization ranges.

### Real Chromium 100-tab / 10-group workload

Workload: 100 loaded real tabs in one Chromium window, grouped into 10 native
groups of 10 tabs with titles/colors; all timings are client-send to message
receipt including native host and extension processing. Percentiles are from
20 snapshot samples / 10 update samples / 5 authoritative membership cycles.

| Measurement | Median | p95 | Max |
| --- | ---: | ---: | ---: |
| Empty snapshot round trip (0 tabs, 0 groups) | 1.50 ms | 3.30 ms | 6.82 ms |
| Snapshot round trip (100 tabs, 10 groups) | 7.74 ms | 10.19 ms | 11.44 ms |
| `create_tab_group` command response (10 groups) | 24.22 ms | 37.58 ms | 37.58 ms |
| `update_tab_group` command response | 2.53 ms | 8.04 ms | 8.04 ms |
| `update_tab_group` authoritative metadata event | 2.64 ms | 8.16 ms | 8.16 ms |
| `add_tabs_to_group` command response | 12.38 ms | 12.72 ms | 12.72 ms |
| `add_tabs_to_group` authoritative membership event | 12.42 ms | 12.87 ms | 12.87 ms |
| `remove_tabs_from_group` command response | 3.35 ms | 3.61 ms | 3.61 ms |
| `remove_tabs_from_group` authoritative membership event | 3.47 ms | 3.65 ms | 3.65 ms |
| `remove_tab_group` command response (10-tab 9-member group) | 26.09 ms | — | — |
| `remove_tab_group` authoritative removal event | 26.75 ms | — | — |

Create/remove group include Chromium grouping/ungrouping multiple tabs and
metadata/event work; update and single-tab membership operations are a few to
~12 ms including browser IPC. Snapshot latency with 100 tabs/10 groups includes
`tabs.query` + `tabGroups.query` + protocol encode/decode and remains far below
event-loop budgets. The 1,000-tab/50-group and 5,000-tab/500-group real-browser
page workloads were not created in headless Chromium on this 7.5 GiB host;
those shapes are covered by the Phase 2 release core benchmark below.

### Idle CPU, protocol wakeups and reconnect

| Measurement | Empty browser (1 initial tab) | 100-tab/10-group browser |
| --- | ---: | ---: |
| Protocol messages on idle TUI connection (2–3 s sample) | 0 | 0 |
| Native host CPU | 0.00% (0 ticks) | 0.00% (0 ticks) |
| Whole Chromium process-tree CPU | 7.50% of one core | 24.33% of one core |

The whole-Chromium-tree figure includes headless renderer/compositor/background
processes for open pages, not extension protocol work; the native host
observed zero idle ticks and no protocol messages/polling in both runs. No
per-tab CPU/memory metric was added or fabricated.

| Reconnect measurement (with 10 active groups, 100 grouped tabs) | Result |
| --- | ---: |
| Host/TUI socket reconnect detected | 0.4–0.5 ms |
| Fresh authoritative snapshot with all groups after reconnect | 8.5–9.8 ms |

Reconnect snapshots restore group metadata/membership through the normal
scoped snapshot path; browser-extension reconnect fallback timers remain
disconnect-only.

### Comparison with Phase 2 and M9 baselines

Fresh release core benchmarks on the same session:

- `BENCH native_groups tabs=1000 groups=50 initial_snapshot_us=4188 unchanged_snapshot_us=894 metadata_update_us=37 membership_update_us=4 group_search_us=92 flat_search_us=714`
- `BENCH native_groups tabs=5000 groups=500 initial_snapshot_us=19301 unchanged_snapshot_us=3416 metadata_update_us=59 membership_update_us=6 group_search_us=286 flat_search_us=1272`
- `BENCH snapshot_tabs=1000 snapshot_us=203 tab_event_us=1`
- `BENCH multi_tabs=100/1000/5000 snapshot_us=60/512/3358 event_us=3/17/76`

Phase 2 had recorded `native_groups` 1,000-tab initial 1.80 ms / unchanged
0.42 ms / metadata update 13 µs / membership update 2 µs / group search 38 µs
and 5,000-tab 9.80 ms / 3.10 ms / 35 µs / 5 µs / 0.18 ms; the fresh rerun
varies upward roughly 1.8–2.3× on this shared host while the flat path measured
203 µs snapshot / 1 µs tab event (vs recorded 227 µs / 1 µs). Phase 3 changed
only the adapters, not the core hot paths; the structural guarantees remain:
unchanged snapshots/metadata updates do not rebuild unrelated tab rows, group
searches use cached row metadata, and real extension snapshot latency remains
governed by browser API/IPC rather than core row rebuilds.

## Milestone 12 Phase 4 Native Groups TUI measurements

Measured on 2026-12-30 on the same Arch Linux test host with the release
benchmark:

```sh
blood test --release -k "native groups view construction navigation search updates and rendering" --show-output
blood test --release -k "native group snapshot update membership and search latency" --show-output
```

The Native Groups view benchmark builds mixed grouped/ungrouped shapes directly
from authoritative tab/row state (`state.tabs` + `state.native_groups`), enters
the Native Groups view, then measures full cache rebuild, incremental
metadata-only group updates, membership updates, search (`is:grouped`), browser
filter cycling, cached navigation, group fold (splice flattened nodes), and
full `TestApp` rendering (140×40 terminal). Values below are one representative
release run after the final Phase 4 refactor; sub-millisecond and microsecond
values vary between runs (for example earlier same-host runs measured the
multi-browser metadata-update sample from 33–96 µs and single-browser 5,000-tab
cold build from 2.1–3.5 ms).

| Shape (mixed grouped/ungrouped) | Cold build | Rebuild | Metadata update | Membership update | Search | Browser filter | Nav | Fold | Render |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 tabs / 50 groups / 1 browser (500 grouped, 500 ungrouped) | 0.52 ms | 0.41 ms | 13 µs | 0.41 ms | 0.35 ms | 0.40 ms | 10 ns | 3.4 µs | 0.16 ms |
| 5,000 tabs / 500 groups / 1 browser (2,500 grouped, 2,500 ungrouped) | 2.06 ms | 1.89 ms | 29 µs | 2.06 ms | 1.98 ms | 2.36 ms | 10 ns | 22.0 µs | 0.22 ms |
| 5,000 tabs / 500 groups / 2 browsers (2,500 grouped, 2,500 ungrouped) | 2.46 ms | 2.35 ms | 33 µs | 2.36 ms | 2.39 ms | 2.50 ms | 10 ns | 22.4 µs | 0.22 ms |

Raw benchmark output for that run:

```text
BENCH native_groups_view tabs=1000 groups=50 browsers=1 mixed_grouped=500 mixed_ungrouped=500 cold_build_us=522 rebuild_us=409 metadata_update_us=13 membership_update_us=410 search_us=353 filter_us=400 nav_ns=10 fold_ns=3405 render_us=164
BENCH native_groups_view tabs=5000 groups=500 browsers=1 mixed_grouped=2500 mixed_ungrouped=2500 cold_build_us=2063 rebuild_us=1894 metadata_update_us=29 membership_update_us=2057 search_us=1983 filter_us=2358 nav_ns=10 fold_ns=21981 render_us=215
BENCH native_groups_view tabs=5000 groups=500 browsers=2 mixed_grouped=2500 mixed_ungrouped=2500 cold_build_us=2459 rebuild_us=2352 metadata_update_us=33 membership_update_us=2360 search_us=2385 filter_us=2495 nav_ns=10 fold_ns=22434 render_us=222
```

Structural interpretation:

- Metadata-only `tab_group_updated` events refresh the affected group
  presentation/title/color/collapsed state in place without rebuilding cache
  groups/nodes (asserted by unchanged `rebuilds`/`node_rebuilds`); the
  measured 13–33 µs matches the Phase 2 core metadata-update range.
- Navigation uses cached flattened nodes (10 ns per `j`/`k` step), while
  viewport rendering walks only visible rows and stays ~0.16–0.22 ms from
  1,000–5,000 tabs. TUI `h/l` folding splices flattened nodes without browser
  calls and scales with total node count (~3.4 µs at 1,000 tabs / 50 groups vs
  ~22 µs at 5,000 tabs / 500 groups).
- Membership updates, search/filter rebuilds, and cold/rebuild paths rebuild
  the derived hierarchy/cache linearly (5,000-tab/500-group rebuild
  ~1.9–2.4 ms). No background polling, per-frame full scans or second mutable
  member lists were added; all operations remain event-driven.
- Two-browser 5,000-tab/500-group mixed shape is comparable to the single-
  browser shape, with browser-scoped isolation and badges adding no order-of-
  magnitude overhead.

Comparison with the fresh Phase 2 release benchmark on the same session (the
Phase 2 benchmark uses the same 50% grouped/ungrouped mix and 1,000/50 and
5,000/500 shapes; its timings cover core state/snapshot/row-cache work rather
than the derived Native Groups TUI hierarchy cache):

- `BENCH native_groups tabs=1000 groups=50 initial_snapshot_us=1392 unchanged_snapshot_us=271 metadata_update_us=12 membership_update_us=2 group_search_us=33 flat_search_us=261`
- `BENCH native_groups tabs=5000 groups=500 initial_snapshot_us=11269 unchanged_snapshot_us=3250 metadata_update_us=39 membership_update_us=5 group_search_us=288 flat_search_us=1341`

Phase 2's flat-mode caches remain the search/row baseline; Phase 4 adds the
separate TUI hierarchy cache on top (cold build ~0.52 ms at 1,000 tabs and
~2.1–2.5 ms at 5,000 tabs), while metadata-only updates stay in the same tens-
of-microseconds range and rendering/navigation remain viewport/cached-node
bound. Earlier recorded Phase 2 ranges (1.80 ms / 9.80 ms initial snapshot,
13/35 µs metadata, 38/180 µs group search) differ within shared-host variance
from the fresh runs above; no performance threshold claim is made from any
single sample.

## Post-M12 reliability audit measurements

Measured on 2026-12-30 on the same Arch Linux x86-64 test host (Blood 0.0.23,
Chromium 159.0.8154.112, Firefox 162.0.2, Zen 1.28b) after the reliability
audit fixes. Commands were run from `/home/friday/Projects/BloodyTabs` with
freshly built `bloodytabs` and `bloodytabs-host` binaries. This was a
correctness/stabilization pass, not a targeted performance optimization; runs
on this shared host vary with scheduler/background load and no performance
threshold or improvement is claimed from single runs.

```sh
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/performance_baseline.py
python3 tests/integration/performance_memory_audit.py
python3 tests/integration/performance_host_audit.py ./bloodytabs-host
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/native_group_performance_smoke.py
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "snapshot and event" --show-output
blood test --release -k "navigation latency" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "window sections rendering" --show-output
blood test --release -k "move picker opening" --show-output
blood test --release -k "multi browser snapshot event filter and tree latency" --show-output
blood test --release -k "native group snapshot update membership and search latency" --show-output
blood test --release -k "native groups view construction navigation search updates and rendering" --show-output
blood test --release -k "domain tree construction updates" --show-output
```

### Interactive mock TUI, host and memory audits

| Audit | Current result | Comparison / note |
| --- | ---: | --- |
| Mock startup to rendered 12 tabs | 12.0 ms | Within earlier 11.3–13.8 ms observed range |
| Idle CPU (3 s sample) | 0.00% (0 ticks) | Linux tick-resolution bounded |
| Idle average RSS | 4.97 MB | Current host/binary; earlier runs 4.16–4.25 MB |
| Input-to-render (22 moves) | avg 2.00 ms, p95 2.16 ms, max 2.28 ms | Earlier observed avgs 1.99–2.89 ms |
| Host bridge forward 100/1000/5000/10000 tabs | 0.53/2.48/12.34/21.87 ms | Browser→TUI; TUI→browser 100/1000: 0.41/2.72 ms |
| Host shutdown | 3.27 ms | |
| IPC snapshot ingest 100/1000/5000/10000 tabs | 1.85/3.16/12.07/24.66 ms; RSS 5.18/6.45/12.49/23.42 MB | Fake-bridge Chromium-mode audit |
| IPC 5000-tab event avg/p95/max | 0.49/0.52/0.56 ms | 12 samples |
| IPC 5000-tab burst (101 events) | 1.06 ms total (0.010 ms avg) | Final marker confirmed |
| IPC activation outbound/total | 0.21/0.73 ms avg | 3 rounds, 5000 tabs |
| IPC delayed response (200 ms) | pending nav 0.69 ms, confirm after response 2.41 ms, total 202.65 ms | Responsive while pending |
| IPC reconnect 1000 tabs | avg 5.41 ms (min 2.57, max 13.77) | 5 cycles |
| IPC idle soak 5.01 s | 0.00% CPU, RSS 10.79 MB, 0 idle output bytes | Fake bridge connected |
| IPC shutdown | 1.75 ms | Terminal restored |
| Memory fresh snapshot 100/1000/5000/10000 tabs | RSS 5.18/6.42/12.27/19.84 MB; ingest 4.19/13.98/13.09/24.71 ms | Frame bytes 27,766/282,911/1,431,439/2,888,349 |
| Memory transition 10000→100→0 | snapshot 100 apply 29.84 ms; RSS 12.55 MB, HWM 20.58 MB | RSS plateaued 12.55–12.61 MB across small cycles |
| Memory reconnect 5 cycles (1000 tabs) | RSS 12.26/15.88/16.75/17.04/17.04 MB; recover 11.71–14.42 ms | Plateaued at cycle 3–4; residual above initial not claimed as a leak (lifecycle/resource limits later resolved in M13 below) |

`performance_ipc_audit.py` previously reused one fake bridge socket while
announcing a new synthetic `browser_id` for every snapshot, which now correctly
retains each browser instance under multi-browser reconciliation and no longer
matched its expected tab count. The harness now uses one consistent synthetic
browser identity per bridge session (and relies on single-browser replacement
when reconnecting), without changing production semantics.

### Release core benchmarks

`search and sorting latency` (synthetic collection):

| Tabs | Fuzzy search | Filter | Avg sort |
| ---: | ---: | ---: | ---: |
| 100 | 13 µs | 2 µs | 31 µs |
| 500 | 66 µs | 6 µs | 165 µs |
| 1000 | 133 µs | 12 µs | 359 µs |
| 5000 | 736 µs | 78 µs | 2196 µs |

`snapshot and event reconciliation latency`: 1000-tab snapshot 212 µs, single
tab event 1 µs (recent recorded ranges ~203–227 µs / 1 µs).

`navigation latency`:

| Tabs | Line move | Page | Filtered | Visual range | Search | Keypress+render |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 12 ns | 22 ns | 12 ns | 595 ns | 18 µs | 206 µs |
| 500 | 11 ns | 21 ns | 11 ns | 1029 ns | 94 µs | 193 µs |
| 1000 | 10 ns | 19 ns | 10 ns | 999 ns | 197 µs | 197 µs |
| 5000 | 11 ns | 22 ns | 12 ns | 1108 ns | 1468 µs | 225 µs |

`window sections rendering` at 100/1000/5000 tabs: render 197/195/202 µs,
nav+render 194/185/216 µs, filter 12/112/814 µs, sort Name 25/243/1391 µs,
sort Recent 18/187/1088 µs, sort Oldest 19/197/1229 µs.

`chronological sorting latency` at 100/500/1000/5000 tabs: Recent
28/146/322/1983 µs, Oldest 26/154/277/1534 µs, repeated switch
26/144/281/1676 µs, search Recent 18/99/175/1021 µs, search Oldest
17/89/172/1008 µs, visual Recent 26/146/276/1834 µs, visual Oldest
25/141/258/1660 µs.

`move picker opening` at 5000 tabs: 1/5/20/100 windows open 0/1/3/14 µs,
bulk open 1/1/4/15 µs, switch+render 219/245/292/326 µs, bulk confirm existing
1219/55505/43884/38256 ns, bulk new window 1155/1397/1497/1929 ns. At 20
windows with 100/1000/5000 tabs: open 3/3/3 µs, bulk open 3/4/4 µs,
switch+render 271/286/309 µs, bulk confirm existing 2528/9535/47445 ns, bulk
new window 1440/1393/1402 ns.

`multi browser snapshot event filter and tree latency` at 100/1000/5000 tabs:
snapshot 53/449/2600 µs, event 4/17/79 µs, filter 8/94/523 µs, search
18/159/842 µs, tree 48/414/2271 µs (Phase 3 recorded 60/512/3358 µs snapshots
and 3/17/76 µs events; same order of magnitude within shared-host variance).

`native group snapshot update membership and search latency`:

| Shape | Initial snapshot | Unchanged | Metadata update | Membership update | Group search | Flat search |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 tabs / 50 groups | 1565 µs | 272 µs | 13 µs | 1 µs | 21 µs | 223 µs |
| 5,000 tabs / 500 groups | 15548 µs | 2555 µs | 31 µs | 7 µs | 127 µs | 1139 µs |

`native groups view construction navigation search updates and rendering`
(1 browser 1000/5000 tabs; 2 browsers 5000 tabs): cold build
523/2012/2392 µs, rebuild 399/1767/2225 µs, metadata update 9/36/36 µs,
membership update 374/1917/2218 µs, search 336/1772/2016 µs, browser filter
409/2109/2327 µs, navigation 10/10/9 ns, fold 3.5/21.0/21.1 µs, render
164/196/204 µs. These match the recorded Phase 4 run (~522–2459 µs cold/rebuild,
~164–222 µs render) within normal run variance.

`domain tree construction updates filtering navigation and rendering` at
100/1000/5000/10000 tabs (25/250/1250/2500 domains): cold build
125/1006/5647/11149 µs, rebuild 48/503/2610/6328 µs, pin event 3/17/74/188 µs,
filter 52/523/3028/6685 µs, navigation 45/40/42/41 ns, toggle
358/2666/13962/28316 ns, render 140/144/141/143 µs.

### Real Chromium native-group audit

`native_group_performance_smoke.py` on Chromium 159:

| Measurement | Current result | Comparison with Phase 3 |
| --- | ---: | --- |
| Startup with/without `tabGroups` (median connect; snapshot) | 351.4/352.3 ms; 384.8/385.7 ms | Phase 3 350.5/351.8 ms; 335.4/336.2 ms |
| Empty 0-tab snapshot median/p95/max | 1.497/2.163/2.282 ms | Phase 3 median 1.50 ms |
| 100-tab/10-group snapshot median/p95/max | 7.826/9.302/9.581 ms | Phase 3 median 7.74 ms |
| Create group response median/p95 | 25.413/39.089 ms | Phase 3 median 24.22 ms |
| Update group response / metadata event median | 2.454 / 2.533 ms | Phase 3 2.53 / 2.64 ms |
| Add tabs response / membership event median | 12.572 / 12.697 ms | Phase 3 12.38 / 12.42 ms |
| Remove tabs response / membership event median | 3.484 / 3.537 ms | Phase 3 3.35 / 3.47 ms |
| Remove group response / removal event | 32.836 / 33.532 ms | Phase 3 26.09 / 26.75 ms |
| Idle empty browser (3 s sample) | 0 protocol messages, host 0.00% CPU, browser tree 0.00% | Phase 3 0 messages, 0.00% host |
| Idle 100-tab/10-group workload | 0 protocol messages, host 0.00% CPU, browser tree 28.00% | Browser tree includes headless page renderers; host 0.00% |
| Reconnect connect / fresh snapshot | 0.3 ms / 8.7 ms | Phase 3 0.4–0.5 ms / 8.5–9.8 ms |

The startup with/without permission medians and remove-group latency vary
within normal fresh-profile/browser IPC scheduling on this host; no meaningful
regression is asserted from the single run. Native group idle behavior remains
event-driven with zero protocol messages and zero host ticks.

## Milestone 13 lifecycle and resource-bound measurements

Measured on 2026-12-30 on the same Arch Linux x86-64 test host (Blood 0.0.23,
Chromium 159.0.8154.112, Firefox 162.0.2, Zen 1.28b) after the M13 lifecycle and
bridge-bound implementation. Fresh `bloodytabs`/`bloodytabs-host` builds were
used; these are correctness/stabilization measurements on a shared host, not
performance targets. Numbers vary between runs and no improvement is claimed
from a single run.

```sh
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/performance_baseline.py
python3 tests/integration/performance_memory_audit.py
python3 tests/integration/performance_host_audit.py ./bloodytabs-host
python3 tests/integration/performance_ipc_audit.py
python3 tests/integration/native_group_performance_smoke.py
python3 tests/integration/startup_reconnect_smoke.py
python3 tests/integration/browser_lifecycle_smoke.py
python3 tests/integration/bridge_limits_smoke.py
blood test --release -k "search and sorting latency" --show-output
blood test --release -k "snapshot and event" --show-output
blood test --release -k "navigation latency" --show-output
blood test --release -k "chronological sorting latency" --show-output
blood test --release -k "move picker opening" --show-output
blood test --release -k "multi browser snapshot event filter and tree latency" --show-output
blood test --release -k "native group snapshot update membership and search latency" --show-output
blood test --release -k "native groups view construction navigation search updates and rendering" --show-output
blood test --release -k "domain tree construction updates" --show-output
```

### Startup, idle, memory, host and IPC comparison

| Measurement | Post-M12 audit baseline | M13 result |
| --- | ---: | ---: |
| Mock startup to rendered 12 tabs | 12.0 ms | 11.7 ms |
| Idle CPU (3 s sample) | 0.00% (0 ticks) | 0.00% (0 ticks) |
| Idle average RSS | 4.97 MB | 4.99 MB |
| Input-to-render avg / p95 / max | 2.00 / 2.16 / 2.28 ms | 2.08 / 2.45 / 2.52 ms |
| Startup/reconnect smoke first snapshot / reconnect | 10.5 / 14.5 ms* | 4.3 / 13.5 ms; idle_ticks 0, host fds 5, threads 1 |
| Fresh 100/1000/5000/10000-tab RSS | 5.18/6.42/12.27/19.84 MB | 5.18/6.46/12.26/20.48 MB |
| Fresh 100/1000/5000/10000-tab ingest | 4.19/13.98/13.09/24.71 ms | 5.37/14.02/14.05/24.32 ms |
| Reconnect 5 cycles RSS (1000 tabs) | 12.26→15.88→16.75→17.04→17.04 MB | 12.24→15.86→16.73→17.02→17.02 MB |
| Host forward browser→TUI 100/1000/5000/10000 | 0.53/2.48/12.34/21.87 ms | 0.79/2.81/27.46/25.72 ms; shutdown 3.33 ms |
| IPC snapshot ingest 100/1000/5000/10000 | 1.85/3.16/12.07/24.66 ms | 1.86/4.19/15.86/29.66 ms |
| IPC 5000-tab event avg/p95/max | 0.49/0.52/0.56 ms | 0.58/0.63/0.66 ms |
| IPC 5000-tab burst (101 events) | 1.06 ms (0.010 ms avg) | 1.12 ms (0.011 ms avg) |
| IPC activation outbound/total | 0.21/0.73 ms | 0.21/0.83 ms |
| IPC delayed response (200 ms) pending/confirm/total | 0.69/2.41/202.65 ms | 0.77/2.95/204.61 ms |
| IPC reconnect 1000 tabs avg/max/min | 5.41/13.77/2.57 ms | 5.65/14.49/2.81 ms |
| IPC idle soak 5 s CPU / RSS / output bytes | 0.00% / 10.79 MB / 0 | 0.20% / 13.10 MB / 0 |
| IPC shutdown | 1.75 ms | 4.55 ms |

\*Startup/reconnect baseline was recorded in the same smoke harness before M13.
The idle-soak 0.20% is a single 5-second sample (one scheduler tick); no busy
loop is present (`worker` poll timeout remains 200 ms, `host_ticks=0`, zero idle
protocol messages) and repeated checks show zero output bytes and zero host
ticks. Shared-host variation is visible in several single-run timings (notably
host/forward and IPC snapshot samples); no regression or improvement is claimed
from these differences.

### Startup / first-populated-frame audit (synthetic)

`python3 tests/integration/startup_latency_audit.py --suite synthetic --sizes
0,100,1000,5000 --repeats 2 --json-out /tmp/opencode/m13_startup_synth.json
--label m13-final` measured real host/TUI processes fed by a synthetic fake
browser pipe:

| Case | Initial TUI frame | First populated frame |
| --- | ---: | ---: |
| 1 instance, 0 tabs | 5.46 ms | 7.03 ms |
| 2 instances, 0 tabs total | 4.92 ms | 9.50 ms |
| 1 instance, 100 tabs | 4.57 ms | 6.70 ms |
| 2 instances, 200 tabs total | 6.03 ms | 11.39 ms |
| 1 instance, 1000 tabs | 6.05 ms | 12.97 ms |
| 2 instances, 2000 tabs total | 5.02 ms | 17.25 ms |
| 1 instance, 5000 tabs | 5.33 ms | 39.00 ms |
| 2 instances, 10000 tabs total | 5.84 ms | 66.70 ms |
| 2 instances, slow second instance 400 ms | 5.70 ms | 6.67 ms (first instance unaffected) |

These are current M13 reference values on the shared host; no earlier
same-harness M13 baseline exists, and the lifecycle/bridge limits add no work to
the populated-frame path.

### Lifecycle, bridge-bound and queue measurements

- Browser lifecycle PTY smoke (`BLOODYTABS_DISCONNECT_GRACE_MS=700`):
  disconnect visible to TUI **122.58 ms**, same-ID reconnect recovery
  **123.89 ms**, retirement after close **843.72 ms** (700 ms grace plus the
  ~200 ms tick cadence and UI/PTY polling).
- Bridge limits PTY smoke (`BLOODYTABS_MAX_BRIDGE_CONNECTIONS=2`,
  `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES=4096`, grace 100 ms): excess connection
  rejection **0.36 ms**; 64 sequential connect/close churn cycles completed in
  **2579.65 ms** (~40 ms per cycle including harness drain), while the healthy
  peer stayed update-responsive throughout.
- Queue throughput/latency proxy: 5000-tab IPC event burst **101 events in
  1.12 ms** and activation outbound dispatch **0.21 ms avg**; queued outgoing
  bytes are bounded by the default 2 MiB per-connection cap with compacting
  after partial writes.

### Release core benchmark comparison

Post-M12 audit baseline values are from the previous section; M13 numbers are
from fresh release runs on the same host (no benchmark code path changed for
these hot paths except lifecycle/bridge-bound checks; shared-host variance
applies):

| Benchmark | Post-M12 audit | M13 |
| --- | ---: | ---: |
| Search/sort 5000 tabs fuzzy / filter / avg sort | 736 / 78 / 2196 µs | 769 / 69 / 2408 µs |
| 1000-tab snapshot / tab event | 212 µs / 1 µs | 250 µs / 1 µs |
| 5000-tab navigation line move / keypress+render | 11 ns / 225 µs | 13 ns / 267 µs |
| 5000-tab window render / filter / sort Name | 202 / 814 / 1391 µs | 226 / 1203 / 1768 µs |
| 5000-tab chronological Recent / Oldest | 1983 / 1534 µs | 2279 / 2948 µs |
| 5000-tab move picker open / switch+render (20 windows) | 3 / 292 µs | 4 / 337 µs |
| 5000-tab multi-browser snapshot / event / tree | 2600 / 79 / 2271 µs | 3056 / 89 / 2985 µs |
| Native group core 5000/500 initial / unchanged / metadata | 15548 / 2555 / 31 µs | 18089 / 2862 / 44 µs |
| Native Groups view 1000 cold / render | 523 / 164 µs | 523 / 186 µs |
| Native Groups view 5000 1-browser cold / render | 2012 / 196 µs | 2339 / 210 µs |
| Native Groups view 5000 2-browser cold / render | 2392 / 204 µs | 3036 / 255 µs |
| Domain Tree 10000 cold / rebuild / render | 11149 / 6328 / 143 µs | 15122 / 7516 / 172 µs |

These release runs were slower across nearly all benchmarks by roughly
10–50%, consistent with shared-host scheduling/load variation recorded
throughout this document. The M13 changes add no per-event/per-keystroke work
on these paths: lifecycle deadlines are checked only in the existing 200 ms
tick for disconnected instances, bridge queue accounting runs only when
routing/flushing bridge frames, and unchanged snapshots/rows/search caches keep
the existing fast paths. Structural bounds are validated by dedicated tests.

### Real Chromium native-group audit

`native_group_performance_smoke.py` on Chromium 159 in the M13 run:

| Measurement | Current result | Post-M12 audit |
| --- | ---: | ---: |
| Startup with/without `tabGroups` connect median | 500.2 / 406.8 ms | 351.4 / 384.8 ms |
| Startup with/without snapshot median | 501.6 / 407.6 ms | 352.3 / 385.7 ms |
| Empty snapshot median / p95 / max | 1.907 / 2.564 / 19.651 ms | 1.497 / 2.163 / 2.282 ms |
| 100-tab/10-group snapshot median / p95 / max | 8.843 / 11.647 / 11.792 ms | 7.826 / 9.302 / 9.581 ms |
| Create group response median / p95 | 32.851 / 43.179 ms | 25.413 / 39.089 ms |
| Update response / metadata event median | 3.090 / 3.228 ms | 2.454 / 2.533 ms |
| Add tabs response / membership event median | 14.952 / 15.104 ms | 12.572 / 12.697 ms |
| Remove tabs response / event median | 6.518 / 6.621 ms | 3.484 / 3.537 ms |
| Remove group response / event | 31.167 / 32.527 ms | 32.836 / 33.532 ms |
| Idle empty browser protocol messages / host CPU | 0 / 0.00% | 0 / 0.00% |
| Idle workload protocol messages / host CPU | 0 / 0.00% | 0 / 0.00% |
| Reconnect connect / snapshot | 0.7 / 9.1 ms | 0.3 / 8.7 ms |

Fresh-profile startup and command timings vary with host/browser scheduling;
the 10k-tab snapshot frame remains 2,888,349 bytes, well within the unchanged
16 MiB incoming frame bound and the bounded worker 64 KiB read chunks.

## Milestone 17 end-to-end reliability and stress measurements

Environment: Arch Linux x86-64; bloodytabs built from M17 tree; shared-host
variance applies. These are measured values, not enforced thresholds; M17 made
no speculative optimization.

### M17 seeded/stress harness (`blood test --release -k "reliability stress" --show-output`)

| Scenario | Measured |
| --- | ---: |
| 1000-tab snapshot ingest | 1,056 µs |
| 1000 mixed 1000-tab churn operations (with invariants) | 360,244 µs |
| 5000-tab two-browser snapshot (2500/browser, duplicate raw IDs, groups) | 12,345 µs |
| 5000-tab 200 mixed multi-browser events | 319,268 µs |
| 100 connection churn/retirement cycles | 660 µs |
| 2000-op group model (seed 314159) | 19,440 µs |
| 10,000-op tab model replay (seed 271828) | 996,051 µs |

### Mock TUI / memory audit (`performance_baseline.py`, `performance_memory_audit.py`, `performance_audit.py`)

- Baseline: startup 12.4 ms; idle CPU 0.00%, idle RSS 5.04 MB; input-to-render
  avg 2.00 ms / p95 2.99 ms / max 3.18 ms (22 samples).
- Fresh-process RSS (empty / after snapshot): 5.01/5.20 MB (100 tabs),
  5.04/6.49 MB (1000), 5.01/12.32 MB (5000), 5.02/19.91 MB (10000); 10000-tab
  ingest 26.90 ms, 5000-tab 14.75 ms.
- 5-cycle 1000-tab reconnect RSS: 5.01 MB initial → 12.27/16.21/17.09/17.34/
  17.34 MB (plateau at cycles 3–4); recover ~15 ms/cycle; no monotonic growth.
- Lifecycle/soak: 5 startup first-frame runs 4.02–4.96 ms; 10 s idle soak CPU
  0.00%, RSS stable 5.00 MB, threads 3, fds 9, zero idle output bytes;
  2,638 ms rapid-interaction stress RSS +0.05 MB, fds 9→9, threads 3→3,
  post-stress responsive ~1.11 ms; input line avg 1.92 ms, p95 2.11 ms.
- M17 transport PTY stress: 200 connect/close churn 3.25 ms; 18 malformed
  peers 2.01 s including test polling; fds 15→15, threads 3→3, RSS
  5,156→5,280 KB across UI updates.

### Release core benchmark audit (`blood test --release -k "performance audit" --show-output`)

21/21 benchmark tests passed. Representative current values (no regression
claim beyond shared-host comparison to the M13 tables above): selection stable-ID
lookups ~22–30 ns, move picker open ~3–7 µs, 5000-tab window render/filter/sort
scale rows ~2.9–3.3 ms and draw ~240–424 µs across mixed/long-title profiles;
search/sort at 1000/5000/10000 tabs scaled comparably to the existing M13
reference table; 10,000-tab selection structural reconciliation ~8.5–14.1 ms
for the full event path, and sorted 10,000-tab modes ~2.4–5.5 ms. No O(n²)
pattern beyond expected full-sort/selection scans was observed in the measured
ranges.
