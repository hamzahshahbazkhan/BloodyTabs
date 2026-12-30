# Roadmap Reconciliation and Product Backlog Audit

**Date:** 2026-12-30
**Repository baseline:** `ea1cf11` (`docs(m17): add end-to-end reliability audit and bug records`)
**Scope:** documentation and backlog reconciliation after Milestone 17. No
production code, protocol contract, adapter, test, script, `LICENSE`, or
runtime behavior was changed.

## 1. Outcome summary

- Milestones **M1–M17 are complete** as historical implementation,
  investigation, audit, or reliability work. M14 was an investigation only and
  made no production changes.
- The existing `ROADMAP.md` had stale status text: its current-status table
  stopped before the actual post-M12 work, its current-next-action section
  referred to an older pre-M13 state, and historical planned M13/M14 names
  collided with the actual completed M13 (lifecycle/resource bounds) and M14
  (cross-instance/Zen workspace investigation).
- Historical records were preserved, not rewritten: historical M1–M12 records,
  the post-M7 roadmap revision decisions, and the original planned
  "Milestone 13 — Action History and Undo" and "Milestone 14 — Platform Support
  and Distribution" sections remain in `ROADMAP.md` as historical/deferred
  planning records, clearly distinguished from completed M13–M17.
- At the M17 baseline, **no confirmed defect is open**. BUG-075..079 were fixed
  with regression coverage in M17. Remaining open/deferred entries are browser
  API limitations or by-design limitations, not newly confirmed defects:
  - BUG-056 — open browser/API compatibility limitation (Zen window sync).
  - BUG-065 — open external API limitation (Zen inactive-workspace enumeration
    and workspace identity).
  - BUG-057 — limitation by design (cross-instance native move/reorder skip).
  - BUG-008 and BUG-035 — deferred platform/API limitations.
- **No evidence-backed correction to `BUGS.md` was found during this audit**, so
  `BUGS.md` was left untouched.
- First public release is **not ready**. The primary release blockers are the
  unresolved MIT copyright-holder placeholder in `LICENSE`, absence of
  reproducible release artifacts/tags, incomplete fresh-profile
  install/uninstall/upgrade verification and troubleshooting, and release
  documentation inconsistencies. These are M18 scope; they are not evidence
  that the implemented M1–M17 functionality is broken.
- The reconciled forward sequence is **M18 → M19 → M20 → M21**, followed by
  longer-term platform/frontend work only if separately prioritized.

## 2. Sources and method

This audit read and cross-checked repository claims against code, manifests,
tests, scripts, CI, and preserved audit reports rather than trusting milestone
prose. Evidence classes used below are:

- **Verified repository evidence:** files, tests, manifests, scripts, CI and
  commit history directly inspected in the repository.
- **Recorded audit evidence:** results documented in M14–M17 reports, including
  real headless Chromium/Firefox/Zen runs. These were not re-executed during
  this documentation-only reconciliation.
- **Unverified / not claimed:** platform, API, or release behavior with no
  repository/browser evidence.

Key sources inspected:

- Policy/backlog/roadmap: `AGENTS.md`, `ROADMAP.md` (pre-reconciliation
  history), `BUGS.md`, `README.md`, `CHANGELOG.md`, `SECURITY.md`, `LICENSE`,
  `CONTRIBUTING.md`, `.github` templates/workflow, `.gitignore`.
- Architecture/contracts: `main.blood`, `host_main.blood`, `package.blood`,
  `package.lock`, `protocol/protocol.blood`, `domain/`, `core/`, `ui/`,
  `transport/`, `adapters/chromium/`, `adapters/firefox/`,
  `adapters/mock/`, `platform/linux/`.
- Tests and scripts: test directory inventory (recorded M17 suites),
  `scripts/check-version.sh`, `scripts/install-*-host.sh`,
  `.github/workflows/ci.yml`, integration harness names documented in
  `docs/TESTING.md`.
- Documentation/audits: `docs/ARCHITECTURE.md`, `docs/BROWSERS.md`,
  `docs/CHROMIUM.md`, `docs/FIREFOX.md`, `docs/ZEN.md`, `docs/NATIVE_GROUPS.md`,
  `docs/DOMAIN_TREE.md`, `docs/SEARCH.md`, `docs/PERFORMANCE.md`,
  `docs/TESTING.md`, `docs/PLATFORM.md`, `docs/VERSIONING.md`,
  `docs/LICENSING.md`, and:
  - `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md`
  - `docs/M15_ZEN_SNAPSHOT_RECONCILIATION_AUDIT.md`
  - `docs/M16_CROSS_BROWSER_RELIABILITY_AUDIT.md`
  - `docs/M17_END_TO_END_RELIABILITY_AUDIT.md`
- Git history and working tree: `git log`, `git status`, `git diff`, file
  inventory. Untracked user files `.gitattributes` and lowercase `bugs.md`
  were preserved untouched and unstaged.

No production tests were run during this reconciliation; they are not required
to validate documentation changes. The M17 report recorded 415 Blood test
definitions (383 fast + 32 bench/stress) and 415 uncached passing tests; those
figures are cited as **recorded M17 evidence**, not as a fresh test run here.

## 3. Verified repository baseline

| Area | Verified state |
| --- | --- |
| Application version | `0.1.0` (`package.blood`, `bloodytabs --help`); no Git tag or release artifact exists |
| Chromium adapter | `adapters/chromium` MV3 service worker, version `0.5.0`, fixed ID `hbifdeolpkkkidgfmiolfhppbjnjjbeb`; permissions `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`, `sessions` |
| Firefox/Zen adapter | Shared `adapters/firefox` Gecko MV3 event page, version `0.2.0`, id `bloodytabs@bloodytabs.dev`; same permission set |
| Protocol | v1 (`PROTOCOL_VERSION = 1`); strict Blood and Chromium/Firefox/Zen JS validation aligned through compatibility tests |
| Blood toolchain | `0.0.23` pinned in `package.blood` and CI; `tui` dependency locked in `package.lock` |
| Verified browser versions | Chromium `159.0.8154.112`, Firefox `162.0.2`, Zen `1.28b` (Gecko `162.0.2`), Linux x86-64, temporary isolated profiles in M14–M17 |
| Platform status | Linux x86-64 verified; macOS/Windows installers, launchers, collectors and verification do not exist/are not claimed |
| Installation automation | Linux-focused native-host manifest registration scripts only; no extension packaging/uninstall/upgrade automation; Firefox/Zen permanent install requires signed XPI, temporary unpacked add-on is development flow |
| Licensing | MIT `LICENSE` still contains exact placeholder `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]`; `docs/LICENSING.md` requires confirmation and a release-time binary/notice audit |
| Changes in reconciliation | Documentation-only; `LICENSE` placeholder preserved; protocol v1 unchanged; no publish/upload/tag performed |

## 4. Milestone verification (M1–M17)

| Milestone | Status | Repository-backed evidence and reconciliation note |
| --- | --- | --- |
| M1 — Native Blood TUI foundation | COMPLETE | Commit `9c0cdfb`; `main.blood`, `ui/`, unit/app tests, mock PTY smoke, historical record preserved. |
| M2 — Browser protocol and mock adapter | COMPLETE | Commit `572719c`; `protocol/`, `transport/framing.blood`, `adapters/mock/`, protocol/framing/mock tests, `docs/PROTOCOL.md`. |
| M3 — Chromium extension and native messaging | COMPLETE | Commit `d186ba7`; `adapters/chromium/`, native host/bridge implementation and pipe/host smokes, Chromium setup docs. |
| M4 — Real tab management operations | COMPLETE | Commit `72f74fb`; operation/pending/selection/bulk engine and real Chromium adapter/PTY coverage; capability-gated failures. |
| M5 — Search, sorting and advanced interaction | COMPLETE | Commit `785d273`; fuzzy search/filter/sort implementation, search tests and benchmark, `docs/SEARCH.md`. |
| M6 — Stabilization, bug fixes and visual selection | COMPLETE | Commits `203ec62`, `4d85cff`, `d735eac`, `0b013fe`, `199cbca`; BUG-001..028 resolved, visual/bulk ops, discard/reorder/new-window/undo, M6.1–6.4 records preserved. |
| M7 — Resource monitoring and performance dashboard | COMPLETE | Commit `a1903a5`; Linux `/proc` host collector, metrics tests, resource view; per-tab CPU/RSS remains honestly unavailable. |
| M8.1–M8.8 — Reliability, navigation, sorting, windows, move picker, baseline | COMPLETE | Commits from `63a0df8` through `d375c26` and recorded M8.8 baseline work; BUG-029..037, navigation/sort/window-section/move-picker tests, initial performance baseline. |
| M9.1–M9.5 — Performance engineering | COMPLETE | Commits `19bbefa`, `d2055a1`, `f9815d4`, `52b105b`, `69f2e0c`; benchmark/optimization series recorded in `docs/PERFORMANCE.md`. |
| M10 — Domain Tree and group operations | COMPLETE | Commits `6145e87`, `50b8376`, `6dec6de`; separate tree view, domain grouping/ops, tests/bench, `docs/DOMAIN_TREE.md`. |
| M11 — Multi-browser architecture | COMPLETE | Commits `f47c903`, `5317652`, `8abccea`, `807be83`; browser instance identity, shared Gecko adapter, concurrent bridge, multi-profile evidence; post-M11 audit fixes in `e017d7a`, `098941e`, `a41956e`, `67f49ed`. |
| M12 — Native browser tab groups | COMPLETE | Commits `7221f7e` (protocol), `8b0ac0b` (core/mock), `8759e8a`/`c058963` (adapters/gating), `be1086b` (Native Groups view); `docs/NATIVE_GROUPS.md`; Zen sync limitation BUG-056 preserved. |
| Post-M12 reliability and product audit | COMPLETE | Commit `d3bf823`; BUG-058..062 hardening and tests; stabilization, not a feature milestone. |
| M13 (post-M12 engineering) — Lifecycle and resource-bound reliability | COMPLETE | Commit `6ecd20b`; BUG-063/064 fixed; lifecycle grace/retirement and bounded bridge connections/queues with tests/smokes. Distinct from original planned "Milestone 13 — Action History and Undo", which remains deferred. |
| M14 — Cross-instance and Zen workspace investigation | COMPLETE (investigation only) | Commits `94ab2ca`, `86f021b`; `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md`; no production or protocol change. Confirmed BUG-056/BUG-057/BUG-065 API limits and evaluated copy/recreate designs. |
| M15 — Zen snapshot and state reconciliation | COMPLETE | Commits `8d0e04f`, `8ecb433`; BUG-066..069 fixed; retained known Zen tabs/session identity and safe inactive-operation guards; BUG-065 remains open, BUG-056/057 unchanged. |
| M16 — Cross-browser adapter reliability | COMPLETE | Commits `80e181d`, `4a98c80`, `142d552`; BUG-070..074 fixed; move validation, pinned destination index, connection event scoping, Gecko unpin refresh, negative-index normalization; no protocol schema change. |
| M17 — End-to-end reliability and adversarial state testing | COMPLETE | Commits `de3a5dd`, `7bbbb95`, `ea1cf11`; BUG-075..079 fixed; source/ownership/alias/ambiguity invariants, deterministic adversarial tests, seeded model tests, stress/fault-injection and real Chromium/Firefox/Zen lifecycle/multi-profile runs recorded in `docs/M17_END_TO_END_RELIABILITY_AUDIT.md`. |

Verified capability boundaries spanning these milestones:

- Flat list, Domain Tree (`t`), Native Groups (`T`), and Resource Monitor
  (`r`) remain separate modes; Domain Tree and native groups are not unified.
- Flat search supports title/URL/domain/browser/window/status, `is:*`,
  `domain:`, `window:`, and `group:` operators; sorting supports manual, name,
  domain, recent/oldest, pinned, active without mutating physical browser order.
- Multi-browser source ownership, per-instance pending/metrics/errors, and
  duplicate raw-ID isolation are enforced by M11–M17 code and tests.
- Resource monitor collects Linux process-tree metrics only; it never invents
  per-tab metrics.
- M14–M17 funnel behavior explicitly rejects undocumented Zen internals and
  preserves BUG-056/BUG-057/BUG-065 semantics.

## 5. Historical discrepancies found and reconciled

1. **Stale top-level status and next action in `ROADMAP.md`.** The old status
   table stopped at planned M13 Action History / M14 Platform Support and did not
   record completed post-M12 engineering M13, actual M14, M15, M16 or M17. The
   old next-action text referred to an earlier M9–M13 state. `ROADMAP.md` now
   has a reconciled current baseline and a current next action pointing to M18.
2. **Historical milestone-name collision.** Original planned M13 (Action History
   and Undo) and M14 (Platform Support and Distribution) remain unimplemented.
   Actual completed M13 was lifecycle/resource-bound reliability, and actual
   completed M14 was the cross-instance/workspace investigation. Both
   historical planning records are preserved with explicit disambiguation.
3. **Milestone evidence labels needed precision.** The reconciled M1–M17 table
   records actual commits/reports, distinguishes investigation (M14) from code
   changes, and notes that test counts are recorded M17 evidence rather than a
   fresh run in this reconciliation. M8 commit range and M12 commit mapping were
   corrected while preserving the detailed historical records.
4. **`CHANGELOG.md` is stale for M14–M17.** `[Unreleased]` currently contains
   M10–M13 entries but no M14 investigation, M15 Zen fixes, M16 adapter fixes,
   or M17 reliability fixes. This is a release-documentation issue for M18, not
   a code defect; it was recorded in the backlog rather than silently edited
   during the documentation reconciliation.
5. **`SECURITY.md` is stale.** Its verified-environment line still says
   Chromium extension `0.4.1` (current Chromium manifest is `0.5.0`) and its
   Chromium permission list omits `tabGroups`; it also does not state the
   verified Firefox/Zen extension `0.2.0` or current supported-version details.
   This is a release-documentation issue for M18.
6. **`README.md` has stale roadmap labels.** The supported-browser table still
   labels action-history popup as "Planned in Milestone 13", colliding with the
   completed post-M12 M13; the overall feature/install/current-status claims were
   otherwise broadly aligned with the repository, but release/install scope
   needs a dedicated M18 audit. Recorded for M18.
7. **`BUGS.md` required no status correction.** Every BUG-001..079 status was
   checked: all entries except open BUG-056/BUG-065, by-design BUG-057 and
   deferred BUG-008/BUG-035 are fixed as documented. Historical content and
   known-limitations sections were preserved unchanged.

## 6. Defect, limitation, and release-gap classification

| Classification | Items | Disposition |
| --- | --- | --- |
| Confirmed open defects | None at M17 baseline. BUG-075..079 were confirmed and fixed in M17; all earlier confirmed entries are fixed. | No open P0 correctness defect identified. Do not reopen closed entries without new reproduction evidence. |
| Browser/API limitations (confirmed/open) | BUG-056 (Zen default window-sync mirror ambiguity), BUG-065 (Zen active-workspace-only query / no workspace identity), per-tab CPU/memory unavailable via extension APIs, Firefox signed-XPI requirement, Chromium unpacked-extension reload requirement. | Preserve honest capability behavior and documentation; do not use undocumented Zen internals or fabricate metrics. BUG-056/065 track upstream Zen/mirror identity API; per-tab metrics remain unavailable unless a supported API appears. |
| By-design limitations | BUG-057 (cross-instance move/reorder skips other-instance tabs), Chromium/Gecko differing move-pin semantics, legacy untargeted snapshot fixture compatibility, Gecko temporary-addon reload identity behavior. | Preserve; a separate explicit capability-gated Copy-to-browser feature must not be confused with native move. |
| Deferred defects/limitations | BUG-008 (OS workspace switching/focus), BUG-035 (Chromium activation/replacement timestamp freshness without extra polling), Zen inactive-workspace complete enumeration. | Platform adapter or upstream/API trigger only; browser window focus works today without OS workspace switching. |
| Missing product features | Action-history popup (`Shift+u`), mute/unmute, media controls, close-whole-window command, URL copy/Copy-to-browser, URL/title editing, flat-view native-group management, configurable keymaps/themes/defaults/detail pane, optional mouse layer, platform adapters, desktop frontend. | Prioritize in M19–M21 or defer; each needs capability/API verification where relevant. |
| UX improvements | Domain Tree/Native Groups visual hierarchy/connectors/summary/collapse policy, browser/window/profile presentation and filter discoverability, search bar/footer/browser-info layout, Backspace/Esc behavior documentation/decision, keymap/help discoverability, consistent selection/overlay affordances. | M19, preserving existing semantics unless explicitly changed. |
| Performance | No confirmed M17 regression; existing benchmark baseline and suites cover search/sort/startup/snapshot/event/lifecycle, plus optional allocation/batch-coalescing ideas recorded in `BUGS.md` known limitations. | Re-baseline/gate each M19–M21 change; optimize only measured issues, keep resource bounds and honest metrics. |
| Documentation / installation / release work | Copyright-holder confirmation, reproducible release artifact/checksum workflow, Linux install/uninstall/upgrade and fresh-profile verification, extension packaging/signing guidance, troubleshooting docs, CHANGELOG/SECURITY/README/roadmap consistency, release test matrix. | M18 release blocker; do not publish/tag without maintainer approval. |
| Maintainer decisions | See backlog and release criteria below; include legal copyright holder, first release version/distribution/tag approval, XPI/packaging policy, default UX behaviors, Copy/media/window feature priority, config persistence scope, and platform/frontend priority. | Required input; agents must not invent legal identity or release/publishing decisions. |

## 7. Prioritized product backlog (P0–P3)

Planning IDs below are local to this backlog; `BUGS.md` remains authoritative
for defect identifiers. Priority reflects release/daily-use impact, not a claim
that every item will be implemented.

| ID / priority | Item | Classification | Dependency / disposition |
| --- | --- | --- | --- |
| **P0-1** | Confirm legal copyright holder for MIT `LICENSE` and replace exact placeholder without inventing identity | Release blocker / maintainer decision | Maintainer decision; M18 gate. Until resolved, release is blocked. |
| **P0-2** | Audit licensing/third-party notices for the actual release artifact type and produce reproducible artifacts/checksums | Release blocker / docs & install | M18; depends on release target/version choice and `docs/LICENSING.md`; no publishing without instruction. |
| **P0-3** | Complete/verify Linux native-host and extension install, uninstall, upgrade, clean fresh-profile end-to-end setup and troubleshooting for Chromium/Firefox/Zen | Release blocker / missing install-release work | M18; signed-XPI limitation and no macOS/Windows support stated honestly. |
| **P0-4** | Release documentation consistency: CHANGELOG M14–M17/release notes, SECURITY extension/version/permissions, README milestone/status/support scope, troubleshooting/known limitations | Release blocker / documentation | M18; reconcile without rewriting historical milestone records. |
| **P1-1** | Domain Tree/Native Groups visual hierarchy, indentation/connectors, group-header distinction, counts/state summaries, explicit default-collapse policy, preserve independent TUI folds and filtered/hidden semantics | UX improvement / missing polish | M19; current tree/native-group views already exist; default collapse is a maintainer/user decision before M21 persistence. |
| **P1-2** | Browser/window/instance presentation: compact identity labels, multi-profile clarity, browser-filter discoverability, browser-qualified window headings, consistent New Window picker, window separators/sorting/pinned order | UX improvement | M19; base sections/badges/filter/picker exist; never mutate physical browser order for view sorting. |
| **P1-3** | Search/keyboard polish: decide Backspace-empty exit, document Esc cascade, search bar/footer replacement and browser info during search, mode-specific help/keymap discoverability; evaluate optional non-mandatory mouse | UX issue / needs decision | M19; Backspace/Esc/mouse are decisions, not confirmed defects; preserve existing keybindings unless explicitly changed. |
| **P1-4** | Context-aware sorting proposals: Domain Tree sort by domain/count/activity; Native Groups sort by group name/count/browser/activity; document view-sort semantics | Proposed UX/research feature | Evaluate in M19/M20; per-view persisted defaults deferred to M21; flat sorts stay global/view-only. |
| **P1-5** | Flat/main-view native-group convenience: create/add/move/rename/remove/group operations outside Native Groups view; better group-level management | Missing feature / UX improvement | M20; M12 view already supports core group commands; verify group-move APIs and preserve Zen ambiguity blocking. |
| **P2-1** | Action history popup `Shift+u` distinct from existing `u` restore: inspect and reverse supported actions with authoritative confirmation and bounded session history | Missing product feature | M20 candidate (original planned M13); preserve `u`; no persistence unless separately justified. |
| **P2-2** | Mute/unmute individual and bulk tabs, audible-tab discovery/management (`is:audible` filter exists) | Missing feature / API verification | M20; verify standard API per browser and additive protocol capability; do not assume mute persists across replacement. |
| **P2-3** | Media play/pause controls | Needs investigation / possibly API-limited | M20 investigation only if a supported standard WebExtension API exists across target browsers; no page scripting. |
| **P2-4** | Close entire browser window with explicit confirmation | Missing feature / API verification | M20; verify native window identity/capability and explicit confirmation; do not fake it by closing tabs one by one. |
| **P2-5** | Copy/paste tab URLs/references; open copied URLs in another window/browser/native group (explicit Copy-to-browser, not Move) | Missing product feature / maintainer priority | M20 if prioritized; capability-gated creation per M14 Design C, source preserved, property loss/partial failure reported; BUG-057 unchanged. |
| **P2-6** | URL/title editing in TUI | Needs investigation / API-limited | M20; URL navigation via `tabs.update` needs explicit capability/protocol design; arbitrary tab-title rename is not generally supported by standard APIs. |
| **P2-7** | Better native-group management/move semantics beyond M12 commands | Missing feature / API investigation | M20; verify per-browser group-move APIs and reuse M12 capability/ambiguity safety. |
| **P2-8** | Resource monitor expansion beyond Linux process tree if justified | Needs investigation / platform feature | Longer-term; never fabricate per-tab CPU/RSS, keep sampling view-scoped. |
| **P2-9** | Performance verification/optimization after UI/feature/config changes; address measured regressions and documented allocation/batch-coalescing hot spots if profiling confirms value | Performance | M19–M21 gates; no confirmed M17 regression; use existing benchmark suites. |
| **P3-1** | Configuration foundation and daily-use polish: validated config file/precedence, keymaps with conflict checks/help, themes/colors, default view/filter/tree expansion, per-view sort defaults, compact/detailed layout, optional detail pane, resource settings | Missing feature / daily-use polish | M21, split into small phases; preserve env/CLI behavior and defaults unless approved; no mandatory config or oversized framework. |
| **P3-2** | Optional mouse interaction layer | Optional UX enhancement | M19/M21 investigation; keyboard must remain fully sufficient. |
| **P3-3** | Linux compositor/window-manager launcher and workspace switching adapter (BUG-008) | Platform integration / deferred | Longer-term after M18–M21; capability-gated platform adapter with no core/compositor coupling. |
| **P3-4** | macOS/Windows host installation, launchers, collectors and real verification | Deferred platform work | Longer-term; requires real platforms/toolchains; no support claim before verification. |
| **P3-5** | Optional Raycast-like desktop frontend | Optional future frontend | Longer-term, separate frontend/API boundary; Blood core retains state/protocol/operations; not a first-release prerequisite or rewrite. |
| **Deferred-1** | Zen workspace/mirror/logical-tab identity (BUG-056, BUG-065) | API limitation / deferred | Blocked on supported upstream Zen extension API; internal `gZenWorkspaces`/DOM APIs prohibited. |
| **Deferred-2** | Cross-instance native move (BUG-057) | By-design limitation / deferred | Keep explicit skip semantics; only explicit Copy-to-browser (P2-5) is a separate possible feature. |

## 8. Proposed milestone sequence

Full objective, scope, out-of-scope, dependencies, acceptance criteria, required
tests, risks, limitations and release-blocking status for each milestone are in
`ROADMAP.md` §5–§9. Summary:

| Milestone | Objective | Key outputs / scope | Gate / dependency | Blocks first release? |
| --- | --- | --- | --- | --- |
| **M18 — Release Readiness and Production Hardening** | External user can install, configure, operate, upgrade/uninstall where supported, and troubleshoot from release artifacts | Copyright/licensing gate; version/release metadata; reproducible Linux artifacts/checksums; install/uninstall/upgrade/fresh-profile verification; first-run/troubleshooting; CHANGELOG/SECURITY/README docs; CI/release checks; honest Linux-only support statement | Maintainer copyright holder, version/distribution decision; real Linux Chromium/Firefox/Zen environment; M13–M17 baseline | **Yes** |
| **M19 — TUI Usability and Visual Consistency** | Clearer, more consistent, more discoverable keyboard-first TUI without breaking semantics/performance | Domain Tree/Native Groups presentation and collapse policy; browser/window/profile/filter/picker clarity; Search/Backspace/Esc/keymap/help/optional mouse decisions; context-aware sort evaluation; selection/overlay consistency | M18 release baseline; user decisions on collapse/Backspace/Esc/mouse; existing view tests/benchmarks | No |
| **M20 — Tab, Group and Media Management** | High-value management capabilities gated by real browser APIs, without conflating move/copy or breaking identity safety | Action history `Shift+u`; mute/audible management; media controls if supported; confirmed close-window; better native-group management; copy/paste URLs and explicit Copy-to-browser; URL/title editing investigation | M18 baseline; M19 conventions; real API verification; additive protocol v1 design/tests; maintainer priority | No |
| **M21 — Configuration and Daily-use Polish** | Safe user tailoring without an oversized configuration framework or default/performance regressions | Validated config file/precedence; keymaps; themes/colors; default view/filter/folds/sorts; compact/detailed/detail pane; resource settings; phased implementation | M19 layout/view decisions; M20 capabilities/keybindings; persistence/default decisions; compatibility with current env/CLI config | No |
| **Longer term** | Platform integrations and optional desktop frontend only after M18–M21 | Linux compositor adapters (BUG-008), macOS/Windows only with real verification, optional separate desktop frontend, upstream Zen API integration if available | Explicit prioritization, real platform/tooling/API verification, separable frontend contract | No |

## 9. Release blockers and release criteria

A first public release is blocked until all of the following are resolved:

1. **Legal/licensing:** maintainer confirms the copyright holder for `LICENSE`
   (exact placeholder still present) and licensing/notice requirements for the
   actual release artifact type are satisfied.
2. **Reproducible release path:** clean-checkout build commands, version checks
   (`scripts/check-version.sh`), artifact layout/checksums, and changelog/release
   notes are reproducible; no binaries/secrets/profiles are committed.
3. **Installation lifecycle:** fresh-profile native-host/extension installation,
   permissions, socket permissions/cleanup, upgrade/reload and uninstall are
   documented and verified on the Linux x86-64 Chromium/Firefox/Zen paths; the
   Firefox signed-XPI and Zen unsigned-XPI constraints are stated honestly.
4. **Documentation:** `CHANGELOG.md`, `SECURITY.md`, `README.md`, roadmap,
   browser/platform docs and known limitations match actual versions/behavior
   and do not misstate macOS/Windows support or completed features.
5. **Correctness/reliability/performance:** M13–M17 invariants and tests pass;
   no open confirmed P0 defect; BUG-056/BUG-057/BUG-065/BUG-008/BUG-035 remain
   documented honestly; existing benchmark/lifecycle/transport bounds show no
   material regression.
6. **Explicit release approval:** maintainer approves release version/tag and
   distribution/publishing action. Absent approval, BloodyTabs remains
   pre-release `0.1.0`; no tag, upload, or publish is performed.

M19–M21 capabilities are not first-release blockers. The release can be useful
without action history, media controls, configuration files, optional mouse
support, platform adapters, or a desktop frontend.

## 10. Deferred and prohibited scope

- Do not implement cross-instance "move" as URL recreation; BUG-057 stays an
  explicit skip limitation unless a separately approved, clearly labelled
  Copy-to-browser feature is added later.
- Do not use undocumented Zen internals or heuristics to invent workspace or
  mirror identity; BUG-056/BUG-065 remain dependent on supported upstream APIs.
- Do not fabricate per-tab CPU/RSS metrics or always-on resource sampling.
- Do not claim macOS/Windows support, release readiness, signed Firefox XPI
  availability, or unverified browser capabilities.
- Do not make mouse, config files, persistence, or a desktop frontend mandatory
  for basic keyboard terminal use.
- Do not publish/upload/tag artifacts without explicit maintainer instruction.

## 11. Documentation validation and change summary

Files changed by this reconciliation:

- `ROADMAP.md` — reconciled current baseline, M1–M17 evidence summary,
  defect/limitation classification, P0–P3 backlog, maintainer decisions,
  detailed M18–M21 proposals, longer-term/deferred direction, release criteria,
  and current next action; all detailed historical milestone/planning records
  preserved.
- `docs/ROADMAP_RECONCILIATION.md` — this audit report.

Intentionally unchanged:

- `BUGS.md` — no evidence-backed status correction required; historical entries
  and known limitations preserved.
- `LICENSE` — exact copyright-holder placeholder preserved as release blocker.
- Untracked `.gitattributes` and lowercase `bugs.md` — user files left
  untouched/unstaged.
- Production code, protocol, adapters, tests, CI, scripts and manifests.

Validation performed for this documentation-only change: Markdown link/path
resolution for files changed/added, `git diff --check` whitespace validation,
`scripts/check-version.sh --toolchain 0.0.23` version consistency check, and
`git status`/`git diff` review. No expensive production test suite was run
because this change does not alter executable behavior.
