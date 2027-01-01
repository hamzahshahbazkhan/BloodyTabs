# Licensing and Redistribution Policy

## BloodyTabs project license

BloodyTabs is licensed under the **MIT License** (see `LICENSE`).

**Copyright (c) 2026 Hamzah Shahbaz Khan.** The maintainer explicitly
authorized this copyright-holder name for project-owned work. The MIT License
permits use, copying, modification, merging, publication, distribution,
sublicensing and sale, including commercial and private use, subject to the
MIT conditions: the copyright notice and permission notice must be included in
all copies or substantial portions of the Software, and the Software is
provided without warranty of any kind. MIT does not remove attribution/notice
obligations and does not relicense third-party components.

Ownership evidence: repository Git history contains 73 commits, all authored
and committed by the single handle `Hamzah <khanhamzah142@gmail.com>`, and no
evidence of another contributor holding copyright over substantial project
code was found in tracked files/history. This project copyright applies only
to BloodyTabs project-owned code and documentation, not to third-party
components; see `THIRD_PARTY_NOTICES.md` and below. If substantial external
contributions are accepted later, contributor licensing/ownership should be
documented separately.

## Third-party notices

`THIRD_PARTY_NOTICES.md` documents third-party components evidenced in
BloodyTabs artifacts and reproduces the applicable copyright, attribution and
license texts from the pinned sources:

- **Blood runtime, standard library and locked Blood packages** — MIT,
  `Copyright (c) 2026 Anomaly`; toolchain `0.0.23`, locked Blood packages
  `tui`, `terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc` at commit
  `f3fc22cb0beab5bef698feaf274a7d472deb61af` (`v0.0.23`). Embedded in both
  compiled binaries; package sources are not vendored in this repository and
  are not included in extension ZIPs.
- **Unicode character data / IDNA implementation** — Unicode License V3,
  `Copyright © 1991-2026 Unicode, Inc.`; per pinned Blood `0.0.23` notice,
  `std/unicode.blood`, `std/url/idna/data.blood` and `pkg/regex/` derive from
  Unicode data. TUI binary evidence includes `std.idna_*` symbols and
  `std/url/idna.blood` / `std/unicode.blood` source paths because BloodyTabs
  calls `std.url.parse` for domain parsing. No evidence in `bloodytabs-host`
  or extensions.
- **notcurses-derived octant lookup table** — Apache License 2.0,
  `Copyright (c) Nick Black and notcurses contributors`; `pkg/terminal/subcell.blood`
  octant table (`OCTANTS`) derived from notcurses `octtrans`. Pinned locked
  `terminal` package source line 181 explicitly states the derivation. TUI
  binary evidence includes `subcell.blood`/terminal symbols; no evidence in
  host or extensions.
- **Ghostty-derived octant lookup table** — MIT,
  `Copyright (c) Mitchell Hashimoto and Ghostty contributors`; same
  `pkg/terminal/subcell.blood` table derived from Ghostty v1.3.1 as stated in
  the pinned source and Blood notice. TUI binary evidence only.

### Notice scope and limitations

- The final written artifacts inspected were Linux `bloodytabs` and
  `bloodytabs-host` binaries, which dynamically link only `libc.so.6` and the
  dynamic loader; compiled Blood runtime/standard library/packages (and the
  derived data noted above for the TUI) are embedded.
- Build-time tools (Blood compiler/toolchain, Clang/lld, Python, Node) are not
  bundled in release artifacts. System libraries (libc/loader) are not bundled
  and remain under their own licenses.
- Extension ZIPs contain only project-authored `manifest.json` and
  `background.js`; no third-party JavaScript or assets were found. Distribute
  `LICENSE` and `THIRD_PARTY_NOTICES.md` alongside any separate extension
  archive.
- Source repository contains project-authored code/docs plus `package.lock`;
  no vendored third-party source/binaries/assets. `CODE_OF_CONDUCT.md` retains
  its Contributor Covenant 2.1 attribution.
- **Limitation:** the release binaries are stripped and no final
  release-optimized link/symbol map exists; exact attribution of every inlined
  table/function cannot be proven from stripped binaries alone. The component
  list is based on pinned source/license evidence and TUI/host symbol/source
  path inspection, not a complete linker map. Before a public binary release,
  re-check any changed build for additional embedded components.
- **notcurses limitation:** pinned Blood `0.0.23` notice/source does not record
  a notcurses upstream version/revision or a separate upstream NOTICE file;
  the copyright attribution and Apache-2.0 license text from the pinned
  toolchain notice are preserved. No other upstream components from the broad
  Blood toolchain notice were evidenced in these artifacts and they are not
  reproduced merely because their source exists in the toolchain cache.
- **Unicode limitation:** exact Unicode data release version is not separately
  stated in the pinned Blood notice; the exact pinned Unicode License V3 text
  from toolchain `0.0.23` is included.

## Packaging integration

- `scripts/package-extensions.sh` packages only project-authored
  `manifest.json`, `background.js` and PNG icons from Chromium and shared Firefox/Zen
  adapters into deterministic unsigned ZIP archives. No third-party JS is
  included; archives are not signed XPIs.
- `scripts/package-release.sh` retains safety gates: it refuses if `LICENSE`
  contains the unresolved placeholder or is missing/unreadable, refuses if
  `THIRD_PARTY_NOTICES.md` is missing, empty, symlinked or unreadable, and
  includes both files exactly once in the reproducible Linux bundle alongside
  the compiled binaries, adapters, install/check scripts, selected docs and
  deterministic extension ZIPs. It writes `SHA256SUMS` and never tags,
  publishes or uploads.
- The repository `LICENSE` is finalized for project-owned work and
  `THIRD_PARTY_NOTICES.md` is present. Actual release packaging/tag/publishing
  is still not authorized/completed; signed Firefox/Zen distribution,
  maintainer release sign-off and unsupported-platform limits remain separate
  release blockers. Fixture-only packaging tests are not real release
  artifacts.

## Contributor expectations

Contributors must not introduce code or assets under incompatible licenses or
without clear provenance. New dependencies or derived code require justification
and an updated `THIRD_PARTY_NOTICES.md` audit. Preserve applicable copyright,
attribution and license notices; do not relicense third-party components.

## Reference upstream evidence

Verified from the installed Blood `0.0.23` toolchain
(`LICENSE`, `THIRD-PARTY-NOTICES.md`, `UNICODE-LICENSE.txt`), repository
`package.blood`/`package.lock`, cached pinned package source
(`pkg/terminal/subcell.blood:181`), and clean-built binary/toolchain inspection;
no third-party copyright or license terms were invented.
