# Security Policy

## Supported versions

BloodyTabs is pre-1.0 development software. Security fixes target the current
`main` branch until versioned releases are established. There is no tagged
release or published artifact yet. Current verified environment: Linux x86-64,
Blood 0.0.23, application `0.1.0`, protocol v1, Chromium `159.0.8154.112` with
Chromium adapter `0.5.0`, Firefox `162.0.2` and Zen Browser `1.28b`
(experimental window-sync/workspace behavior) with shared Firefox/Zen adapter
`0.2.0`. macOS and Windows are not supported or verified.

## Reporting a vulnerability

Please do **not** open a public issue for an exploitable vulnerability. Use the
repository's GitHub **Security -> Advisories -> Report a vulnerability** private
reporting flow, or contact the maintainer through GitHub.

Include:

- Affected version/commit and component (TUI, protocol, native host, extension,
  installer).
- Reproduction steps/environment.
- Impact assessment (for example local socket access, command execution,
  permission exposure, tab data exposure).
- Any suggested fix or mitigation.

Do not attach personal browser profiles, cookies, credentials or secrets.
Reports are handled on a best-effort basis.

## Security-relevant design notes

- The native host is a local process communicating over stdin/stdout native
  messaging and a per-user Unix-domain socket created mode `0600`; the TUI checks
  peer effective UID.
- The Chromium extension and shared Firefox/Zen extension request only `tabs`,
  `tabGroups`, `nativeMessaging`, `storage`, `alarms` and `sessions`; neither
  requests host permissions, injects content scripts, or reads page content.
  `tabGroups` is used for browser-native group metadata/operations and remains
  capability-gated when unavailable.
- Linux native-host installers write only the per-user
  `com.bloodytabs.host.json` manifest under the configured browser config/HOME
  path, using a temporary file plus atomic rename and mode `0644`. They refuse
  to overwrite symlinks, directories, or unrecognized existing files, and
  check/uninstall modes verify a recognized BloodyTabs manifest before acting.
  Uninstall leaves host binaries, extensions, profiles, and directories intact.
- Local release packaging scripts package only explicit allowlisted project
  files; extension archives contain only `manifest.json`, `background.js` and PNG icons.
  The project `LICENSE` is finalized MIT (Copyright (c) 2026 Hamzah Shahbaz
  Khan), and release-bundle packaging requires `THIRD_PARTY_NOTICES.md` while
  retaining refusal safety checks for placeholder/missing/empty notices.
  Generated extension ZIPs are unsigned and are not a signing or distribution
  service.
- BloodyTabs performs no telemetry and does not persist browser tab snapshots.
- Integration and release-tooling tests always use temporary browser profiles
  or temporary directories and must never be pointed at a personal profile or
  the user's real browser configuration.

## Dependency and extension updates

When updating Blood, dependencies, either browser extension, or the native
host, run `blood check`, relevant tests/lint/builds, protocol compatibility,
native-host, installer/package smoke tests, mock and relevant real-browser
integration tests. Unpacked Chromium extensions and temporary Firefox/Zen
add-ons must be reloaded after code/permission changes. Do not disable Firefox
signature requirements or claim an unsigned archive is a signed XPI.
