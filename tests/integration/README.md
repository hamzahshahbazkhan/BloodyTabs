# Integration Harnesses

Python standard-library only. All real Chromium tests launch a temporary
profile and unpacked extension; never use a personal profile.

## CI-safe (Blood build + host binary + mock PTY)

- `protocol_compat_smoke.py` — protocol/capability and strict extension-validator compatibility
- `release_tooling_smoke.py` — shell/JS/manifest metadata checks, isolated Linux installer/check/uninstall/upgrade safety (symlink/unrelated-file refusal), deterministic unsigned extension packaging, reproducible release-bundle fixture/checksum/content exclusions, and local documentation links; never touches personal config or the repository LICENSE
- `native_host_pipe_smoke.py` — native host framing/bridge + metrics control, malformed TUI frame and TUI write-failure reconnect without host exit
- `transport_resilience_smoke.py` — socket path safety, replaced-socket shutdown preservation, invalid-UTF-8 close/reaccept and worker reconnect after malformed frame
- `browser_lifecycle_smoke.py` — bridge PTY disconnect grace/reconnect/retirement, stale duplicate close suppression, Native Groups updates and new-profile independence
- `bridge_limits_smoke.py` — deterministic connection cap, rapid connect/disconnect churn, oversized/truncated frame cleanup and slow-peer isolation
- `zen_adapter_mock_smoke.py` — deterministic Node mock of the shared Gecko adapter: Zen tracked-tab snapshot union, reconnect/background reload, browser-session ID rotation, explicit close removal, single-window restore focus correction, multi-window restore refusal and inactive-workspace operation guards (skips if `node` is unavailable)
- `adapter_reliability_mock_smoke.py` / `.js` — deterministic Node VM tests for both adapters: move result validation (empty/object/array/index/window), stale queued events across connection replacement, transient negative index normalization and Gecko silent-unpin tab update (skips if `node` is unavailable)
- `reliability_transport_stress.py` — real TUI bridge worker PTY transport stress: 200 connect/close cycles, 18 malformed/invalid-UTF-8/zero-length/truncated/oversized/bad-JSON peers with healthy-peer isolation, and `/proc` fd/thread/RSS measurements before/after
- `tui_mock_pty_smoke.py` — mock TUI operations through a real PTY
- `tui_domain_tree_mock_pty_smoke.py` — Domain Tree mode navigation/collapse/filter/group ops PTY
- `tui_native_groups_mock_pty_smoke.py` — Native Groups mode view switching/navigation/folds/search/overlays/group actions/narrow PTY
- `tui_native_groups_bridge_pty_smoke.py` — Native Groups bridge PTY: failure retry selection, permission-less membership-only, multi-browser filter, offline/reconnect, large hierarchy
- `tui_navigation_mock_pty_smoke.py` — G/gg, Home/End, PageUp/PageDown and filter cursor PTY
- `tui_window_sections_mock_pty_smoke.py` — window headers/counts/active/continued and move/filter PTY
- `tui_move_picker_mock_pty_smoke.py` — move picker rows/navigation/cancel/single+bulk moves/narrow layout PTY

## CI-safe multi-browser/transport smoke

```sh
python3 tests/integration/multi_browser_worker_smoke.py
python3 tests/integration/startup_reconnect_smoke.py
```

`multi_browser_worker_smoke.py` also covers unnamed probe-socket closes and
duplicate same-browser reconnect retirement without a false disconnect.

## Real-browser installer/release validation (local, temporary profiles)

- `release_real_browser_smoke.py [chromium|firefox|zen|all]` — actual Linux installer scripts + real browser + actual BloodyTabs TUI snapshot for fresh install, idempotent reinstall, host-path upgrade, safe uninstall, missing-host recovery, and ambiguous-manifest refusal. Uses isolated temporary HOME/profile/socket directories; Firefox/Zen use temporary developer extension loading without signature-pref changes. Not part of CI; requires installed browser binaries.

## Startup latency audit

```sh
python3 tests/integration/startup_latency_audit.py --suite all \
  --real-tabs 0,10,100 --repeats 3 --sizes 0,10,100,1000,5000
```

Uses `BLOODYTABS_STARTUP_TRACE` and temporary extension instrumentation; no
personal browser data is touched. Results/methodology are recorded in
`docs/PERFORMANCE.md`.

## Local Linux + multi-Chromium profiles

```sh
python3 tests/integration/multi_chromium_profiles_smoke.py
```

Launches two real headless Chromium profiles with the unpacked extension and
native host against one `bloodytabs --multi` PTY session.

## Local Linux + Firefox / Zen Browser

```sh
python3 tests/integration/gecko_adapter_smoke.py firefox
python3 tests/integration/gecko_adapter_smoke.py zen
python3 tests/integration/native_group_gecko_smoke.py firefox
python3 tests/integration/native_group_gecko_smoke.py zen
python3 tests/integration/zen_workspace_smoke.py
python3 tests/integration/gecko_move_reliability_smoke.py firefox
python3 tests/integration/gecko_move_reliability_smoke.py zen
python3 tests/integration/gecko_multi_profile_smoke.py firefox
python3 tests/integration/gecko_multi_profile_smoke.py zen
```

`zen_workspace_smoke.py` verifies Zen workspace snapshot retention, inactive
tab/group operation guards, inactive group update/removal, inactive tab close,
active-workspace pin, and a real browser restart with a fresh session
`browser_id`; it uses only temporary profiles/HOME and local test pages.

Uses temporary profiles/HOME, Marionette temporary extension install and the
real `bloodytabs-host`; no `geckodriver`/`web-ext` dependency. See
`docs/FIREFOX.md` and `docs/ZEN.md`.

## Local Linux + Chromium (requires `chromium` or `CHROMIUM_BIN`)

- `chromium_adapter_smoke.py` — adapter commands/events/reconnect
- `chromium_lifecycle_smoke.py` — real Chromium service-worker target restart (same browser_id + fresh snapshot) and browser process restart (new browser_id + no old state)
- `chromium_move_reliability_smoke.py` — real Chromium clamped pinned-boundary move rejection, grouped cross-window valid frame/ungrouped reconciliation and out-of-range clamped move success
- `native_group_chromium_smoke.py` — real native groups: permission/no-permission capabilities, snapshots, event order, all five commands, cross-window/stale/closure/reconnect, multi-profile isolation
- `stabilization_chromium_smoke.py` — discard/replacement/reorder, background undo with focus/pinned/window checks, window restore metadata, vanished-window bulk restore relocation
- `external_discard_wake_chromium_smoke.py` — external active/background discard wake
- `sort_timestamps_chromium_smoke.py` — real `lastAccessed` snapshot/event/restore timestamps
- `chromium_metrics_smoke.py` — real Linux `/proc` resource metrics + overhead
- `tui_chromium_pty_smoke.py` — basic real Chromium TUI
- `tui_search_sort_chromium_pty_smoke.py` — search/filter/sort PTY
- `tui_operations_chromium_pty_smoke.py` — tab operations PTY
- `tui_stabilization_chromium_pty_smoke.py` — visual/discard/reorder/undo PTY
- `tui_stabilization_controls_pty_smoke.py` — mock PTY for `is:idle`, focus-first Search Enter, `●` single-marker visual unmark, bulk undo and recent-tab cycling
- `tui_multitab_chromium_pty_smoke.py` — visual bulk operations PTY
- `tui_domain_tree_chromium_pty_smoke.py` — Domain Tree grouping/group ops PTY
- `tui_metrics_chromium_pty_smoke.py` — resource dashboard PTY
- `tui_native_groups_chromium_pty_smoke.py` — real Chromium Native Groups TUI: full permission, permission-less membership-only, remove group keeping tabs open, reconnect, multi-profile isolation
- `tui_native_groups_gecko_pty_smoke.py firefox|zen` — real Firefox/Zen Native Groups TUI: full permission, permission-less membership-only, native collapse, reconnect, remove group keeping tabs open

## Measurement-only baseline

- `performance_baseline.py` — mock TUI startup/idle/input-to-render baseline
  (measurement script, no performance threshold assertions)
- `performance_audit.py` — M9.1 lifecycle/input/visual/picker/resource PTY audit
  with idle soak and rapid-interaction stress (measurement-only)
- `performance_ipc_audit.py` — M9.1 fake-bridge Chromium-mode snapshot/event/
  response/delayed-response/reconnect IPC audit against the real TUI
  (measurement-only; synthetic protocol data, not real Chromium)
- `native_group_performance_smoke.py` — real Chromium native group startup,
  snapshot, command/event latency, idle protocol/host CPU, reconnect
  measurement audit (measurement-only; 100-tab/10-group workload)

See `docs/TESTING.md` and `docs/CHROMIUM.md` for commands and setup.
