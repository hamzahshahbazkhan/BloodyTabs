# Versioning and Release Policy

## Current versions (do not change arbitrarily)

- **BloodyTabs application package:** `0.1.0` (`package.blood`; also printed by
  `./bloodytabs --help`). No tagged release exists yet. Project license:
  MIT, Copyright (c) 2026 Hamzah Shahbaz Khan (`LICENSE`); third-party
  notices are in `THIRD_PARTY_NOTICES.md`.
- **Chromium extension:** `0.5.0` (`adapters/chromium/manifest.json` and
  `EXTENSION_VERSION` in `adapters/chromium/background.js`; adapter identity is
  `bloodytabs-chromium-extension/0.5.0`).
- **Firefox/Zen adapter:** `0.2.0` (`adapters/firefox/manifest.json` and
  `EXTENSION_VERSION` in `adapters/firefox/background.js`; adapter identity is
  `bloodytabs-firefox-adapter/0.2.0`).
- **Browser protocol:** v1 (`PROTOCOL_VERSION = 1`). Additive compatible changes
  have kept protocol v1 so far.
- **Blood toolchain pin:** `0.0.23` (`package.blood`), validated by
  `scripts/check-version.sh --toolchain 0.0.23` and CI.

Application and extension versions are intentionally separate: the extension
can receive adapter fixes independently of TUI releases. Do not bump either
number without a corresponding release/change decision.

## Semantic Versioning policy

Use `MAJOR.MINOR.PATCH`:

- **PATCH (`x.y.Z`):** backwards-compatible bug fixes, documentation or
  implementation corrections with no new user-facing contract.
- **MINOR (`x.Y.z`):** backwards-compatible features, new keybindings/overlays,
  new supported operations or compatible protocol additions (new optional
  fields/messages/capability flags).
- **MAJOR (`X.y.z`):** breaking changes to CLI flags/defaults, persisted state
  format, documented API/behavior expectations, or protocol semantics.

### Browser protocol changes

- Keep `PROTOCOL_VERSION = 1` for additive changes that older adapters/TUI can
  safely ignore/decode via optional fields or capability flags (for example
  `restore_closed`, `move_tab_to_new_window`, `host_metrics`).
- Adding a capability flag requires a safe default (`false`) for older adapters;
  unsupported commands must fail explicitly, never be silently ignored.
- Removing/renaming fields, changing existing field semantics, requiring new
  fields, or rejecting previously valid messages is a breaking protocol change:
  increment the protocol version, document compatibility, and bump the
  application major/minor according to impact.
- Keep `protocol/protocol.blood`, `docs/PROTOCOL.md`, the mock adapter, the
  Chromium extension and `protocol_compat_smoke.py` in sync. Run the static
  compatibility check and integration tests.

### Adapter versions

- Each browser adapter has its own SemVer matching its manifest/adapter
  identifier. Any extension/adapter code or capability change updates that
  adapter's version (for example `0.4.1 -> 0.5.0` for native tab group
  permissions/APIs on Chromium, and `0.1.0 -> 0.2.0` on shared Firefox/Zen)
  and is documented in `CHANGELOG.md` and `docs/CHROMIUM.md`/`docs/FIREFOX.md`.
- Application releases should state tested adapter/protocol versions in release
  notes.

## Changelog policy

- Maintain `CHANGELOG.md` in Keep-a-Changelog style.
- Put unreleased changes under `## [Unreleased]` in categories Added, Changed,
  Fixed, Security/Documentation as appropriate.
- Do not rewrite historical released entries; move Unreleased entries under a
  version heading only when that release is created.

## Tags and releases

- No release tag has been created yet. Do not create/publish a release or tag
  without explicit maintainer request.
- When requested, create an annotated tag from `main` after the release
  checklist passes: `vMAJOR.MINOR.PATCH` (for example `v0.2.0`) for the
  application release, with extension version recorded in release notes.
- Release artifacts are built only from a clean checkout using the documented
  commands (`blood pkg lock`, `blood check`, `blood test`, `blood lint`,
  `blood build`, `blood build bloodytabs.host.main -o bloodytabs-host`).
  `LICENSE` is finalized MIT (Copyright (c) 2026 Hamzah Shahbaz Khan) and
  `THIRD_PARTY_NOTICES.md` documents reproduced third-party notices; packaging
  still refuses an unresolved placeholder or missing/empty notice file and
  actual release distribution requires explicit approval.
- Deterministic local packaging tooling is provided:
  - `scripts/package-extensions.sh --out DIR` creates reproducible unsigned
    extension ZIP archives containing only `manifest.json`, `background.js` and PNG icons
    for Chromium and shared Firefox/Zen. These archives are not signed XPIs.
  - `scripts/package-release.sh --out DIR` requires built `bloodytabs` and
    `bloodytabs-host`, validates versions, refuses to run while the `LICENSE`
    placeholder remains or while required `THIRD_PARTY_NOTICES.md` is missing/
    empty, and builds a reproducible Linux bundle (including LICENSE and
    THIRD_PARTY_NOTICES.md) plus `SHA256SUMS`. The generated extension ZIPs
    remain unsigned; Firefox/Zen permanent installation still requires a
    signed XPI from an appropriate distribution channel.
  - Neither script creates Git tags, publishes, or uploads artifacts. Release
    packaging currently targets Linux; macOS and Windows are unsupported and
    unverified.
- `.github/workflows/release.yml` validates a pushed `v`-prefixed strict
  SemVer tag against `package.blood`, requires its exact commit to be reachable
  from `main`, runs the release checks and builds both Linux binaries, then
  packages the bundle and checksums. A valid tag creates a **draft** GitHub
  release with generated notes; prerelease tags (for example `v0.2.0-rc.1`)
  receive GitHub's prerelease flag. The workflow never publishes a release.
- To exercise the release build without creating a GitHub release, use
  **Actions → Application release → Run workflow** on a commit in `main`.
  `workflow_dispatch` always runs the same checks and puts files in a
  short-lived Actions artifact only. Download and inspect that artifact; no
  draft or published release is created.
- For an actual candidate, first finish the release checklist and update
  `package.blood` to the intended exact SemVer, including any prerelease
  suffix. From a clean checkout of that commit on `main`, push an annotated
  matching tag, such as `git tag -a v0.2.0-rc.1 -m 'BloodyTabs v0.2.0-rc.1'`
  followed by `git push origin v0.2.0-rc.1`. The workflow rejects mismatched
  tags and tags whose commit is not on `main`; it refuses to replace an
  existing release. Review the generated draft, notes, archive contents and
  `SHA256SUMS`. Publishing remains a separate deliberate maintainer action in
  the GitHub draft release page after the required release approval. There is
  no automatic publication or fallback when protection is unconfigured.
- The workflow's write permission is limited to the draft-release job;
  build and manual dry-run jobs only need read access. Actions are pinned to
  full commit SHAs. Keep GitHub's normal branch/tag protections in place and
  do not push a release tag until maintainers request the release.
- Distribution starts with reviewed GitHub Release drafts and a separately
  submitted Firefox/Zen package for Mozilla Add-ons review and signing. The
  generated Firefox/Zen ZIP is unsigned and does not publish or install a
  permanent listing. Mozilla submission needs its own maintainer review and
  credentials; this workflow does not contact Mozilla. AUR and Chrome Web
  Store publication are deferred.
- Packaging excludes Git metadata, tests, profiles, caches, secrets, and
  unrelated/user files. Verify package contents and checksums before any
  explicit publication decision.

## Release checklist / workflow

1. Verify the finalized `LICENSE` (Copyright (c) 2026 Hamzah Shahbaz Khan) and
   keep the exact `THIRD_PARTY_NOTICES.md` current for the redistributed
   artifact type (see `docs/LICENSING.md`); note final stripped-link-map/
   notcurses-NOTICE limitations. Packaging still refuses placeholder/missing/
   empty notices; actual release approval/distribution remains blocked until
   the remaining release gates are satisfied.
2. Update application/extension/changelog versions deliberately (no arbitrary
   bumps); run `scripts/check-version.sh` with expected `--app`, `--extension`
   and `--toolchain` values where appropriate.
3. Run `blood pkg lock`, `blood check`, `blood test`, `blood lint`, both builds,
   protocol compatibility, native host pipe, mock PTY, release tooling smoke,
   shell/JS/JSON validation, documentation link checks, and relevant real
   browser tests (Chromium, Firefox, Zen as applicable).
4. Validate installation, check, upgrade/reinstall, and uninstall in isolated
   temporary profiles/HOME directories for Chromium, Firefox and Zen using the
   scripts and troubleshooting workflow; never test against personal profiles.
5. Review `docs/PERFORMANCE.md` baseline/regression results where applicable.
6. Review current browser and platform limitations in `docs/ZEN.md`,
   `docs/BROWSERS.md`, `docs/PLATFORM.md`, and `docs/TROUBLESHOOTING.md`,
   including Zen workspace mirroring, inactive-workspace enumeration, and
   cross-instance move/reorder behavior.
7. Build local artifacts with `scripts/package-release.sh --out DIR`, inspect
   archive contents/checksums, and verify no generated artifacts are staged.
8. Verify clean Git working tree except approved release commits; create
   annotated tag and release notes only after maintainer approval. Release
   checklist pass is not implied by passing M18 tests.
9. Publish only after explicit request; do not force-push or rewrite tags.

Automation supports application/extension/toolchain version consistency with
`scripts/check-version.sh`, local deterministic packaging and draft-only GitHub
Actions release automation; automatic publication is intentionally disabled.
