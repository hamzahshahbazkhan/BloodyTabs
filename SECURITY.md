# Security Policy

## Supported versions

BloodyTabs is pre-1.0 development software. Security fixes target the current
`main` branch until versioned releases are established. Current verified
environment: Linux x86-64, Chromium 159, Blood 0.0.23, extension 0.4.1.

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
- The Chromium extension requests only `tabs`, `nativeMessaging`, `storage`,
  `alarms` and `sessions`; it injects no content scripts and reads no page
  content.
- BloodyTabs performs no telemetry and does not persist browser tab snapshots.
- Integration tests always use temporary browser profiles and must never be
  pointed at a personal profile.

## Dependency and extension updates

When updating Blood, dependencies or the Chromium extension, re-run protocol
compatibility, native-host, mock and real-Chromium integration tests. Unpacked
Chromium extensions must be reloaded after code/permission changes.
