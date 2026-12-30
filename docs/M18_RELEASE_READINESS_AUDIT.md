# M18 — Release Readiness and Production Hardening Audit

**Date:** 2026-12-30
**Status:** IN PROGRESS / PARTIALLY IMPLEMENTED — **not release-ready**
**Baseline commit:** `aa18e45` (`docs(roadmap): reconcile product roadmap and release backlog`)
**Scope:** documentation, Linux installation/packaging tooling, CI-safe
validation, and release-documentation reconciliation. No Blood production code,
protocol v1 contract, browser adapter behavior, or existing test assertion was
changed.

## 1. Initial repository baseline and Git state

- Baseline Git history included M17 completion (`ea1cf11`, `7bbbb95`,
  `de3a5dd`) and the M17 roadmap reconciliation commit (`aa18e45`).
- Initial `git status --short` showed no tracked modifications and two
  pre-existing untracked user files:
  - `.gitattributes`
  - lowercase `bugs.md`
  Both were preserved untouched and unstaged throughout M18.
- `LICENSE` contained the exact unresolved placeholder
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`; it was not modified.
- No Git tag, release artifact, or published package existed. No tag, upload,
  or publication was performed.
- `bloodytabs` / `bloodytabs-host` binaries were present as ignored build
  outputs; no generated artifacts were staged.

## 2. Actual application, extension, protocol, and toolchain versions

Read directly from repository files, not old milestone prose:

| Component | Version / identity | Source |
| --- | --- | --- |
| Application package | `0.1.0` | `package.blood`; `bloodytabs --help` |
| Chromium extension | `0.5.0` | `adapters/chromium/manifest.json`; `EXTENSION_VERSION` in `background.js` |
| Firefox/Zen shared extension | `0.2.0` | `adapters/firefox/manifest.json`; `EXTENSION_VERSION` in `background.js` |
| Browser protocol | v1 (`1`) | `protocol/protocol.blood` (`PROTOCOL_VERSION`) |
| Blood toolchain pin | `0.0.23` | `package.blood`; CI `BLOOD_VERSION` |
| Locked `tui` dependency | `v0.0.23` / `f3fc22cb0beab5bef698feaf274a7d472deb61af` | `package.lock` |
| Verified browsers (historical M14–M17 evidence) | Chromium `159.0.8154.112`, Firefox `162.0.2`, Zen `1.28b` on Linux x86-64 | M14–M17 reports; M18 did not rerun real browsers |
| Supported platform claim | Linux x86-64 only | README/docs; macOS/Windows unsupported |

Manifest permission sets were verified as `tabs`, `tabGroups`,
`nativeMessaging`, `storage`, `alarms`, `sessions`; no host permissions or
content scripts. `scripts/check-version.sh --toolchain 0.0.23` passed.

## 3. Installation architecture and browser-specific behavior

- Browser extensions are thin JS adapters; `bloodytabs-host` is the shared
  native-messaging host; the Blood TUI opens the per-user Unix-domain bridge
  socket (`0600`, peer-UID checked by core).
- Host registration is user-level and Linux-only:
  - Chromium:
    `${BLOODTABS_CHROMIUM_PROFILE:-${XDG_CONFIG_HOME:-$HOME/.config}/chromium}/NativeMessagingHosts/com.bloodytabs.host.json`
    with `allowed_origins: ["chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/"]`.
  - Firefox/Zen:
    `${BLOODTABS_FIREFOX_HOME:-$HOME}/.mozilla/native-messaging-hosts/com.bloodytabs.host.json`
    with `allowed_extensions: ["bloodytabs@bloodytabs.dev"]`.
- `install-zen-host.sh` delegates to the shared Gecko installer. Both browsers
  read the same `$HOME/.mozilla/native-messaging-hosts` schema in the verified
  Linux setup.
- The installers register only the manifest; they do not install browsers,
  extensions, or system packages, and they do not assume distro-specific
  browser binary paths. Missing browser executables are reported
  informationally by diagnostics; manifest registration does not require a
  browser binary at install time.
- Browser-specific extension installation limits remain:
  - Chromium unpacked extensions must be reloaded after changes; no signed
    store package was produced.
  - Firefox permanent install requires a signed XPI; unsigned loading is
    temporary/development only.
  - Zen accepts an unsigned permanent XPI only with non-default
    `xpinstall.signatures.required=false`; signed XPI remains the safe path.
- No macOS/Windows installer or launcher was added or claimed.

## 4. Findings for Chromium, Firefox, and Zen

### Chromium

- Fixed ID: `hbifdeolpkkkidgfmiolfhppbjnjjbeb`; version `0.5.0`; MV3 service
  worker `background.js`; permissions verified.
- Custom profile path is supported via `BLOODTABS_CHROMIUM_PROFILE`; default
  path follows `XDG_CONFIG_HOME`/`HOME`.
- Installer output reminder now refers to current version and required
  permissions including `tabGroups` and `sessions`.
- Existing unrelated profiles/config are never recursively modified; only the
  recognized manifest file is managed.

### Firefox

- Shared Gecko manifest uses MV3 `background.scripts` (verified browsers reject
  `service_worker`), fixed ID `bloodytabs@bloodytabs.dev`, version `0.2.0`.
- Shared manifest path under `$HOME/.mozilla/native-messaging-hosts` or
  `BLOODTABS_FIREFOX_HOME`.
- Signed-XPI constraint documented and preserved; no unsigned permanent
  Firefox path was invented.

### Zen Browser

- Uses the shared Firefox adapter/manifest; version `0.2.0`; same Linux
  manifest path and safety behavior.
- Experimental window-sync/workspace limitations remain unchanged:
  BUG-056 (window-sync mirror ambiguity), BUG-065 (active-workspace-only query
  and no workspace identity), BUG-068/BUG-069 handling from M15 preserved.
  No undocumented Zen APIs were used.
- Documentation continues to recommend `zen.window-sync.enabled=false` for
  deterministic per-window/native-group behavior; Zen is not claimed fully
  supported beyond the recorded basic/experimental path.

## 5. Installer/uninstaller/upgrade behavior

Pre-M18 behavior was audited and a concrete security issue was reproduced:
the old installer followed a symlink at the manifest path and overwrote the
outside target file while returning success. It also lacked uninstall/check
support and directly overwrote unrecognized files. This is recorded as
**BUG-080 (fixed in M18)**.

Implemented shared behavior in `scripts/lib/host-install-common.sh` and all
three installers:

- **Argument handling:** `--help`, `--host PATH` / positional host path,
  `--check`/`--status`, `--uninstall`; unknown options/invalid combinations
  fail with explicit status `2`/`1` and no writes.
- **Host validation:** requires a non-empty regular executable file; resolves
  relative paths/directories to an absolute path; rejects control characters;
  JSON-escapes paths (including spaces/quotes/backslashes).
- **Manifest safety:** refuses symlinks, directories, non-regular files, and
  unrecognized existing manifests; verifies ownership markers (`name`,
  `type`, and browser-specific allowed origin/extension) before replacing or
  removing. Unrelated user files in the manifest directory are untouched.
- **Atomic writes:** temporary file in the same manifest directory, `chmod
  0644`, `cmp` for idempotency, atomic `mv` replacement; interrupted writes do
  not replace a valid manifest. Traps clean temporary files on signals.
- **Idempotent reinstall/upgrade:** same content reports already up to date;
  changed host path updates only a recognized BloodyTabs manifest.
- **Safe uninstall:** missing manifest is a successful idempotent no-op;
  recognized manifest is removed; symlink/directory/unrecognized file is
  refused and retained; host binary, extension, browser profile, and manifest
  directory are retained and reported.
- **Diagnostics:** `scripts/check-installation.sh` checks selected/all
  registrations without modification, validates manifest ownership/mode/path/
  executable, reports browser executable presence informationally, and exits
  nonzero when a selected registration is missing/invalid.
- **Isolated verification:** `release_tooling_smoke.py` runs installer flows in
  temporary directories with fake executables, never against real user
  browser profiles/HOME.

**Not verified in M18:** real Chromium/Firefox/Zen fresh-profile installation,
upgrade, and uninstall through actual browser launches. Existing M14–M17
browser tests are not a substitute for that release gate. Real-browser testing
was intentionally not added to this focused validation set.

## 6. Packaging and reproducibility findings

Before M18 there was no packaging automation or checksum artifact workflow.

Implemented:

- `scripts/package-extensions.sh --out DIR`:
  - validates version consistency, manifest JSON/shape, extension
    `EXTENSION_VERSION` match, and adapter directory allowlist;
  - packages only `manifest.json` and `background.js` for Chromium and shared
    Firefox/Zen into deterministic unsigned ZIPs (fixed entry order, timestamp
    `1980-01-01 00:00:00`, mode `0644`, stored entries);
  - verifies archive list, CRC, and exact source contents;
  - rejects unexpected files in adapter source directories;
  - never signs, tags, publishes, or uploads.
- `scripts/package-release.sh --out DIR`:
  - refuses to run while `LICENSE` contains the unresolved placeholder, before
    creating output;
  - requires Linux and built executable `bloodytabs`/`bloodytabs-host`;
  - validates version metadata and builds a deterministic
    `bloodytabs-<version>-linux-<arch>.tar.gz` containing binaries, adapter
    source dirs, safe install/check scripts, selected docs, LICENSE, root
    release docs, `RELEASE_INFO.txt`, and the deterministic unsigned extension
    ZIPs;
  - excludes Git metadata, tests, profiles/caches, secrets, `.gitattributes`,
    and lowercase `bugs.md`;
  - writes deterministic `SHA256SUMS` for the tarball and extension ZIPs;
  - does not tag, publish, or upload; unsigned extension archives are plainly
    labelled as not signed XPIs;
  - docs still require upstream/third-party notice completion for compiled
    binaries before public release.
- `docs/LICENSING.md` was updated with the actual packaging audit; compiled
  binary redistribution obligations remain a release gate, and the exact
  copyright holder still requires maintainer confirmation.

**Verification boundary:** actual repository `package-release.sh` was tested
for placeholder refusal (no output created). Full bundle/checksum determinism
and content exclusions were verified in `release_tooling_smoke.py` using an
isolated fixture repo with a fixture-only finalized license and fake binaries;
the repository `LICENSE` was not modified. Real release packaging remains
blocked by the placeholder and is not claimed ready.

## 7. Native messaging registration and diagnostics

- Generated manifests are canonical JSON with correct name/type/path and
  browser-specific allowed origin/extension.
- `--check` validates manifest existence/regularity/no-symlink/readability,
  recognized ownership, non-group/world-writable permissions, absolute host
  path, and host existence/regular-file/executable checks.
- Browser-facing failure modes are documented in
  `docs/TROUBLESHOOTING.md`:
  - TUI offline/disconnected and browser/native-host startup order;
  - missing/invalid native-host manifest;
  - missing/non-executable host;
  - missing `tabGroups` permission and stale unpacked/temporary extension;
  - bridge socket path mismatch, permissions, stale-socket cleanup;
  - partial installation/recovery and safe uninstall;
  - Firefox signed-XPI and Zen experimental/workspace limits;
  - unsupported macOS/Windows.
- Existing native-host framing/validation and protocol v1 were not changed.
  No sensitive environment dump or profile inspection was added; diagnostic
  output prints only the relevant manifest/target paths and optional browser
  executable presence.

## 8. Security and filesystem safety findings

- **BUG-080 (P0, fixed):** old Linux installers followed manifest symlinks and
  overwrote the symlink target, and directly overwrote unrecognized files.
  Reproduced against a copy of the pre-M18 Chromium installer with a temporary
  profile and outside sentinel file; fixed with ownership/type checks and atomic
  replacement; regression tests cover symlink/unrelated-file refusal for
  install/check/uninstall and sentinel preservation.
- Implemented safeguards: strict POSIX shell quoting, `--` argument separators
  for filesystem operations, no recursive deletion, no broad browser-config
  directory removal, private temp files for manifest writes, safe cleanup trap,
  JSON escaping/rejection of control characters, explicit permissions (`0644`
  manifest, `0755` binaries/scripts), safe output temp paths, explicit allowlists
  in packaging, no temp/profile/secret files in archives.
- Retained existing M13/M17 protections: Unix socket mode `0600` and peer UID
  check, stale-socket ownership rules, bounded bridge/lifecycle resources,
  source ownership/alias invariants, and no telemetry/profile persistence.
- No production Blood runtime or protocol changes were needed for M18; no
  speculative rewrite was performed.

## 9. CI and validation changes

`.github/workflows/ci.yml` now adds inexpensive deterministic checks:

- installs `nodejs` for syntax checks;
- validates all shell scripts with `sh -n`;
- checks extension JS syntax with `node --check`;
- runs `python3 tests/integration/release_tooling_smoke.py` (shell/metadata,
  isolated installers, packaging determinism/content, docs links/versions);
- retains existing version/toolchain check, Blood check/test/lint/builds,
  protocol compatibility, native-host pipe, mock PTY smoke and search/sort
  benchmark smoke.

`tests/integration/release_tooling_smoke.py` was added as a focused CI-safe
test (Python standard library only, temp dirs, no browser). Real-browser tests
remain separate/local or environment-provided; CI does not claim real-browser
coverage.

## 10. Documentation corrections

- `CHANGELOG.md`: added M14 investigation, M15 Zen fixes, M16 adapter fixes,
  M17 reliability fixes, and M18 release-tooling/installer/doc/CI entries;
  preserved historical entries; no release tag/version created.
- `SECURITY.md`: corrected verified environment/version matrix, extension
  versions, full permissions including `tabGroups`, no host permissions/content
  scripts, installer/package safety notes, and update testing guidance.
- `README.md`: fixed ambiguous “Planned in Milestone 13” action-history label,
  added explicit pre-release/license/platform status, updated prerequisites,
  install/check/uninstall/diagnostic instructions, packaging/refusal limits,
  troubleshooting link, and focused test command.
- `docs/TROUBLESHOOTING.md`: added complete user troubleshooting/install
  recovery/safe uninstall/package/socket/unsupported-platform guide.
- `docs/VERSIONING.md`: documented deterministic local packaging, license gate,
  unsigned-XPI limits, release checklist validation/installation/package steps
  and no tag/publish guarantee.
- `docs/LICENSING.md`: documented M18 packaging audit, extension contents,
  bundle license inclusion, refusal on placeholder, binary notice gate, and
  unsupported-platform artifact scope.
- `docs/PLATFORM.md`: added current M18 Linux-only/installer/unsupported
  platform status and preserved historical M6 workspace-focus investigation.
- `docs/BROWSERS.md`, `docs/CHROMIUM.md`, `docs/FIREFOX.md`, `docs/ZEN.md`,
  `docs/TESTING.md`, `docs/ARCHITECTURE.md`, `CONTRIBUTING.md`,
  `tests/integration/README.md`: updated install/check/uninstall/diagnostics,
  packaging, CI-safe tests, and M18 architecture notes.
- `ROADMAP.md`: recorded actual M18 partial progress and remaining blockers;
  **did not mark M18 complete**.
- `BUGS.md`: added BUG-080 with pre-fix reproduction, fix and regression test;
  preserved all prior history and BUG-056/057/065 statuses.
- `LICENSE`: untouched; placeholder remains an explicit release blocker.

## 11. Tests and exact commands executed

From repository root on Linux:

```sh
for f in scripts/*.sh scripts/lib/*.sh; do sh -n "$f" || exit 1; done
node --check adapters/chromium/background.js
node --check adapters/firefox/background.js
node --check tests/integration/adapter_reliability_mock_smoke.js
node --check tests/integration/zen_adapter_mock_smoke.js
./scripts/check-version.sh --toolchain 0.0.23
python3 -m json.tool adapters/chromium/manifest.json >/dev/null
python3 -m json.tool adapters/firefox/manifest.json >/dev/null
python3 tests/integration/release_tooling_smoke.py
python3 tests/integration/protocol_compat_smoke.py
blood check
blood test -k "M17"
git diff --check
```

Additional targeted checks performed during implementation:

- Manual isolated temp-directory installer run for Chromium and shared
  Gecko (install, idempotent repeat, check, uninstall, missing-manifest
  uninstall no-op) using a fake executable path with spaces.
- Manual `package-extensions.sh` runs into two temp output directories with
  byte/hash comparison and ZIP metadata/content inspection.
- Manual `package-release.sh --out <tmp>` against repository placeholder:
  exited nonzero with explicit blocker and created no output.
- `release_tooling_smoke.py` internally runs shell syntax, isolated installer
  flows for Chromium and shared Firefox/Zen (including spaces/quotes in host
  path, upgrade, check, permission failure, unrelated-file and symlink refusal,
  uninstall/no-op), deterministic extension ZIP comparison, placeholder
  refusal, deterministic fixture release bundle/checksum/content/exclusion
  checks, and Markdown link/version checks.

## 12. Results, including failures and unavailable environments

- **Passed:** shell syntax; JS syntax checks; manifest JSON; version check;
  protocol compatibility smoke; `release_tooling_smoke.py`; `blood check`;
  focused `blood test -k "M17"` (24 executed, 24 passed, 0 failed/skipped);
  `git diff --check`; historical symlink-overwrite reproduction on pre-M18
  script (confirmed old bug before fix).
- **No failures remain in the executed focused set.**
- **Intentionally not run / unavailable in this focused M18 run:**
  - full `blood test` / release benchmark matrix (no Blood production code
    changed; avoided expensive suite by task instruction);
  - real Chromium/Firefox/Zen fresh-profile installation/upgrade/uninstall
    browser-launch verification (only isolated temp-dir installer/package
    tests and fake-binary release fixture were run; existing browser
    environments not exercised in M18);
  - actual GitHub Actions workflow execution (workflow edited and locally
    equivalent commands run; hosted runner behavior not available here);
  - actual signed XPI production/installation (signing is external and no
    signing service/credentials exist; no fake XPI created);
  - full compiled-binary third-party notice verification (requires maintainer
    legal/release decision and exact artifact audit per `docs/LICENSING.md`).
- No claim is made that these focused tests equal full release verification or
  real-browser coverage.

## 13. Remaining release blockers

1. **Unresolved `LICENSE` copyright holder:** exact placeholder
   `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` remains; release
   packaging refuses by design until maintainer replaces it.
2. **Binary/third-party notice audit:** exact notice bundle for compiled
   `bloodytabs`/`bloodytabs-host` artifacts (upstream Blood MIT notice,
   third-party-derived components per `docs/LICENSING.md`) is not finalized.
3. **Fresh-profile real-browser installation/upgrade/uninstall verification:**
   not performed in M18 for actual Chromium/Firefox/Zen; installer tests are
   isolated temp-directory/fake-host tests only.
4. **Firefox/Zen signed-XPI distribution path:** permanent Firefox install
   requires signed XPI; Zen unsigned permanent install requires non-default
   preference. No signing/distribution path is established; unsigned local ZIPs
   are not release-signed XPIs.
5. **Actual release artifact/clean-checkout matrix and explicit release
   decision:** no release tag, upload, or publication; no maintainer approval
   for version/tag/distribution; full clean-checkout build/test/lint and full
   release test matrix not executed for release sign-off.
6. **Unsupported platform scope:** macOS/Windows lack implementations and
   verification; they must remain unsupported in any release statement.
7. **Documented experimental/API limits:** BUG-056, BUG-057, BUG-065, BUG-008,
   BUG-035 and per-tab metric unavailability remain documented limitations and
   must not be hidden or silently changed.

## 14. Maintainer decisions still required

- Legal copyright holder for MIT `LICENSE` (exact legal individual/entity).
- Whether/when to create the first release, application version/tag, and which
  artifacts/distribution channels are intended.
- Firefox/Zen signed-XPI signing/distribution path and whether Chromium
  packaged/store distribution is in scope.
- Exact binary/third-party notice bundle approval for compiled release
  artifacts (`docs/LICENSING.md`).
- Approval to run/expose real-browser fresh-profile release matrix in the
  target release environment and any maintainers/GitHub release permissions.
- Later product decisions from the reconciled backlog (M19/M20/M21 scope,
  default UX collapse/Backspace/Esc/mouse behavior, Copy-to-browser/media/
  window features, configuration persistence scope, optional platform/frontend
  work); not started in M18.

## 15. Explicit limitations and unsupported platforms

- Supported/verified platform: Linux x86-64 only, with previously verified
  Chromium 159.0.8154.112, Firefox 162.0.2, Zen 1.28b; M18 did not re-verify
  those browser behaviors.
- macOS/Windows: unsupported, no installers/launchers/collectors; no claims.
- Chromium unpacked extension requires manual reload/remove/reload after
  changes; no signed browser-store package was produced.
- Firefox permanent install requires signed XPI; Zen remains experimental for
  window-sync/workspace behavior; no undocumented Zen APIs.
- Per-tab CPU/memory metrics are unavailable from verified browser APIs; never
  fabricated. Linux process-tree metrics remain host-level.
- Bridge socket/workspace switching limits (BUG-008/BUG-035/BUG-056/BUG-057/
  BUG-065) remain as documented; M18 did not close or narrow them.
- Local packaging generates unsigned extension ZIPs and an explicitly
  non-release-fixture-tested bundle path; actual release packaging is blocked
  by the `LICENSE` placeholder and notice/release decisions.

## 16. M18 acceptance-criteria checklist

- [ ] **LICENSE placeholder resolved or release explicitly blocked** —
  release is explicitly blocked and packaging refuses, but legal placeholder
  resolution remains open and requires maintainer action.
- [ ] **Clean-checkout build/test/lint; version check; reproducible checksummed
  release artifacts** — version check and deterministic tooling/fixture tests
  pass; full clean-checkout build/test/lint release matrix and actual
  repository release artifact were not run because release is blocked.
- [ ] **Fresh temporary-profile real Chromium/Firefox/Zen install/uninstall/
  upgrade verification** — isolated temp-directory fake-host installer tests
  pass; real-browser fresh-profile verification not performed in M18.
- [x] **Troubleshooting guide covers offline, missing manifest, permission,
  socket, stale extension, unsupported browser, clean uninstall/socket
  cleanup** — `docs/TROUBLESHOOTING.md` added and linked.
- [ ] **Full release test matrix passes** — only focused CI-safe release
  tooling/protocol/M17-subset checks executed; full suite/benchmark/real-browser
  release matrix not run.
- [x] **No open P0 confirmed defect or undocumented release-blocking
  limitation** — BUG-080 fixed with regression coverage; remaining open entries
  are documented API/by-design/deferred limitations; release blockers are
  documented above.

**Conclusion:** M18 tooling/documentation work is implemented and locally
verified where feasible, but M18 is **not complete** and BloodyTabs is **not
release-ready** until the open blockers and maintainer decisions are resolved.

## 17. Files changed and commit information

Changed/added in this M18 change set:

- New: `docs/M18_RELEASE_READINESS_AUDIT.md`, `docs/TROUBLESHOOTING.md`,
  `scripts/check-installation.sh`, `scripts/lib/host-install-common.sh`,
  `scripts/package-extensions.sh`, `scripts/package-release.sh`,
  `tests/integration/release_tooling_smoke.py`.
- Modified: `scripts/install-chromium-host.sh`,
  `scripts/install-firefox-host.sh`, `scripts/install-zen-host.sh`,
  `.github/workflows/ci.yml`, `.gitignore`, `BUGS.md`, `CHANGELOG.md`,
  `CONTRIBUTING.md`, `README.md`, `ROADMAP.md`, `SECURITY.md`,
  `docs/ARCHITECTURE.md`, `docs/BROWSERS.md`, `docs/CHROMIUM.md`,
  `docs/FIREFOX.md`, `docs/LICENSING.md`, `docs/PLATFORM.md`,
  `docs/TESTING.md`, `docs/VERSIONING.md`, `docs/ZEN.md`,
  `tests/integration/README.md`.
- Intentionally unchanged: `LICENSE` (placeholder preserved), `.gitattributes`
  and lowercase `bugs.md` (untracked user files untouched/unstaged), all Blood
  production sources, protocol, adapters, and existing test assertions.

**Commit:** baseline `aa18e45`; this change set is committed with the
Conventional Commit message `feat(release): harden installation and release
readiness`. The resulting commit hash is reported in the final task completion
summary (a commit cannot contain its own hash). No tag, upload, or publish was
performed.
