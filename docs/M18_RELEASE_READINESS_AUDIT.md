# M18 — Release Readiness and Production Hardening Audit

**Date:** 2026-12-30
**Status:** **M18 ENGINEERING VERIFICATION COMPLETE; PROJECT LICENSE AND
THIRD-PARTY NOTICES FINALIZED; M18 OVERALL INCOMPLETE — RELEASE BLOCKED / NOT
RELEASE-READY.** Real-browser installation workflows, clean-checkout
build/test/lint/CI-equivalent validation, packaging reproducibility, and notice
provenance audit are complete for the available environment; project MIT
licensing and third-party notices are finalized from pinned evidence, while
signed-distribution/release-artifact/release-approval blockers remain.
**Phase 3 baseline commit:** `b1cabbd` (`fix(release): validate host manifests
and verify browser installs`)
**Phase 1 baseline commit:** `3ccfe53` (`feat(release): harden installation and
release readiness`)
**Earlier baseline:** `aa18e45` (`docs(roadmap): reconcile product roadmap and
release backlog`)
**Scope:** documentation, Linux installation/packaging tooling, CI-safe
validation, real-browser temporary-profile installation verification, clean
checkout packaging reproducibility, and release-documentation reconciliation.
No Blood production code, protocol v1 contract, browser adapter behavior, or
existing test assertion was changed.

## 1. Initial repository baseline and Git state

- Phase 2 started from commit `3ccfe53` on `main` with no tracked working-tree
  modifications and the same two pre-existing untracked user files:
  - `.gitattributes`
  - lowercase `bugs.md`
  Both remained untouched and unstaged throughout Phase 1 and Phase 2.
- `LICENSE` still contains the exact unresolved placeholder
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`; it was not modified.
- No Git tag, release artifact, or published package exists; none was created,
  tagged, uploaded, or published.
- `bloodytabs` / `bloodytabs-host` are ignored build outputs used for real
  browser and packaging verification; no generated outputs were staged.
- Real browser binaries found for Phase 2:
  - `/usr/bin/chromium` — `Chromium 159.0.8154.112 Arch Linux`
  - `/usr/bin/firefox` — `Mozilla Firefox 162.0.2`
  - `/usr/bin/zen-browser` — `Mozilla Zen 1.28b`

## 2. Actual application, extension, protocol, and toolchain versions

Read directly from repository files:

| Component | Version / identity | Source |
| --- | --- | --- |
| Application package | `0.1.0` | `package.blood`; `bloodytabs --help` |
| Chromium extension | `0.5.0` | `adapters/chromium/manifest.json`; `EXTENSION_VERSION` in `background.js` |
| Firefox/Zen shared extension | `0.2.0` | `adapters/firefox/manifest.json`; `EXTENSION_VERSION` in `background.js` |
| Browser protocol | v1 (`1`) | `protocol/protocol.blood` (`PROTOCOL_VERSION`) |
| Blood toolchain pin | `0.0.23` | `package.blood`; CI `BLOOD_VERSION` |
| Locked `tui` dependency | `v0.0.23` / `f3fc22cb0beab5bef698feaf274a7d472deb61af` | `package.lock` |
| M18 Phase 2 verified browsers | Chromium `159.0.8154.112`, Firefox `162.0.2`, Zen `1.28b` on Linux x86-64 | real temporary-profile runs below |
| Supported platform claim | Linux x86-64 only | README/docs; macOS/Windows unsupported |

Manifest permission sets are `tabs`, `tabGroups`, `nativeMessaging`, `storage`,
`alarms`, `sessions`; no host permissions/content scripts.
`scripts/check-version.sh --toolchain 0.0.23` passes.

## 3. Installation architecture and browser-specific behavior

- Blood owns TUI/core/protocol/state/host behavior; extensions are thin JS
  adapters; `bloodytabs-host` is the shared native-messaging host; the TUI
  opens the per-user Unix-domain bridge socket (`0600`, peer-UID checked).
- Linux user-level host registration:
  - Chromium:
    `${BLOODTABS_CHROMIUM_PROFILE:-${XDG_CONFIG_HOME:-$HOME/.config}/chromium}/NativeMessagingHosts/com.bloodytabs.host.json`
    with `allowed_origins: ["chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/"]`.
  - Firefox/Zen:
    `${BLOODTABS_FIREFOX_HOME:-$HOME}/.mozilla/native-messaging-hosts/com.bloodytabs.host.json`
    with `allowed_extensions: ["bloodytabs@bloodytabs.dev"]`.
- `install-zen-host.sh` delegates to the shared Gecko installer; both Firefox
  and Zen read the user-level Gecko manifest directory in this verified setup.
- Installers register only the native-host manifest; they do not install
  browsers/extensions/system packages and do not assume distro-specific binary
  paths. Diagnostics report browser binary presence informationally.
- Browser extension installation limits remain:
  - Chromium unpacked extensions must be reloaded after changes; no signed
    store package was produced.
  - Firefox permanent install requires a signed XPI; unsigned loading is
    temporary/developer-only.
  - Zen unsigned permanent XPI requires non-default signature settings; signed
    XPI remains the safe path. Phase 2 did **not** change signature enforcement
    and did not install an unsigned extension persistently.
- No macOS/Windows installer or launcher exists or is claimed.

## 4. Findings and real-browser verification for Chromium, Firefox, and Zen

All three browsers were available on this host and tested independently with
isolated temporary directories. Results below are actual real-browser runs, not
mock-only claims.

### Temporary-profile isolation method

`tests/integration/release_real_browser_smoke.py` creates a fresh
`tempfile.mkdtemp(prefix=f"bt-m18-{browser}-")` per browser (run with
`TMPDIR=/tmp/opencode`, yielding `/tmp/opencode/bt-m18-<browser>-*`), containing
only temporary `home/`, `profile/`, `bridge.sock`, and browser/TUI logs. It sets
`HOME`, `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, and an explicit
`BLOODYTABS_SOCKET` inside that temp root; installer receives
`BLOODTABS_CHROMIUM_PROFILE=<temp profile>` or
`BLOODTABS_FIREFOX_HOME=<temp home>`. It never targets personal browser
profiles/HOME. Every temp root is removed in `finally`; all runs completed and
cleaned up.

### Chromium — `159.0.8154.112` (`/usr/bin/chromium`)

- **PASS — fresh installation:** actual `install-chromium-host.sh` wrote valid
  JSON manifest in `<temp profile>/NativeMessagingHosts/`, absolute
  `/home/friday/Projects/BloodyTabs/bloodytabs-host` path, mode `0644`, current
  uid ownership, correct `allowed_origins` ID/URL; diagnostics passed.
- **PASS — fresh browser/TUI:** real Chromium launched with temp profile and
  unpacked `adapters/chromium`; actual `bloodytabs --multi` PTY received
  `connected` and marker tab snapshot `M18 Fresh chromium`.
- **PASS — reinstall/upgrade:** same-target reinstall reported already up to
  date and preserved manifest bytes/inode/mtime, unrelated files, and profile
  sentinel data. Copying host to an alternate absolute path and reinstalling
  updated the manifest; relaunched Chromium/TUI received snapshot
  `M18 Upgrade chromium`.
- **PASS — uninstall:** `--uninstall` removed only the recognized manifest;
  unrelated manifest/file, binaries, extension directories, and profile data
  were retained; second uninstall returned a safe no-op; diagnostics then
  reported not registered.
- **PASS — recovery/ambiguity:** recognized manifest pointing at a deleted host
  executable was diagnosed as missing; reinstall with the real host recovered;
  unrelated `{"name": "some-other-tool"}` at the manifest path was refused by
  check/install/uninstall and remained byte-identical.

### Firefox — `162.0.2` (`/usr/bin/firefox`)

- **PASS — fresh installation:** actual `install-firefox-host.sh` wrote valid
  JSON manifest at temp home `.mozilla/native-messaging-hosts/`, absolute host
  path, mode `0644`, current uid, exact `allowed_extensions`; diagnostics
  passed.
- **PASS — fresh browser/TUI:** real headless Firefox launched with temp
  profile/HOME and the shared extension installed temporarily through
  Marionette (`Addon:Install` temporary; supported developer path, signature
  enforcement left at browser default — no `xpinstall.signatures.required=false`
  pref was set); actual BloodyTabs TUI received `connected` and snapshot
  `M18 Fresh firefox`.
- **PASS — reinstall/upgrade, uninstall, recovery/ambiguity:** same checks as
  Chromium all passed, including snapshot `M18 Upgrade firefox` after host-path
  upgrade and relaunch. Permanent signed-XPI installation is not claimed or
  tested as a release package.

### Zen Browser — `1.28b` (`/usr/bin/zen-browser`)

- **PASS — fresh installation:** actual `install-zen-host.sh` (shared Gecko
  installer) wrote valid JSON manifest at temp home
  `.mozilla/native-messaging-hosts/`, absolute host path, mode `0644`, current
  uid, exact `allowed_extensions`; diagnostics passed.
- **PASS — fresh browser/TUI:** real headless Zen launched with temp
  profile/HOME and temporary developer extension via Marionette with signature
  enforcement unchanged; actual BloodyTabs TUI received `connected` and
  snapshot `M18 Fresh zen`.
- **PASS — reinstall/upgrade, uninstall, recovery/ambiguity:** all passed,
  including snapshot `M18 Upgrade zen` after host-path upgrade relaunch.
- Zen's known experimental window-sync/workspace limitations (BUG-056/BUG-065)
  remain; this installer/snapshot verification does not claim workspace parity
  or create a signed XPI.

## 5. Installer/uninstaller/upgrade behavior and verification

Phase 1 fixed BUG-080 (old installers followed manifest symlinks and overwrote
unrecognized files). Shared behavior in `scripts/lib/host-install-common.sh` and
all three installers:

- explicit `--help`, `--host PATH`/positional path, `--check`/`--status`,
  `--uninstall`; invalid options/combinations fail without writes;
- host validation for regular executable absolute path, control-character
  rejection and JSON path escaping;
- manifest ownership/type checks, refusal of symlinks/directories/non-regular/
  unrecognized files, unrelated-file preservation;
- atomic same-directory temporary write, mode `0644`, `cmp` idempotency, atomic
  rename, signal cleanup;
- safe uninstall removing only a recognized manifest (missing manifest is an
  idempotent success), retaining binaries/extensions/profiles/directories;
- aggregate read-only diagnostics `scripts/check-installation.sh`.

Phase 2 real-browser validation confirmed fresh install, reinstall/upgrade,
uninstall, recovery, and ambiguity refusal for Chromium, Firefox, and Zen as
recorded in §4. Phase 2 also found and fixed **BUG-081**: the Phase 1 validation
checked marker text only and returned `ok` for malformed/truncated JSON
manifests. The shared helper now parses and validates canonical JSON shape,
types, keys, browser-specific ID/origin list, and control-free path using Python
3 when available, with a canonical manifest fallback when Python 3 is absent.
Malformed JSON is rejected by check/install/uninstall rather than accepted,
overwritten, or removed. Both parser paths were manually exercised (including a
PATH without `python3` for the fallback).

**Verified in Phase 2:** real-browser fresh/upgrade/uninstall/recovery and
isolated malformed/ambiguous-fixture behavior on the documented Linux paths.
**Not verified/claimed:** permanent signed-XPI installation on Firefox/Zen;
distro-specific browser binary paths; macOS/Windows paths.

## 6. Packaging, reproducibility, and third-party notice findings

### Packaging workflow

- `scripts/package-extensions.sh --out DIR`: validates versions/JSON/adapters,
  packages only `manifest.json` and `background.js` into deterministic unsigned
  ZIPs (fixed entry order, 1980-01-01 timestamps, mode `0644`, stored entries),
  verifies contents/CRC, rejects unexpected adapter files, does not sign/tag/
  upload.
- `scripts/package-release.sh --out DIR`: requires Linux, built executable
  binaries, resolved `LICENSE`, and an approved non-empty
  `THIRD_PARTY_NOTICES.md`; refuses before creating output otherwise. Builds a
  deterministic tar.gz containing binaries, adapter dirs, install/check scripts,
  selected docs, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `RELEASE_INFO.txt`, and
  deterministic unsigned extension ZIPs; excludes Git metadata, tests, profiles/
  caches, secrets, `.gitattributes`, lowercase `bugs.md`, and the internal M18
  audit report; writes deterministic `SHA256SUMS`; never tags/publishes/uploads.
- Phase 2 added the `THIRD_PARTY_NOTICES.md` requirement/inclusion guard after
  the notice audit in §6c identified a packaging omission: compiled binaries
  require upstream/third-party notices, so packaging must not silently proceed
  just because `LICENSE` is resolved.

### Clean-checkout reproducibility results

A clean tracked checkout of the final staged M18 tree was materialized without
Git metadata/user files via `git checkout-index --prefix=... -a` in a temporary
directory under `/tmp/opencode` (`m18-final-clean.*`). A Phase 1 baseline clean
checkout at `3ccfe53` was also tested from `git archive`.

Verified from the clean checkout:

- required scripts present and executable: `check-installation.sh`,
  `check-version.sh`, `install-{chromium,firefox,zen}-host.sh`,
  `package-extensions.sh`, `package-release.sh` (`0755`); shared library `0644`;
- `.git`, `.gitattributes`, and lowercase `bugs.md` absent;
- `scripts/check-version.sh --toolchain 0.0.23` passed;
- `package-extensions.sh` ran twice into separate temp outputs; ZIPs were
  byte-identical; contents exactly `["background.js", "manifest.json"]` with
  fixed timestamps/mode matching adapter source;
- actual `package-release.sh` in the clean checkout refused with exit `1` due
  the unresolved `LICENSE` placeholder and created no output;
- isolated fixture copy of the clean checkout (fixture-only finalized LICENSE
  and fixture-only `THIRD_PARTY_NOTICES.md`, real built binaries copied in) ran
  `package-release.sh` twice; all four outputs were byte-identical, including
  the release tar.gz and `SHA256SUMS`; checksums matched; forbidden members
  (`.git`, `.gitattributes`, `bugs.md`, tests, `__pycache__`, `.pyc`, logs,
  profiles, internal audit report) were absent; required binaries, LICENSE,
  notice file, docs, scripts, adapters, extension ZIPs were present; tar
  entries had mtime 0, uid/gid 0, empty uname/gname.

Packaging hashes (final staged clean tree; fixture release values are
fixture-only and not a release artifact):

| Artifact | SHA-256 |
| --- | --- |
| `bloodytabs-chromium-extension-0.5.0.zip` | `631e37b754cef50f740801afc1e65b0c78f14ff65d12389d26d28d30b3f66ac1` |
| `bloodytabs-firefox-zen-extension-0.2.0.zip` | `f4c9c1c07a72e06412cec64c4430d8f3ed15831958d2ac07a05949bee35cd9d4` |
| Fixture-only `bloodytabs-0.1.0-linux-x86_64.tar.gz` | `a01b4e32fc956499ed5fa1bd678dcaed045af38f5cdb59176cfcd57267c547a0` |

The fixture release bundle contained 49 members including binaries, adapters,
install/check scripts, docs, LICENSE, fixture notice, `RELEASE_INFO.txt`, both
extension ZIPs, and `SHA256SUMS`. The actual repository remains blocked from
release packaging by the unresolved `LICENSE` placeholder and missing approved
`THIRD_PARTY_NOTICES.md`.

### 6c. Third-party notice and redistribution audit

Inspected: installed Blood `0.0.23` toolchain
`/home/friday/.blood/toolchains/v0.0.23/{LICENSE,THIRD-PARTY-NOTICES.md,UNICODE-LICENSE.txt}`;
repository `package.blood`, `package.lock`, `git ls-files`, adapters, docs; and
`file`/`ldd` on `bloodytabs` / `bloodytabs-host`.

- **Source repository:** project-authored Blood/JS/Python/shell/Markdown/config
  only; no vendored third-party source/assets/binaries. `CODE_OF_CONDUCT.md`
  retains Contributor Covenant attribution. No source `THIRD_PARTY_NOTICES`
  needed today; BloodyTabs MIT `LICENSE` placeholder remains unresolved.
- **Source/locked Blood dependencies/build tool:** `package.lock` pins `tui`,
  `terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc` at Blood `v0.0.23`
  (`f3fc22cb...`). Toolchain `0.0.23` is a build-time tool (not needed at
  runtime), MIT licensed `Copyright (c) 2026 Anomaly`; locked packages are
  declared MIT upstream. No external C sources/link libraries/non-Blood FFI
  dependencies are declared in `package.lock` (`0 c_sources, 0 libs`).
- **Extension ZIPs:** only project-authored `manifest.json` + `background.js`;
  no third-party JS, content scripts, or host permissions. No extension
  third-party notice required today, though BloodyTabs MIT `LICENSE` must be
  included after maintainer finalization.
- **Compiled binaries (`bloodytabs` TUI, `bloodytabs-host`):** ELF Linux x86-64
  PIE binaries dynamically linking only libc and dynamic loader; Blood
  runtime/standard library/locked packages are embedded. `bloodytabs` uses
  `std.url` (Unicode IDNA data — upstream notice maps to Unicode License V3)
  and the `tui` -> `terminal`/`ansi`/`ui.tokens` dependency chain; upstream
  `THIRD-PARTY-NOTICES.md` identifies `pkg/terminal/subcell.blood` octant table
  as derived from notcurses (Apache-2.0) and Ghostty (MIT). Therefore the
  likely required compiled-binary notice set includes:
  - upstream Blood MIT `LICENSE` (`Copyright (c) 2026 Anomaly`);
  - Unicode License V3 notice/full text (`UNICODE-LICENSE.txt`);
  - notcurses Apache-2.0 copyright/notice/full license text;
  - Ghostty MIT copyright/notice/full license text.
- **Other upstream toolchain notice entries** (Wycheproof, Zstandard,
  libdeflate, musl math, FDLIBM, Brotli, image-rs, tree-sitter-javascript,
  jsdiff/OpenCode, OpenTUI, Żmij, Dragonbox, 1BRC, Zoekt, Wayland/wlr protocols)
  correspond to modules/test/bench/UI components not directly imported by this
  project source; copying the entire upstream notice file indiscriminately is
  not justified. The binaries are stripped and exact linked-symbol/transitive
  stdlib inclusion has not been proven with a non-stripped release link map, so
  the final scoped notice bundle cannot yet be declared complete. It is a
  maintainer/release action item; no real `THIRD_PARTY_NOTICES.md` was invented.
- **Current packaging result:** `scripts/package-release.sh` now blocks without
  `THIRD_PARTY_NOTICES.md` and includes it in release bundles; source and
  extension packages alone do not fulfill compiled-binary notice obligations.

## 7. Native messaging registration and diagnostics

- Generated manifests are canonical JSON with correct name/type/path and
  browser-specific allowed origin/extension; Phase 2 confirmed valid JSON,
  absolute executable path, mode `0644`, current uid ownership, and actual
  browser discovery/launch through real Chromium/Firefox/Zen sessions.
- `--check` validates file existence/regularity/no-symlink/readability, JSON
  parse/schema/ownership/browser-specific ID, non-group/world-writable mode,
  absolute control-free host path, host existence/regular-file/executable.
- Phase 2 fixed BUG-081 so malformed/truncated JSON manifests are no longer
  reported `ok`; missing registered host executables are reported as missing;
  ambiguous/unrelated manifests are refused by install/check/uninstall.
- `scripts/check-installation.sh` aggregates Chromium and shared Gecko checks
  without modifying files and reports browser executable presence
  informationally. Troubleshooting guide covers offline/disconnected, missing
  manifest, missing/non-executable host, missing `tabGroups`, stale extension,
  socket path/permissions/stale cleanup, partial recovery, safe uninstall,
  signed-XPI/Zen limits, and unsupported platforms.
- Native-host framing/validation and protocol v1 were unchanged; no sensitive
  environment dumps or profile inspection were added.

## 8. Security and filesystem safety findings

- **BUG-080 (P0, fixed Phase 1):** old installers followed manifest symlinks,
  overwrote unrecognized files, and lacked safe atomic/deletion verification.
  Reproduced on old script with temporary profile + outside sentinel file;
  fixed with ownership/type checks, JSON escaping, atomic temp+rename, idempotent
  upgrade, and ownership-verified uninstall. Regression tests cover symlink/
  unrelated-file refusal and sentinel preservation.
- **BUG-081 (P2, fixed Phase 2):** diagnostics accepted malformed JSON manifests
  with matching marker lines as valid `ok`. Reproduced with truncated
  manifest; fixed via shared JSON validation (with canonical fallback); test
  covers malformed check/install/uninstall refusal and unchanged bytes.
- Phase 2 isolated real-browser tests confirm unrelated manifest/file and
  profile sentinel data persist through reinstall/upgrade/uninstall and that
  ambiguous manifests are never overwritten/deleted. Temp browser profiles/HOME
  and sockets are created under per-run temp roots and removed; no personal
  profile or real browser config was touched.
- Implemented safeguards retained: strict quoting/`--` separators, no recursive
  broad deletions, private manifest temp files, explicit modes, packaging
  allowlists/exclusions, `0600` Unix socket + peer UID checks, M13 resource
  bounds, M17 source ownership/stale-cache invariants; no Blood runtime changes.

## 9. CI and validation changes

- Prior Phase 1 CI additions remain: shell `sh -n`, JS `node --check`, version
  consistency, `release_tooling_smoke.py` (isolated installers, packaging
  determinism/content, docs links/versions), plus existing Blood builds/tests/
  lint/protocol/host/PTY/benchmark-smoke checks.
- Phase 2 expanded `release_tooling_smoke.py` with malformed JSON manifest
  refusal and missing/approved `THIRD_PARTY_NOTICES.md` packaging-guard tests.
- Added `tests/integration/release_real_browser_smoke.py` for local/manual
  real-browser verification (not added to CI because it requires installed
  Chromium/Firefox/Zen and temporary browser profiles; real-browser runs are
  distinct from CI-safe checks). No CI workflow change was required in Phase 2.
- Existing real-browser integration suites remain separate from CI-safe tests;
  CI results are not represented as real-browser coverage.

## 10. Documentation corrections

- `BUGS.md`: added BUG-081 with reproduction, fix and regression coverage;
  BUG-080 and all prior history/statuses preserved.
- `CHANGELOG.md`: added Phase 2 manifest-validation/notice-guard/real-browser
  verification entry; M14–M17/M18 Phase 1 entries preserved; no release tag or
  version bump.
- `docs/LICENSING.md`: documented actual Phase 2 toolchain notice findings,
  likely required compiled-binary notices, unverified link-map boundary, no
  invented real notice file, and `THIRD_PARTY_NOTICES.md` packaging guard.
- `docs/VERSIONING.md`, `docs/TROUBLESHOOTING.md`, `README.md`: updated release
  packaging gates to require both finalized `LICENSE` and approved
  `THIRD_PARTY_NOTICES.md`; no release-readiness claim.
- `docs/TESTING.md`, `tests/integration/README.md`: documented local
  real-browser `release_real_browser_smoke.py` commands/isolation and its
  temporary-extension/no-signature-change boundaries.
- `ROADMAP.md`: updated only verified M18 progress (real-browser verification,
  clean-checkout packaging, BUG-081); still IN PROGRESS, not complete.
- `docs/M18_RELEASE_READINESS_AUDIT.md`: this Phase 2 audit update.
- `LICENSE`: unchanged placeholder. No unrelated docs modified.

## 11. Tests and exact commands executed

Phase 2 commands (from repository root unless noted; run with isolated temp
profiles/directories and no personal profile access):

```sh
for f in scripts/*.sh scripts/lib/*.sh; do sh -n "$f" || exit 1; done
python3 -m py_compile tests/integration/release_real_browser_smoke.py
python3 tests/integration/release_tooling_smoke.py
TMPDIR=/tmp/opencode python3 tests/integration/release_real_browser_smoke.py chromium
TMPDIR=/tmp/opencode python3 tests/integration/release_real_browser_smoke.py firefox
TMPDIR=/tmp/opencode python3 tests/integration/release_real_browser_smoke.py zen
TMPDIR=/tmp/opencode python3 tests/integration/release_real_browser_smoke.py all
git diff --check
```

Manual malformed-manifest reproduction (temporary profile/truncated JSON):

```sh
# Pre-fix: install-chromium-host.sh --check returned 0/ok for truncated JSON.
# Post-fix: returns 1 with "manifest is not valid JSON or is not a recognized
# BloodyTabs chromium manifest"; release_tooling_smoke covers check/install/
# uninstall refusal and byte preservation.
```

Dependency-free canonical fallback check (temporary PATH without `python3`):
`install-chromium-host.sh --check` succeeded for canonical manifest and failed
with malformed JSON.

Clean-checkout/packaging commands (temporary clean tree under
`/tmp/opencode/m18-final-clean.*`, no Git metadata/user files):

```sh
git checkout-index --prefix="$clean/" -a
cd "$clean"
./scripts/check-version.sh --toolchain 0.0.23
./scripts/package-extensions.sh --out "$base/ext-a"
./scripts/package-extensions.sh --out "$base/ext-b"
sha256sum "$base/ext-a"/*.zip "$base/ext-b"/*.zip
cmp "$base/ext-a/bloodytabs-chromium-extension-0.5.0.zip" "$base/ext-b/bloodytabs-chromium-extension-0.5.0.zip"
cmp "$base/ext-a/bloodytabs-firefox-zen-extension-0.2.0.zip" "$base/ext-b/bloodytabs-firefox-zen-extension-0.2.0.zip"
./scripts/package-release.sh --out "$base/blocked-release"   # expected refusal (placeholder), no output
# Fixture-only release reproducibility (separate temporary copy; fixture-only
# finalized LICENSE + fixture-only THIRD_PARTY_NOTICES.md + real built binaries):
./scripts/package-release.sh --out "$base/release-a"
./scripts/package-release.sh --out "$base/release-b"
cat "$base/release-a/SHA256SUMS"
cmp "$base/release-a/<artifact>" "$base/release-b/<artifact>"   # tar + both extension ZIPs
```

No Blood production source changed; the full Blood test/benchmark suite was not
run in Phase 2 per instruction. Prior Phase 1 focused validation (`blood check`,
`blood test -k "M17"`, protocol compatibility, JS/JSON/version checks) remains
recorded in its commit/report; Phase 2 ran the focused release/real-browser/
clean-checkout suite above.

## 12. Results, including failures and unavailable environments

- **Passed Phase 2:**
  - real-browser Chromium 159.0.8154.112: fresh install/browser/TUI snapshot,
    reinstall, host-path upgrade/relaunch snapshot, uninstall/no-op, missing-host
    recovery, ambiguous-manifest refusal — **PASS**;
  - real-browser Firefox 162.0.2 (temporary developer extension, default
    signature enforcement): all same checks — **PASS**;
  - real-browser Zen Browser 1.28b (temporary developer extension, default
    signature enforcement): all same checks — **PASS**;
  - clean checkout at final staged tree + `3ccfe53` baseline: tracked executable
    scripts, absent user/Git files, version check, deterministic extension ZIPs,
    placeholder refusal, deterministic fixture release bundle/checksums/content
    exclusions — **PASS**;
  - shell syntax, Python compile, `release_tooling_smoke.py`, malformed JSON
    check and Python-less canonical fallback — **PASS**.
- **Failures found and fixed in Phase 2:**
  - pre-fix diagnostics returned `ok` for malformed JSON manifest (BUG-081);
    now fixed and covered by regression tests. No other real-browser or clean
    packaging failure occurred.
- **Not tested / unavailable / out of scope in Phase 2:**
  - full Blood test/lint/benchmark matrix and full clean-checkout build/test/
    lint release matrix (no Blood production code changed; task says avoid full
    suite; actual release remains blocked);
  - permanent signed Firefox/Zen XPI production/install (no signing service or
    signed artifact exists; no signature enforcement changed);
  - actual repository release bundle/publishing (intentionally refused while
    LICENSE placeholder and THIRD_PARTY_NOTICES.md remain unresolved);
  - macOS/Windows (unsupported/unavailable, not applicable);
  - real-browser matrix beyond the three installed browsers/versions recorded
    above.
- No real-browser success is inferred from mock/CI-safe tests; each browser
  result above came from its actual browser session.

## 13. Remaining release blockers

1. **Project license / notice file:** resolved in §19 — MIT `LICENSE` is
   finalized as `Copyright (c) 2026 Hamzah Shahbaz Khan`, and
   `THIRD_PARTY_NOTICES.md` is present with pinned-source license/attribution
   texts and documented limitations.
2. **Final-artifact notice scope limitation:** stripped binaries and absence
   of a final release-optimized link/symbol map prevent exhaustive attribution;
   the notcurses upstream revision/separate NOTICE file is not recorded in the
   pinned Blood notice/source. Current notice set is conservative and
   evidence-based; revisit if a final release build links additional components
   or upstream NOTICE confirmation is required.
3. **Release distribution/sign-off:** clean-checkout build/test/lint/CI/
   packaging/performance engineering verification passes (§18); actual tagged
   release distribution/sign-off remains blocked by signed-XPI constraints,
   release approval, and absence of a real release artifact. No release
   artifact or tag has been produced.
4. **Firefox/Zen signed-XPI distribution path:** permanent Firefox requires
   signed XPI; Zen unsigned permanent install requires non-default preference.
   No signing/distribution path established; unsigned local ZIPs are not signed
   XPIs.
5. **Actual release artifact/tag/distribution and maintainer approval:** no
   tag/upload/publish; no release version/tag/distribution decision or explicit
   maintainer approval.
6. **Unsupported platform scope:** macOS/Windows not implemented/verified;
   must remain unsupported in release claims.
7. **Documented browser/API limitations:** BUG-056/BUG-057/BUG-065/BUG-008/
   BUG-035 and unavailable per-tab metrics remain documented; Zen experimental;
   do not hide or fabricate capabilities/metrics.

## 14. Maintainer decisions still required

- Legal copyright holder for MIT `LICENSE`.
- Exact compiled-binary `THIRD_PARTY_NOTICES.md` content/approval (and final
  linked-binary check) before release packaging.
- First release version/tag, artifact set, distribution channels, and explicit
  publish/tag approval.
- Firefox/Zen signed-XPI signing/distribution path and Chromium package/store
  distribution scope.
- Release sign-off approval for full clean-checkout build/test/lint/performance
  matrix in target environment.
- Later product decisions (M19/M20/M21 scope, UX defaults, copy/media/window
  features, configuration persistence, optional platform/frontend work) — not
  started in M18.

## 15. Explicit limitations and unsupported platforms

- Supported/verified platform: Linux x86-64 with Chromium `159.0.8154.112`,
  Firefox `162.0.2`, Zen `1.28b` (Phase 2 real installation/TUI snapshot
  validation completed on these exact binaries); Zen remains experimental for
  window-sync/workspace behavior (BUG-056/BUG-065). No macOS/Windows support or
  installers.
- Chromium unpacked extension needs manual reload/remove/reload after changes;
  no signed store package.
- Firefox permanent install requires signed XPI; Phase 2 used only temporary
  developer extension installation via Marionette with default signature
  enforcement. Zen unsigned-XPI workaround remains non-default/not used.
- Per-tab CPU/memory metrics are unavailable from verified browser APIs and
  never fabricated; resource monitoring remains Linux host process-tree scope.
- BUG-008 (workspace switching), BUG-035 (timestamp freshness), BUG-056,
  BUG-057, BUG-065 remain open/deferred/by-design as documented; M18 did not
  change them.
- Local packaging produces deterministic unsigned extension ZIPs and, only in
  fixture tests, fixture bundles; actual release packaging is blocked by
  LICENSE + notice bundle + release approval.

## 16. M18 acceptance-criteria checklist

- [x] **LICENSE placeholder resolved or release explicitly blocked** —
  placeholder replaced with maintainer-authorized `Copyright (c) 2026 Hamzah
  Shahbaz Khan`; standard MIT text retained; packaging safety placeholder check
  remains for future regressions.
- [x] **Clean-checkout build/test/lint; version check; reproducible checksummed
  release artifacts** — clean checkout `b1cabbd` passed full build/check/lint/
  415-test suite and CI-equivalent integration, plus deterministic extension
  ZIP and fixture release-bundle/checksum reproducibility (see §18). Actual
  release artifact packaging remains intentionally blocked by `LICENSE`/
  `THIRD_PARTY_NOTICES.md`; fixture-only evidence is not treated as a real
  release artifact.
- [x] **Fresh temporary-profile real Chromium/Firefox/Zen install/uninstall/
  upgrade verification** — Chromium 159.0.8154.112, Firefox 162.0.2, Zen 1.28b
  passed fresh install, actual native-host/TUI snapshot, idempotent reinstall,
  host-path upgrade, safe uninstall/no-op, missing-host recovery, and
  ambiguous-manifest refusal in isolated temp profiles. Firefox/Zen permanent
  signed-XPI install remains an explicitly documented constraint, not claimed.
- [x] **Troubleshooting guide covers offline, missing manifest, permission,
  socket, stale extension, unsupported browser, clean uninstall/socket
  cleanup** — `docs/TROUBLESHOOTING.md` covers all; updated packaging gates.
- [x] **Full release engineering test matrix passes for available scope** —
  clean-checkout Blood check/test/lint/builds, 14 extra CI-safe integration
  suites, protocol/host/mock PTY/benchmark smoke, real-browser install flows,
  and interactive performance baseline all passed; signed Firefox/Zen
  distribution is separately **BLOCKED**, macOS/Windows **NOT SUPPORTED**, and
  actual release distribution/sign-off remains blocked.
- [x] **No open P0 confirmed defect or undocumented release-blocking
  limitation** — BUG-080 fixed; BUG-081 fixed; remaining open entries are
  documented limitations. Release blockers are documented above.

**Conclusion:** M18 engineering verification is complete for the available
Linux environment: real-browser installation workflows, clean-checkout
build/test/lint/CI checks, deterministic packaging mechanics, and notice
provenance investigation all pass/are documented. Project MIT licensing and
third-party notices are finalized from pinned evidence (§19). **M18 overall
remains incomplete** and **BloodyTabs is not release-ready** because signed
Firefox/Zen distribution, actual release artifact/tag/publication approval,
final-artifact notice-scope/notcurses-NOTICE confirmation limitations, and
maintainer release decisions remain blocked/unresolved. Fixture-only packaging
and temporary developer browser extensions are not real release artifacts or
signed distribution.

## 17. Files changed and commit information

Phase 2 changed/added files (relative to Phase 1 commit `3ccfe53`):

- New: `tests/integration/release_real_browser_smoke.py`
- Modified: `BUGS.md`, `CHANGELOG.md`, `README.md`, `ROADMAP.md`,
  `docs/LICENSING.md`, `docs/M18_RELEASE_READINESS_AUDIT.md`,
  `docs/TESTING.md`, `docs/TROUBLESHOOTING.md`, `docs/VERSIONING.md`,
  `scripts/lib/host-install-common.sh`, `scripts/package-release.sh`,
  `tests/integration/README.md`, `tests/integration/release_tooling_smoke.py`.
- Intentionally unchanged: `LICENSE`, pre-existing untracked `.gitattributes`
  and lowercase `bugs.md`, all Blood production sources/protocol/adapters and
  existing test assertions.

**Commit:** Phase 1 baseline `3ccfe53`; Phase 2 changes are committed with
Conventional Commit message
`fix(release): validate host manifests and verify browser installs`.
The resulting Phase 2 commit hash is reported in the final completion summary
(a commit cannot contain its own hash). No release tag, upload, or publish was
performed.

## 18. Phase 3 — Final clean-checkout engineering verification and release sign-off

**Phase 3 baseline:** `b1cabbd1591685bf14e9a7ec574d40dd3203d47f`
(`fix(release): validate host manifests and verify browser installs`)
**Clean checkout identity:** temporary archive checkout at `/tmp/opencode/m18-phase3.vqtZbu/checkout`
created with `git archive b1cabbd | tar -x -C <temp>`; 187 tracked files, no
`.git`, no `.gitattributes`, no lowercase `bugs.md`; cleaned after validation.
**Environment:** `Linux 7.3.11-arch1-2 x86_64 GNU/Linux`; Blood toolchain
`0.0.23` (`#304e45c1`, store vintage `#ce5d0f30`); Python `3.14.10`; Node
`v26.15.1`; `lld` present (`/usr/bin/lld`); repository default build tooling
was used from the Blood toolchain.
**Versions verified:** application `0.1.0`; Chromium extension `0.5.0`;
Firefox/Zen extension `0.2.0`; protocol v1 (`1`); Blood toolchain pin `0.0.23`;
`package.lock` locked six Blood packages (`tui`, `terminal`, `fuzzy`, `ansi`,
`ui.tokens`, `ui.doc`) at commit `f3fc22cb0beab5bef698feaf274a7d472deb61af`.

### 18.1 Clean-checkout commands and results

All commands below ran inside the isolated clean checkout unless noted.

| Check | Exact command | Result |
| --- | --- | --- |
| Version/toolchain | `./scripts/check-version.sh --toolchain 0.0.23` | PASS: `version check ok: application=0.1.0 chromium-extension=0.5.0 firefox-zen-extension=0.2.0 toolchain=0.0.23` |
| Shell syntax | `for script in scripts/*.sh scripts/lib/*.sh; do sh -n "$script"; done` | PASS |
| JS syntax | `node --check adapters/chromium/background.js`; `node --check adapters/firefox/background.js` | PASS |
| Manifest JSON | `python3 -m json.tool adapters/chromium/manifest.json`; same for `adapters/firefox/manifest.json` | PASS |
| Release tooling/docs | `python3 tests/integration/release_tooling_smoke.py` | PASS: `release tooling smoke test: ok (app 0.1.0, Chromium 0.5.0, Firefox/Zen 0.2.0, protocol 1, Blood 0.0.23)` |
| Dependency resolution | `blood pkg lock` | PASS: `6 verified dependencies`; `terminal`/`tui` ffi `0 c_sources, 0 libs`; `package.lock` unchanged |
| Blood check | `blood check` | PASS: `ok: check` |
| Blood full suite (uncached) | `BLOOD_NO_VERDICT_CACHE=1 blood test` | PASS: `listed=0 picked=415 executed=415 passed=415 failed=0 skipped=0 refused=0` |
| Blood full suite (exact CI command) | `blood test` | PASS: `listed=0 picked=415 executed=355 passed=415 failed=0 skipped=0 refused=0 cached=60` |
| Blood lint | `blood lint` | PASS: `ok: 0 lint findings` |
| Build TUI | `blood build` | PASS: built `bloodytabs` (2,756,400 bytes) |
| Build native host | `blood build bloodytabs.host.main -o bloodytabs-host` | PASS: built `bloodytabs-host` (937,376 bytes) |
| Protocol compatibility | `python3 tests/integration/protocol_compat_smoke.py` | PASS: 37 payload types, 24 capabilities, Chromium + Firefox/Zen strict validators |
| Native host pipe | `python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host` | PASS: bridge pipe, metrics interception, invalid browser/TUI frame lengths, TUI write-failure reconnect, wait/reconnect tests |
| Mock TUI PTY | `python3 tests/integration/tui_mock_pty_smoke.py` | PASS |
| CI release benchmark smoke | `blood test --release -k "search and sorting latency" --show-output` | PASS: 1 picked/executed/passed; recorded timings in log |
| Interactive performance baseline | `python3 tests/integration/performance_baseline.py` | PASS: startup `11.8 ms`; idle CPU `0.00%`; idle RSS `5.05 MB`; input-to-render avg `2.11 ms`, p95 `2.72 ms`, max `2.83 ms` (22 samples); consistent with recorded baseline range |

Additional documented CI-safe integration suites executed from the clean
checkout, all **PASS**:

```text
transport_resilience_smoke.py, multi_browser_worker_smoke.py,
browser_lifecycle_smoke.py, bridge_limits_smoke.py,
startup_reconnect_smoke.py, adapter_reliability_mock_smoke.py,
zen_adapter_mock_smoke.py, reliability_transport_stress.py,
tui_navigation_mock_pty_smoke.py, tui_window_sections_mock_pty_smoke.py,
tui_move_picker_mock_pty_smoke.py, tui_domain_tree_mock_pty_smoke.py,
tui_native_groups_mock_pty_smoke.py, tui_native_groups_bridge_pty_smoke.py
```

Observed transport/lifecycle smoke results included bridge limits
(`BRIDGE_LIMITS max_connections=2 excess_reject_ms=0.54 churn_64_ms=2582.90`),
transport stress (200 churn / 18 malformed peers; fds/threads/RSS stable),
startup reconnect, and all mock PTY suites.
Build output binaries were reproducible with the main workspace build:
`bloodytabs` SHA-256 `3ddf5a51e80d95a157f8b019e9ee99c2fdc81a2d61b323da18de60134a405732`;
`bloodytabs-host` SHA-256 `dceb19395da39ab3f1eb7640efd2a96b79089bfbcca4a8cd2d0dd8aa0ec7ec2f`.

Failures/unavailable checks in clean checkout:
- None of the executed CI/CI-safe/build/package checks failed.
- Full Blood suite was run uncached (415 executed) and via exact CI command
  (415 passed, 355 executed + 60 cached).
- No macOS/Windows execution environment; those remain unsupported.
- No signed XPI tooling/credentials; signed distribution remains blocked.
- No real release artifact generation was attempted (intentionally refused by
  packaging gates).

### 18.2 Packaging revalidation from clean checkout

- `scripts/package-extensions.sh` run twice into separate outputs: byte-identical
  ZIPs. Both contain exactly `background.js` and `manifest.json`; fixed
  timestamp `1980-01-01 00:00:00`; file mode `0644`; CRC `testzip()` none;
  SHA-256:
  - Chromium `0.5.0`: `631e37b754cef50f740801afc1e65b0c78f14ff65d12389d26d28d30b3f66ac1`
  - Firefox/Zen `0.2.0`: `f4c9c1c07a72e06412cec64c4430d8f3ed15831958d2ac07a05949bee35cd9d4`
- Actual clean-checkout `scripts/package-release.sh --out ...` refused with
  exit `1` at Phase 3 baseline `b1cabbd` because `LICENSE` contained
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`; no output directory
  was created. (Placeholder later finalized in §19; refusal checks remain for
  regression.)
- Disposable fixture from the clean checkout (fixture-only finalized LICENSE;
  fixture-only `THIRD_PARTY_NOTICES.md`; clean-built binaries) confirmed:
  - missing `THIRD_PARTY_NOTICES.md` refused with exit `1`, no output;
  - empty `THIRD_PARTY_NOTICES.md` refused with exit `1`, no output;
  - two runs with fixture notice produced byte-identical tar.gz, extension
    ZIPs and `SHA256SUMS`;
  - fixture `SHA256SUMS` (fixture-only; not a release artifact):
    - `cb2f4e2181dd282aba6acb9a9c4d012b01d7d2e3defc95e9c40545f05075dd8b  bloodytabs-0.1.0-linux-x86_64.tar.gz`
    - `631e37b754cef50f740801afc1e65b0c78f14ff65d12389d26d28d30b3f66ac1  bloodytabs-chromium-extension-0.5.0.zip`
    - `f4c9c1c07a72e06412cec64c4430d8f3ed15831958d2ac07a05949bee35cd9d4  bloodytabs-firefox-zen-extension-0.2.0.zip`
  - fixture tar had 49 members, mtime 0, uid/gid 0, empty uname/gname; required
    binaries/adapters/install scripts/docs/LICENSE/notice/extension ZIPs
    present; excluded Git metadata, `.gitattributes`, lowercase `bugs.md`,
    tests, caches, profiles, `.pyc`, logs, and internal M18 audit report.
- `scripts/check-installation.sh` in clean checkout:
  - with isolated temp HOME/profile and no manifest: exit `1`, reported
    `not registered`;
  - after isolated install: reported `installation check ok`;
  - after uninstall: registration removed.

### 18.3 Third-party notice provenance final findings

Evidence gathered from actual clean-checkout builds and locally available
toolchain/package sources (no notice file fabricated):

- `package.blood` direct dependency: `tui` (Blood package, Env capability,
  ffi allowed for terminal); `package.lock` resolves `tui`, `terminal`,
  `fuzzy`, `ansi`, `ui.tokens`, `ui.doc` at Blood `v0.0.23`
  (`f3fc22cb0beab5bef698feaf274a7d472deb61af`). `package.lock` output reports
  `0 c_sources, 0 libs`; no vendored third-party source/assets in repository.
- Build-time tools: Blood `0.0.23` toolchain (MIT `Copyright (c) 2026 Anomaly`),
  local clang/lld build tooling; not redistributed by release packaging.
- Runtime dynamic linkage: `ldd` on both clean-built binaries shows only
  `libc.so.6` and the dynamic loader; Blood runtime/stdlib/packages are
  embedded.
- **TUI `bloodytabs` evidence:** disposable `blood build --symbols --dev`
  output (not committed) contains `blood$std.idna_*` symbols
  (`std.idna_lookup`, `std.idna_to_ascii_whatwg`, `std.idna_nfc`, etc.),
  source paths `std/url/idna.blood` (73 string references),
  `std/unicode.blood` (22), and `.blood/pkgs/5d3b4f1b.../subcell.blood`;
  symbols include `terminal_terminal.ghostty_wide_graphemes` and
  `terminal_terminal.term_kind_supports_octants`. Cached locked package source
  `pkg/terminal/subcell.blood:181` explicitly states:
  `// Octant lookup table derived from Ghostty v1.3.1 and notcurses octtrans.`
  Stripped clean binary `.blood_blame` also contains `std/unicode.blood` and
  `std/url/idna.blood` path strings. This supports likely required TUI notices:
  upstream Blood MIT, Unicode License V3, notcurses Apache-2.0, Ghostty MIT.
- **Host `bloodytabs-host` evidence:** symbol/source inspection found no
  `std/url/idna`, `std/unicode`, `terminal`/`tui`, `subcell`, Ghostty or
  notcurses symbols/paths; standard modules observed were JSON/parse/float/
  math/OS/sys/runtime. Evidence supports upstream Blood MIT notice for the
  host binary; no current basis for Unicode/notcurses/Ghostty notices in host.
- **Not evidenced in binary scans:** `pkg/regex`, `pkg/tls`, `std/crypto`,
  `std/compress`, `pkg/brotli`, `pkg/image`, `pkg/tree_sitter`, `pkg/diff`,
  `std/text/f32.blood`, `std/text/f64.blood`, `pkg/ui/linux`, 1BRC/Zoekt,
  OpenTUI conformance tests. `std/math/exp.blood` path appeared in symbol
  metadata but no expm1/log2/log10 symbols were found; FDLIBM inclusion is not
  established. Do not include these blindly.
- **Limitation:** final release binaries are stripped and a final
  release-optimized link/symbol map has not been produced; optimizer inlining
  can affect exact table inclusion. The conservative TUI notice set above is
  evidence-supported but final `THIRD_PARTY_NOTICES.md` remains
  maintainer/release-blocked. No copyright holder/license term was invented.

### 18.4 Release sign-off matrix

| Area / item | Status | Evidence / explanation |
| --- | --- | --- |
| Linux clean-checkout build | **PASS** | `blood build` and host build succeeded from isolated clean checkout `b1cabbd`; binaries built and hashes matched main workspace build. |
| Blood unit tests | **PASS** | Uncached full suite 415/415 passed; exact CI command reported 415 passed (355 executed + 60 cached), 0 failed/skipped/refused. |
| Lint/check | **PASS** | `blood check` `ok: check`; `blood lint` `0 lint findings`. |
| JavaScript validation | **PASS** | `node --check` both adapter JS files; protocol compatibility smoke strict validators passed. |
| Shell validation | **PASS** | `sh -n` all `scripts/*.sh` and `scripts/lib/*.sh` passed. |
| Extension packaging | **PASS** | Deterministic unsigned ZIPs built twice with identical hashes/content/timestamps/modes. |
| Release bundle packaging (actual) | **BLOCKED** | Actual release artifact/tag/publication remains blocked by signed-distribution/release approval; Phase 3 clean-checkout refusals predated §19 finalization. Packaging gates now have finalized LICENSE/notices but no real release artifact was created. |
| Release bundle mechanics (fixture-only) | **PASS** | Fixture copy with fixture-only license/notice and clean binaries produced reproducible bundle; not a real release artifact test. |
| Checksums (actual release) | **BLOCKED** | Actual release artifact/packaging blocked; no real release checksums exist. |
| Checksum mechanics (fixture-only) | **PASS** | `SHA256SUMS` matched all three fixture artifacts; two runs byte-identical. |
| Chromium installation | **PASS** | Real Chromium 159.0.8154.112 temp-profile installer/native-host/TUI snapshot verification (Phase 2). |
| Firefox installation | **PASS** | Real Firefox 162.0.2 temp-profile installer/native-host/TUI snapshot using temporary developer extension; not signed permanent distribution. |
| Zen installation | **PASS** | Real Zen 1.28b temp-profile installer/native-host/TUI snapshot using temporary developer extension; experimental caveats preserved. |
| Reinstall/upgrade | **PASS** | Real-browser same-target idempotent reinstall and host-path upgrade/relaunch snapshot passed for all three. |
| Uninstall | **PASS** | Real-browser safe uninstall removed only owned manifest, retained unrelated/profile/binaries, second uninstall no-op. |
| Recovery | **PASS** | Missing executable diagnosis + reinstall recovery and ambiguous-manifest refusal passed for all three. |
| Native messaging | **PASS** | Real browsers discovered/launched native host and TUI received snapshots; clean native-host pipe tests passed. |
| Signed Firefox distribution | **BLOCKED** | No signed XPI or signing/distribution path exists; signature requirements were not disabled. |
| Signed Zen distribution | **BLOCKED** | No signed XPI/safe permanent distribution path established; unsigned workaround not used. |
| Third-party notices | **PASS** | `THIRD_PARTY_NOTICES.md` added from pinned toolchain/package evidence with full Blood MIT, Unicode V3, notcurses Apache-2.0, Ghostty MIT texts and scope/limitations (§19). |
| License confirmation | **PASS** | `LICENSE` finalized as standard MIT with `Copyright (c) 2026 Hamzah Shahbaz Khan`; placeholder removed (§19). |
| Documentation consistency | **PASS** | `release_tooling_smoke.py` local Markdown link/version checks passed; docs reconciled for M18. |
| macOS support | **NOT SUPPORTED** | No installers/launchers/collectors/verification; unsupported. |
| Windows support | **NOT SUPPORTED** | No installers/launchers/collectors/verification; unsupported. |
| Performance baseline comparison | **PASS** | CI release search/sort smoke passed; interactive mock baseline 11.8 ms startup, 0.00% idle CPU, 5.05 MB RSS, 2.11 ms input avg; consistent with recorded ranges (single run). |

### 18.5 Remaining release blockers and maintainer decisions (unchanged/confirmed)

Resolved by §19:
- `LICENSE` copyright-holder placeholder replaced with authorized
  `Hamzah Shahbaz Khan` under standard MIT; project ownership evidence checked.
- `THIRD_PARTY_NOTICES.md` added with pinned-source license/attribution texts
  and documented final-link-map/notcurses-NOTICE limitations.

Still blocked:
1. Final-artifact notice-scope limitation: stripped binaries/no final
   release-optimized link map prevent exhaustive attribution; notcurses
   upstream revision/separate NOTICE file is not recorded in pinned evidence.
2. Real release distribution/tag/version/publication approval and signed
   Firefox/Zen distribution path not established.
3. macOS/Windows unsupported; signed permanent Firefox/Zen installation not
   tested/claimed.

Maintainer decisions still required:
- Confirm whether final release build/notice scope requires additional
  linked-binary/link-map or upstream notcurses NOTICE confirmation.
- First release version/tag, artifact set, distribution channels, explicit
  publish approval.
- Firefox/Zen signing/distribution path and Chromium packaging/store scope.
- Later M19–M21 product decisions (not started in M18).

### 18.6 Phase 3 files changed / commit note

Phase 3 is documentation/audit-only: updated `docs/M18_RELEASE_READINESS_AUDIT.md`,
`docs/LICENSING.md`, and `ROADMAP.md` with clean-checkout validation results,
notice provenance evidence, sign-off matrix, and actual progress. No Blood
production source, protocol, adapter, test, packaging implementation, `LICENSE`,
or user file changed in Phase 3. No new confirmed defect was found; `BUGS.md`
unchanged in Phase 3. Phase 3 commit message:
`docs(release): record clean-checkout verification results`; final hash is
reported in the completion summary.

## 19. Project licensing finalization and third-party notices

**Date:** 2026-12-30 (follow-up licensing finalization after `e690b1c`).
This section supersedes earlier report statements that `LICENSE` still
contained the placeholder or that `THIRD_PARTY_NOTICES.md` was absent.

### 19.1 Project MIT license and ownership

- Maintainer explicitly authorized the copyright-holder name
  **Hamzah Shahbaz Khan** for project-owned work.
- `LICENSE` placeholder
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` was replaced with
  `Copyright (c) 2026 Hamzah Shahbaz Khan`. The standard MIT License text was
  preserved unchanged; the license remains MIT and permits commercial/private
  use, modification, redistribution and sublicensing subject to retention of
  copyright/permission notices and no-warranty terms. MIT does not remove
  attribution/notice obligations and does not relicense third-party components.
- Ownership check: Git history contains 73 commits, all authored and
  committed by the single handle `Hamzah <khanhamzah142@gmail.com>`; no evidence
  of another contributor holding copyright over substantial project-owned code
  was found in tracked files/history. Project copyright applies only to
  BloodyTabs project-owned code/documentation, not third-party components.
  This is an engineering/ownership evidence record, not independent legal
  verification of identity; maintainer authorization supplied the name.

### 19.2 `THIRD_PARTY_NOTICES.md` creation and evidence

Created root `THIRD_PARTY_NOTICES.md` from pinned sources (no fabricated
copyright/license terms), reproducing complete applicable texts:

| Component | Pinned source/revision | License / attribution | Artifact scope |
| --- | --- | --- | --- |
| Blood runtime, standard library, locked Blood packages (`tui`, `terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc`) | Blood toolchain `0.0.23`; `anomalyco/blood` locked commit `f3fc22cb0beab5bef698feaf274a7d472deb61af` (`v0.0.23` tag) | MIT; `Copyright (c) 2026 Anomaly`; full text from pinned toolchain `LICENSE` | Embedded in both `bloodytabs` and `bloodytabs-host` compiled binaries; not vendored source or extension ZIPs |
| Unicode character data / IDNA | Blood `0.0.23` pinned std/package sources per notice (`std/unicode.blood`, `std/url/idna/data.blood`, `pkg/regex/`); exact Unicode release not separately stated | Unicode License V3; `Copyright © 1991-2026 Unicode, Inc.`; full text from pinned toolchain `UNICODE-LICENSE.txt` | `bloodytabs` TUI binary only (symbols/source paths `std.idna_*`, `std/url/idna.blood`, `std/unicode.blood`); no host/extension evidence |
| notcurses-derived octant lookup table | `pkg/terminal/subcell.blood:181` in locked `terminal` package hash `5d3b4f1b884b63de79095710554faee4b285a508a59136c74120cd0181ca5b13` (Blood commit `f3fc22...`); upstream notcurses version/NOTICE not recorded in pinned notice | Apache License 2.0; `Copyright (c) Nick Black and notcurses contributors`; full text from pinned Blood `0.0.23` `THIRD-PARTY-NOTICES.md` | `bloodytabs` TUI binary only; no host/extension evidence |
| Ghostty-derived octant lookup table | `pkg/terminal/subcell.blood:181` (Ghostty v1.3.1); same locked package/hash/commit | MIT; `Copyright (c) Mitchell Hashimoto and Ghostty contributors`; full text from pinned toolchain notice | `bloodytabs` TUI binary only; no host/extension evidence |

Additional scope/limitations recorded in the notice:

- BloodyTabs original code is MIT (see `LICENSE`); extension ZIPs contain only
  project-authored `manifest.json` and `background.js` (no third-party JS).
- Source repo contains no vendored third-party code/assets; `CODE_OF_CONDUCT.md`
  retains Contributor Covenant 2.1 attribution.
- Build tools (Blood compiler, Clang/lld, Python, Node) are not bundled; Linux
  binaries dynamically link only `libc.so.6` and the loader (not bundled).
- Final release binaries are stripped and no release-optimized link/symbol map
  exists; exact attribution of inlined/transformed tables is limited. Upstream
  Blood notice lists other components not evidenced in BloodyTabs artifacts;
  they were not blindly copied into the notice.
- Pinned Blood `0.0.23` notice/source does not record a notcurses upstream
  revision or separate NOTICE file; the attribution and Apache-2.0 text from
  the pinned toolchain notice are preserved. If stricter upstream NOTICE
  attribution for an exact derived revision is later confirmed, update the
  notice before release.

### 19.3 Packaging and validation updates

- `scripts/package-release.sh` retains all safety gates:
  - refuses missing/unreadable `LICENSE` or unresolved placeholder text;
  - refuses missing, empty, symlinked, or unreadable `THIRD_PARTY_NOTICES.md`;
  - includes `LICENSE` and `THIRD_PARTY_NOTICES.md` exactly once in the
    deterministic reproducible bundle alongside extension ZIPs/checksums.
- `tests/integration/release_tooling_smoke.py` updated to:
  - validate actual repository `LICENSE` structure and authorized copyright
    line/placeholder absence;
  - validate actual repository `THIRD_PARTY_NOTICES.md` presence/required
    attribution/license markers;
  - exercise placeholder refusal, missing-notice refusal, and empty-notice
    refusal in disposable fixture copies;
  - verify repository finalized license/notices pass packaging gate checks up
    to expected missing-binary refusal without creating an artifact;
  - verify `THIRD_PARTY_NOTICES.md` appears exactly once in the fixture bundle;
  - retain extension-ZIP reproducibility/content checks and docs links.
- Extension ZIP contents and deterministic hashes remain unchanged:
  - Chromium `0.5.0`: `631e37b754cef50f740801afc1e65b0c78f14ff65d12389d26d28d30b3f66ac1`
  - Firefox/Zen `0.2.0`: `f4c9c1c07a72e06412cec64c4430d8f3ed15831958d2ac07a05949bee35cd9d4`
- No real release artifact, tag, upload, or publish was created.

### 19.4 Final conclusion distinctions

- **Project licensing finalized:** YES — standard MIT with
  `Copyright (c) 2026 Hamzah Shahbaz Khan`.
- **Third-party notices finalized:** YES for current pinned evidence/artifacts
  — `THIRD_PARTY_NOTICES.md` includes complete verified texts and attribution
  for the evidenced components, with the explicit final stripped-link-map and
  notcurses upstream-NOTICE/revision limitations documented above.
- **M18 engineering work:** complete for available environment (clean-checkout
  build/tests/lint/CI/reproducibility, real-browser installation workflows, and
  licensing/notice audit).
- **M18 overall:** **not complete** — signed Firefox/Zen distribution, actual
  release artifact/tag/publication approval, maintainer release sign-off, and
  final release-artifact notice-scope/notcurses-NOTICE confirmation limitations
  remain.
- **BloodyTabs release-ready:** **NO** — no release tag/artifact/publish; actual
  release distribution/sign-off and signed-XPI path unresolved; macOS/Windows
  remain unsupported.
