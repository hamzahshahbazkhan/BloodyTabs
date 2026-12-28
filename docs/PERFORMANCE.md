# BloodyTabs Performance Baseline

This document records a repeatable baseline for Milestone 8.7 / Milestone 9
comparisons. Measurements are actual outputs from the commands below on the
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

`search_bench_tests.blood` (`BENCH` output):

| Tabs | Fuzzy search (`ghpr`) | Filter (`is:pinned domain:github.com`) | Average sort mode |
| ---: | ---: | ---: | ---: |
| 100 | 28 µs | 1 µs | 19 µs |
| 500 | 150 µs | 6 µs | 115 µs |
| 1000 | 271 µs | 11 µs | 232 µs |
| 5000 | 1438 µs | 56 µs | 1476 µs |

## Snapshot and event reconciliation baseline (release)

`event_bench_tests.blood` (`BENCH` output) with a 1000-tab state:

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

## Scope notes

- This baseline covers startup, idle resource usage, input-to-render latency,
  synthetic search/filter/sort, snapshot/tab-event reconciliation and resource
  collector overhead.
- Real Chromium PTY/startup latency with arbitrary browser profiles and
  multi-browser scale are not inferred from these synthetic measurements.
- Future Milestone 9 changes should report before/after numbers using these same
  commands and environment notes.
