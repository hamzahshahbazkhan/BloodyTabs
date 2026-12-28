# Licensing Audit and Recommendation

**Status: pending maintainer approval. No `LICENSE` file is included yet.**
Do not publish or redistribute BloodyTabs under an open-source license until the
maintainer explicitly approves the license and exact copyright holder text.

## Existing repository audit

- **Existing license files:** none in the BloodyTabs repository. No project
  copyright headers are present in source files.
- **Blood compiler/runtime:** the installed Blood 0.0.23 toolchain is licensed
  under the **MIT License** (`Copyright (c) 2026 Anomaly`). It also includes
  third-party notices for Unicode License V3, Apache-2.0 (notcurses octant
  table and Project Wycheproof test vectors), MIT (libdeflate, Ghostty, musl,
  Brotli dictionary), BSD (Zstandard algorithm), and FDLIBM permissive notice.
  See the toolchain's `LICENSE`, `UNICODE-LICENSE.txt`, and
  `THIRD-PARTY-NOTICES.md`.
- **Blood package dependencies:** `package.lock` pins `tui` and its transitive
  Blood packages (`terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc`) from the
  `anomalyco/blood` repository at tag/commit `v0.0.23`
  (`f3fc22cb0beab5bef698feaf274a7d472deb61af`). They share Blood's MIT
  licensing and third-party notices; no external runtime libraries are linked
  into BloodyTabs (`ffi: Ffi {}`, no C sources/libs in `blood pkg lock` output).
- **Chromium extension:** plain JavaScript with no third-party libraries or
  bundled dependencies; only Chrome extension APIs declared in
  `adapters/chromium/manifest.json` (`tabs`, `nativeMessaging`, `storage`,
  `alarms`, `sessions`). No vendored code or assets.
- **Python integration harnesses:** standard library only; no pip/npm
  dependencies.
- **Assets/notices:** no third-party images, fonts, icons or vendored files are
  currently checked into this repository. The extension manifest contains a
  public extension key required for stable extension identity.

## License options

| Option | Advantages | Trade-offs | Compatibility with current stack |
| --- | --- | --- | --- |
| **MIT** | Short, permissive, widely understood; matches Blood toolchain/package licensing; easy for contributors and redistributors; low compliance burden | No express patent grant; must preserve copyright/permission notice | Directly compatible with Blood's MIT and current metadata |
| **Apache License 2.0** | Permissive plus express patent grant, patent retaliation, trademark clause, explicit NOTICE workflow | Longer/more formal compliance; requires NOTICE handling and marking changes; additional overhead for a small lightweight CLI project | Compatible with MIT inputs when MIT notices are preserved, but adds obligations without a concrete patent concern identified |

No other license has a concrete justification from the current repository
contents.

## Recommendation

**Recommend MIT for BloodyTabs**, matching the Blood toolchain/package MIT
licensing and the project's lightweight, low-friction goals. If patent
protection/formal contribution terms are a priority, Apache-2.0 is the viable
alternative.

Before creating `LICENSE`, the maintainer must explicitly approve:

1. The chosen license (recommended: MIT).
2. The exact copyright holder line/year (do not invent a name; Git config is not
   a legal identity).
3. Whether to add a `THIRD-PARTY-NOTICES.md`/license bundle to release artifacts
   for Blood runtime/toolchain dependencies. The repository source itself has no
   vendored third-party code, but distributed binaries/releases should include
   the applicable Blood MIT license and third-party notices if the toolchain or
   linked standard library requires them.

After approval: add the complete selected license text at `LICENSE`, update
`README.md` and package metadata, add required third-party notices for release
artifacts, and document dependency license expectations in `CONTRIBUTING.md`.
