# Third-Party Notices

BloodyTabs original project code is licensed under the MIT License (see
`LICENSE`), Copyright (c) 2026 Hamzah Shahbaz Khan. This file records
third-party components included in BloodyTabs distributions and reproduces
the applicable attribution and license texts. The BloodyTabs MIT license does
not replace or relicense third-party components; each component remains under
its own license. The copyright and permission notices below must be retained
with copies of the affected binaries/distributions as required by their
licenses.

## Provenance, scope, and limitations

Pinned evidence inspected for this file:

- Installed Blood toolchain `0.0.23` files
  (`/home/friday/.blood/toolchains/v0.0.23/LICENSE`,
  `THIRD-PARTY-NOTICES.md`, `UNICODE-LICENSE.txt`).
- Repository `package.blood` and `package.lock`: locked Blood packages `tui`,
  `terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc` from
  `anomalyco/blood` at commit
  `f3fc22cb0beab5bef698feaf274a7d472deb61af` (tag `v0.0.23`).
- Cached pinned package source for `terminal` hash
  `5d3b4f1b884b63de79095710554faee4b285a508a59136c74120cd0181ca5b13`,
  especially `pkg/terminal/subcell.blood` line 181.
- Clean-built `bloodytabs` and `bloodytabs-host` binaries, `ldd`/`file`,
  stripped-binary `.blood_blame` source path strings, and disposable
  `blood build --symbols --dev` symbol/source-path inspection.

Artifact applicability:

- **`bloodytabs` (TUI binary):** embeds Blood runtime/standard library and
  locked Blood packages (MIT), Unicode data/IDNA code (Unicode License V3),
  and the terminal octant lookup table in `pkg/terminal/subcell.blood`
  derived from notcurses `octtrans` (Apache-2.0) and Ghostty v1.3.1 (MIT).
- **`bloodytabs-host` (native host binary):** embeds Blood runtime/standard
  library and packages used by the host (MIT). Targeted symbol/source-path
  inspection found no evidence of Unicode/IDNA, terminal/tui, subcell,
  notcurses, or Ghostty components in this binary.
- **Chromium/Firefox/Zen extension ZIPs:** contain only project-authored
  `manifest.json`, `background.js` and PNG icons; no third-party JavaScript or assets
  were found. No third-party component in this file is included in those
  extension archives.
- **Source repository:** project-authored code/docs plus `package.lock`;
  no vendored third-party source or assets. `CODE_OF_CONDUCT.md` retains its
  Contributor Covenant 2.1 attribution.
- **Build-time-only tools:** Blood compiler/toolchain `0.0.23`, Clang/lld,
  Python, and Node are development/build tools and are not bundled in release
  artifacts (the embedded Blood runtime/standard library in compiled binaries
  is covered by the Blood MIT notice below).
- **Dynamically linked system libraries:** `ldd` shows the Linux binaries link
  only `libc.so.6` and the dynamic loader; those system libraries are not
  bundled and remain under their own system licenses.

Project ownership evidence: Git history at this commit contains 73 commits,
all authored and committed by the single handle `Hamzah
<khanhamzah142@gmail.com>`. No evidence of another contributor holding
copyright over substantial project-owned code was found in tracked files or
history. The maintainer explicitly authorized the copyright holder name
`Hamzah Shahbaz Khan` for project-owned work; third-party components are not
claimed by BloodyTabs.

Limitations: the final release binaries are stripped, and no release-optimized
link/symbol map is available. The component list below is based on pinned
source/license evidence and observable symbols/source paths, not a complete
linker map; inlined or transformed code can make exact binary attribution
impossible. The pinned Blood `0.0.23` notice does not record a notcurses
upstream version/revision or a separate notcurses NOTICE file; only the
attribution and Apache-2.0 license text available in the pinned notice are
reproduced below. Other components listed in upstream Blood's broader
toolchain notice were not evidenced in these BloodyTabs artifacts and are not
reproduced here. If a future build links additional components, this file must
be updated before redistribution.

## 1. Blood runtime, standard library, and locked Blood packages — MIT License

- **Component:** Blood language runtime/standard library and locked Blood
  packages `tui`, `terminal`, `fuzzy`, `ansi`, `ui.tokens`, `ui.doc`.
- **Upstream project:** Blood, `https://github.com/anomalyco/blood`.
- **Pinned version/revision:** Blood toolchain `0.0.23`; locked packages at
  commit `f3fc22cb0beab5bef698feaf274a7d472deb61af` (tag `v0.0.23`).
- **Copyright notice:** `Copyright (c) 2026 Anomaly`.
- **License:** MIT License.
- **Relevant material:** Blood runtime/standard-library modules and locked
  packages compiled into `bloodytabs` and `bloodytabs-host`; package sources
  are fetched at build time, not vendored in the repository or included in
  extension ZIPs.
- **License text source:** installed Blood `0.0.23` toolchain `LICENSE`
  (pinned toolchain file). No separate per-package license files were present
  in the cached package sources; the pinned toolchain license/notice applies.

```text
MIT License

Copyright (c) 2026 Anomaly

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 2. Unicode character data and IDNA implementation — Unicode License V3

- **Component:** Unicode character data/property tables and IDNA data
  (`std/unicode.blood`, `std/url/idna/data.blood`, `pkg/regex/` as identified
  by the pinned Blood notice).
- **Upstream project:** Unicode, Inc. (`https://www.unicode.org/`).
- **Pinned version/revision:** Blood toolchain `0.0.23` / locked package
  commit `f3fc22cb0beab5bef698feaf274a7d472deb61af`; exact Unicode data
  release version is not separately stated in the pinned notice.
- **Copyright notice:** `Copyright © 1991-2026 Unicode, Inc.`
- **License:** Unicode License V3.
- **Relevant material:** TUI binary evidence includes `std.idna_*` symbols and
  `std/url/idna.blood` / `std/unicode.blood` source paths; BloodyTabs uses
  `std.url.parse` for domain parsing. No evidence of these components in
  `bloodytabs-host` or extension archives.
- **License text source:** installed Blood `0.0.23` toolchain
  `UNICODE-LICENSE.txt`.

```text
UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright © 1991-2026 Unicode, Inc.

NOTICE TO USER: Carefully read the following legal agreement. BY
DOWNLOADING, INSTALLING, COPYING OR OTHERWISE USING DATA FILES, AND/OR
SOFTWARE, YOU UNEQUIVOCALLY ACCEPT, AND AGREE TO BE BOUND BY, ALL OF THE
TERMS AND CONDITIONS OF THIS AGREEMENT. IF YOU DO NOT AGREE, DO NOT
DOWNLOAD, INSTALL, COPY, DISTRIBUTE OR USE THE DATA FILES OR SOFTWARE.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.
```

## 3. notcurses-derived octant lookup table — Apache License 2.0

- **Component:** octant lookup table (`OCTANTS`) in
  `pkg/terminal/subcell.blood`, derived from notcurses `octtrans`.
- **Upstream project:** notcurses, `https://github.com/dankamongmen/notcurses`.
- **Pinned version/revision:** derived material is pinned in Blood `0.0.23`
  locked package `terminal`
  (`5d3b4f1b884b63de79095710554faee4b285a508a59136c74120cd0181ca5b13`,
  Blood commit `f3fc22cb0beab5bef698feaf274a7d472deb61af`); the pinned Blood
  notice/source does not state an upstream notcurses version or revision.
- **Copyright notice:** `Copyright (c) Nick Black and notcurses contributors`.
- **License:** Apache License, Version 2.0.
- **Relevant material:** `pkg/terminal/subcell.blood:181` states `Octant
  lookup table derived from Ghostty v1.3.1 and notcurses octtrans`; TUI
  binary evidence includes the locked `subcell.blood` source path and
  terminal octant/glyph symbols. No evidence in `bloodytabs-host` or extension
  archives.
- **NOTICE information:** the pinned Blood `0.0.23` notice identifies no
  separate notcurses NOTICE file or attribution and no notcurses revision;
  no independent upstream NOTICE text can be verified from the pinned
  artifacts. The copyright attribution above and the Apache-2.0 license text
  from the pinned notice are preserved here.
- **License text source:** installed Blood `0.0.23` toolchain
  `THIRD-PARTY-NOTICES.md` (Apache License 2.0 section).

```text
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS
```

## 4. Ghostty-derived octant lookup table — MIT License

- **Component:** octant lookup table (`OCTANTS`) in
  `pkg/terminal/subcell.blood`, derived from Ghostty v1.3.1.
- **Upstream project:** Ghostty, `https://github.com/ghostty-org/ghostty`.
- **Pinned version/revision:** Ghostty v1.3.1 as stated in
  `pkg/terminal/subcell.blood:181` and the pinned Blood `0.0.23` notice;
  derived material pinned in locked `terminal` package
  (`5d3b4f1b884b63de79095710554faee4b285a508a59136c74120cd0181ca5b13`,
  Blood commit `f3fc22cb0beab5bef698feaf274a7d472deb61af`).
- **Copyright notice:** `Copyright (c) Mitchell Hashimoto and Ghostty
  contributors`.
- **License:** MIT License.
- **Relevant material:** octant lookup table in `pkg/terminal/subcell.blood`;
  TUI binary evidence includes the pinned `subcell.blood` source path and
  `terminal_terminal.ghostty_wide_graphemes` / octant-related symbols. No
  evidence in `bloodytabs-host` or extension archives; other Ghostty-derived
  files mentioned in the broader Blood toolchain notice were not evidenced
  in these artifacts.
- **License text source:** installed Blood `0.0.23` toolchain
  `THIRD-PARTY-NOTICES.md` (MIT License section); copyright notice from its
  Ghostty entry.

```text
MIT License

Copyright (c) Mitchell Hashimoto and Ghostty contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software
and associated documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Project license and packaging note

The BloodyTabs project's own MIT license is in `LICENSE`; project-owned code
is Copyright (c) 2026 Hamzah Shahbaz Khan. `scripts/package-release.sh`
requires a readable non-empty `THIRD_PARTY_NOTICES.md`, includes it exactly
once alongside `LICENSE` in release bundles, and keeps deterministic packaging
and safety checks. Extension ZIPs contain only project-authored
`manifest.json`, `background.js` and PNG icons; distribute `LICENSE` and this notice
alongside any separate extension distribution.
