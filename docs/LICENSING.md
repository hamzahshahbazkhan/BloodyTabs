# Licensing and Redistribution Policy

## BloodyTabs license

BloodyTabs is licensed under the **MIT License** (see `LICENSE`).

**Copyright-holder status: pending maintainer confirmation.** The `LICENSE`
file intentionally uses the exact placeholder
`[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`. The maintainer must
replace that placeholder with the legal individual or organization name before
the license can be considered finalized for redistribution. The copyright
holder was not inferred from Git configuration, GitHub account metadata,
directory names or commit authors.

The initial year `2026` matches the project's actual Git history (first commit
on 2026-12-28). Update the year only when justified by actual publication
history.

This license applies only to BloodyTabs' original source and documentation. It
does not apply to, and does not claim ownership over, the Blood language
toolchain, Blood standard library, third-party Blood packages or any other
third-party component. Those remain under their own licenses and copyrights.

## Dependency and artifact audit

### Build-time/toolchain dependency (not redistributed in this repository)

- **Blood compiler/toolchain `0.0.23`:** required to compile/test BloodyTabs and
  to build `bloodytabs`/`bloodytabs-host`. The toolchain itself is licensed
  under the MIT License (`Copyright (c) 2026 Anomaly`) and carries its own
  `LICENSE`, `UNICODE-LICENSE.txt` and `THIRD-PARTY-NOTICES.md`. It is not
  vendored in this repository and is not needed at runtime after binaries are
  built.

### Locked Blood dependencies (fetched at build time, not vendored)

`package.lock` pins `tui` and its transitive Blood packages (`terminal`,
`fuzzy`, `ansi`, `ui.tokens`, `ui.doc`) from `anomalyco/blood` at tag/commit
`v0.0.23` (`f3fc22cb0beab5bef698feaf274a7d472deb61af`). They are MIT-licensed
Blood packages and are not copied into this repository. BloodyTabs declares no
external C sources, link libraries or non-Blood FFI dependencies (`ffi: Ffi {}`
and the lock output reports `0 c_sources, 0 libs`).

### Source repository artifacts

The tracked BloodyTabs repository contains only project-authored Blood, JS,
Python, shell, Markdown and configuration files (plus `package.lock` metadata).
It contains no vendored third-party source code, binaries, fonts, images or
logos. `CODE_OF_CONDUCT.md` is adapted from Contributor Covenant 2.1 with its
attribution/source link retained; `docs/PROTOCOL.md` and other docs are project
documentation citing public specifications/APIs rather than redistributing
third-party code. The Chromium extension uses Chrome extension APIs directly
with no bundled JavaScript libraries. Python harnesses use the Python standard
library only.

**Current finding:** no third-party component is redistributed by the current
source repository, so **no `THIRD_PARTY_NOTICES` file is required for the
source distribution today**.

### Current packaging audit (Milestone 18)

- `scripts/package-extensions.sh` packages only the project-authored
  `manifest.json` and `background.js` files from `adapters/chromium` and
  `adapters/firefox` into deterministic unsigned ZIP archives. It rejects
  unexpected files in adapter source directories and contains no third-party
  JavaScript libraries or vendored code; no extension third-party notice is
  required for those archives today. The archives are not signed XPIs.
- `scripts/package-release.sh` refuses to run while `LICENSE` contains the
  unresolved placeholder `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`.
  Once the maintainer confirms the legal copyright holder, the local bundle
  includes the root `LICENSE`, browser/platform/versioning/licensing docs and
  the unsigned extension archives. It never tags, publishes, or uploads.
- Compiled `bloodytabs` and `bloodytabs-host` binaries still statically link
  the Blood runtime/standard library and locked Blood packages; the upstream
  Blood/third-party notice work below must be completed for the exact artifact
  before public binary redistribution. Source and extension packaging alone do
  not satisfy binary redistribution obligations.
- macOS/Windows artifacts are not produced or supported; Linux packaging does
  not claim verification beyond the documented Linux x86-64 browser paths.

### Future binary/extension release redistribution

When BloodyTabs publishes compiled `bloodytabs`/`bloodytabs-host` artifacts or
packaged extension archives, release packaging must be audited against the exact
pinned toolchain/dependency versions:

- Compiled binaries statically link the Blood runtime/standard library and the
  locked Blood packages, all MIT-licensed by Anomaly and contributors. Include
  Anomaly's MIT copyright/permission notice (the upstream Blood `LICENSE`) in
  binary distributions; do not claim ownership of that code.
- Some upstream Blood components that may be linked into the TUI binary embed
  third-party-derived material. Upstream Blood `0.0.23` notices identify, for
  example, the terminal octant lookup table in `pkg/terminal/subcell.blood` as
  derived from notcurses (Apache License 2.0, Nick Black/contributors) and
  Ghostty (MIT License, Mitchell Hashimoto/contributors). Depending on the
  exact linked standard-library/toolchain symbols, other upstream notices
  (for example Unicode License V3 for Unicode data or MIT/BSD/Apache components
  listed in the upstream toolchain notice) may apply.
- Do not copy the entire upstream `THIRD-PARTY-NOTICES.md` indiscriminately.
  At release time, inspect the actual distributable binary/dependency set and
  include an accurately scoped `THIRD_PARTY_NOTICES` (or equivalent release
  notice bundle) with the upstream copyright notices and full license texts for
  components actually redistributed, alongside the BloodyTabs `LICENSE`.
- Extension archives contain only project-authored JS/manifest; if third-party
  code is ever added, record its license and include required notices before
  distribution.
- No binary release artifacts or release tags currently exist; this policy is
  a release gate, not a claim that a notice bundle has already been published.

## Contributor expectations

Contributors must not introduce code or assets under incompatible licenses or
without clear provenance. New dependencies require justification and an updated
licensing/notice audit. Before any public binary release, confirm the MIT
copyright-holder line is filled in and complete the redistribution notice audit
above.

## Reference upstream evidence

Verified from the installed Blood `0.0.23` toolchain files
(`LICENSE`, `THIRD-PARTY-NOTICES.md`, `UNICODE-LICENSE.txt`) and repository
`package.lock` / `git ls-files`; no third-party license details were invented.
