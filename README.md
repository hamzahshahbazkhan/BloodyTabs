<h1 align="center"><img src="branding/wordmark.svg" width="380" alt="BloodyTabs"></h1>

<p align="center">Manage tabs across browsers from one terminal.</p>

Find a tab by title, put a whole domain to sleep or move a selection into a
new window. BloodyTabs connects to each browser profile through a local
extension. Your tab data stays on your machine.

## Install

On **Linux x86-64**, download the application archive from
[GitHub Releases](https://github.com/hamzahshahbazkhan/BloodyTabs/releases).
Extract it, open a terminal in the extracted folder and run:

```sh
./install.sh --all
```

For just one browser, replace `--all` with `--chromium`, `--firefox` or `--zen`.
The installer puts the app and its browser helper in `~/.local/bin`.
If your shell can't find them, add `export PATH="$HOME/.local/bin:$PATH"`
to your shell profile and reopen the terminal.

<details>
<summary>Install from the latest stable release with a script</summary>

The bootstrap script needs a published stable release. It checks the bundle
against the release checksums before running the installer.

```sh
curl -fsSLo bootstrap.sh https://raw.githubusercontent.com/hamzahshahbazkhan/BloodyTabs/main/bootstrap.sh
less bootstrap.sh
sh bootstrap.sh --all
```

</details>

<details>
<summary>Build from source or try the demo before installing</summary>

Install [Blood](https://blood-lang.org) 0.0.23 and Clang 16 or newer.
From the repository root:

```sh
blood pkg fetch
blood build
./bloodytabs --mock
```

Press `q` to exit. Run `./install.sh --all` to build the browser helper
and install both programs.

</details>

## Connect your browser

Load the extension once in each profile you want to use.

- **Chromium** — Open `chrome://extensions`, enable **Developer mode**, choose
  **Load unpacked** and select `~/.local/share/bloodytabs/adapters/chromium`.
- **Firefox and Zen** — Open `about:debugging#/runtime/this-firefox`, choose
  **Load Temporary Add-on** and select
  `~/.local/share/bloodytabs/adapters/firefox/manifest.json`.
  Temporary add-ons need to be loaded again after a browser restart.

Now run **`bloodytabs`** from any directory. All connected profiles appear
together. The installer also provides **`btb`** when that name is free.
To explore without connecting a browser, run `bloodytabs --mock`.

## Try it

Press `/`, type `github` and press `Enter` to focus the first match.
Press `Enter` again to open it in the browser, or `s` to sleep an eligible
tab without switching to it. Try `is:audible` to find the tab making noise.

| Key | Action |
| --- | --- |
| `1` · `2` · `3` · `4` | Tabs · Domains · Groups · Resources |
| `j` / `k` or arrows | Move down or up |
| `b` | Cycle through browsers and profiles |
| `/` then `Tab` | Act on search results without leaving search |
| `Space` / `v` | Mark one item or select a range |
| `s` / `p` | Sleep or wake tabs / pin or unpin |
| `m` | Move tabs to a window or native group |
| `x` / `u` | Close tabs / undo the last close batch |
| `n` / `N` | Cycle sort order / choose a sort |
| `?` | Search the shortcuts for the current view |
| `Esc` / `q` | Back out one step / quit |

## Setup and support

To check your installation or remove it, use the same browser flags you
installed with. Remove the extension separately in each browser.

```sh
bloodytabs-install --all --check
bloodytabs-install --all --uninstall
```

<details>
<summary>Customize colors and shortcuts</summary>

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
selection = "#343B4D"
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

</details>

<details>
<summary>Environment variables</summary>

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

</details>

[Browser compatibility](docs/BROWSERS.md) · [Search filters](docs/SEARCH.md) ·
[Troubleshooting](docs/TROUBLESHOOTING.md) · [Privacy](docs/PRIVACY.md) ·
[Performance](docs/PERFORMANCE.md) · [Testing](docs/TESTING.md) · [MIT license](LICENSE)

<details>
<summary>Architecture and how it works</summary>

### System map

```mermaid
flowchart TB
    Start["bloodytabs<br/>main.blood"]

    subgraph App["BloodyTabs application process"]
        UI["Terminal UI<br/>ui/app.blood · ui/input.blood"]
        State["AppState and reconciliation<br/>core/state.blood · core/events.blood"]
        Bridge["Bridge worker and Unix socket<br/>transport/chromium_client.blood · transport/ipc.blood"]
        UI <-->|keys, messages, redraws| State
        State <-->|protocol envelopes and commands| Bridge
    end

    subgraph Profile["Each browser profile"]
        Browser["Browser APIs"]
        Adapter["Browser extension adapter<br/>Chromium or shared Firefox/Zen"]
        Host["Native host process<br/>host_main.blood"]
        Browser <-->|"tab APIs and browser events"| Adapter
        Adapter <-->|connectNative and Native Messaging| Host
    end

    Start -->|starts TUI and bridge listener| UI
    Bridge <-->|JSON over local Unix socket| Host
```

### Startup and browser data

Running `bloodytabs` starts the terminal UI and, in the default multi-browser
mode, a local Unix socket listener with a background bridge worker. The
`--mock` option uses the in-process mock worker instead. The `--chromium` name
remains a legacy alias for multi-browser mode.

Each installed browser extension calls `runtime.connectNative`. The browser
starts `bloodytabs-host`, which speaks length-prefixed Native Messaging over
standard input/output and connects to the TUI's Unix socket. Chromium uses
`adapters/chromium/`; Firefox and Zen share `adapters/firefox/`. Each browser
profile connects as its own browser instance, so multiple profiles can appear
at once.

Adapters send a `browser_connected` envelope and an initial `tab_snapshot`,
then send incremental tab, window, group, and connection events. The host
forwards protocol v1 JSON envelopes to the bridge worker. The worker delivers
them to the UI thread, where `core/events.blood` validates and reconciles
browser-scoped state in `AppState`; the UI redraws when that state changes.
Snapshots establish or refresh authoritative state, while events keep it
current between snapshots. A disconnected profile retains its cached state
during the configured grace period; a reconnect with the same browser ID
resumes that instance, and a different ID stays separate.

### Commands and confirmation

A key or UI action is handled by `ui/input.blood` and `core/operations.blood`.
The operation records its pending request and target browser, then queues a
protocol command for the bridge worker. The worker routes it through the
matching host process and extension to the browser API. The adapter returns a
`command_response` or `command_failed` envelope; the browser also emits the
resulting state events. Core reconciliation uses the response and authoritative
browser updates to complete or fail the pending operation and refresh the UI.

Resource metrics follow a subscription path: opening the resource view asks
the host to sample; closing it stops sampling. On Linux the host uses the
collector in `platform/linux/metrics.blood` and returns metric snapshots. The
dashboard and metric freshness/formatting live in `ui/resource_view.blood` and
`core/metrics.blood`.

### Where to look

| Area | Main source |
| --- | --- |
| TUI startup and event loop | [`main.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/main.blood), [`ui/app.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/ui/app.blood), [`ui/input.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/ui/input.blood) |
| Domain data and protocol v1 | [`domain/`](https://github.com/hamzahshahbazkhan/BloodyTabs/tree/main/domain), [`protocol/protocol.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/protocol/protocol.blood) |
| State, reconciliation, and operations | [`core/state.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/core/state.blood), [`core/events.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/core/events.blood), [`core/operations.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/core/operations.blood) |
| Socket bridge and native host | [`transport/`](https://github.com/hamzahshahbazkhan/BloodyTabs/tree/main/transport), [`host_main.blood`](https://github.com/hamzahshahbazkhan/BloodyTabs/blob/main/host_main.blood) |
| Browser adapters and mock | [`adapters/chromium/`](https://github.com/hamzahshahbazkhan/BloodyTabs/tree/main/adapters/chromium), [`adapters/firefox/`](https://github.com/hamzahshahbazkhan/BloodyTabs/tree/main/adapters/firefox), [`adapters/mock/`](https://github.com/hamzahshahbazkhan/BloodyTabs/tree/main/adapters/mock) |

The mock worker speaks the same protocol boundary and state flow without a
browser or socket, which makes it useful for demos and deterministic tests.
Configuration is read from `$XDG_CONFIG_HOME/bloodytabs/config.toml`, or
`~/.config/bloodytabs/config.toml` when `XDG_CONFIG_HOME` is unset. The
`BLOODYTABS_ADAPTER` and `BLOODYTABS_SOCKET` environment variables can select
the adapter mode and bridge socket; see the Environment variables section
above.

### Build and packages

`scripts/package-extensions.sh --out DIR` creates deterministic extension ZIPs
from the two browser adapter directories. A source release build first runs
`blood build` and `blood build bloodytabs.host.main -o bloodytabs-host`, then
`scripts/package-release.sh --out DIR` creates the Linux bundle, both extension
ZIPs, and `SHA256SUMS`. The Firefox/Zen ZIP is unsigned and is not a signed
XPI; see [browser compatibility](docs/BROWSERS.md),
[testing](docs/TESTING.md), and [release policy](docs/VERSIONING.md).

</details>
