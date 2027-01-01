# BloodyTabs Troubleshooting and Installation Recovery

BloodyTabs is currently verified on **Linux x86-64** only with Chromium
`159.0.8154.112`, Firefox `162.0.2`, Zen Browser `1.28b`, Blood `0.0.23`, and
the pre-release application `0.1.0`. macOS and Windows are not supported or
claimed. See [BROWSERS.md](BROWSERS.md) and [PLATFORM.md](PLATFORM.md).

## Quick checks

```sh
# Build both Blood binaries first
blood build
blood build bloodytabs.host.main -o bloodytabs-host

# Validate versions, manifests, host executable paths, and permissions
./scripts/check-installation.sh --all
./scripts/install-chromium-host.sh --check
./scripts/install-firefox-host.sh --check

# Run the TUI against browser bridges
./bloodytabs --multi

# Run only the CI-safe release-tooling tests
python3 tests/integration/release_tooling_smoke.py
```

`check-installation.sh` checks native-host registration and reports where the
configured browser executable was found. Browser executable absence is
informational: registering the host manifest does not require a browser to be
installed at that moment.

## TUI starts but no browser appears

1. Start the TUI in multi-browser mode: `./bloodytabs --multi` (mock mode is the
   default). `--chromium` remains a legacy alias for `--multi`.
2. Confirm the native-host manifest is valid with
   `./scripts/check-installation.sh --all`.
3. Confirm the browser extension is installed and enabled.
4. Confirm the TUI and native host see the same `BLOODYTABS_SOCKET` value if
   you override the default socket. A browser normally inherits environment
   variables from the desktop session that launched it, not from a terminal
   where you later started the TUI.
5. Restart the browser after installing or changing the native-host manifest,
   or let the adapter reconnect if it supports reconnection in your build.

## Missing or invalid native-host manifest

Install (or upgrade) the manifest for the target browser. Re-running an
installer is idempotent and replaces only a recognized BloodyTabs manifest
atomically:

```sh
./scripts/install-chromium-host.sh
./scripts/install-firefox-host.sh
./scripts/install-zen-host.sh
```

Linux user-level manifest locations:

- Chromium:
  `${XDG_CONFIG_HOME:-$HOME/.config}/chromium/NativeMessagingHosts/com.bloodytabs.host.json`
- Firefox and Zen:
  `$HOME/.mozilla/native-messaging-hosts/com.bloodytabs.host.json`

Custom locations for development/testing:

```sh
# Chromium: path to the directory used as --user-data-dir
BLOODYTABS_CHROMIUM_PROFILE=/path/to/profile ./scripts/install-chromium-host.sh
# Firefox/Zen: home root whose .mozilla directory contains the manifest
BLOODTABS_FIREFOX_HOME=/path/to/home ./scripts/install-firefox-host.sh
```

The installer requires an absolute or relative path to an existing executable
`bloodytabs-host` (default: `<repo>/bloodytabs-host`) and resolves it to an
absolute path in the manifest. If the installed host binary moves, re-run the
matching installer.

If the target path is a symlink, a directory, or a file that is not a
recognized BloodyTabs manifest, the installer refuses to overwrite it. Inspect
the existing file and move it aside only if you are sure it is not needed; do
not delete unrelated browser configuration. The installer never recursively
deletes directories.

## Host exists but executable is missing or not executable

`--check` reports a missing path or a non-executable target. Rebuild the host
and reinstall the manifest:

```sh
ls -l ./bloodytabs-host
blood build bloodytabs.host.main -o bloodytabs-host
./scripts/install-chromium-host.sh --host "$PWD/bloodytabs-host"
# or ./scripts/install-firefox-host.sh --host "$PWD/bloodytabs-host"
```

If the manifest points at a path that no longer exists, the installer's
atomic replacement updates it. Do not use `chmod 777`; owner execute (`0755`
for binaries) is sufficient.

## Extension version or permission problems

The current extension versions are Chromium **0.5.0** and shared Firefox/Zen
**0.2.0**. Both request `tabs`, `tabGroups`, `nativeMessaging`, `storage`,
`alarms`, and `sessions`. They request no host permissions, inject no content
scripts, and read no page content.

### Chromium

- Open `chrome://extensions`, enable Developer mode, and load
  `adapters/chromium` unpacked if it is not present.
- Confirm extension ID `hbifdeolpkkkidgfmiolfhppbjnjjbeb`, version `0.5.0`,
  and the permissions above.
- After updating extension files or permissions, click **Reload**; if the
  version or permissions still look stale, remove and reload the unpacked
  extension or restart the browser profile. Updating only the native-host
  manifest does not reload the extension.
- `tabGroups` is required for native group metadata/edit operations; without
  it the adapter reports honest capability limits for those operations.

### Firefox and Zen

- Development/testing uses `adapters/firefox` as a temporary add-on via
  `about:debugging#/runtime/this-firefox` or the test harness. Reload the
  temporary add-on after extension changes.
- Firefox release builds require a **signed XPI** for permanent installation.
  Do not disable signature requirements as a workaround; an unsigned
  development load is not a permanent distribution path.
- Zen can install an unsigned permanent XPI only when
  `xpinstall.signatures.required=false`; the default is `true`, so a signed XPI
  is the safe distribution path. This project does not fabricate or sign XPI
  files.
- Reinstall/reload the extension after permission changes; updating only the
  native host does not reload the extension.
- Zen's default window-sync and inactive-workspace enumeration remain
  experimental (BUG-056/BUG-065). Prefer `zen.window-sync.enabled=false` when
  deterministic per-window/native-group behavior is needed, and do not expect
  BloodyTabs to list tabs that Zen never exposed through supported extension
  APIs. No undocumented Zen APIs are used.

## Bridge socket errors

Mouse-free TUI startup in `--multi` mode opens a per-user Unix-domain socket
with owner-only permissions (`0600`). The default path is:

- `${XDG_RUNTIME_DIR}/bloodytabs/chromium.sock` when `XDG_RUNTIME_DIR` is set
- otherwise `/tmp/bloodytabs-<uid>/chromium.sock`

Use the same explicit path for the TUI and browser native hosts:

```sh
BLOODYTABS_SOCKET=/path/to/shared.sock ./bloodytabs --multi
# browser/native host processes must inherit the same BLOODYTABS_SOCKET
```

Common causes:

- **TUI reports it cannot listen**: the parent directory is not writable, the
  path belongs to another user, or a non-socket file already exists there.
  BloodyTabs removes only a stale socket owned by the current user and never
  unlinks arbitrary files or another user's socket. Choose a writable path with
  `--socket`/`BLOODYTABS_SOCKET`; do not pre-create or `chmod` another user's
  path.
- **Socket path mismatch**: the TUI and browser/native host were started with
  different `BLOODYTABS_SOCKET` values or different users. Make them match;
  never run the browser/native host as root or another user to work around a
  permission error.
- **Offline until browser connects**: the TUI shows disconnected/offline state
  while no native host has connected. Start the TUI first or start/reload the
  browser extension; the native host waits for the socket and reconnects.
- **Cleanup**: the TUI removes its socket on normal shutdown when it still owns
  the path. A killed process can leave a stale socket, which the next start
  safely replaces only if it is a stale socket owned by the same user.

## Partial installation or recovery

- Installers write the manifest to a temporary file in the same directory,
  set mode `0644`, and rename it into place. A failed or interrupted write does
  not replace a valid manifest.
- If an interrupted run leaves a file named
  `.com.bloodytabs.host.json.tmp.*` in the manifest directory, it is an
  installer temporary file, not a registered manifest. Inspect it before
  removing anything; do not delete the directory or other browser files.
- Re-run the installer to recover or upgrade. It overwrites only a recognized
  BloodyTabs manifest and leaves unrelated files in the manifest directory
  intact.
- If the manifest is malformed or belongs to another tool, `--check` and
  `--uninstall` report the conflict and refuse to guess. Resolve the file
  manually after inspecting it.

## Uninstall and cleanup

The scripts remove only the recognized native-host manifest:

```sh
./scripts/install-chromium-host.sh --uninstall
./scripts/install-firefox-host.sh --uninstall
# or ./scripts/install-zen-host.sh --uninstall
```

Uninstall behavior:

- Missing manifest is treated as already uninstalled (successful idempotent
  no-op).
- A symlink, directory, or unrecognized file at the manifest path is refused
  and left untouched.
- The host binary, browser extension, browser profile, and manifest directory
  are retained. Remove the extension in the browser UI if desired; remove the
  `bloodytabs`/`bloodytabs-host` binaries only when you no longer need them.
- Browser profile/configuration directories are never recursively removed. If
  you manually remove an empty `NativeMessagingHosts` or
  `.mozilla/native-messaging-hosts` directory, verify it contains no other
  tools' manifests first.
- Run `./scripts/check-installation.sh --all` after cleanup; a nonzero result
  for a missing manifest is expected once unregistered.

## Local packaging checks

The packaging scripts are local build tools; they do not tag, publish, or
upload releases:

```sh
./scripts/package-extensions.sh --out /tmp/bloodytabs-packages
./scripts/package-release.sh --out /tmp/bloodytabs-release
```

`package-extensions.sh` produces deterministic unsigned extension ZIPs
containing only `manifest.json`, `background.js` and PNG icons. `package-release.sh`
requires built binaries, a finalized `LICENSE`, and a readable non-empty
`THIRD_PARTY_NOTICES.md`; it retains refusal gates if the copyright-holder
placeholder is present or if `THIRD_PARTY_NOTICES.md` is missing/empty.
`LICENSE` is finalized MIT (Copyright (c) 2026 Hamzah Shahbaz Khan) and
`THIRD_PARTY_NOTICES.md` is present; actual release packaging/tag/publishing
still requires explicit maintainer approval and signed-distribution decisions.

## Unsupported platforms and limitations

- **macOS and Windows**: no installers, launchers, platform collectors, or
  verification; do not expect support or run Linux-only scripts there.
- **Linux distributors/browser variants**: standard user-level Chromium and
  Gecko manifest directories are documented; distro-packaged browsers may use
  different system paths and are not assumed or automated here.
- **Firefox permanent install**: signed XPI is externally required. No fake or
  unsigned workaround is a supported permanent release path.
- **Zen**: experimental window-sync/workspace behavior (BUG-056/BUG-065);
  workspace switching on the desktop (BUG-008) and per-tab CPU/memory metrics
  are not implemented; unavailable metrics are never fabricated.
- **Cross-instance move/reorder**: BUG-057 remains a by-design limitation;
  moving/reordering skips tabs in other browser instances rather than
  recreating them.
