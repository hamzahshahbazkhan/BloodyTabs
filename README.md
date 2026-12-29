# BloodyTabs

BloodyTabs is a lightweight, keyboard-driven terminal application for managing
real browser tabs. It is written primarily in [Blood](https://blood-lang.org)
and is designed around a browser-independent core, an event-driven protocol and
a fast retained-terminal UI.

It is not a browser automation framework or a system monitor. The goal is a
responsive Vim/Telescope-style tab manager with honest capability reporting,
safe asynchronous operations and minimal runtime overhead.

## Current features

- **Real Chromium tab management:** initial snapshots, live lifecycle events,
  reconnects, and asynchronous commands confirmed by browser events/snapshots.
- **Tab operations:** activate/focus window, close, pin/unpin, discard/sleep,
  wake, move to another window, move to a new window, undo closed tab/window,
  and physical tab reorder (`J`/`K`).
- **Fuzzy search and filters:** title, URL, domain, browser/window metadata and
  status, with `is:pinned`, `is:active`, `is:discarded`/`is:sleeping`,
  `is:audible`, `is:loading`, `domain:` and `window:` operators.
- **Sorting modes:** Manual, Name A-Z/Z-A, Domain, Recent (newest first),
  Oldest (oldest first), Pinned and Active with deterministic ties and missing
  values last.
- **Window sections:** compact one-line per-window headers with stable fallback
  window labels, visible/total tab counts, pinned count, `continued` markers
  under global sorts and text `ACTIVE` markers, while preserving global sorting
  and tab-only navigation.
- **Move picker:** consistent aligned destination rows for existing windows and
  `New Window`, active/count/pinned metadata, full keyboard navigation,
  explicit unavailable-destination warnings, already-destination skip
  reporting and sequential bulk moves that preserve failed selections.
- **Visual selection and Space marks:** Vim-style `v` range selection with
  stable tab-ID tracking across sorting, filtering and tab replacement, plus
  direct visual actions and bulk close/pin/discard/move/reorder.
- **Domain Tree Mode (`t`):** a separate file-explorer-style view grouping tabs
  by browser-scoped registrable domain, with `localhost`/IP/scheme/unknown
  handling, expand/collapse, hierarchy navigation, search/filter-aware counts,
  domain marks and safe group close/pin/unpin/discard/move using the existing
  operation batch/confirmation system. Flat Mode remains the default and keeps
  its own selection/marks across mode switches. See
  [docs/DOMAIN_TREE.md](docs/DOMAIN_TREE.md).
- **Resource monitor (`r`):** Linux browser-process-tree CPU/memory/process
  count via the native host and `/proc`, process sorting, freshness and explicit
  unavailable/estimated/shared labels. Per-tab CPU/memory is not fabricated and
  remains unavailable on Chromium.
- **Mock mode:** deterministic browser/process fixture over the same JSON
  protocol for development and tests without a browser.

## Supported browsers and platforms

| Browser / platform | Status |
| --- | --- |
| Chromium 159, Linux x86-64 | Primary supported target; verified with real headless Chromium integration tests |
| Chromium other versions/platforms | May work, but not currently verified; native-host installation automation is Linux/Chromium only |
| Mock adapter | Cross-platform development/testing mode |
| Firefox / Zen Browser | Planned in Milestone 11 — not implemented yet |
| Domain Tree Mode | Implemented in Milestone 10 |
| Native browser tab groups / action-history popup | Planned in Milestones 12 and 13 — not implemented yet |

## Installation

### Prerequisites

- Linux x86-64 (current verified platform)
- Blood compiler **0.0.23** and Clang 16+ (required by Blood)
- Chromium for real browser mode; Python 3 standard library for integration
  harnesses

Install Blood 0.0.23 using the official installer:

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.23
export PATH="$HOME/.blood/bin:$PATH"
blood --version
```

### Build from source

```sh
cd /path/to/BloodyTabs
blood pkg lock                 # use --offline when dependencies are already cached
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host
```

Generated binaries `bloodytabs` and `bloodytabs-host` are ignored by Git.

### Chromium extension and native host

See [docs/CHROMIUM.md](docs/CHROMIUM.md) for loading `adapters/chromium` as an
unpacked extension, installing the native-messaging host manifest and the
mandatory extension reload procedure after updates. The extension ID is
`hbifdeolpkkkidgfmiolfhppbjnjjbeb`; current extension version is `0.4.1`.

```sh
./scripts/install-chromium-host.sh
```

## Usage

Mock mode (no browser required, default):

```sh
./bloodytabs --mock
# or
blood run -- --mock
```

Chromium mode:

```sh
./bloodytabs --chromium
# optional custom bridge socket shared with Chromium/native host:
./bloodytabs --chromium --socket /tmp/bloodytabs.sock
```

If the TUI starts before Chromium, it shows offline/disconnected state and
connects when the extension/native host connects.

### Keybindings

| Key | Action |
| --- | --- |
| `j`/`k` or arrows | Move selection down/up; in visual mode extend/shrink range |
| `gg` / `G` | Jump to first/last visible result (Home/End also work) |
| `PageUp` / `PageDown` | Move one list viewport with overlap; extends visual range |
| `/` | Search/filter; Enter applies/activates, Esc clears and restores cursor |
| `Enter` | Activate selected tab and focus its browser window |
| `x` | Close selected tab(s); confirms multi-selection close |
| `p` | Pin/unpin selected tab(s) |
| `s` | Discard/sleep eligible selected tab(s) |
| `w` | Wake discarded selected tab |
| `m` | Open move-window picker (existing window or New Window; `j`/`k`/`gg`/`G`/Home/End/PageUp/PageDown navigate, Enter confirms, Esc cancels) |
| `J`/`K` | Move tab/selection down/up in browser order |
| `Space` | Toggle independent multi-selection mark |
| `v` | Toggle visual selection mode; direct `x p s m u J/K` act on range |
| `n` | Cycle sort mode (manual/name/domain/recent ↓/oldest ↑/pinned/active) |
| `u` | Undo last closed tab/window (Chromium `sessions.restore`) |
| `r` | Toggle resource monitor dashboard (`m`/`c`/`t` sort processes) |
| `t` | Toggle Domain Tree Mode (tree: `j/k` move, `h/l` collapse/expand or parent/child, `Enter` toggle/open, `gg/G` first/last, `x/p/s/m` group actions, `Space` mark group/leaf, `w` wake leaf, `n` sort, `Esc` clear search or return to flat) |
| `?` | Toggle help overlay (tree-specific help inside Tree Mode) |
| `Esc` | Cancel overlay/visual/search or clear selection; quit when nothing to cancel |
| `q` / `Ctrl-C` | Quit cleanly and restore terminal |

### Configuration / environment

| Variable | Purpose |
| --- | --- |
| `BLOODYTABS_ADAPTER=mock\|chromium` | Default adapter mode (CLI flags override) |
| `BLOODYTABS_SOCKET=/path/to/sock` | Bridge Unix socket shared by TUI and native host |
| `BLOODYTABS_METRICS_INTERVAL_MS=<ms>` | Linux host metrics sampling interval (default 2000 ms, clamped 500–60000 ms) |
| `BLOODYTABS_CHROMIUM_PROFILE=<profile>` | Profile directory used by `scripts/install-chromium-host.sh` for manifest placement |

No configuration file or persistent preferences are implemented yet.

## Architecture

BloodyTabs keeps application core/state/reconciliation, protocol, browser
adapters, platform metrics and TUI rendering in separated modules:

- `domain/` — browser-independent tab, capability and metric models
- `protocol/` — versioned v1 JSON protocol and validation
- `core/` — state, event reconciliation, search, selection/visual mode,
  operations/move coordination and metrics presentation logic
- `ui/` — retained TUI rendering, input dispatch and resource dashboard
- `transport/` — native messaging framing, Unix socket bridge, host and worker
- `adapters/chromium/` — thin MV3 Chromium extension
- `adapters/mock/` — deterministic mock transport/fixture/runtime
- `platform/linux/` — Linux `/proc` metrics collector
- `main.blood`, `host_main.blood` — TUI and native-host entrypoints

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the audit, module
dependency direction and rationale. Protocol details are in
[docs/PROTOCOL.md](docs/PROTOCOL.md); domain grouping and tree semantics in
[docs/DOMAIN_TREE.md](docs/DOMAIN_TREE.md); search/sorting in
[docs/SEARCH.md](docs/SEARCH.md); Chromium setup in
[docs/CHROMIUM.md](docs/CHROMIUM.md); performance baseline in
[docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Testing

CI-safe checks and local real-Chromium integration tests are documented in
[docs/TESTING.md](docs/TESTING.md). Basic checks:

```sh
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host
python3 tests/integration/transport_resilience_smoke.py
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_domain_tree_mock_pty_smoke.py
python3 tests/integration/tui_move_picker_mock_pty_smoke.py
```

Real Chromium tests use temporary profiles and headless Chromium; they never
touch a personal browser profile. See [docs/CHROMIUM.md](docs/CHROMIUM.md).

## Roadmap and bugs

- [ROADMAP.md](ROADMAP.md) — preserved project history and upcoming milestones
- [BUGS.md](BUGS.md) — reproduced/fixed issues and known limitations

## Contributing

Development setup, coding conventions, module boundaries, test guidance and
pull-request expectations are in [CONTRIBUTING.md](CONTRIBUTING.md). Security
reporting is in [SECURITY.md](SECURITY.md).

## License

BloodyTabs is licensed under the **MIT License**; see [LICENSE](LICENSE).

**Copyright-holder confirmation is still required:** the `LICENSE` file uses
the placeholder `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` until
the maintainer supplies the legal name/organization. Dependency licensing,
redistribution/notice policy and artifact audit findings are documented in
[docs/LICENSING.md](docs/LICENSING.md).
