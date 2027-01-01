# <img src="branding/bloodytabs.svg" width="40" height="40" align="absmiddle" alt=""> BloodyTabs

BloodyTabs is a lightweight, keyboard-driven terminal application for managing
real browser tabs. It is written primarily in [Blood](https://blood-lang.org)
and is designed around a browser-independent core, an event-driven protocol and
a fast retained-terminal UI.

It is not a browser automation framework or a system monitor. The goal is a
responsive Vim/Telescope-style tab manager with honest capability reporting,
safe asynchronous operations and minimal runtime overhead.

## Current features

- **Multi-browser tab management:** real Chromium, Firefox and Zen Browser
  adapters (Gecko shared adapter) with multiple simultaneously connected
  browser instances/profiles, independent snapshots/events/connections/pending
  work/metrics, source-attributed concurrent bridge connections, browser-instance
  filtering (`b`) and browser ownership badges (`[chr1]`, `[ffx2]`). A
  persistent compact browser/filter indicator (with hidden other-browser tab
  count and offline marker) remains visible at every supported width,
  including Resource and short-height layouts; `b` is advertised in applicable
  footers; the normal footer carries a restrained right-side full/compact/badge
  browser roster with connection (`●`/`○`) and active-filter markers. Tab leaf
  rows use raw titles without repeated per-tab `[chrN]` prefixes: browser
  boundaries carry `[chr1]`/`[ffx2]` badges, while window headers and
  move-picker source/targets are browser-qualified (`WINDOW chr1:10`) when
  multiple browsers exist. Browser boundaries also use a subtle stable
  per-instance accent color (distinct slots for same-family profiles) that
  never replaces text/badge identity, is stable across refreshes and is
  neutral under `NO_COLOR`/monochrome. Single-browser window labels are
  explicitly local opaque IDs (`WINDOW 10 (local)`), not ordinals. Initial
  snapshots, live lifecycle events, reconnects, and asynchronous commands are
  confirmed by browser events/snapshots. Disconnected instances keep cached
  state during a bounded configurable grace period (default 30 s), recover on
  exact same-ID reconnect, and are deterministically retired afterwards; the
  TUI bridge enforces configurable live-connection (default 16) and per-peer
  queued-byte (default 2 MiB) bounds with slow/malformed-peer isolation.
- **Tab operations:** activate/focus window, close (scope-labelled confirmation
  for group/window/browser/domain batches), pin/unpin, discard/sleep,
  background wake (reloads discarded tab(s) in place without activation or
  focus change, single or bulk batch), move to another window, move to a new
  window, move same-window tabs into existing native groups or a new native
  group from Flat, undo closed tab/bulk/group batches (`u`/footer `u undo`),
  direct browser-stack fallback restore (`U`), and physical tab reorder
  (`J`/`K`; automatically switches to Manual sort so movement is visible). `u`
  uses bounded session history for closes issued through BloodyTabs: restores
  original window/index/pinned state, preserves group membership where
  supported, runs in the background without changing the active tab or focused
  window, keeps browser ownership, survives partial failures with retryable
  remaining history and reports group/unsupported/disconnected limits
  explicitly. If a closed window disappeared, tab-shaped restores are
  relocated into the previously focused existing window instead of leaving an
  unnecessary new window; whole-window restores keep window semantics.
  Browser-native restore is implemented on Chromium, Firefox and Zen
  single-window sessions; Zen refuses multi-window restore honestly because
  default workspace/window sync can mirror restored tabs across windows and add
  placeholders. Skipped/unsupported/failed targets are reported and
  failed selections remain retryable.
- **Fuzzy search and filters:** title, URL, domain, browser/window metadata and
  status, with `is:pinned`, `is:active`, `is:idle`, `is:discarded`/`is:sleeping`,
  `is:audible`, `is:loading`, `is:grouped`, `is:ungrouped`, `group:`, `domain:`
  and `window:` operators. `is:idle` requires browser-reported inactive state
  (`active: false`) that is not discarded, audible or loading; missing/unknown
  active state is not idle, recently-used inactive tabs remain idle, and
  disconnected lifecycle does not fabricate idle. Search is a responsive
  sentence-case bottom command bar with live singular/plural match counts,
  cell-aware caret scrolling for long/CJK/combining queries, and matching
  `Enter Focus first` / `Tab Actions` hints. Invalid filters are distinguished
  from no-match/empty/browser-filter/disconnected states and unambiguous `is:`
  corrections are suggested (for example `is:pin` → `Try is:pinned`). Backspace
  edits the query and exits empty search; first Enter in Search focuses the
  highlighted TUI result (Flat/Tree/Native, including result actions) without
  activating a browser tab and keeps the persistent `Filter` bar; a separate
  second Enter in the normal list explicitly activates/opens it. `Tab` toggles
  the distinct `Actions` result mode so Space/`v`/`x p s m` operate on search
  results without activating them or editing the query; successful actions
  clear completed selection/marks and return to base mode while retaining the
  filter. Esc clears active visual/marks before query/view/mode/quit, with
  priority documented in Help and the command bar always shows the next actual
  Escape action.
- **Deterministic Escape cascade:** modal/sort picker/active search editor →
  active visual range → independent Space marks → persistent search/filter
  query → current view return → application quit; clearing marks leaves the
  current view/query intact and cancelling visual/modal never clears unrelated
  marks.
- **Sorting modes and picker:** Flat: Manual, Name A-Z/Z-A, Domain, Recent
  (newest first), Oldest (oldest first), Pinned and Active; Domain Tree adds
  group tab-count sorting (`count ↓`) and sorts domain groups by the selected
  mode; Native Groups omits Flat-only domain/tree-only count modes. `n` still
  cycles the supported modes per view; uppercase `S` opens a centered **Sort
  tabs** picker with separate applied (`✓`) and highlighted (`▸`) markers,
  `j`/`k`/arrows/Home/End/PageUp/PageDown navigation, Enter to apply once and
  Esc to cancel. Navigating the picker never reorders the list or issues
  browser commands; applying preserves stable selected tab identity, marks,
  query/filter and hierarchy state. The picker scrolls internally on short
  terminals and is never opened from Resource Monitor or text-entry/search
  editing contexts (where `S` remains text). Switching to a view that does not
  support the active sort normalizes it immediately to Manual (shared modes
  are preserved), so the displayed sort always matches actual ordering;
  returning does not resurrect a normalized-away mode. Deterministic ties and
  missing values last.
- **Recent-tab switching:** `Ctrl+Tab` (Kitty/modifyOtherKeys) and `]` move to
  the next older recently used tab across browser instances; `Ctrl+Shift+Tab`
  and `[` reverse through the same bounded event-driven ring. Plain Tab in
  legacy terminals is never treated as Ctrl+Tab; brackets always work.
- **Flat tab display:** the group column shows `G` for a native-group member,
  `?` when membership is unknown, and a blank for ungrouped tabs. Confirmed
  idle tabs have a blank status; other states remain labelled. Physical tab
  positions are shown in Manual order, while global sorts show window ownership.
  At 100 columns or wider, the group name and browser-reported color appear
  when available. Narrow globally sorted lists show the selected tab's window
  in the header when it fits. At 60 columns and 11 rows or more, selection
  feedback shares the context line so marking does not resize the tab list.
- **Window sections:** manual order keeps compact one-line per-window headers
  with visible/total tab counts, pinned count and text `ACTIVE` markers;
  non-manual global sorts omit repeated header/separator rows and show an
  explicit `Win` ownership column at standard widths instead. Labels clarify
  browser-session-local opaque IDs (`WINDOW <short> (local)` single-browser;
  `WINDOW <badge>:<short>` multi-browser), preserving global sorting and
  tab-only navigation.
- **Move picker:** consistent aligned destination rows for existing windows,
  same-browser/same-window native groups (`GROUP [badge] title` in multi-browser
  sessions), `+ New Group`, and one-cell ASCII `+ New Window` (kept last), with
  active/count/pinned metadata, full keyboard navigation, explicit unavailable-
  destination warnings, already-destination skip reporting and sequential bulk
  moves that preserve failed selections. Group destinations are capability- and
  context-gated: mixed-window/cross-browser selections and ambiguous, pending
  or metadata-invalid groups are never offered, and cancellation preserves
  selection and query. No new protocol command was needed (existing
  `add_tabs_to_group`/`create_tab_group` are reused).
- **Visual selection and Space marks:** Vim-style `v` range selection with
  one marked/unmarked marker (`●` when marked, blank when unmarked; no separate
  mark vs visual glyph, shape visible without color), Help marker legends,
  stable tab-ID tracking across sorting, filtering and tab replacement, plus
  direct visual actions and bulk close/pin/discard/move/reorder. One visual pass
  marks the selected range; another pass over an already-marked range unmarks
  it. Parent group/window/browser rows toggle all descendants on Space and show
  the same `●` when any descendant is marked.
- **Domain Tree Mode (`2`):** a separate file-explorer-style view grouping tabs
  by browser-scoped registrable domain, with `localhost`/IP/scheme/unknown
  handling, indentation-only hierarchy (no connector lines), bold group headers
  with `-`/`+` expanded/collapsed markers distinct from the `▸` cursor and
  boundary `[chrN]` browser badges in multi-browser mode, raw leaf titles,
  hierarchy navigation, search/filter-aware counts and collapsed-parent mark/
  visual descendant counts right-aligned without shifting labels, Space marks,
  visual ranges (`v`) over visible tab leaves, one `●`/blank marked language,
  hierarchical group Space toggle (marks/unmarks all descendant tabs), and safe
  close/pin/unpin/discard/move/
  sleep/wake/undo operations driven by explicit marks/visual selection (or selected
  group/leaf when none) through the existing operation batch/confirmation
  system. Domain groups start collapsed; `l`/`Enter`
  expand locally and `H`/`L` collapse/expand all branches for the session.
  Search/filter auto-reveals matching descendants without changing manual
  expansion preferences and clearing restores the prior state. Composite
  browser identities prevent duplicate raw IDs from crossing browsers;
  background wake reloads discarded tabs in place without activating them
  (single or bulk). Flat Mode remains the default and keeps its own
  selection/marks across mode switches. See [docs/DOMAIN_TREE.md](docs/DOMAIN_TREE.md).
- **Native Groups Mode (`3`):** a separate view for browser-native tab groups
  derived from authoritative group metadata/membership, with an
  indentation-only Browser → Window → Native group → member tabs hierarchy
  (no connector lines, bold/raised parent headers, `-`/`+` TUI fold markers
  distinct from the `▸` cursor) plus ungrouped tabs, multi-browser badges at
  the browser boundary only, stable selection/search/sort integration, TUI
  expansion separate from browser-native collapsed state (all branches start
  collapsed; `H`/`L` collapse/expand all for the session; filter auto-reveal
  restores manual preferences), right-aligned descendant mark/visual counts
  that stay put when marking, capability-gated create/add/remove-tabs/rename/
  color/native collapse/remove-group actions, explicit overlays/confirmations
  (close confirms group/window/browser scope; `c`/`a`/`d` footer hints appear
  only for actionable tab/selection context), honest
  metadata-unavailable/membership-only and ambiguous-group states,
  one `●`/blank marked language, hierarchical Browser/Window/Group Space
  toggles (whole group/window marking and second-pass unmarking) with dedupe
  and unrelated-mark preservation, plus Help/wide-header `G`/`U`/`?` membership
  legends, and
  removal that always ungroups and keeps tabs open. See
  [docs/NATIVE_GROUPS.md](docs/NATIVE_GROUPS.md).
- **Resource monitor (`4`):** Linux browser-process-tree CPU/memory/process
  count via the native host and `/proc`, process sorting, freshness and explicit
  unavailable/estimated/shared labels. Per-tab CPU/memory is not fabricated and
  remains unavailable on Chromium.
- **Tab details (`i`):** read-only details for the focused tab in Flat, Domain
  Tree and Native Groups views. Shows its full URL, browser/window identity,
  position, domain, group, combined live states, pinned and audible state;
  Unicode-safe wrapping and scrolling keep long URLs readable. Escape closes
  the overlay without changing the current view, filter, marks or selection.
- **Capability-aware mixed operations:** each browser reports capabilities;
  supported tabs execute with per-browser routing, while unsupported or
  disconnected tabs are skipped and explicitly reported without losing the
  retryable selection.
- **Mock mode:** deterministic browser/process fixture over the same JSON
  protocol for development and tests without a browser.

## Supported browsers and platforms

| Browser / platform | Status |
| --- | --- |
| Chromium 159, Linux x86-64 | Supported; verified with real headless Chromium integration tests (including multiple profiles/instances) |
| Firefox 162.0.2, Linux x86-64 | Supported; verified with real headless Firefox through the shared Gecko adapter |
| Zen Browser 1.28b, Linux x86-64 | Basic adapter path verified with real Zen; **experimental** for default window-sync/workspace cross-window moves (`docs/ZEN.md`); single-window `u` restore supported/verified in background; multi-window restore refused honestly because default window sync can mirror/place restored tabs wrongly |
| Chromium other versions/platforms | May work, but not currently verified; native-host installation automation is Linux-focused |
| Mock adapter | Cross-platform development/testing mode |
| Domain Tree Mode | Implemented in Milestone 10 (multi-browser aware in Milestone 11) |
| Native browser tab groups | Implemented in Milestone 12 Phases 1–4 (Chromium/Firefox/Zen + mock, separate Native Groups view); Zen window-sync mirroring remains experimental (`docs/ZEN.md`) |
| Action-history popup | Deferred product feature — not implemented yet |

**Release status:** BloodyTabs is pre-release development software at
application version `0.1.0`. No release tag or artifact has been published.
The project is licensed under the MIT License with copyright holder
`Hamzah Shahbaz Khan` (see [LICENSE](LICENSE)), and third-party attribution and
license texts are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). M18
provides installer, diagnostic and deterministic packaging tooling, but **it
does not make the project release-ready**; see
[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for installation recovery
and [docs/VERSIONING.md](docs/VERSIONING.md) for release gates. Verified
browser/platform support is Linux x86-64 only; macOS and Windows are not
supported.

## Installation

### Download bootstrap (Linux x86-64)

Inspect the bootstrap script, then run it with the browser selection you want:

```sh
curl -fsSLo bootstrap.sh https://github.com/hamzahshahbazkhan/BloodyTabs/raw/main/bootstrap.sh
less bootstrap.sh
sh bootstrap.sh --chromium
```

It selects the latest stable release by default, checks the downloaded bundle
against its exact `SHA256SUMS` entry, then passes the remaining options to the
bundle's `install.sh`. Select a pre-release explicitly with
`sh bootstrap.sh --version 0.2.0-beta.1 --all`. The installer supports
`--dry-run` and `--prefix DIR` for review and isolated setup.

### Quick start (Linux)

From a source checkout or extracted Linux release bundle, select a browser and
run the unified installer. It builds missing binaries in a source checkout,
installs the app and host persistently under `~/.local/bin`, then registers
only the selected browser's native messaging manifest:

```sh
./install.sh --chromium
# or: ./install.sh --firefox / ./install.sh --zen / ./install.sh --all
~/.local/bin/bloodytabs
```

Load the extension separately from its persistent install location:

- Chromium: open `chrome://extensions`, enable Developer mode, choose **Load
  unpacked**, and select `~/.local/share/bloodytabs/adapters/chromium`. Its
  extension ID stays `hbifdeolpkkkidgfmiolfhppbjnjjbeb`. Reload it from this
  stable path after updates.
- Firefox and Zen: open `about:debugging` and load
  `~/.local/share/bloodytabs/adapters/firefox` as a temporary add-on. Firefox
  permanent installs require a signed XPI.

The installer also persists a `bloodytabs-install` command and its
support files under `~/.local/share/bloodytabs`, so verification and
uninstallation work after the extracted bundle is removed:

```sh
~/.local/bin/bloodytabs-install --chromium --check
~/.local/bin/bloodytabs-install --chromium --uninstall
```

When the name is free, the installer also creates `~/.local/bin/btb` as a
symlink to `bloodytabs`. An existing file or symlink named `btb` is left alone
on install, upgrade, and uninstall. The installer does not edit shell profiles
or change `PATH`: if `~/.local/bin` is not already on `PATH`, run
`~/.local/bin/btb` directly or add `export PATH="$HOME/.local/bin:$PATH"` to
your shell configuration yourself. With `--prefix DIR`, the shortcut is at
`DIR/.local/bin/btb` and is not added to the normal user PATH.

After uninstalling, remove the extension separately from the browser's
extensions page. The adapter files are retained at the stable path for that
step and for future installs.

For isolated testing, add `--prefix /tmp/bloodytabs-test` to installation; this
keeps binaries, manifests, and support files under that directory. To preview
an install use `./install.sh --chromium --dry-run`. To run without a browser,
use `~/.local/bin/bloodytabs --mock`. See the browser setup sections below and
[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) when a browser does not
connect.

### Prerequisites

- Linux x86-64 (current verified platform)
- Blood compiler **0.0.23** and Clang 16+ (required by Blood)
- Chromium, Firefox and/or Zen Browser for real browser mode
- Python 3 standard library for integration harnesses and local release
  packaging/validation tooling (not a runtime dependency of the Blood binaries)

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

### Browser extensions and native host

See [docs/BROWSERS.md](docs/BROWSERS.md) for the compatibility matrix and setup
overview.

- Chromium: load `adapters/chromium` unpacked; extension ID
  `hbifdeolpkkkidgfmiolfhppbjnjjbeb`, version `0.5.0` (requests `tabGroups`).
  Register the host with `./scripts/install-chromium-host.sh`. Reload unpacked
  extensions after updates (including new permissions). Details:
  [docs/CHROMIUM.md](docs/CHROMIUM.md).
- Firefox and Zen: shared `adapters/firefox` extension (Gecko MV3 event page,
  id `bloodytabs@bloodytabs.dev`, version `0.2.0`, requests `tabGroups`).
  Register the host with `./scripts/install-firefox-host.sh` or
  `./scripts/install-zen-host.sh`. Details: [docs/FIREFOX.md](docs/FIREFOX.md),
  [docs/ZEN.md](docs/ZEN.md), and native group capability/limitations in
  [docs/NATIVE_GROUPS.md](docs/NATIVE_GROUPS.md); native groups use the separate
  Native Groups view (`3`).
- Native-host scripts are Linux-only and accept `--help`, `--host PATH`,
  `--check`/`--status`, and `--uninstall`. Re-running is idempotent; an
  unrelated file or symlink at the manifest path is never overwritten/removed.
  Diagnose registration with `./scripts/check-installation.sh --all`, and see
  [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for missing manifests,
  permission/socket problems, stale extensions, and safe uninstall/upgrade.
- Firefox permanent extension installation requires a signed XPI; the shared
  adapter is loaded temporarily for development. Zen's unsigned-XPI workaround
  is not the default-safe distribution path. Local deterministic unsigned
  extension archives can be built with `./scripts/package-extensions.sh`; local
  release bundles require built binaries, the finalized `LICENSE`, and a
  non-empty `THIRD_PARTY_NOTICES.md` via `./scripts/package-release.sh`
  (which still refuses an unresolved placeholder or missing/empty notice
  file). Neither script tags, publishes, or uploads anything.

Release automation validates SemVer tags against `package.blood`, builds and
packages from commits reachable from `main`, then creates a draft release for
maintainer review. Run the manual workflow for a build-only dry run; it uploads
temporary Actions artifacts and does not create a release. See
[docs/VERSIONING.md](docs/VERSIONING.md) for tag, dry-run and draft review steps.

## Usage

Browser bridge mode (default):

```sh
./bloodytabs
# explicitly select the same mode
./bloodytabs --multi
# legacy alias:
./bloodytabs --chromium
# optional custom bridge socket shared with browser/native hosts:
./bloodytabs --multi --socket /tmp/bloodytabs.sock
```

The default connects to Chromium, Firefox, and Zen native-host bridges. To use
the built-in synthetic data instead, select mock mode:

```sh
./bloodytabs --mock
# or
blood run -- --mock
```

If the TUI starts before a browser, it shows offline/disconnected state and
connects when an extension/native host connects. Multiple browser processes/
profiles can connect concurrently; the header shows `n/m BROWSERS`, summary
shows `LINK n/m connected`, and `b` cycles the browser-instance filter. The
active/all filter indicator (full name at wide widths, compact badge in narrow
panes, `B:code+N` tiny form) and hidden other-browser tab count stay visible at
all supported widths; `b` is listed in applicable footers and Help.

### User configuration

BloodyTabs reads optional files once at startup from
`$XDG_CONFIG_HOME/bloodytabs` (or `~/.config/bloodytabs` when
`XDG_CONFIG_HOME` is unset). It never creates or writes these files. The
configuration reader supports single-line section/key assignments and comments;
it does not accept multiline values or arrays. The supported settings are:

```toml
# theme.toml
[colors]
background = "#0B0B0A"
surface = "#171614"
selection = "#171614"
border = "#39342E"
accent = "#65A9FF"
primary = "#E6EAF0"
secondary = "#AAB4C3"
muted = "#778293"
cursor = "#65A9FF"
marked = "#65A9FF"
active = "#75D7A2"
idle = "#E6EAF0"
sleeping = "#AAB4C3"
audible = "#F2C66D"
warning = "#F2C66D"
error = "#FF7474"

[browsers]
"chromium-profile-opaque-id" = "#65A9FF"

[windows]
"chromium-profile-opaque-id|window-opaque-id" = "#75D7A2"
```

```toml
# config.toml
[display]
ascii_markers = true # opt in to ASCII cursor/status markers

[keys]
search = "f"
mark = ","
visual = "V"
move = "M"
details = "I"
```

Every color must be a quoted `#RRGGBB` value. Unsupported or invalid
settings are ignored with a startup diagnostic. `NO_COLOR` and detected
terminal color limits continue to control color output; defaults remain in
effect when files or settings are absent. `COLORTERM=truecolor` enables RGB
output when `NO_COLOR` is unset. `[keys]` accepts one printable ASCII
character per command: `search`, `mark`, `visual`, `sort_next`, `sort_picker`,
`sleep_wake`, `move`, and `details`. Built-in/reserved keys and duplicate
bindings are rejected with a startup diagnostic. Remaps update contextual Help
entries and footer hints. Search and title text entry keep literal input.

`[browsers]` keys are exact browser instance IDs. `[windows]` keys combine the
exact browser instance ID and window ID as `browser-id|window-id`; quote keys
that contain punctuation. These overrides color the corresponding browser or
window labels and remain local to those IDs.

Manual check: start `./bloodytabs --mock` with the example config, confirm the
ASCII markers and remapped keys, then set `NO_COLOR=1` and confirm color output
is suppressed while text and markers remain readable. Try a malformed color or
two conflicting keys to see the startup diagnostic and default behavior.

### Keybindings

| Key | Action |
| --- | --- |
| `j`/`k` or arrows | Move selection down/up; in visual mode extend/shrink range |
| `gg` / `G` | Jump to first/last visible result (Home/End also work) |
| `PageUp` / `PageDown` | Move one list viewport with overlap; extends visual range |
| `/` | Open the Search bottom command bar or edit an active `Filter`; live match count and caret scrolling; Backspace edits and exits empty search; first Enter in Search focuses the top-ranked visible TUI result (even if a previous selection still matches) without browser activation and keeps the filter; explicit second Enter in the normal list activates; Esc clears and restores cursor |
| `Tab` | In active Search: toggle `Actions` result mode (`Space`/`v`/`x p s m` act on results without activation or query edits); `Tab` returns to search editing; Enter focuses the top-ranked visible result without activation |
| `Enter` | Activate selected tab and focus its browser window (explicit activation; Search Enter only focuses) |
| `Ctrl+Tab` / `]` | Activate next older recently used tab across browser instances (`Ctrl+Shift+Tab` / `[` reverse); Ctrl+Tab requires Kitty/modifyOtherKeys modified-Tab support, brackets always work; plain Tab is never treated as Ctrl+Tab |
| `x` | Close selected tab(s); confirms multi-selection close and labels group/window/browser/domain scope when acting on a node |
| `p` | Pin/unpin selected tab(s) |
| `s` | Sleep awake eligible selected tabs; when all eligible selected tabs are sleeping, wake them in the background without activation/focus change |
| `m` | Open move picker (existing window, same-browser/same-window native group, `+ New Group`, or `+ New Window`; `j`/`k`/`gg`/`G`/Home/End/PageUp/PageDown navigate, Enter confirms, Esc cancels) |
| `J`/`K` | Move tab/selection down/up in browser order (switches to Manual sort automatically if needed) |
| `Space` | Toggle independent multi-selection mark |
| `v` | Toggle visual selection mode; direct `x p s m u J/K` act on range |
| `n` | Cycle view sort mode (Flat: manual/name/domain/recent ↓/oldest ↑/pinned/active; Tree includes count ↓; Native omits domain/count) |
| `S` | Open the **Sort tabs** picker for the current supported modes (`j`/`k`, arrows, Home/End, PageUp/PageDown, Enter apply, Esc cancel); ignored in Resource Monitor and text-entry/search editing where `S` is text |
| `b` | Cycle the browser filter (all / each connected or known profile; works in Tabs, Tree, Native Groups, and Resources) |
| `u` / `U` | `u` undo last close batch from bounded blood history; `U` restore browser's own most-recently-closed entry directly (clears stale tracked history on success); background restore preserves active tab/focus and original placement, with group repair where supported and honest Zen multi-window refusal |
| `1`–`4` | Switch to Tabs, Domains, Native Groups, or Resources; active browser filter and each view's cursor state are retained |
| `?` | Toggle mode-specific help overlay (`j/k`/arrows/`PgUp`/`PgDn`/Home/End scroll; Tab changes categories; `/` searches; Esc exits Help search first) |
| `Esc` | Priority: modal/overlay → visual range → active marks → persistent query/search editor → view return → quit; clears only the top interaction and preserves unrelated state |
| `q` / `Ctrl-C` | Quit cleanly and restore terminal |

### Configuration / environment

| Variable | Purpose |
| --- | --- |
| `BLOODYTABS_ADAPTER=mock\|multi\|chromium` | Adapter mode override when no CLI mode is given; unset defaults to `multi`, and `chromium` is a legacy alias for `multi` |
| `BLOODYTABS_SOCKET=/path/to/sock` | Bridge Unix socket shared by TUI and native host |
| `BLOODYTABS_METRICS_INTERVAL_MS=<ms>` | Linux host metrics sampling interval (default 2000 ms, clamped 500–60000 ms) |
| `BLOODYTABS_DISCONNECT_GRACE_MS=<ms>` | Disconnected browser instance grace period before retirement (default 30000 ms, clamped 100–3600000 ms) |
| `BLOODYTABS_MAX_BRIDGE_CONNECTIONS=<n>` | Hard maximum live TUI bridge connections (default 16, clamped 2–64; excess peers are closed without evicting healthy browsers) |
| `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES=<bytes>` | Hard maximum pending outgoing bytes per bridge connection (default 2 MiB, clamped 4 KiB–64 MiB; overflow disconnects only the slow peer) |
| `BLOODYTABS_CHROMIUM_PROFILE=<profile>` | Profile directory used by `scripts/install-chromium-host.sh` for manifest placement |
| `BLOODYTABS_FIREFOX_HOME=<home>` | Optional HOME root used by Firefox/Zen host install script (manifest at `<home>/.mozilla/native-messaging-hosts`) |
| `NO_COLOR=1` | Standard hint honored by the terminal capability layer: selects monochrome output (no color SGR); `●` marked selection, `●`/`○` roster status and text labels remain distinct |

### Terminal layout

The TUI uses deliberate responsive tiers instead of clipping labels mid-word:
width tiers (`wide` ≥100, `standard` 60–99, `compact` 40–59, `tiny` <40) and
height tiers (`full` ≥11 rows, `compact` 6–10, `minimal` 3–5, `too-small`
0–2). There is no permanent idle search row: active Search and persistent
filters occupy the bottom search/footer slot and replace normal footer hints
without overlapping status or modals; ending search/filter restores the normal
footer immediately. Footer hints are whole priority-ordered key/label pairs;
lower-priority hints are dropped cleanly with a compact fallback (`? help`,
`Esc cancel`, etc.) rather than shown as ellipsis fragments. In multi-browser
sessions the normal footer carries a right-side full/compact/badge roster
(badges when space is restrained; the header filter/all indicator stays visible
at tiny sizes/short heights). Below 11 rows summary state (`LINK`, `SEL`,
active mode/filter) folds into the header; status, pending counts (from 44
columns) and errors remain visible at short heights. Placeholder Memory/CPU
columns are hidden when visible rows have no real per-tab metrics and return
when real values are present. The target
compact-support floor is 20×5; widths below 20 are best-effort, and modal
safety down to 0–2 rows follows the short-terminal contract. Selection is shown
distinctly by shape as well as color: cursor (`▸`), independent `Space` marks
(`●`), visual ranges also use the same `●` marked state (blank when unmarked),
and compact `SEL N (H hidden)` summaries; parent rows show `●` when any
descendant is marked so hierarchy columns stay stable. Pressing Space on a
whole group/window/browser row marks all descendants, and pressing it again
unmarks them. Browser boundary labels use restrained per-instance accents while
retaining `[chrN]` badges/names; `NO_COLOR`/monochrome keeps all shapes/text. Help includes mark/visual/cursor/fold legends and the wide Native
Groups header shows the `G`/`U`/`?` membership legend (`grouped`/`ungrouped`/
`membership unknown`). Tree/Native hierarchy is indentation-only (no
continuous connector lines) with ASCII `-`/`+` fold markers; both views start
collapsed by default for the session. Manual `h`/`l`/`Enter` changes persist
across filters within the session, `H`/`L` collapse/expand all branches, and
filter/search auto-reveal never overwrites manual expansion preferences; no
collapse preference is persisted to disk yet. UTF-8 terminal/font support with basic
box/symbol glyphs and a 20×5 minimum layout are recommended; `NO_COLOR=1`
switches the terminal capability layer to monochrome (no color SGR) and shape/
text cues remain readable. Production mouse capture is intentionally disabled
so keyboard-first use and native terminal text selection work unchanged;
optional broad mouse interaction and selectable themes/ASCII labels are
deferred to M21/future decisions.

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
- `adapters/firefox/` — shared thin Gecko adapter for Firefox and Zen
- `adapters/mock/` — deterministic mock transport/fixture/runtime
- `platform/linux/` — Linux `/proc` metrics collector
- `main.blood`, `host_main.blood` — TUI and native-host entrypoints

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the audit, module
dependency direction and rationale. Protocol details are in
[docs/PROTOCOL.md](docs/PROTOCOL.md); domain grouping and tree semantics in
[docs/DOMAIN_TREE.md](docs/DOMAIN_TREE.md); search/sorting in
[docs/SEARCH.md](docs/SEARCH.md); stabilization decisions and capability
matrix in [docs/STABILIZATION.md](docs/STABILIZATION.md); browser setup/compatibility in
[docs/BROWSERS.md](docs/BROWSERS.md), [docs/CHROMIUM.md](docs/CHROMIUM.md),
[docs/FIREFOX.md](docs/FIREFOX.md), [docs/ZEN.md](docs/ZEN.md); performance
baseline in [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Testing

CI-safe checks and local real-browser integration tests are documented in
[docs/TESTING.md](docs/TESTING.md). Basic checks:

```sh
blood check
blood test
blood lint
blood build
blood build bloodytabs.host.main -o bloodytabs-host
python3 tests/integration/protocol_compat_smoke.py
python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host
python3 tests/integration/release_tooling_smoke.py
python3 tests/integration/transport_resilience_smoke.py
python3 tests/integration/multi_browser_worker_smoke.py
python3 tests/integration/startup_reconnect_smoke.py
python3 tests/integration/tui_mock_pty_smoke.py
python3 tests/integration/tui_domain_tree_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_mock_pty_smoke.py
python3 tests/integration/tui_native_groups_bridge_pty_smoke.py
python3 tests/integration/tui_move_picker_mock_pty_smoke.py
python3 tests/integration/tui_accessibility_consistency_pty_smoke.py
```

`release_tooling_smoke.py` validates shell syntax, manifests/JS metadata,
isolated installer/check/uninstall/upgrade safety, deterministic extension
archives, release-bundle reproducibility in a temporary fixture, and local
documentation links. It needs no browser and never touches personal profiles or
modifies the repository `LICENSE`/`THIRD_PARTY_NOTICES.md` (fixture-only copies
exercise refusal and mechanics).

Real Chromium/Firefox/Zen tests use temporary profiles and headless browsers;
they never touch a personal browser profile. `multi_chromium_profiles_smoke.py`
verifies two real Chromium profiles connected simultaneously. See
[docs/BROWSERS.md](docs/BROWSERS.md) and [docs/TESTING.md](docs/TESTING.md).

## Support and limitations

Current browser behavior and compatibility limits are documented in
[docs/BROWSERS.md](docs/BROWSERS.md), [docs/PLATFORM.md](docs/PLATFORM.md),
and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). Release requirements
and supported distribution scope are in [docs/VERSIONING.md](docs/VERSIONING.md).

## Contributing

Development setup, coding conventions, module boundaries, test guidance and
pull-request expectations are in [CONTRIBUTING.md](CONTRIBUTING.md). Security
reporting is in [SECURITY.md](SECURITY.md).

## License

BloodyTabs is licensed under the **MIT License**,
Copyright (c) 2026 Hamzah Shahbaz Khan; see [LICENSE](LICENSE). Commercial and
private use, modification and redistribution are permitted subject to the MIT
conditions (retain copyright/license notices; no warranty). Third-party
components retain their own licenses and attribution; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Dependency licensing,
redistribution/notice policy and artifact audit findings are documented in
[docs/LICENSING.md](docs/LICENSING.md).
