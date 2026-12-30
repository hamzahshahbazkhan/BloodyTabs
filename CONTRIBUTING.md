# Contributing to BloodyTabs

Thank you for helping improve BloodyTabs. The project values small,
behavior-preserving changes, honest capability reporting, low runtime overhead
and tests that prove behavior instead of only checking compilation.

## Development setup

Requirements:

- Linux x86-64 for the currently verified real-browser/platform path.
- Blood compiler **0.0.23** and Clang 16+.
- Python 3 (standard library only) for integration harnesses.
- Chromium for real browser integration and PTY tests (optional for core work).
- No Node.js or Python runtime dependency is allowed in the shipped
  application; the application binary and native host are Blood.

Install Blood 0.0.23:

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.23
export PATH="$HOME/.blood/bin:$PATH"
```

Read the local Blood guidance before writing Blood code:

```sh
blood guide
blood guide language
blood guide ownership
blood guide style
blood guide testing
blood guide packages
```

## Repository layout

```text
core/                 Application state/events, operations, selection, move, search, metrics logic
domain/               Tab, capability and metric data models
protocol/             Versioned browser protocol and request tracker
transport/            Native messaging framing, bridge IPC, host and Chromium client worker
adapters/chromium/    Thin MV3 Chromium extension (JS + manifest)
adapters/mock/        Deterministic mock fixture, transport and runtime
platform/linux/       Linux /proc resource collector
ui/                   TUI rendering, input dispatch and resource dashboard
tests/unit/           Blood core/UI/model/operations/selection/stabilization tests
tests/protocol/       Blood protocol and framing tests
tests/mock/           Mock adapter tests
tests/bench/          Search/sort + snapshot/event benchmarks
tests/integration/    Python host/browser/mock PTY/real Chromium harnesses and baseline script
docs/                 Architecture, protocol, browser setup, troubleshooting, search, performance, testing, versioning/licensing
scripts/              Safe Linux host install/check/uninstall, version validation and local packaging helpers
scripts/lib/          Shared native-host manifest safety helpers
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module ownership and
dependency direction.

## Build and test

Run these before committing:

```sh
blood pkg lock --offline   # during normal development after dependencies are cached
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host
```

Useful focused checks:

```sh
blood test -k "some test title substring"
python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host
python3 tests/integration/release_tooling_smoke.py
python3 tests/integration/tui_mock_pty_smoke.py
for f in scripts/*.sh scripts/lib/*.sh; do sh -n "$f"; done
```

Real Chromium/Firefox/Zen tests require installed browsers or overrides
(`CHROMIUM_BIN`, `FIREFOX_BIN`, `ZEN_BIN`) and are run locally/manual with
browser support; see [docs/TESTING.md](docs/TESTING.md),
[docs/CHROMIUM.md](docs/CHROMIUM.md), [docs/FIREFOX.md](docs/FIREFOX.md) and
[docs/ZEN.md](docs/ZEN.md). Never point tests at a personal browser profile or
commit generated profiles/cache/log files. Installer/package tests use only
temporary directories and must never be aimed at real `HOME`/browser config.
Local packaging scripts retain refusal gates for an unresolved copyright
placeholder or missing/empty `THIRD_PARTY_NOTICES.md`; do not create a real
release artifact, tag, or publication without maintainer approval or claim
release readiness.

## Coding conventions

- **Blood-first:** Keep application logic in Blood. JavaScript is only for the
  thin Chromium extension; Python is only for tests/harnesses; shell only for
  installation/quality scripts.
- **Module boundaries:** Domain/protocol must not depend on browser APIs. Core
  must not call Chromium/Firefox-specific code directly. Platform-specific code
  belongs under `platform/`, browser API translation under `adapters/`, and TUI
  rendering/input under `ui/`.
- **Naming/visibility:** Follow Blood idioms from `blood guide naming/style`.
  Exported items/fields use `pub`; internal helpers use `priv`. Sibling files in
  the same package/namespace may call private free functions, but private
  associated methods stay file-local. Avoid creating public exports used only
  by tests; use private free helpers inside the package when appropriate.
- **Performance:** Keep hot paths allocation-conscious. Avoid full-list rebuilds
  or process scans during rendering; state changes should invalidate only what
  is needed. Event handling must remain event-driven with no busy loops or
  blocking browser I/O in the TUI.
- **Formatting:** 4-space indentation for Blood and Python, 2 spaces for
  JavaScript/JSON/YAML, LF line endings, UTF-8. See `.editorconfig`.
- **Protocol compatibility:** Any protocol change must be backwards-compatible
  where possible, documented in `docs/PROTOCOL.md`, covered by protocol tests and
  the static compatibility check. Update mock adapter and Chromium adapter as
  needed; never claim unsupported capabilities.
- **State ownership:** `AppState` in `core/state.blood` is the central state;
  avoid hidden duplicate state in UI or adapters.
- **Errors:** Report failures honestly with user-visible status. Never confirm
  operations optimistically before authoritative browser events/snapshots.

## Branch and commit conventions

- Work from a focused topic branch when possible.
- Use small, independently buildable commits with Conventional Commit messages:
  - `feat(...)`: new user/API functionality
  - `fix(...)`: bug fix
  - `refactor(...)`: structural change without behavior change
  - `perf(...)`: measured performance improvement
  - `test(...)`: tests/benchmarks
  - `docs(...)`: documentation/roadmap/hygiene
  - `build(...)` / `ci(...)`: build, packaging or CI
- Preserve existing history; never rewrite published history or force-push.
- Do not commit generated binaries, temporary browser profiles, secrets or
  personal data. Do not stage `.gitattributes` or lowercase `bugs.md` unless
  explicitly requested by their owner.
- Before committing: inspect `git status`/`git diff`, run relevant checks/tests,
  and stage only task-related files.

## Pull request expectations

- Explain the problem, behavior before/after, and scope.
- List tests run and actual results.
- Include deterministic tests for logic/races and real Chromium integration tests
  when browser behavior changes.
- Update documentation/help/roadmap/bug notes when behavior or supported
  keys/capabilities change.
- Preserve existing tab operations, visual selection, metrics reporting honesty
  and protocol compatibility.
- Confirm no unrelated changes, generated artifacts or licensing problems.

## How to add browser functionality

1. Confirm the browser API exists in the supported browser version; do not
   assume APIs from another browser/OS.
2. Define/update the browser-independent protocol message and capability flag in
   `protocol/protocol.blood` and `domain/tab.blood`; document it in
   `docs/PROTOCOL.md`.
3. Implement translation in the relevant adapter under `adapters/` (for example
   `adapters/chromium/background.js`) keeping the adapter thin.
4. Implement deterministic mock behavior under `adapters/mock/` without faking
   unsupported real capabilities.
5. Handle async command response + authoritative event/snapshot confirmation and
   failure/timeout paths in `core/operations.blood`/`core/move.blood`.
6. Add protocol tests, mock adapter tests, Blood core tests and real-browser
   integration tests where practical. Update protocol compatibility checks and
   documentation.

## How to add tests

- Choose the right location:
  - Core/UI/model/operations/selection/reconciliation logic: `tests/unit/*_tests.blood`
  - Protocol/framing: `tests/protocol/*_tests.blood`
  - Mock adapter: `tests/mock/*_tests.blood`
  - Performance benchmarks: `tests/bench/*_bench_tests.blood`
  - Python host/PTY/real Chromium integration: `tests/integration/*.py`
- Prefer deterministic fixed-clock/virtual-transport tests for races, ordering,
  failures and protocol behavior.
- Real browser tests must use temporary profiles and clean them up.
- Add regression tests for every bug fix and verify no existing behavior breaks.
- Update `docs/PERFORMANCE.md` only with actual measured commands/results.

## License and contributions

BloodyTabs uses the MIT License, Copyright (c) 2026 Hamzah Shahbaz Khan; see
`LICENSE`, [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and
[docs/LICENSING.md](docs/LICENSING.md). Project-owned contributions are made
under the project's MIT licensing; do not relicense third-party components. By
contributing, do not introduce code or assets whose license conflicts with MIT
or without clear provenance, and update third-party notices/license texts where
required for redistribution.
