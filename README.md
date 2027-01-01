<h1 align="center"><img src="branding/wordmark.svg" width="380" alt="BloodyTabs"></h1>

<p align="center">Manage tabs across Chromium, Firefox and Zen from one terminal.</p>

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
