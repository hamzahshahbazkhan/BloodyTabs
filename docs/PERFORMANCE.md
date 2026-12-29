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

## Scope notes

- This baseline covers startup, idle resource usage, input-to-render latency,
  synthetic search/filter/sort, snapshot/tab-event reconciliation and resource
  collector overhead.
- Real Chromium PTY/startup latency with arbitrary browser profiles and
  multi-browser scale are not inferred from these synthetic measurements.
- Future Milestone 9 changes should report before/after numbers using these same
  commands and environment notes.
