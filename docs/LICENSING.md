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
  unresolved placeholder `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`,
  or while a readable non-empty root `THIRD_PARTY_NOTICES.md` is absent. Once
  both release notices are approved, the local bundle includes `LICENSE`,
  `THIRD_PARTY_NOTICES.md`, browser/platform/versioning/licensing docs and the
  unsigned extension archives. It never tags, publishes, or uploads. The
  repository currently has no `THIRD_PARTY_NOTICES.md`, so release packaging
  remains blocked even beyond the placeholder.
- Compiled `bloodytabs` and `bloodytabs-host` binaries include the Blood
  runtime/standard library and locked Blood packages; `ldd` on the current
  Linux builds shows only `libc.so.6` and the dynamic loader, so the Blood
  components are embedded in the binaries. The upstream Blood/third-party
  notice work below must be completed for the exact artifact before public
  binary redistribution. Source and extension packaging alone do not satisfy
  binary redistribution obligations.
- macOS/Windows artifacts are not produced or supported; Linux packaging does
  not claim verification beyond the documented Linux x86-64 browser paths.

### M18 Phase 2 dependency and notice findings

Inspected files: installed Blood `0.0.23` toolchain `LICENSE`,
`THIRD-PARTY-NOTICES.md`, `UNICODE-LICENSE.txt`; repository `package.blood`,
`package.lock`, tracked source list, adapter manifests/JS and build outputs;
`file`/`ldd` on `bloodytabs` and `bloodytabs-host`.

- **Source repository:** project-authored Blood/JS/Python/shell/Markdown/config
  only; no vendored third-party code/assets/binaries. `CODE_OF_CONDUCT.md`
  retains its Contributor Covenant attribution. No source `THIRD_PARTY_NOTICES`
  file is required today; the BloodyTabs MIT `LICENSE` still has an unresolved
  copyright-holder placeholder.
- **Locked Blood packages/build tools:** `package.lock` pins `tui`, `terminal`,
  `fuzzy`, `ansi`, `ui.tokens`, `ui.doc` at Blood `v0.0.23`
  (`f3fc22cb...`), all declared MIT in upstream package metadata; Blood
  compiler/toolchain `0.0.23` is a build-time tool (not needed at runtime) and
  its `LICENSE` is MIT `Copyright (c) 2026 Anomaly`.
- **Extension ZIPs:** only project-authored `manifest.json` + `background.js`;
  no third-party JS, content scripts, or host permissions. No extension
  third-party notice is required today, but copies/distribution should include
  the finalized BloodyTabs MIT notice alongside the archive.
- **Compiled binaries / actual potential notices:** `bloodytabs` (TUI) and
  `bloodytabs-host` are ELF Linux x86-64 binaries dynamically linking only libc
  and the loader; Blood runtime/std/packages are embedded. The upstream
  toolchain's broad `THIRD-PARTY-NOTICES.md` lists Unicode License V3
  (`std/unicode`, `std/url/idna/data`, `pkg/regex`), notcurses Apache-2.0 and
  Ghostty MIT (`pkg/terminal/subcell.blood` octant table), plus other
  toolchain/test/bench components (Wycheproof, Zstandard, libdeflate, musl math,
  FDLIBM, Brotli, image-rs, tree-sitter-javascript, jsdiff/OpenCode, OpenTUI,
  Żmij/Dragonbox, 1BRC/Zoekt, Wayland/wlr protocols).
  - Current app source directly calls `std.url` (domain parsing), whose
    Unicode IDNA data maps to the toolchain's Unicode License V3 notice.
  - The TUI uses `tui` -> `terminal`/`ansi`/`ui.tokens`; upstream identifies
    `pkg/terminal/subcell.blood` (octant table) as derived from notcurses
    (Apache-2.0) and Ghostty (MIT), so an accurately scoped binary notice
    bundle must include those notices if that code is embedded in the final
    TUI binary. A conservative candidate bundle therefore includes Blood's MIT
    `LICENSE`, `UNICODE-LICENSE.txt`/Unicode License V3, notcurses Apache-2.0
    notice/text, and Ghostty MIT notice/text.
  - No direct project imports of the toolchain's TLS/crypto test vectors,
    compression, image, diff/tree-sitter, benchmark, or Wayland protocol
    modules were found, so those entries should not be blindly copied.
- **M18 Phase 3 symbol/source-path evidence (clean checkout `b1cabbd`):**
  Disposable `blood build --symbols --dev` outputs (not committed) and the
  clean built binaries were inspected with `nm`, `strings`, `file`, and `ldd`
  to improve provenance without inventing a final notice bundle.
  - **TUI `bloodytabs`:** `ldd` shows only libc/loader; symbol output contains
    `blood$std.idna_*` functions (including `std.idna_lookup`,
    `std.idna_to_ascii_whatwg`, `std.idna_nfc`, etc.), source paths
    `std/url/idna.blood` (73 string references), `std/unicode.blood` (22), and
    `.blood/pkgs/5d3b4f1b.../subcell.blood`; symbols include
    `terminal_terminal.ghostty_wide_graphemes` and
    `terminal_terminal.term_kind_supports_octants`. Cached locked package
    source `pkg/terminal/subcell.blood` line 181 explicitly states:
    `// Octant lookup table derived from Ghostty v1.3.1 and notcurses octtrans.`
    This is concrete evidence supporting upstream Blood MIT, Unicode License
    V3, notcurses Apache-2.0, and Ghostty MIT notice obligations for the TUI
    binary (subject to final release-artifact confirmation).
  - **Host `bloodytabs-host`:** symbol/source-path inspection found no
    `std/url/idna`, `std/unicode`, `terminal`/`tui`, `subcell`, Ghostty, or
    notcurses symbols/paths; observed std paths were JSON/parse/float/math/
    OS/sys/runtime modules. This supports including upstream Blood MIT notice
    for the host binary, with no evidence today requiring the Unicode/
    notcurses/Ghostty notices in the host itself; final transitive-link
    confirmation remains part of exact release notice sign-off.
  - **Not evidenced in either binary scan:** `pkg/regex`, `pkg/tls`,
    `std/crypto`, `std/compress`, `pkg/brotli`, `pkg/image`, `pkg/tree_sitter`,
    `pkg/diff`, `std/text/f32.blood`, `std/text/f64.blood`, `pkg/ui/linux`,
    1BRC/Zoekt benchmark material, or OpenTUI conformance tests. TUI symbol
    metadata referenced `std/math/exp.blood` path but no `expm1`/`log2`/`log10`
    symbols were found, so FDLIBM inclusion is not established; do not add
    those notices without confirmation. The actual release binaries are
    stripped (though `.blood_blame` retains many source paths), and optimizer/
    inlining can remove or merge data tables; a final release artifact symbol/
    link-map audit is still required before declaring the notice bundle exact.
- **Current decision:** no real `THIRD_PARTY_NOTICES.md` is created from this
  audit; the exact bundle remains a maintainer/release blocker.
  `scripts/package-release.sh` now refuses to run without that file and will
  include it in the bundle once approved.

### Future binary/extension release redistribution

When BloodyTabs publishes compiled `bloodytabs`/`bloodytabs-host` artifacts or
packaged extension archives, release packaging must be audited against the exact
pinned toolchain/dependency versions:

- Compiled binaries include the Blood runtime/standard library and the locked
  Blood packages under the upstream Blood MIT license (`Copyright (c) 2026
  Anomaly`). Include the upstream Blood `LICENSE` notice in binary
  distributions; do not claim ownership of that code.
- Some upstream Blood components that may be linked into the TUI binary embed
  third-party-derived material identified above (for example Unicode data,
  notcurses/Ghostty terminal table material). Depending on the exact linked
  standard-library/toolchain symbols, the corresponding notices and full
  license texts must accompany the binaries.
- Do not copy the entire upstream `THIRD-PARTY-NOTICES.md` indiscriminately.
  At release time, inspect the actual distributable binary/dependency/link-map
  set and include an accurately scoped `THIRD_PARTY_NOTICES.md` with the
  upstream copyright notices and full license texts for components actually
  redistributed, alongside the BloodyTabs `LICENSE`.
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
