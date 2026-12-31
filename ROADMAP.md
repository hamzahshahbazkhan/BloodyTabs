# BloodyTabs — Development Roadmap

> **Reconciled after post-M20 correctness recovery (2026-12-31).** M18 remains
> incomplete/release-gated; M19 and M20 (Phases 1–3) are complete. The
> **Post-M20 Stabilization** pass and the follow-up **Correctness Recovery**
> restored reliable background undo/restore (including vanished-window
> relocation and honest Zen single-window vs multi-window handling), bulk
> background wake, non-activating Search/action flows, single marked/unmarked
> selection, stable composite tab identity/reordering, recently-used-tab
> `Ctrl+Tab`, per-view sorting (including Domain Tree group count), and updated
> unit/PTY/mock/real-browser validation (`docs/STABILIZATION.md`). M21/M22+ are
> **not started**. Release blockers are limited to M18 packaging/signing/
> release approval and verified Linux release scope; all other product requests
> below are post-release. Detailed M1–M12 history and old investigations
> remain preserved below only as historical records.

## 1. Project Vision and Architectural Principles

BloodyTabs is a lightweight, high-performance, keyboard-driven terminal
application for managing real browser tabs across Chromium, Firefox, Zen
Browser and a deterministic mock adapter.

The experience should combine:

- The visual clarity of btop.
- The navigation and search experience of Vim and Telescope.
- The responsiveness of a native terminal application.
- The convenience of a global desktop launcher, as an optional future frontend.

Architectural principles that remain mandatory:

- **Blood-first:** Blood owns the application core, protocol, state,
  reconciliation, operations and TUI. JavaScript is limited to thin browser
  adapters; Python to tests/harnesses; shell to installation/validation tools.
- **Browser-agnostic core:** browser-specific behavior stays in adapters and is
  capability-gated. Unsupported operations fail or are hidden honestly; no
  browser is made to imitate another browser's semantics where APIs differ.
- **Platform-neutral core:** OS/compositor/window-manager and terminal-specific
  behavior belongs outside the Blood core, with no dependency on Hyprland, KDE,
  GNOME or a particular terminal. Support is claimed only after verification.
- **Separate concepts:** Domain Tree groups (virtual registrable-domain
  grouping), browser-native tab groups, browser windows, browser instances and
  Zen workspaces/folders remain distinct concepts and are never silently unified.
- **Event-driven and bounded:** no busy loops, no blocking browser I/O on the
  draw path, authoritative confirmation for operations, explicit resource
  bounds and deterministic lifecycle cleanup.
- **Performance is project-wide:** startup, idle CPU, memory, rendering, input
  latency, large tab sets, multi-instance state and lifecycle cleanup are
  considered in every milestone; use existing benchmarks rather than inventing
  unmeasured targets.
- **Keyboard-first:** normal operation must not require a mouse. Optional mouse
  support may be added as a non-mandatory layer.
- **Honest observability:** unavailable metrics are explicitly unavailable, never
  zero or fabricated; browser API limitations are documented, not hidden behind
  undocumented internal APIs.
- **Release safety:** no feature work should compromise correctness, resource
  bounds, selection/retry semantics, or the MIT/licensing/release gates.

## 2. Current Implementation and Supported Capabilities

Verified against the repository, tests and M14–M17 reports at commit `ea1cf11`
(M17 documentation commit; fixes `de3a5dd`, tests `7bbbb95`):

| Area | Current repository-backed state |
| --- | --- |
| Application version | `0.1.0` in `package.blood` and `bloodytabs --help`; no tagged release exists |
| Protocol | v1 (`PROTOCOL_VERSION = 1`); additive capabilities/messages only; strict Blood + Chromium/Firefox/Zen JS validation |
| Blood toolchain | `0.0.23` pinned in `package.blood` and CI; Blood dependency `tui` locked in `package.lock` |
| Chromium adapter | `adapters/chromium` MV3 service worker, manifest version `0.5.0`, fixed ID `hbifdeolpkkkidgfmiolfhppbjnjjbeb`, permissions `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`, `sessions` |
| Firefox/Zen adapter | Shared `adapters/firefox` Gecko MV3 event-page adapter, manifest version `0.2.0`, id `bloodytabs@bloodytabs.dev`, permissions `tabs`, `tabGroups`, `nativeMessaging`, `storage`, `alarms`, `sessions` |
| Verified browsers | Chromium `159.0.8154.112`, Firefox `162.0.2`, Zen `1.28b` (Gecko `162.0.2`) on Linux x86-64; real headless temporary-profile integration suites |
| Supported platform status | Linux x86-64 verified; macOS/Windows launchers, host installers and platform collectors are not implemented/verified |
| Multi-browser | Multiple concurrent profiles/instances, source-attributed bridge transport, browser filter `b`, ownership badges, per-instance pending/metrics/errors, lifecycle grace/retirement, bounded bridge connections/queues |
| Tab operations | Activate/focus window, close, pin/unpin, discard/sleep with safety guards, single/bulk background wake, move to existing/new window, batch/group undo (`u`) + direct browser-stack restore (`U`) with background focus correction, vanished-window relocation and retryable history, recent-tab cycling across instances (`Ctrl+Tab`/`]`/`[`), physical reorder (`J`/`K`, auto-Manual), bulk/visual operations with authoritative confirmation and selection lifecycle |
| Search/sort/navigation | Fuzzy title/URL/domain/browser/window/status search; operators `is:*` (including `is:idle`), `domain:`, `window:`, `group:`; first Enter focuses/commits result without activation, successful actions return to base mode, Esc priority visual→marks→query/view; Flat sort modes Manual/Name/Domain/Recent/Oldest/Pinned/Active, Domain Tree adds `count ↓` group sorting, Native omits domain/count; `j/k`, `gg/G`, Home/End, PageUp/PageDown; window section headers with `continued`/`ACTIVE` markers |
| Views | Flat list, Domain Tree (`t`), Native Groups (`T`), Resource Monitor (`r`); view-specific help/overlays and state separation |
| Native groups | Browser-scoped metadata/membership, Chromium/Gecko ordering/intermediate convergence, capability detection including permission-less membership-only flow; create/add/remove-tabs/rename/color/collapse/expand/remove-group with ambiguity blocking; Zen window-sync duplicate raw IDs remain unsafe/ambiguous and are blocked |
| Resource monitoring | Linux native-host `/proc` process-tree CPU/RSS/process count with explicit estimated/shared/stale labels; per-tab CPU/memory unavailable and never fabricated; sampling only while resource view is active |
| Reliability/lifecycle | M13 grace/retirement, M15 Zen snapshot retention/session identity, M16 move/connection reliability, M17 source/owner/alias/ambiguity invariants, deterministic adversarial/state-machine tests, stress benchmarks and transport fault injection |
| Tests | M17 audit recorded 415 Blood test definitions (383 fast + 32 bench/stress) and 415 uncached tests passing, plus CI-safe transport/mock PTY suites and real Chromium/Firefox/Zen lifecycle, native-group, move, multi-profile and TUI PTY integrations. These figures are historical M17 evidence; the reconciliation itself did not re-run the suite. |
| Missing product features | General action-history popup (`Shift+u` currently direct browser-stack restore, not full reverse-action history), mute/media controls, close-whole-window command, URL copying/recreation across browsers, remaining group/window bulk operations, validated config file/custom keymaps/themes/detail pane, mouse layer, desktop frontend, macOS/Windows/other Linux desktop platform adapters, reproducible benchmark runner |
| Known limitations | BUG-056 (Zen window-sync), BUG-057 (cross-instance move by design), BUG-065 (Zen inactive-workspace enumeration/identity), BUG-008 (workspace switching), BUG-035 (Chromium activation timestamp freshness), plus M13–M17 documented limitations |

**No production feature work was added during this roadmap reconciliation.**

## 3. Completed Milestones M1–M17 (and post-M17 status)

Historical M1–M12 detailed records are preserved below. M13–M17 are recorded
here with repository evidence and preserved reports:

| Milestone | Status | Repository evidence / scope |
| --- | --- | --- |
| M1 — Native Blood TUI foundation | COMPLETE | Commit `9c0cdfb`; TUI model/app tests and mock PTY smoke |
| M2 — Browser protocol and mock adapter | COMPLETE | Commit `572719c`; `protocol/`, `adapters/mock/`, protocol/framing/mock tests, `docs/PROTOCOL.md` |
| M3 — Chromium extension and native messaging | COMPLETE | Commit `d186ba7`; MV3 adapter, native host, bridge socket/host tests |
| M4 — Real tab management operations | COMPLETE | Commit `72f74fb`; operations/pending/selection/bulk tests, Chromium adapter/PTY smokes |
| M5 — Search, sorting and advanced interaction | COMPLETE | Commit `785d273`; search/sort/navigation tests, search benchmark |
| M6 — Stabilization, bug fixes and visual selection | COMPLETE | Commits `203ec62`, `4d85cff`, `d735eac`, `0b013fe`, `199cbca`; BUG-001..028, visual mode, discard/reorder/new-window/undo |
| M6.1–M6.4 — Chromium integration, audits, races, multi-tab | COMPLETE | Version/capability negotiation, race fixes, visual bulk actions, move/reorder sequences; historical records below |
| M7 — Resource monitoring and performance dashboard | COMPLETE | Commit `a1903a5`; Linux `/proc` collector, metrics tests, Chromium metrics/PTY tests; per-tab attribution honestly unavailable |
| M8.1–M8.8 — Reliability, navigation, sorting, windows, move picker, baseline | COMPLETE | Commits `63a0df8`..`d375c26` plus the recorded M8.8 baseline work; BUG-029..037, navigation/sort/window/move-picker tests; see preserved records |
| M9.1–M9.5 — Performance engineering | COMPLETE | Commits `19bbefa`, `d2055a1`, `f9815d4`, `52b105b`, `69f2e0c`; exhaustive benchmarks/audits; `docs/PERFORMANCE.md` |
| M10 — Domain Tree and group operations | COMPLETE | Commits `6145e87`, `50b8376`, `6dec6de`; Domain Tree view/ops/tests/bench/`docs/DOMAIN_TREE.md` |
| M11 — Multi-browser architecture | COMPLETE | Commits `f47c903`, `5317652`, `8abccea`, `807be83`; Chromium/Firefox/Zen identity, concurrent transport, browser filter, multi-profile tests |
| M12 — Native browser tab groups | COMPLETE | Commits `7221f7e`, `8b0ac0b`, `8759e8a`, `c058963`, `be1086b`; Phases 1–4 protocol/core/adapters/Native Groups TUI, permission/matrix tests, `docs/NATIVE_GROUPS.md` |
| Post-M12 reliability and product audit (stabilization) | COMPLETE | Commit `d3bf823`; BUG-058..062 fixes and regression coverage; no feature milestone |
| M13 (post-M12 engineering) — Lifecycle and resource-bound reliability | COMPLETE | Commit `6ecd20b`; BUG-063/064 engine, tests, smokes; **distinct from original planned "Milestone 13 — Action History and Undo"**, which remains deferred |
| M14 — Cross-instance and Zen workspace investigation | COMPLETE (investigation only) | Commits `94ab2ca`, `86f021b`; `docs/M14_CROSS_INSTANCE_AND_WORKSPACE_INVESTIGATION.md`; no production feature implementation |
| M15 — Zen snapshot and state reconciliation | COMPLETE | Commits `8d0e04f`, `8ecb433`; BUG-066..069 fixes; `docs/M15_ZEN_SNAPSHOT_RECONCILIATION_AUDIT.md`; BUG-065 remains open |
| M16 — Cross-browser adapter reliability | COMPLETE | Commits `80e181d`, `4a98c80`, `142d552`; BUG-070..074 fixes; `docs/M16_CROSS_BROWSER_RELIABILITY_AUDIT.md` |
| M17 — End-to-end reliability and adversarial state testing | COMPLETE | Commits `de3a5dd`, `7bbbb95`, `ea1cf11`; BUG-075..079 fixes; deterministic adversarial/model/stress tests; transport stress; Chromium/Firefox/Zen lifecycle/multi-profile smokes; `docs/M17_END_TO_END_RELIABILITY_AUDIT.md` |

Post-M17 status (reconciled 2026-12-31):

| Milestone | Status | Repository evidence / scope |
| --- | --- | --- |
| M18 — Release readiness and production hardening | **INCOMPLETE — release still blocked/not release-ready** | Installers, diagnostics, deterministic packaging, notices and Linux temp-profile verification implemented; release tag/artifact approval, signed Firefox/Zen XPI distribution, notice-provenance limits and macOS/Windows support remain unresolved. All M18 blockers preserved in §5 and `docs/M18_RELEASE_READINESS_AUDIT.md`. |
| M19 — TUI usability and visual consistency | **COMPLETE (Phases 1–7)** | Commit `d163775` (`feat(tui): improve accessibility consistency and terminal support`); Phases 1–7 completed from investigation through accessibility/terminal compatibility; BUG-082 fixed; `docs/M19_TUI_USABILITY_INVESTIGATION.md`; PI-01–PI-11 reconciliation in §6 below. |
| M20 — Interaction, calm layout/hierarchy, wake and existing operations | **COMPLETE (Phases 1–3)** | Investigation/roadmap committed as `75d7c86`; Phase 1 implemented Backspace/Escape/search result `ACTIONS` mode/Domain Tree mark+visual action parity; Phase 2 implemented bottom-only Search/filter, no idle search row, footer browser roster, boundary browser identity/raw tab titles, metric-column visibility, non-manual `Win` ownership column/omitted repeated window headers, `WINDOW <id> (local)` local-ID wording, one-cell ASCII `+ New Window`, indentation-only hierarchy, default-collapsed Tree/Native branches, filter auto-reveal/manual restore and H/L all controls; Phase 3 implemented probed non-activating background wake (Chromium/Firefox/Zen `tabs.reload` via existing `set_discarded`), scope-labelled close confirmations, Native footer context gating (PI-04), and Flat same-window native-group/`+ New Group` move destinations with ownership/ambiguity/pending/retry guards, real-browser probes, unit/PTY/benchmark coverage and Help/docs. No protocol, config, benchmark directory, media/copy, mouse or packaging changes. M21/M22+ not started (§7; report §9–§11). |
| Post-M20 Stabilization + Correctness Recovery | **COMPLETE** | `docs/STABILIZATION.md`; bounded single/bulk/group undo + `U` fallback, background focus correction, vanished-window relocation without extra windows, honest Zen single-window restore vs multi-window refusal; bulk background wake; Search Enter focus/action completion/`Esc` priority; one `●` marked/unmarked state with whole group/window toggles; stable composite identity/reorder auto-Manual; browser colors/`is:idle`; `Ctrl+Tab` recent tabs across instances; Domain Tree count/per-view sorting; group/window capability matrix; unit/PTY/mock/real browser coverage; protocol unchanged; M21/M22+ not started. |

M14–M19 are verified implementation/investigation milestones using the
existing Blood test and integration architecture; no protocol v1 schema change
was made in M14–M19. The original planned M13 action-history and M14
platform/distribution records below are preserved as deferred product planning
items and are not evidence of completion.

## 4. Current Known Defects and Limitations

### 4.1 Maintained defect backlog (`BUGS.md`)

`BUGS.md` is the authoritative defect backlog. At M17 baseline:

- **BUG-056 — open:** Zen 1.28b default window-sync mirrors tabs/groups across
  windows and returns mirror IDs; v1 browser-instance-scoped group/tab identity
  cannot distinguish mirrors. Mitigation: pass-through display, ambiguity
  blocking, single-window restore (multi-window refused explicitly), and
  `zen.window-sync.enabled=false` recommendation. **Browser/API limitation/
  experimental support, not a core wrong-target defect.**
- **BUG-057 — limitation by design:** WebExtension move/reorder cannot move a
  tab to another browser/profile/family; mixed selections skip other-instance
  tabs explicitly. **Not equivalent to copy-to-browser.** Preserve distinction;
  any future Copy-to-browser is a separate capability-gated feature proposal.
- **BUG-065 — open:** Zen exposes only active-workspace `tabs.query` and no
  public workspace identity; M15 retains previously observed known tabs but
  never-observed inactive tabs remain unenumerable. **External browser API
  limitation**; do not use undocumented Zen internals.
- **BUG-008 — deferred:** OS compositor workspace switching/focus requires a
  platform adapter; browser window focus works.
- **BUG-035 — deferred:** Chromium `onActivated`/replacement events lack a
  refreshed `lastAccessed` timestamp; snapshots/next `tab_updated` reconcile
  it; no extra polling without a protocol/API reason.
- Historical BUG-001..079 other entries are fixed as documented in `BUGS.md`;
  M17 fixed BUG-075..079 with deterministic regression coverage. No
  evidence-backed status correction was required during this reconciliation.
- Additional known limitations recorded in `BUGS.md`/M13–M17 reports remain
  accepted boundaries: unavailable per-tab metrics, commit-message/state
  cleanup only during retirement ticks, no configurable keymap/UI, Linux-only
  installers/collectors, Firefox signed-XPI requirement, Chromium stale
  unpacked-extension reload requirement, legacy untargeted snapshot fixture
  compatibility, and Gecko temporary-addon reload identity behavior.

### 4.2 Prioritized product backlog

**Release scope (realistic):** BloodyTabs can target an initial Linux x86-64
preview once M18 packaging/signing/release-approval blockers and the verified
Chromium/Firefox/Zen release smoke gates are closed. Release blockers are
limited to packaging/install verification, signed Firefox/Zen distribution,
release documentation consistency, approved version/tag/artifact publication,
and the documented Linux browser limitations (Zen window-sync/workspace limits;
no fabricated per-tab metrics). Everything below marked P1/P2/P3 (config,
custom keymaps, themes, mouse, media/mute, copy/paste/editing, compositor
workspace switching, desktop frontend, other OS/desktop support, benchmark
directory) is **post-release** unless a maintainer explicitly promotes it.

This backlog separates confirmed defects from limitations, features and
improvements. IDs are planning references; `BUGS.md` remains authoritative for
defect IDs. At the M17 baseline, **no confirmed defect is open**: BUG-075..079
are fixed, while BUG-056/BUG-065 are API limitations, BUG-057 is by-design,
and BUG-008/BUG-035 are deferred. Open product gaps below are missing features,
UX polish, release/install/documentation work, or maintainer decisions — not
newly confirmed defects.

| Priority | Item | Classification | Dependency / disposition |
| --- | --- | --- | --- |
| **Resolved** | Confirm legal copyright holder for `LICENSE` and finalize third-party notices | Release blocker resolved | Completed: standard MIT `LICENSE` Copyright (c) 2026 Hamzah Shahbaz Khan; `THIRD_PARTY_NOTICES.md` added from pinned evidence with documented final-link-map/notcurses-NOTICE limitations |
| **P0** | Reproducible release artifacts, install/uninstall/upgrade and clean fresh-profile verification | Release blocker / missing installation/release work | M18; depends on user-selected distribution scope/version |
| **P0** | Release documentation consistency: CHANGELOG lacks M14–M17 entries; `SECURITY.md` stale extension `0.4.1`/permissions; README milestone labels/install scope | Release blocker / documentation issue | M18 |
| **P1** | Domain Tree/Native Groups indentation, group-header hierarchy, counts/state summaries, default-collapse policy and configurable preference; preserve independent TUI folds and filtered/hidden group semantics | UX improvement / missing polish (M10/M12 base exists) | M19 Phase 6 implemented hierarchy clarity; M20 Phase 1 added Domain Tree visual/marks action parity and `◉N`/`●N` descendant counts; **M20 Phase 2 complete:** indentation-only hierarchy, all Tree/Native branches default collapsed, manual h/l/Enter + H/L all, filter auto-reveal without overwriting manual expansion, clear restores state; persistence/config remains M21 |
| **P1** | Browser/window/instance presentation: compact identity labels, multi-profile clarity, filter discoverability, browser-qualified window headers, consistent New Window picker | UX improvement (base sections/badges/filter/picker already implemented) | M19 Phase 5 implemented identity/filter/roster/window clarity; **M20 Phase 2 complete:** removes repeated per-tab browser prefixes, moves restrained roster to footer, fixes one-cell ASCII `+ New Window`, labels local opaque IDs `(local)`/badge-scoped, omits non-manual repeated window headers with `Win` column; view sorting stays separate from physical order |
| **P1** | Search/keyboard polish: decide Backspace-empty exit behavior, document Esc cascade, search bar/footer/browser info layout, mode-specific key help/discoverability | UX issue/requires decision (existing behavior documented; not a defect) | **M20 Phase 1 complete:** Backspace edit/empty exit restores cursor, deterministic Escape priority (modal/active editor→visual→marks→query→view→quit), search result `ACTIONS` mode via `Tab`, Enter activation preserved. **M20 Phase 2 complete:** idle search row removed; active Search/filter occupies bottom footer slot without overlapping status/modals; footer roster/indicators; Help/key reference updated for bottom search, indentation, H/L and local window IDs |
| **P1** | Flat-view native-group convenience: create/add/move/rename/remove groups from main list, better group-level operations | Missing product feature / UX improvement | **M20 Phase 3 complete:** Flat move picker offers same-browser/same-window existing native group destinations and `+ New Group` reusing existing group commands with ownership/ambiguity/pending/retry guards. Full Flat group management (rename/color/remove/ungroup-tab dedicated actions) is not added and remains a later UX candidate; M12 Native Groups view already supports the full workflows |
| **P1** | Context-aware sorting proposals: Domain Tree count/activity sorts; Native Groups group order/activity; clarify sort semantics | UX feature | **Correctness recovery implemented:** per-view sort cycles, Domain Tree `count ↓` group sort and cached aggregates, Native cycle omits domain/count; view-only sorting never changes physical order. Further group-column sorting is post-release. |
| **P1** | Search/help documentation consistency and mouse-free discoverability; optional mouse layer only if low-risk and non-mandatory | UX / optional enhancement | M19 Phase 3/7 improved Help/footer/shapes and disabled production mouse capture; M20 Phase 2 completed Help/layout clarity; broad mouse deferred pending explicit priority |
| **P2** | General action-history popup (`Shift+u`) distinct from existing `u` close-batch undo and `U` direct browser-stack restore; inspect/reverse supported actions with authoritative confirmation | Post-release missing product feature (historical planned M13; preserved candidate) | Not implemented beyond close undo + `U` fallback; core-only orchestration, bounded session history, no persistence unless justified |
| **P2** | Mute/unmute individual and bulk tabs; audible-tab discovery (`is:audible` exists; management missing) | Missing feature / needs API capability verification | M21 Phase 2; verify real `mutedInfo`/`tabs.update({muted})` capabilities across Chromium/Firefox/Zen, additive protocol design, `is:muted` and lightweight Audible view; never infer muted from audible or assume mute survives ID replacement |
| **P2** | Media play/pause controls | Needs investigation / browser-API-blocked | **Rejected/deferred for thin-adapter core:** no standard tab API; requires content scripts/host permissions/page injection, outside current architecture; document honestly and offer mute/activation |
| **P2** | Close entire browser window with explicit confirmation | Missing feature; browser `windows.remove` API needs capability/identity verification | Existing Native Window node batch `x/p/s/m/w` and scope-labelled confirmations completed M20 Phase 3; additive capability-gated `close_window` command (`windows.remove`) with real Chromium/Firefox/Zen probes remains M21 Phase 2; never blind sequential tab closes |
| **P2** | Clipboard and tab-editing workflows with Vim-like bindings: copy/paste tab URLs/references, open copied URLs in another window/browser/group, URL editing | Post-release missing feature; requires explicit Copy-to-browser design, not Move | Internal yank + OSC52 URL copy + additive `create_tab`/`duplicate` capability and M14 Design C Copy-to-browser; source preserved; no cross-instance native move; resolve `p` pin/paste key conflict; title rename rejected, URL navigation optional with confirmation |
| **P2** | URL/title editing in TUI | Needs investigation / browser-API-limited | Title rename **rejected** (no standard existing-tab API; Firefox discarded-create title is not rename); URL navigation (`tabs.update({url})`) optional P3/M21 after capability/confirmation design with privileged-URL safety; never call navigation metadata edit |
| **P2** | Better native group management/move semantics beyond existing commands | Missing feature / capability investigation | **M20 Phase 3:** existing group ops surfaced/context-gated/confirmed; Flat move-to-group/new-group implemented; `tabGroups.move` probed (Chromium/Firefox work; Zen fails/mirrors per BUG-056) and **not exposed** without an approved additive capability. Whole-group move stays M21 Phase 2 candidate with Zen ambiguity blocking |
| **P2** | Resource monitor expansion beyond Linux/process tree if justified; machine resource-consumption benchmarks | Post-release investigation / measurement | Longer-term platform work; never fabricate per-tab CPU/RSS; keep sampling view-scoped; add reproducible machine resource-consumption benchmarks after release infrastructure |
| **P2** | Performance verification and optimization: startup/initial snapshot improvements, re-run existing benchmarks after UI/feature/config changes, reproducible benchmark directory/runner and machine resource-consumption benchmarks | Performance measurement / optimization (no confirmed regression) | Keep existing benchmarks and measure before optimizing; reproducible benchmark directory/runner is post-release infrastructure, no invented thresholds |
| **P3** | Programmable keymaps/themes/colors/config file/default view/filter/tree expansion/compact/detailed/detail pane/resource settings, better keymap/help interface | Post-release daily-use polish; multi-phase configuration | M21 Phase 1 minimal JSON v1 config with strict validation/precedence and theme/ASCII/metrics/collapse/view defaults; Phase 2 per-view sorts/mouse opt-in decision; Phase 3 action-registry keymaps/improved generated Help; avoid oversized framework |
| **P3** | Optional mouse interaction layer | Optional UX enhancement | M19 Phase 7 disabled production capture for keyboard-first/native text selection; broad mouse/selector clicks deferred, only revisit with explicit priority and tradeoff analysis |
| **P3** | Linux compositor/window-manager launcher and workspace switching adapter (BUG-008) | Platform integration; deferred | M22+ after M20/M21; compositor adapters behind capability interface, no Hyprland coupling in core |
| **P3** | macOS, Windows and additional Linux desktop support: host installation, launchers, collectors and platform verification | Post-release deferred platform work | Requires actual platform/toolchain testing; do not claim support before verified; Linux x86-64 remains first release scope |
| **P3** | Optional polished native centered-window desktop UI / Raycast-like launcher frontend | Post-release separate presentation frontend | Requires UI-independent Blood controller/view-model boundary; Blood owns state/protocol/operations; not a first-release prerequisite or core rewrite |
| **Deferred** | Zen workspace/folders/logical mirror identity (BUG-056/BUG-065) | Blocked by upstream public WebExtension API | Track upstream Zen; no internal `gZenWorkspaces`/DOM dependency; revisit only with supported API and real tests; workspace remains unsupported (report §3.9.7/§5) |
| **Deferred** | Cross-instance native move (BUG-057) | By-design limitation; not a defect | Preserve explicit skip; only separate explicit Copy-to-browser feature can be considered (M21 candidate) |

### 4.3 Maintainer decisions required

These decisions gate scope or release and must not be invented by an agent:

| Decision | Needed for | Current default / guardrail |
| --- | --- | --- |
| Legal copyright holder for MIT `LICENSE` / third-party notice confirmation | Release gate (M18) | Resolved: `LICENSE` Copyright (c) 2026 Hamzah Shahbaz Khan; `THIRD_PARTY_NOTICES.md` added from pinned evidence; final link-map/notcurses NOTICE limitation documented for release review |
| First release version, distribution format/target and whether/when to tag or publish | Release gate (M18) | No tags/artifacts; no publishing without explicit request |
| Firefox/Zen signed-XPI packaging path and Chromium extension distribution format | Release/install gate (M18) | Document signed-XPI requirement honestly; do not claim permanent unsigned Firefox install |
| Default collapse policy, Backspace-empty/Esc behavior, mouse priority | M20 Phase 2 implemented and M21 persistence | **Phase 1 implemented:** explicit Escape priority, Backspace-empty exit, `Tab` search result `ACTIONS` mode, Domain Tree marks/visual parity; mouse remains disabled. **Phase 2 implemented and verified:** indentation-only hierarchy; Domain Tree domains and Native browser/window/group branches start collapsed; filter auto-reveals without overwriting session expansion; H/L all controls; no persistence/config yet (M21) |
| Hierarchy direction: indentation-only vs connectors, window/group styling, browser boundary labels | M20 Phase 2 implemented | **Phase 2 decision implemented:** indentation-only hierarchy (no connector lines), clear parent/leaf styling, browser badges at boundary rows only, no repeated per-tab `[chrN]` prefixes; Help/README/Tree/Native docs/tests updated |
| Wake behavior: background restore vs activation fallback | M20 Phase 3 implemented / M21 preference | **M20 Phase 3 verified and implemented:** `tabs.reload` wakes discarded tabs in background without activation/focus on Chromium/Firefox/Zen; wake now uses non-activating reload, while Enter remains activation. Optional M21 `wake_activate`/preference remains unimplemented |
| Priority/approval for Copy-to-browser, mute/media, close-window, URL navigate, group-move, containers | M20/M21 scope | Keep BUG-057 move semantics, capability-gated additive protocol; title rename and media play/pause rejected; Zen workspaces deferred/upstream-blocked. M20 Phase 3 probed group move but did not expose it (Zen fails/mirrors); additive capability requires separate M21 approval |
| Configuration/persistence format, defaults and migration policy | M21 Phase 1/2 | Existing env/CLI behavior compatible; no mandatory config; proposed JSON v1 schema, strict validation/fallback, startup-only loading; keymaps Phase 3 |
| Benchmark directory/runner ownership, metadata schema and CI scope | M21 infrastructure | No `benchmarks/` directory created; keep existing scripts; document reproducibility protocol first, no invented thresholds |
| Whether/when to pursue Linux compositor, macOS/Windows or desktop-frontend work | M22+ longer-term direction | No support claim; separate UI-independent controller/frontend work after M20/M21 |

## 5. M18 — Release Readiness and Production Hardening

**Status: M18 ENGINEERING VERIFICATION COMPLETE; PROJECT LICENSE AND
THIRD-PARTY NOTICES FINALIZED; M18 OVERALL INCOMPLETE — RELEASE STILL BLOCKED /
NOT RELEASE-READY.** Clean-checkout build/test/lint/CI and packaging
reproducibility, real-browser installation verification, and notice-provenance
audit are complete for the available Linux environment; `LICENSE` is finalized
standard MIT with maintainer-authorized copyright holder Hamzah Shahbaz Khan
and `THIRD_PARTY_NOTICES.md` is added from pinned evidence. Signed-distribution,
release-artifact/tag/publication approval, and final stripped-link-map/notcurses
NOTICE limitations remain. This is not a release-readiness claim. See
`docs/M18_RELEASE_READINESS_AUDIT.md` for the current audit, exact checks,
hashes, sign-off matrix, and remaining blockers.

Implemented M18 progress so far:

- Linux Chromium/Firefox/Zen host installers hardened with shared safe
  manifest helpers, JSON-escaped atomic mode-`0644` writes, refusal of
  symlinks/directories/unrecognized files, idempotent install/upgrade,
  `--help`, `--host`, `--check`/`--status`, and ownership-verified `--uninstall`
  that preserves unrelated files/profiles/binaries (BUG-080 fixed). Manifest
  validation now parses JSON and rejects malformed/truncated manifests
  (BUG-081 fixed).
- Read-only installation diagnostics (`scripts/check-installation.sh`),
  deterministic unsigned extension packaging (`scripts/package-extensions.sh`),
  and deterministic local release-bundle packaging with `SHA256SUMS`
  (`scripts/package-release.sh`, which refuses while the `LICENSE` placeholder
  remains or while required `THIRD_PARTY_NOTICES.md` is missing/empty) added.
- Real-browser temporary-profile verification
  (`tests/integration/release_real_browser_smoke.py`) passed independently on
  Chromium 159.0.8154.112, Firefox 162.0.2, and Zen 1.28b: installer-generated
  manifest, actual browser native-host discovery, actual BloodyTabs TUI
  receiving a real snapshot, idempotent reinstall, host-path upgrade, safe
  uninstall, missing-executable recovery, and ambiguous-manifest refusal.
  Firefox/Zen used temporary developer extension loading with signature
  enforcement unchanged.
- Clean checkout at `b1cabbd` (Phase 3) verified the complete tracked project
  with the pinned Blood `0.0.23` toolchain: `blood pkg lock` (6 locked
  dependencies, 0 C sources/libs), `blood check`, full `blood test` (415
  passed; uncached 415 executed), `blood lint` (0 findings), both builds,
  protocol compatibility, native host pipe, mock TUI PTY, CI release benchmark
  smoke, 14 additional documented CI-safe integration suites, interactive
  performance baseline, deterministic extension packaging, placeholder refusal,
  fixture-only release-bundle/checksum reproducibility, and
  `check-installation.sh` isolated install/check/uninstall. See
  `docs/M18_RELEASE_READINESS_AUDIT.md` §18 for exact commands/counts.
- Notice-provenance audit (Phase 3) inspected actual clean-built TUI/host
  binaries and disposable `--symbols` builds plus cached locked package source:
  TUI evidence supports Unicode License V3, notcurses Apache-2.0, Ghostty MIT,
  and upstream Blood MIT notices; host evidence supports Blood MIT only; no
  evidence for toolchain TLS/compression/image/diff/Wayland/test modules in
  these binaries.
- Licensing/notices finalization: `LICENSE` placeholder replaced with
  maintainer-authorized `Copyright (c) 2026 Hamzah Shahbaz Khan` preserving
  standard MIT text; root `THIRD_PARTY_NOTICES.md` added with complete pinned
  Blood MIT, Unicode License V3, notcurses Apache-2.0 and Ghostty MIT texts and
  explicit application scope/limitations. Packaging safety gates for
  placeholder/missing/empty notices retained; extension ZIP contents/hashes
  unchanged; focused packaging/license tests updated and passing. No actual
  release artifact/tag/publish created.
- Isolated installer/package/release-bundle/documentation tests
  (`tests/integration/release_tooling_smoke.py`) and CI shell/JS/manifest/link
  checks added; `docs/TROUBLESHOOTING.md` added; README/SECURITY/CHANGELOG/
  browser/versioning/licensing/platform/testing docs reconciled.
- No Blood runtime, protocol v1, adapter behavior, or existing test behavior
  changed.

Still unresolved / not yet complete:

- Final-artifact notice-scope limitation: stripped binaries and absence of a
  final release-optimized link/symbol map prevent exhaustive attribution; the
  pinned notcurses notice/source records no upstream revision or separate
  NOTICE file. `THIRD_PARTY_NOTICES.md` is conservative/evidence-based; revisit
  if a final release build links additional components or upstream notcurses
  NOTICE confirmation is required.
- Clean-checkout engineering matrix is complete and passing (§18 of M18 audit);
  actual release distribution/sign-off remains blocked by Firefox/Zen
  signed-XPI distribution path and explicit maintainer version/tag/publication
  approval. No actual release artifact/tag has been created.
- macOS/Windows support is still absent/unverified; Zen remains experimental
  under BUG-056/BUG-065; BUG-057 cross-instance move limitation is preserved.

Original M18 proposal (kept for scope/reference):

- **Objective:** Make a fresh external user able to install, configure, operate,
  upgrade/uninstall where supported, and troubleshoot BloodyTabs from release
  artifacts, without developer-only knowledge or hidden steps.
- **Scope:**
  - Resolve release gates: confirm MIT copyright holder (requires maintainer
    decision; preserve exact placeholder until then), decide first release
    version, audit license/third-party notice needs for the exact redistributed
    artifact type (`docs/LICENSING.md`), and keep no publishing/uploading without
    explicit request.
  - Make build/release reproducible on the verified Linux x86-64 target:
    documented clean-checkout build, version consistency across package,
    adapters, protocol and toolchain, release artifact layout and checksums.
  - Install/uninstall/upgrade path: validate native-host registration scripts
    for Chromium/Firefox/Zen, extension packaging/installation (Chromium unpacked
    or packaged artifact; Firefox/Zen signed-XPI limitation), manifest paths,
    permissions, stale-extension reload/upgrade instructions, socket path/mode
    and cleanup, and a fresh-profile end-to-end run for each verified browser.
  - First-run/troubleshooting: offline/disconnected/unsupported states, missing
    host manifest, missing permission (`tabGroups`), stale extension, bridge
    socket errors, browser not supported/launch failures, clear error/help
    diagnostics and troubleshooting docs. No silent capability drops.
  - Documentation release audit: update `CHANGELOG.md` with M14–M17 and release
    notes, correct stale `SECURITY.md` extension/browser permission statements,
    align `README.md` supported matrix/installation/limitations/current status,
    and ensure roadmap/BUGS/known-limitation references are accurate.
  - CI/release checks: CI-safe Blood/transport/mock/version checks plus
    documented manual/CI-if-available real-browser release smoke matrix; no claim
    that ordinary smoke tests equal fresh installation verification.
  - Supported platform statement: Linux x86-64 with verified Chromium/Firefox/Zen
    versions; macOS/Windows clearly unsupported/unverified until implemented.
- **Out of scope:** new TUI features/visual redesign, action history, mute/media
  controls, cross-browser copy/recreation, configuration framework, new platform
  adapters, protocol v1 changes without a release defect, publishing artifacts or
  tags.
- **Dependencies:** M13–M17 baseline; maintainer decisions on copyright holder,
  release version/tag and distribution target; actual Linux test environment with
  Chromium/Firefox/Zen; licensing/notice audit.
- **Acceptance criteria:**
  - `LICENSE` placeholder resolved or release explicitly blocked (never invented).
  - Clean checkout can build/test/lint; version check passes; release artifacts
    are reproducible and checksummed; release notes/changelog/known limitations
    complete.
  - Fresh temporary-profile install/uninstall/upgrade verification passes on
    Linux x86-64 for documented Chromium/Firefox/Zen paths; Firefox signed-XPI
    constraint documented honestly; no unverified platform claim.
  - Troubleshooting guide covers offline, missing manifest, permission, socket,
    stale extension, unsupported browser and clean uninstall/socket cleanup.
  - Full release test matrix passes (Blood/tests/lint/builds, CI-safe transport
    and mock PTY, real browser verification where available, performance baseline
    comparison), with any unavailable hardware/browser checks reported honestly.
  - No open P0 confirmed defect or undocumented release-blocking limitation.
- **Required tests:** version/consistency + license/notice checks; install script
  path/permission tests; fresh-profile Chromium/Firefox/Zen connection,
  snapshot, operation, reconnect, shutdown and uninstall checks; `blood check`,
  `blood test`, `blood lint`, both builds; CI-safe integration suite; manual or
  environment-provided real-browser matrix; docs/link validation.
- **Risks:** legal placeholder impossible to auto-resolve; Firefox permanent XPI
  signing external dependency; host manifest path/permission differences;
  release scope creep into M19–M21; overstating CI real-browser coverage.
- **Known limitations:** macOS/Windows not supported; Zen remains experimental
  with BUG-056/BUG-065; per-tab resource metrics unavailable; Firefox permanent
  unsigned installation unsupported; no release artifacts/tags yet.
- **Blocks first release:** **Yes.**

## 6. M19 — TUI Usability and Visual Consistency

**Status: COMPLETE — PHASE 1 INVESTIGATION COMPLETE; PHASES 2–7 IMPLEMENTED
AND VERIFIED (BUG-082 SHORT-TERMINAL MODAL SAFETY; HELP/FOOTER/KEY CONSISTENCY
AND SEARCH GUIDANCE/COPY; RESPONSIVE LAYOUT/FOOTER/STATUS AND SELECTION
VISIBILITY; MULTI-BROWSER IDENTITY/FILTER/ROSTER/WINDOW/NAVIGATION CLARITY;
DOMAIN TREE/NATIVE GROUPS HIERARCHY CLARITY WITH PI-07 EVALUATION; PHASE 7
ACCESSIBILITY SHAPES/LEGENDS/WIDTH/NO_COLOR/MOUSE-CAPTURE FIXES WITH
THEME/ASCII/MOUSE/SORT EVALUATIONS RECORDED). M19-F11 is addressed for its
defined accessibility scope; PI-05/PI-06/PI-10 evaluated in Phase 7, PI-07
default-collapse was later resolved in M20 Phase 2 (persistence remains M21), and other
PI follow-ups remain documented separately. M19 is complete for its planned
scope and not release-blocking once M18 criteria pass; M18 remains
independent/incomplete.**
Phases 1–7 are recorded in
[`docs/M19_TUI_USABILITY_INVESTIGATION.md`](docs/M19_TUI_USABILITY_INVESTIGATION.md).
Phase 1 audited the actual Blood TUI architecture, all modes/overlays,
keybinding consistency, visual/responsive behavior, discoverability,
accessibility, performance constraints, and existing mock PTY/unit coverage.
No production UI, protocol, adapter, keybinding, script or test code was changed
in Phase 1.

Phase 1 confirmed one functional defect: **BUG-082** (short-terminal modal
shortcuts could confirm an invisible move/AddPicker target or trap help input;
see `BUGS.md` and M19-F01 in the report). **Phase 2 fixed and verified
BUG-082** (`BUGS.md` status now fixed — M19 Phase 2): shared terminal-row/
picker visibility helpers, compact visible target rows in short MovePicker/
AddPicker layouts, rejected invisible confirmation/navigation with explicit
errors, always-visible compact Help close legend/input isolation, and clipped
close-confirm/Native-Group-form rejection with hidden-input gating. **Phase 3
also fixed M19-F02/F03/F04/F10**: central `ui/key_reference.blood` help/footer/
search metadata; scrollable mode-specific Help with an always-visible internal
scroll/close legend and compact fallback; Resource-specific help/footer with
`b`; Domain Tree `T`; Native active-selection/sort/filter hints; corrected
Search `Enter open` copy/README wording; shared concise search field/syntax
hints across Flat/Tree/Native empty states and Help; 5 new unit tests plus
`tui_help_search_consistency_pty_smoke.py`. **Phase 4 fixed M19-F05/F06/F08:**
`ui/responsive.blood` width tiers and whole-hint `FooterCursor` packing (no
clipped fragments; mode-appropriate compact fallback); shared
`list_layout`/`resource_layout` height tiers with status/pending/error retained
at every positive height; priority header/summary adaptation, active
multi-browser filter indicator in the header under 110 cols, compact Resource
title/metrics/process rows, deliberate Tiny column hiding and documented 20×5
minimum target; cached `●N`/`◉N` Tree/Native descendant mark counts (collapsed
and hidden), `SEL N (H hidden)` summary/header/filtered-empty cues, and
browser-filter cursor-return memory with stable composite identity; 8 unit
tests in `responsive_layout_selection_tests.blood` plus
`tui_responsive_layout_selection_pty_smoke.py`. **Phase 5 fixed M19-F07/PI-09:**
cached browser identity/filter/roster/row/window labels (no per-frame browser/
window formatting), persistent full/compact/tiny filter/all indicator with
hidden other-browser tab counts at every supported width (including Resource
and short heights), `b filter` in Flat/filtered/Visual/Tree footers alongside
existing Native `n/b` and Resource `b`, non-clipping full/compact/badge browser
roster with shortened multi-browser idle hints, browser-qualified
`WINDOW <badge>:<short>` headers/Native hierarchy/move targets/source/skip
status (single-browser labels unchanged), plus 5 deterministic unit tests and
the dedicated `tui_multi_browser_identity_pty_smoke.py` bridge PTY fixture.
**Phase 6 fixed M19-F09 hierarchy clarity gaps and evaluated PI-07:** cached
primitive connector branch bits on Domain Tree/Native Group nodes, static
`hierarchy_prefix` helpers (`├`/`└`/`│` connectors with real depth indentation
wide/compact), ASCII `-`/`+` fold controls distinct from the `▸` cursor,
bold/raised parent headers vs leaf rows, Domain Tree leaf connectors, stable
right-side descendant mark/visual counts (no label shift when marking),
omitted redundant `0 groups ·` browser/window metadata, and lower group-count
(≥56) / tab-status (≥60) thresholds; Native/Flat/Resource and all primary keys
unchanged. Default-collapse evaluation compared preserve-expanded,
default-collapse, adaptive and user-preference options; no clearly superior
default was established, so the expanded default is retained with no config/
persistence (PI-07 remains maintainer-decision-gated for M21). Added 4
deterministic unit tests in `hierarchy_clarity_tests.blood` and
`tui_hierarchy_clarity_pty_smoke.py`. At Phase 6 completion the remaining
open items were M19-F11/Phase 7 (accessibility/theme/legend/mouse gaps) and
separate PI follow-ups; Phase 7 subsequently completed the accessibility/
compatibility scope below. PI-01..PI-11 remain separate follow-ups unless
individually resolved/evaluated; they are not inflated into bug entries or
marked complete by unrelated work.

### M19 PI-01–PI-11 reconciliation (M20 investigation)

M20 re-read the M19 report against the current source/tests and preserved all
follow-ups rather than silently closing them. See
`docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md` §1.1/§4 and the M19 report §11:

| ID | Reconciled status | Disposition / next owner |
| --- | --- | --- |
| PI-01 | **OPEN** — source-confirmed Flat filtered-empty empty-query state can show `Esc clear search` while Flat Esc quits when no effective marks/query exist | Not changed in Phase 1–3; deterministic unit/PTY reproduction and copy/behavior fix remain follow-up work |
| PI-02 | **OPEN** — Domain Tree empty state does not distinguish disconnected browser from connected empty browser | Not changed in Phase 1–3; honest empty-state copy + test remain follow-up work |
| PI-03 | **OPEN** — single-line status truncation and generic adapter error context lack browser identity at narrow widths | Not changed in Phase 1–3; status copy/identity test + compact layout preservation remain follow-up work |
| PI-04 | **RESOLVED (M20 Phase 3)** — Native Groups footer advertises create/add on browser/window nodes where cross-window validation may reject | Native footer now gates `c`/`a`/`d` on actionable tab or explicit mark/visual context (and grouped tab for `d`); browser/window/group rows no longer advertise group actions. Deterministic unit/PTY coverage added |
| PI-05 | **ADDRESSED (Phase 7 scoped)** — cell-width budgeting/CJK/emoji/combining coverage implemented; non-UTF-8 locale matrix and full ASCII label mode remain deferred | M21 terminal/config scope; do not claim complete ASCII mode |
| PI-06 | **EVALUATED (Phase 7)** — production mouse capture disabled (`RunConfig { mouse: false }`); broad optional mouse layer deferred | No priority assumed; revisit only with explicit maintainer decision |
| PI-07 | **RESOLVED (M20 Phase 2)** — indentation-only hierarchy; Domain Tree domains and Native browser/window/group branches default collapsed; manual `h/l/Enter` + `H/L` all controls; filter auto-reveals without overwriting manual expansion and clear restores it | Closed by Phase 2 implementation/tests; persistence/config of explicit collapse defaults remains M21 |
| PI-08 | **RESOLVED (M20 Phase 1)** — Backspace-empty exits Search/restores cursor; deterministic Escape priority implemented and tested across Flat/Tree/Native/modal/search/action mode; search result action mode does not edit query or auto-activate; Help/docs/PTY updated | Closed by M20 Phase 1 implementation and tests (report §9) |
| PI-09 | **COMPLETE (Phase 5)** — dedicated deterministic multi-browser bridge PTY suite implemented | Closed with reported verification |
| PI-10 | **EVALUATED (Phase 7) / DEFERRED** — shared view-only sort retained; per-view Domain/Native aggregate sorts are new product semantics | M21 Phase 2 per-view sorts with cached aggregate keys/defaults; preserve physical browser order |
| PI-11 | **OPEN** — Resource narrow layout/long localization copy remains unverified/clipping | Not claimed fixed in Phase 1–3; compact/long-copy verification remains follow-up work |

### Phase 1 — Investigation (COMPLETE)

- Audited `main.blood`, `ui/app.blood`, `ui/input.blood`,
  `ui/domain_tree_view.blood`, `ui/native_groups_view.blood`,
  `ui/resource_view.blood`, relevant core state/view/operation helpers, unit
  tests, TUI PTY suites and related docs.
- Ran controlled mock PTY probes at 140×30, 100×24, 80×24, 60×24, 44×8/12,
  40×24/12, 30×8/6, 24×5, 20×4, 80×5/4/6, 90×6 and live 100×24→60×15→100×24
  resize, plus existing mock PTY suites; detailed evidence and exact file/line
  references are in the report.
- Recorded BUG-082 as open at Phase 1 (`BUGS.md`; now fixed in Phase 2);
  documented all other findings as M19-F02..F11 and unverified follow-ups
  PI-01..PI-11 without overstating them as defects.
- Preserved all historical milestones, M1–M17 records, M18 blockers/status and
  pre-existing untracked user files. At Phase 1 completion M19 was not complete;
  Phases 2–7 subsequently completed (see §6 status above and report §10.6).

### M19 implementation phases (Phases 2–7 COMPLETE)

These phases are independently deliverable and preserve existing architecture,
keybindings, view separation and performance guarantees unless a later explicit
maintainer decision changes behavior:

1. **Phase 2 — Short-terminal modal safety (P1, BUG-082) — COMPLETE:** shared
   `effective_terminal_rows` / `picker_scroll_start` / `picker_index_visible`
   helpers; compact MovePicker/AddPicker layouts keep the selected target row
   visible and scroll with selection; navigation rejects zero-row viewports and
   confirmation rejects invisible selected targets without retargeting or
   dispatch; Help always renders while active with a compact visible
   `Esc / ? close` legend at tiny heights while preserving `?`/Esc/`q` exits and
   input isolation; clipped close confirmation and Native Group forms render a
   visible too-short fallback, reject clipped confirmation and consume hidden
   input while Esc/Ctrl-C stay reachable. No new mutable viewport state, no
   protocol/adapter/keybinding changes, no optimistic dispatch. Added 9
   deterministic unit tests (`move_picker_tests.blood`,
   `native_groups_view_tests.blood`, `app_tests.blood`) and
   `tests/integration/tui_short_terminal_modal_pty_smoke.py` (100×24/80×5/
   80×2/80×4/90×6 live-resize scenarios). Verified `blood check`, `blood lint`
   (0 findings), `blood test --skip-tag bench` 392 passed, full `blood test`
   424 passed, all 7 existing mock/bridge PTY suites + new PTY suite, and
   performance baseline/move-picker benchmarks within prior ranges. BUG-082
   fixed in `BUGS.md`; at Phase 2 completion M19 was still in progress
   (subsequently completed in Phases 3–7).
2. **Phase 3 — Help/footer/key consistency (P2) — COMPLETE:** added
   `ui/key_reference.blood` central `HelpEntry`/`KeyHint`/`HelpLayout` tables
   for Flat, Domain Tree, Native Groups and Resource Monitor; added transient
   `help_scroll` state with `j/k`/Up/Down/PageUp/PageDown/Home/End/`G` scrolling,
   resize clamping and reset; Help now renders fixed title/divider, viewport
   slice and always-visible internal `j/k scroll · PgUp/PgDn page · ?/Esc close
   · q quit` legend with Phase 2 compact fallback; Resource help/footer include
   `b filter` and no inactive Flat keys; Domain Tree help includes `T`; Native
   footer exposes `v visual`, `x p s m w act`, `n/b sort/filter` while keeping
   capability-gated dynamic hints; Search Enter copy is `open` in UI/README and
   Help explains activation; width-aware search field/syntax hints are shared
   across Flat/Tree/Native empty states and Help. Added 5 deterministic tests
   in `tests/unit/help_content_tests.blood` and
   `tests/integration/tui_help_search_consistency_pty_smoke.py`
   (100×24/150×30/60×20/44×12/80×4/20×5). Verified `blood check`, `blood lint`
   (0 findings), `blood build`, fast `blood test --skip-tag bench` 397 passed,
   full `blood test` 429 passed, all 9 mock/bridge PTY suites, and 5-run
   performance baseline post ranges overlapping pre-Phase-3 ranges (median avg
   ~2.20 ms; no consistent regression). At Phase 3 completion M19 was still in
   progress (subsequently completed in Phases 4–7).
3. **Phase 4 — Responsive layout and selection visibility (P2) — COMPLETE:**
   added `ui/responsive.blood` with `WidthTier` (`Wide` ≥100, `Standard` 60–99,
   `Compact` 40–59, `Tiny` <40), cell-width helper, whole-hint `FooterCursor`
   packing/fallbacks, tiered link/browser-filter/selection labels and `●N`/`◉N`
   marker text/cell widths. Added shared `HeightTier`/`list_layout`/
   `resource_layout` (`Full` ≥11, `Compact` 6–10, `Minimal` 3–5, `TooSmall`
   0–2) used by both draw and page navigation; status/pending/error feedback is
   preserved at every height ≥1 (pending count from width 44), summary state
   folds into the header below 11 rows, and Resource keeps title/status before
   footer at short heights. Footer `KeyHint` arrays are ordered by individual
   priority and drawn only as whole key+label hints (no mid-label ellipses),
   with mode-specific compact fallbacks (`? help`, `Esc cancel`, etc.);
   capability-gated Native hints remain gated and only appear when higher
   priorities fit. Header/summary adopt width-tier priority fields (TABS, SEL
   with hidden count, LINK connected/disconnected/online/offline/on/off, SORT,
   active/multi BROWSER, windows, SOURCE; tagline reserved at ≥140); Search
   syntax hints gain 40–47/28–39/tiny tiers; filtered bar reflects hidden
   cursor restore; flat columns hide Idx below 28 and Status below 36 cols;
   window ACTIVE text hides below 24 cols. Selection visibility adds cached
   domain-group and Native browser/window/group `marked_tabs`/`visual_tabs`
   counts refreshed from authoritative selections (not per-row scan/frame),
   fixed marker cells for collapsed/hidden descendants, `SEL N (H hidden)`
   summary/header/empty-state cues, hidden-selection retained copy, and
   text-query + browser-filter shared `filter_return_id`/`return_key` cursor
   memory with unchanged explicit-commit/lifecycle semantics. Resource view
   gets compact title (`RESOURCE MONITOR`/`RESOURCE`/`RES`), `CPU/MEM`, `PROC`,
   status header, shorter notes/empty text and compact process rows at <60 cols.
   Added 8 deterministic unit tests in
   `tests/unit/responsive_layout_selection_tests.blood` and
   `tests/integration/tui_responsive_layout_selection_pty_smoke.py`
   (150×30/100×24/80×24/60×20/44×12/20×24/20×5 + short 80×7/5/4/3 live resize
   across Flat/Tree/Native/Resource/Search/Visual). Verified `blood check`,
   `blood lint` (0 findings), `blood build`, fast `blood test --skip-tag bench`
   405 passed (342 executed +63 cached), full `blood test` 437 passed (374
   executed +63 cached), all 10 mock/bridge PTY suites, and
   `release_tooling_smoke.py`. Performance baseline pre/post input-to-render
   ranges overlapped/improved (pre 2.04–2.18 ms avg, post 2.01–2.16 ms; idle CPU
   0.00%; RSS ~5.0 MB; startup 12.3–19.9 ms under host load avg ~1.6–2.0 vs
   11.3–12.8 ms pre). Release 5k/10k render/navigation/search/selection
   benchmarks were rerun with interleaved baseline/current runs on the loaded
   host showing overlapping/noisy ranges and no consistent path-specific
   regression after skipping selection flags/marker widgets during
   no-selection rendering. F09/F11, PI follow-ups and Phases 6–7 remain open
   (F07/Phase 5 was subsequently completed in item 4 below); M19 overall
   remains incomplete. See §10.3.
4. **Phase 5 — Multi-browser identity/filter (P2) — COMPLETE:** added cached
   `BrowserInstance` badge/identity/safe-name/tab-count presentation and cached
   filter/roster/count labels refreshed on browser metadata/filter/lifecycle
   changes; persistent tiered filter/all indicator (`BROWSER <name> (on/off) ·
   <N> hidden` → `B:<badge> <N> hidden` → `B:<badge>[!][+<N>]`, all variants)
   at all supported widths, short heights and Resource view; hidden
   other-browser tab counts; non-clipping full/compact/tiny badge roster with
   status `●`/`○` and `(filter)`/`▸` active marker, shortened multi-browser
   idle-search hints, fixed-width roster rendering; `b filter` added to Flat,
   filtered, Visual and Domain Tree clear/filtered footers (Native `n/b`
   and Resource `b` already present; Help covered); cached row/group labels and
   `WINDOW <badge>:<short>` qualification for window headers, Native Windows,
   move-picker source/targets and same-window skip status; single-browser
   legacy labels preserved exactly and filter cycling/order/IDs/selection/
   physical ordering unchanged. Added 5 unit tests in
   `tests/unit/multi_browser_identity_tests.blood` (identity/collisions/
   families/sanitization/lifecycle, single-browser preservation, filter/hidden
   counts/responsive widths+heights, long-name roster variants/markers/omission,
   Tree/Native/move/skip qualification, marks/selection/visual/footers/Resource/
   overlay persistence), updated responsive/help assertions, and added
   `tests/integration/tui_multi_browser_identity_pty_smoke.py` (deterministic
   bridge PTY with colliding raw tab/window IDs across 150×30/110×24/100×24/
   80×24/60×20/44×12/20×5 + 80×7, marks/filter/selection restore, roster
   fallbacks, Tree/Native/Resource/move picker, disconnect/offline/retire/
   reconnect). Verified `blood check`, `blood lint` (0 findings), `blood build`,
   fast `blood test --skip-tag bench` 411 passed (348 executed +63 cached),
   full `blood test` 443 passed (380 executed +63 cached), all existing
   mock/bridge PTY suites plus new PTY suite, `release_tooling_smoke.py`,
   `git diff --check`, and rerun release performance benchmarks within noisy
   shared-host ranges (no per-frame browser/window formatting; cached labels
   refreshed only on metadata/filter/count changes). At Phase 5 completion
   F09/F11 and Phases 6–7 were still open (subsequently completed); see report
   §10.4.
5. **Phase 6 — Domain Tree/Native Groups hierarchy polish (P2) — COMPLETE
   (F09; PI-07 evaluated):** added cached `branch` bits to Domain Tree/Native
   nodes (computed during rebuild/expand, no per-frame scans), static
   `hierarchy_prefix()` connectors (`├`/`└`/`│`, 2-cell wide/1-cell compact)
   and `hierarchy_fold_glyph()` ASCII `-`/`+` markers distinct from `▸`
   cursor; parent Browser/Window/Group and Tree group rows use bold labels with
   subtle raised background when unselected, real per-depth Native indentation
   (Window/Group no longer share a column), Domain Tree leaf connectors aligned
   under group fold, and right-side fixed marker cells so marks/visual counts
   do not shift labels. Native browser/window counts omit redundant `0 groups`
   when no groups exist; group counts show from 56 columns and tab status from
   60 columns (matching Domain Tree). Evaluation of four default-collapse
   options retained the existing fully-expanded default (no config/persistence;
   PI-07 remains maintainer-decision-gated). Added 4 deterministic tests in
   `tests/unit/hierarchy_clarity_tests.blood` (prefix matrix, connectors,
   empty/single-child groups, marks/visual/collapse/filter/duplicate identity,
   all target sizes/modes) and `tests/integration/tui_hierarchy_clarity_pty_smoke.py`
   (two-browser long/colliding IDs at 150×30/100×24/80×24/60×20/44×12/20×24/
   20×5/80×7/80×5/80×4/80×3 across Tree/Native/Flat/Resource). Verified
   `blood check`, `blood lint` (0 findings), `blood build`, fast
   `blood test --skip-tag bench` 415 passed, full `blood test` 447 passed,
   existing + new PTY suites, `release_tooling_smoke.py`, `git diff --check`,
   and interleaved baseline/current performance benchmarks: render/navigation
   overlapped shared-host ranges; Native fold microbenchmark measured ~28 µs
   vs ~19.5 µs baseline for 5000 tabs/500 groups (tiny absolute branch-bit
   arithmetic cost, documented in report §10.5). At Phase 6 completion
   M19-F11/Phase 7 remained open; Phase 7 subsequently completed below. See
   §10.5.
6. **Phase 7 — Accessibility/terminal compatibility/mouse/sort evaluation
   (P3) — COMPLETE:** distinct `●`/`◉` leaf shapes (visual precedence if both),
   Flat/Tree/Native Help mark/visual/cursor/pin/fold legends and wide Native
   `G/U/?` header legend, Unicode cell-width budgeting (`text_cells()` uses
   terminal cell widths + ASCII fast path; Resource cell padding), Help/Tree/
   Native message updates, unused production mouse capture disabled
   (`mouse: false`) while keyboard-first/native selection stays complete,
   `NO_COLOR`/monochrome shape verification, CJK/emoji/combining unit + bridge
   PTY coverage, and documented terminal/font/20×5 assumptions. Deferred to
   explicit M21/M20/maintainer decisions with no M19 config/persistence/new
   mouse layer: selectable light/high-contrast theme + full ASCII labels,
   optional broad mouse interaction, and per-view context-aware sorts. Added
   `tests/unit/accessibility_consistency_tests.blood` (3 tests) and
   `tests/integration/tui_accessibility_consistency_pty_smoke.py` (3 PTY
   scenarios); verified `blood check`/`lint`/`build`, fast 418/full 450 tests,
   all 13 deterministic TUI PTY suites, release tooling/checks, and Phase 6
   baseline benchmark comparisons within shared-host variance. **M19 OVERALL
   COMPLETE**; M18 release blockers unchanged. See report §10.6.

### Original M19 scope/reference (preserved)

- **Objective:** Make the terminal UI clearer, more consistent and more
  discoverable for daily keyboard use while preserving all existing behavior,
  performance and view separation.
- **Scope:**
  - Domain Tree/Native Groups presentation: clear indentation/hierarchy,
    btop-like visual affordances where terminal/theme support allows, distinct
    group headers, useful counts/state summaries; evaluate continuous connector
    lines without breaking width/layout lint. Support an explicit default
    collapse policy after maintainer/user decision; preserve independent TUI
    folds and filtered-hidden semantics. Keep Domain Tree, native groups,
    windows/instances and Zen workspaces distinct.
  - Browser/window/instance presentation: compact identity labels, multi-profile
    clarity, browser-filter discoverability, browser-qualified window labels
    where needed, consistent New Window picker; never mutate physical browser
    order to satisfy a view sort.
  - Search/keyboard behavior: settle Backspace-empty and Esc cascade policy,
    search bar/footer placement (shortcut footer replacement while searching),
    browser information during search, keymap/help discoverability and
    mode-specific keybinding documentation; preserve existing bindings unless an
    explicit user decision changes them. Evaluate optional non-mandatory mouse
    support.
  - Context-aware sorting proposals: investigate/implement Domain Tree domain
    name/count/activity sorts and Native Groups group name/count/browser/activity
    sorts where they add clear value without collapsing concepts; keep flat sorts
    global and view-only. Defer persisted per-view sort defaults to M21.
  - Consistent visual selection/bulk operation affordances across views, hidden
    filtered tabs and overlays; preserve selection/retry semantics.
- **Out of scope:** new browser operations/protocol capabilities, action history,
  media/mute controls, cross-browser copy, config file/keymaps/themes persistence,
  desktop frontend, physical browser-order changes.
- **Dependencies:** M18 release baseline; user decision on default collapse,
  Backspace/Esc policy and mouse priority; existing domain/native-group render
  and tests; terminal capability/theme infrastructure (without adding a new
  dependency).
- **Acceptance criteria:** each approved visual/interaction change is documented
  and covered by deterministic unit/mock PTY and where practical real browser PTY
  tests; all existing keybindings and modes remain intact or explicitly migrated;
  layout lint passes at narrow/wide sizes; large-list/search/render benchmarks
  show no material regression; Domain Tree/native groups/window sorting semantics
  remain documented and separate.
- **Required tests:** unit render/state tests, layout-lint tests in mock PTY and
  real PTY, browser/filter/window navigation tests, visual/marks/overlay tests,
  performance baseline/render/navigation benchmarks.
- **Risks:** visual polish increasing draw allocations/width regressions;
  changing default collapse/filter behavior surprising existing users; scope
  creep into new features; conflating Domain Tree/native/window grouping.
- **Known limitations:** no persistence until M21; mouse support only if
  terminal/runtime supports it; no configurable themes/keymaps until M21.
- **Blocks first release:** No.

## 7. M20 — Tab, Group and Media Management / Core Interaction, Hierarchy and Existing Operation Consistency

**Status: M20 PHASES 1–3 COMPLETE AND VERIFIED; M21/M22+ NOT STARTED.**
Phase 1 implemented Backspace/Escape/search-result `ACTIONS` interaction and
Domain Tree mark/visual/action parity; Phase 2 implemented the calmer layout,
boundary identity, metric visibility, window-label cleanup, ASCII New Window
glyph, indentation-only hierarchy, default-collapsed Tree/Native branches,
filter auto-reveal/manual restore and H/L controls; Phase 3 verified and
implemented non-activating background wake on Chromium/Firefox/Zen, explicit
close-confirmation scope, Native footer context gating (PI-04), and Flat
same-window native-group/`+ New Group` move destinations with deterministic
unit/PTY/benchmark coverage and real-browser probe evidence. No protocol,
configuration, benchmark directory, media/copy, mouse or packaging changes
were made; adapters changed only to use verified background `tabs.reload` for
existing `set_discarded`. M18 release blockers remain unchanged. The full
evidence, 21 issue classifications, capability matrix, seven wireframes,
priority matrix, unresolved decisions and Phase 1–3 results are in
[`docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md`](docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md)
§9–§11.

### 7.1 M20 investigation-backed implementation plan

**Goal:** make everyday use predictable, consistent and calm without turning
BloodyTabs into a giant dashboard. Keep protocol v1, thin adapters, browser
ownership/composite identity, selection/retry semantics, view separation,
keyboard-first operation and performance constraints. Default normal views show
only what identifies/manages tabs; advanced metrics/actions stay in
Resource/Help/overlays/on request.

1. **M20 Phase 1 — Interaction and selection correctness contract (P1) — COMPLETE:**
   - **Implemented:** deterministic Escape priority (modal/help/overlay/active
     search editor → active visual range → independent Space marks → persistent
     query/filter → view/mode return → quit), preserving marks on visual cancel,
     modal isolation, browser filter and view/query state. Backspace edits
     non-empty query; Backspace on empty active Search exits/clears query and
     restores cursor/filter-return without closing modals or clearing
     marks/browser filter. `Tab` enters distinct search result `ACTIONS` mode
     (Enter remains activate/open + persistent filter; result action keys
     `x/p/s/m/w/u/J/K` plus Space/v and view-specific actions dispatch without
     editing query or auto-activating; Esc/Tab return to edit; modal nesting
     preserved; active/discarded guards and failure/retry/selection lifecycle
     preserved; bulk wake rejected explicitly). Domain Tree now supports `v`
     visual range over visible tab leaves, `●N`/`◉M` counts, explicit
     marks/visual effective action selection with composite `browser|tab`
     identity and group/leaf fallback, shared x/p/s/m/w/u dispatch, explicit
     filtered/collapsed/confirmation scope, partial-failure retention; Help,
     README, SEARCH/DOMAIN_TREE/NATIVE_GROUPS/TESTING docs updated.
   - **Delivered tests:** 13 deterministic tests in
     `tests/unit/m20_phase1_interaction_tests.blood` plus mock/bridge
     `tests/integration/tui_m20_phase1_interaction_pty_smoke.py`; existing
     affected unit/PTY expectations updated intentionally for new Escape order
     and Help copy. No protocol/adapter/config changes. Performance compared
     pre/post (no repeated full-scan/per-frame formatting; results in report
     §9.2). PI-08 resolved; PI-01 copy issue remains open.
2. **M20 Phase 2 — Calm layout, hierarchy and collapse design pass (P1) — COMPLETE:**
   - **Implemented:** removed the permanent idle search row; active
     Search/persistent filter occupies the bottom search/footer slot without
     overlapping status/modals and restores normal hints when cleared; normal
     footer carries a restrained right-side multi-browser roster (full/compact/
     badges fallback) while header indicators persist; removed repeated per-tab
     `[chrN]` prefixes; hid placeholder Memory/CPU columns unless visible rows
     have real per-tab bytes/permille metrics; omitted repeated window headers
     under non-manual global sorts with a `Win` ownership column at standard
     widths while Manual keeps headers; clarified browser-session-local opaque
     window IDs (`WINDOW <id> (local)` single-browser, badge-scoped multi) and
     Help/docs; changed New Window target to one-cell ASCII `+ New Window` with
     aligned move-picker layout. Hierarchy is indentation-only (no continuous
     connector lines), browser badges live at boundaries (domain/browser rows),
     and native groups/leaves have no repeated browser prefix. Domain Tree
     domains and Native browser/window/group branches start collapsed; `h/l/
     Enter` expand/collapse locally, `H/L` collapse/expand all for the session;
     filter/search auto-reveals matching paths without overwriting manual
     expansion preferences and clearing restores them; selection/marks/hidden
     counts stay stable and expansion dispatches no operations. M21 persists
     preferences. Public spec `docs/DOMAIN_TREE.md`, `docs/NATIVE_GROUPS.md`,
     Help/README/TESTING updated.
   - **Delivered tests/performance:** 7 new Phase 2 unit tests in
     `tests/unit/m20_phase2_layout_hierarchy_tests.blood` plus deterministic
     mock/bridge `tests/integration/tui_m20_phase2_layout_hierarchy_pty_smoke.py`;
     existing unit/PTY suites updated intentionally (legacy expanded baseline
     uses explicit `L` where appropriate). Benchmarks updated so collapsed
     first paint and explicit expanded baseline are reported separately;
     results in report §10.4. No adapter/protocol/config/mouse/persistence
     changes; `BUGS.md` unchanged.
3. **M20 Phase 3 — Consistent multi-tab and existing group/window operations (P1/P2) — COMPLETE:**
   - **Implemented:** background wake now uses existing
     `set_discarded {discarded:false}` (both Chromium and Gecko adapters use
     `tabs.reload` without activation/focus; mock matches); verified reliable
     on Chromium 159, Firefox 162 and Zen 1.28b with active tab/focus/window
     preservation and authoritative event confirmation. Bulk wake remains
     explicitly rejected. Close confirmation carries explicit scope for
     Native group/window/browser and Domain Tree domain nodes
     (`Close N tabs in ...?`) while explicit marks/visual selection keeps the
     generic `Close N selected tabs?` wording; cancellation/events clear scope.
     Native footer `c`/`a`/`d` hints are gated by actionable tab/selection
     context (and grouped tab for `d`), resolving PI-04. Flat move picker now
     offers same-browser/same-window native groups (`GROUP [badge] title` in
     multi-browser sessions) and `+ New Group` using existing
     `add_tabs_to_group`/`create_tab_group`, with `+ New Window` kept last;
     mixed-window/cross-browser, ambiguous, pending, already-in-group and
     metadata-invalid targets are omitted; cancellation preserves selection/
     query and partial failures preserve retryable selection. `tabGroups.move`
     was probed (Chromium/Firefox reliable; Zen errors and mirrors per
     BUG-056) and whole-group move is not exposed because no protocol expansion
     was approved; `BUGS.md` unchanged. Existing group/window batch actions,
     skipped/unsupported/failed reporting and retry selection were preserved
     and documented in an operation support matrix.
   - **Delivered tests/probes:** 9 deterministic tests in
     `tests/unit/m20_phase3_operations_tests.blood`; mock/bridge
     `tests/integration/tui_m20_phase3_operations_pty_smoke.py`; reproducible
     real-browser `tests/integration/operation_capability_probe.py`
     (Chromium/Firefox/Zen wake + group move) and real wake assertions in
     `external_discard_wake_chromium_smoke.py`/`gecko_adapter_smoke.py`;
     `tests/bench/m20_phase3_operations_bench_tests.blood` plus existing move
     picker benchmark comparison; Help/docs updated. Results in report §11.
   - **Out of scope/preserved:** no protocol/config/keymap/theme/persistence,
     media/mute/play-pause, clipboard, create/duplicate, packaging, native
     frontend, mouse, broad sorting or M22 work; browser filter semantics
     unchanged (M21 preference).
4. **M20 explicit non-goals:** no config file/keymaps/themes implementation
   (M21); no content-script media play/pause; no title rename; no
   copy/duplicate/create protocol expansion or packaging/release changes; no
   native desktop UI; no `benchmarks/` directory creation in this
   investigation (proposal only; infrastructure in M21 or separate task);
   action-history popup stays a preserved candidate for a later maintainer
   priority decision, not silently dropped.

**Next implementation task:** M20 Phases 1–3 are complete and locked. M21 and
M22+ have not started; any next step requires explicit maintainer priority
selection (candidate M21 config/keymaps/per-view sorts/copy/create after
separate capability probes) and must resolve M18 release blockers separately.
PI-01, PI-02, PI-03 and PI-11 remain open follow-ups as scoped in §6/report
§9; PI-04 was resolved in Phase 3 and PI-07 default collapse was implemented
in Phase 2 (persistence remains M21).

**M20 dependencies/risks:** Phase 1 interaction contract, Phase 2 layout/
hierarchy/default-collapse policy and Phase 3 operation/wake consistency are
locked (Escape priority, `Tab` search result mode, query/mark semantics, bottom
search slot, indentation-only, collapsed-by-default session state, filter
auto-reveal/manual restore, background non-activating wake, explicit close
scope, context-gated Native hints, same-window Flat group destinations);
existing selection/pending/retry lifecycle and responsive layout/PTY suites;
real-browser probe evidence recorded for wake and future close-window/group-
move; high test churn handled through explicit transition matrices and
snapshot/lint tests; never reopen M18 blockers or silently overwrite M19
Phase 6/7 records.

### 7.2 Preserved original M20 — Tab, Group and Media Management scope

The original planning scope below is preserved verbatim as historical/product
backlog; investigation findings and milestone placement for each item are in
`docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md` §3–§7 (media play/pause and
title rename rejected; mute/Audible view, copy/duplicate, close-window,
group-move and URL navigation capability-gated M21 candidates after probes).

- **Objective:** Add high-value management capabilities where supported by real
  browser APIs, without conflating them with native move or broken assumptions.
- **Scope:**
  - Action history: preserve `u` closed-tab/window restore; add inspectable,
    bounded session action history (`Shift+u`) with support classification,
    explicit reverse confirmation and authoritative browser confirmation; no
    persistent history unless separately justified.
  - Mute/unmute individual and bulk tabs plus audible-tab discovery after
    verifying real API/capability behavior; expose availability honestly.
  - Media play/pause or related controls only where a supported standard browser
    API exists; otherwise document as unavailable/browser-API-limited.
  - Close entire browser window with clear confirmation and safe native window
    identity/capability contract; never implement as blind sequential tab closes.
  - Native group management improvements: create/add/move/rename/remove from
    flat/main TUI where sensible, verify browser group-move API support and
    preserve Zen ambiguity blocking.
  - Copy/paste tab URLs/references; explicit Copy-to-browser creation of URLs in
    another window/browser/group as a separate capability-gated feature (M14
    Design C), source preserved, property-loss documented; do not change BUG-057
    move semantics or imply atomic transfer.
  - URL/title editing only where browser APIs meaningfully support it: document
    that independent tab title renaming is not generally available; URL
    navigation requires an explicit capability/protocol decision.
- **Out of scope:** cross-instance native tab move, Zen workspace navigation/
  IDs/internal APIs, page content injection/scripting, destructive automation,
  persistent action database, full configuration framework (M21), desktop
  frontend.
- **Dependencies:** M18 release baseline; M19 TUI conventions; real Chromium/
  Firefox/Zen API/capability verification; additive protocol v1 design and
  adapter/mock tests where needed; maintainer priority decision for Copy-to-browser
  and media/window features.
- **Acceptance criteria:** every added operation has capability flags, explicit
  unsupported-state behavior, authoritative confirmation/timeout/disconnect/cleanup,
  selection safety, mock + real browser coverage across supported browsers, and
  documented property/browser limitations; existing operations/protocol
  compatibility preserved.
- **Required tests:** deterministic protocol/mock/core tests; real Chromium/
  Firefox/Zen command/event/error tests; capability-less fallback tests; undo/
  history reversal tests; copy-to-browser partial-failure tests; performance
  checks for history/bulk/media paths.
- **Risks:** browser API differences/inconsistent support; action-history
  reversal creating stale-state hazards; media APIs limited/absent; copy creating
  duplicates or tab storms; closing windows losing multi-tab state; scope growth.
- **Known limitations:** BUG-056/BUG-057/BUG-065 remain; browser-native title
  editing impossible in general; media controls may remain unsupported; no
  inherent atomicity for copied sessions/tabs.
- **Blocks first release:** No.

## 8. M21 — Configuration, Richer Capabilities and Daily-use Polish

**Status: PROPOSED — after M20; phased, capability-gated and optional
(defaults remain fully usable without config).**

### 8.1 M21 investigation-backed phase plan

1. **Phase 1 — Minimal config foundation (P3):** JSON `config.json` version 1
   with strict Blood parsing/validation, startup-only loading, clear
   diagnostics and safe fallback to defaults; precedence CLI > env > config >
   defaults; XDG/Linux, macOS and Windows paths documented (implemented support
   claimed only where verified); theme/`glyphs` unicode/ASCII, view defaults,
   collapse defaults, per-tab-metrics visibility and resource settings; no
   hot reload, no shell execution, adapters remain config-free; parse once at
   startup with benchmark/config tests. M20 default/key decisions are
   prerequisites.
2. **Phase 2 — Advanced capability-gated management and organization (P2):**
   real Chromium/Firefox/Zen probes first; additive protocol v1 capability
   fields/commands/mock/adapters/tests for `muted`/`mutedInfo`/`set_muted` and
   `is:muted` + lightweight Audible view (no fake play/pause); optional
   group-move (`tabGroups.move`) and Flat group/New-Group move targets;
   whole-window close (`windows.remove`) after probes with confirmation and Zen
   mirror risk handling; optional URL navigation edit with confirmation and
   privileged-URL safety; per-view context-aware sorts (Domain Tree/Native/
   window aggregates) with cached keys, clear labels/defaults and unchanged
   physical browser order; optional Firefox container metadata/filter only if
   explicit permission/security scope approved; Zen workspaces remain
   upstream-blocked; media play/pause and title rename remain rejected.
3. **Phase 3 — Copy/duplicate/create, keymaps and infrastructure (P2/P3):**
   internal yank/URL copy (OSC 52/platform capability) + additive
   `create_tab`/`duplicate` commands + explicit M14 Design C Copy-to-browser
   (source preserved, property loss/partial failures, no BUG-057 move change);
   action registry/custom keymaps/conflict detection/generated Help; benchmark
   metadata/result-schema standardization and optional unified runner wrapping
   existing Blood/Python benchmarks; user-local Linux installation/first-run
   diagnostics/Linux package investigation; preserve all M18 release blockers
   and never claim release approval.

**M21 blockers/dependencies:** M20 Phase 1–3 key/default decisions; real
protocol/API probes on verified browser versions; maintainer approval for any
new extension permission (containers), for copy/duplicate scope, and for
config schema/fallback. Do not implement features whose capability is
unverified; keep M18 release gates separate.

### 8.2 Preserved original M21 — Configuration and Daily-use Polish scope

- **Objective:** Let users tailor common behavior safely without creating an
  oversized configuration framework or compromising defaults/performance.
- **Scope:** validated configuration file with explicit precedence (CLI/env/file/
  defaults), schema/version and validation errors; configurable keymaps with
  conflict checks and generated help; themes/colors; default view/browser-filter
  defaults; tree/native-group expansion defaults; compact/detailed layouts;
  optional detail pane; per-view sort defaults; resource-monitor settings
  (interval/view defaults, never always-on scanning). Split into small phases
  (config core → keymaps/help → presentation preferences → resource/layout
  preferences) if needed.
- **Out of scope:** mandatory config file, complex plugin system, remote/cloud
  settings, changing existing defaults without maintainer decision, persistence
  of sensitive browser data, unrelated new management features.
- **Dependencies:** M19 view/layout decisions; M20 capabilities/keybindings;
  user/maintainer decisions on defaults, persistence format and backward
  compatibility; existing config parsing (`core/config.blood`) and env behavior
  must remain compatible.
- **Acceptance criteria:** defaults preserve current behavior; invalid/missing/
  conflicting config fails clearly with actionable messages and safe fallback;
  env/CLI precedence documented and tested; keymap help reflects active bindings;
  themes/layouts have no terminal safety or performance regressions; persistence
  writes are atomic, bounded and user-readable; no hidden background work.
- **Required tests:** config parser/validation/precedence/error tests; keymap
  conflict/fallback tests; theme/layout render/lint tests; persistence upgrade/
  malformed-file tests; benchmark startup/config-load overhead; mock/PTY and real
  browser state tests for defaults (no browser API change expected).
- **Risks:** configuration framework overgrowth; default changes breaking scripts/
  muscle memory; keymap conflicts and help drift; persistence corruption;
  startup latency/allocations.
- **Known limitations:** no config/persistence exists at M17; no keymap/theme
  framework; resource metrics remain platform/API-scoped; Zen limitations remain.
- **Blocks first release:** No (defaults are usable without config; M18 should
  ship a clear "configuration is environment/CLI only" statement).

## 9. Longer-term Direction — M22+ Platform Integrations and Optional Desktop Frontend

- **Platform adapters (deferred, separate from browser adapters):** Linux
  compositor/window-manager integration (Hyprland/KDE/GNOME/wlroots classes),
  macOS and Windows launch/focus/resource collectors only after real platform/
  Blood capability verification. Keep core/browser-independent, capability-gated,
  with no-op fallback and BUG-008 workspace switching honesty. Do not hardcode
  compositor commands in `core/` or `ui/`. No evidence-backed macOS/Windows
  support exists today; do not claim it.
- **Optional desktop frontend (Raycast-like centered/floating UI) — M22+:** future
  separate presentation/frontend layer, not a Blood core rewrite and not a first
  release prerequisite. Blood remains owner of state, protocol, operations,
  reconciliation and selection semantics; browser extensions remain thin
  adapters; the desktop frontend should communicate through a separable
  **UI-independent Blood controller/view-model/command boundary** (separate from
  the browser adapter protocol v1) and must not fork search/sort/filter/
  selection/operation semantics or browser logic. TUI rendering/input remains
  one client; no desktop framework (Quickshell/Electron/etc.) is committed.
  Evaluate only after M20/M21 and platform/runtime feasibility; no architecture
  commitment now.
- **Future cross-instance Copy-to-browser:** if prioritized, remains a separate
  explicit capability-gated feature (M14 Design C), never a change to native
  move/BUG-057; preserve source, report property loss and partial failures.
- **Zen workspace/folders:** tracked upstream for a supported public WebExtension
  workspace/mirror identity API; until then BUG-056/BUG-065 remain open and
  internal APIs are prohibited.

## 10. Deferred Items and Dependencies

| Item | Classification | Dependency / trigger |
| --- | --- | --- |
| Historical Action History and Undo (`Shift+u`) | Deferred missing feature (preserved planning record below; M21+ candidate after maintainer priority) | User priority; no browser API blocker; core design; not selected in M20 investigation's first implementation scope |
| Historical Platform Support and Distribution plan | Deferred/split into M18/M21/M22+ | M18 release baseline; user platform decisions; verified Blood/platform APIs |
| Zen window-sync/workspace identity | Blocked by external browser API (BUG-056/BUG-065) | Upstream Zen public workspace/mirror API + semantics + real tests; no public workspace API today |
| Cross-instance Copy-to-browser | Needs maintainer decision/design (M14 Design C) | Explicit product priority; additive capability/protocol; not native move; M21 Phase 3 candidate |
| Mute/audio management | Feasible after capability probe (M21 Phase 2) | Real `mutedInfo`/`tabs.update({muted})` probes across Chromium/Firefox/Zen; additive protocol; lightweight Audible view; `a` key conflict decision |
| Media play/pause controls | Rejected/deferred for thin-adapter core | Requires page scripting/content scripts/host permissions; not standard tab API; only separate architecture project if ever approved |
| Whole-window close (`windows.remove`) | Needs real-browser probe and additive capability (M21 Phase 2) | Explicit confirmation/identity; Chromium/Firefox/Zen event/window-sync behavior; never blind sequential closes |
| URL editing/navigation | Optional M21 Phase 2 after capability/confirmation design | `tabs.update({url})` navigates (not metadata edit); privileged URL rules; independent title rename rejected |
| Native group move (`tabGroups.move`) / Flat group move picker | Capability investigation M21 Phase 2; existing same-window group destination picker M20 late/M21 Phase 1 | Real-browser `tabGroups.move` probe; Zen ambiguity blocking; cross-window rules |
| Audible/Media dedicated view | Deferred until mute capability (M21 Phase 2) | `is:audible` exists; add `is:muted` and lightweight Audible view only after mute state; no fake media controls |
| Configuration/keymaps/themes/persistence | Deferred daily-use polish | M20 Phase 1–3 decisions; M21 Phase 1 config, Phase 2 sorts/visibility, Phase 3 keymaps/help |
| Benchmark reproducibility runner/metadata schema | Proposed infrastructure (no `benchmarks/` directory created) | M20/M21 maintenance task; wrap existing `tests/bench`/Python audits; no invented thresholds |
| Linux compositor workspace switching | Deferred platform feature (BUG-008) | M22+ platform adapter design and environment tests |
| macOS/Windows installers/launchers/collectors | Deferred platform work | M22+ actual verified platform implementation/toolchain; not claimed |
| Desktop frontend | M22+ long-term optional frontend | Requires UI-independent Blood controller/view-model/command boundary; separable from protocol v1; not release blocker |
| Persisted UI state/groups folds/selection/browser visibility | Not implemented (M10/M12/M21) | M21 configuration/persistence design decision; only explicit preferences unless separately approved |
| Firefox container metadata/filters | Optional future capability | Requires `cookies`/`contextualIdentities` permissions, additive protocol/tab fields, security/UX review; containers distinct from groups/windows |

## 11. Release Criteria

A first public release is **not ready** until all release gates pass:

1. **Legal/licensing gate:** project `LICENSE` is finalized MIT
   (`Copyright (c) 2026 Hamzah Shahbaz Khan`) and `THIRD_PARTY_NOTICES.md`
   contains pinned evidence-based third-party notices, with documented final
   stripped-link-map/notcurses-NOTICE limitations (`docs/LICENSING.md`). No
   release tag/artifact may be published by the agent without explicit
   instruction; review any final release build for additional linked notices.
2. **Version/release metadata:** application/extension/protocol/toolchain
   versions and release notes/changelog are consistent; `scripts/check-version.sh`
   passes; current known limitations and experimental statuses are explicit.
3. **Reproducible Linux release path:** clean-checkout documented build produces
   `bloodytabs`/`bloodytabs-host` (and documented extension packaging if any)
   with checksums; no generated binaries/profiles/secrets committed.
4. **Fresh-profile installation/upgrade/uninstall:** documented Chromium, Firefox
   and Zen temporary/isolated profile flows work from a fresh user setup,
   including native-host manifest registration, extension permission/reload
   steps, socket permissions/cleanup and troubleshooting; signed-XPI and
   unsupported-platform limits are stated honestly.
5. **Correctness/reliability gate:** M13–M20 invariants and tests pass; no open
   confirmed P0 defect and no undocumented wrong-tab/data-loss/security issue;
   BUG-056/BUG-057/BUG-065/BUG-008/BUG-035 remain documented limitations with
   honest capability behavior (Zen experimental and `zen.window-sync.enabled=false`
   guidance preserved).
6. **Performance/resource gate:** existing benchmarks and lifecycle/transport
   audits show no material regression; memory/CPU/socket/queue bounds remain
   enforced; no busy loops or fabricated metrics.
7. **Documentation gate:** README, CHANGELOG, SECURITY, LICENSING,
   ROADMAP/BUGS, browser/platform/troubleshooting docs match actual supported
   versions and behavior; no stale extension versions/milestone claims.
8. **Explicit release decision:** maintainer approves release version/tag and
   publishing; absent that, remain in pre-release `0.1.0` development state.

---

# Preserved Historical Milestone and Planning Records

> The detailed M1–M12 records below are preserved as historical project
> documentation. The original planned "Milestone 13 — Action History and Undo"
> and "Milestone 14 — Platform Support and Distribution" sections are preserved
> as deferred historical planning records; they are not the completed M13–M17
> milestones summarized in §3 above. Actual M14 was the cross-instance/workspace
> investigation; M15–M17 were Zen reconciliation, adapter reliability and
> end-to-end reliability audits. See `docs/ROADMAP_RECONCILIATION.md`.

## Historical roadmap revision (confirmed after Milestone 7)

> Preserved historical planning record. Its old milestone-number mapping was
> superseded by the reconciled sequence after M17 (M18–M21); the product
> decisions and deferred tasks remain part of project history.

The upcoming sequence prioritizes reliability and measured performance before
new structural views, multi-browser support and distribution. Historical
Milestone 1–7 and 6.1–6.4 records above are preserved with their original
numbering. Previously planned future milestones are reconciled without losing
their tasks:

| Previous planned milestone | Now covered by |
| -------------------------- | -------------- |
| 8 — Firefox Integration | Milestone 11 — Multi-Browser Architecture (expanded with Chromium/Firefox/Zen unification and adapter-sharing investigation) |
| 9 — Cross-Platform Launcher and Focus Integration | Milestone 14 — Platform Support and Distribution (now deferred; see reconciled M18/longer-term sections) |
| 10 — Performance and Polish | Milestone 9 — Performance Engineering (measurement/optimization) and Milestone 14 (configuration/UI polish/distribution; now split across M18/M21/long-term) |
| 11 — Release and Packaging | Milestone 14 — Platform Support and Distribution (release readiness now M18) |

Confirmed product decisions recorded in this revision:

- **Domain Tree is a separate view/mode:** the flat tab list remains intact;
  users switch between Flat Mode and Tree Mode. Tree Mode groups by
  registrable domain and adds expand/collapse, group selection and group-level
  operations. Native browser tab groups are implemented separately in
  Milestone 12 and remain distinct from the virtual domain tree.
- **Multi-browser is the long-term direction:** a unified TUI for Chromium,
  Firefox and Zen Browser with capability-aware operations across browsers;
  unsupported operations must be reported accurately. Firefox/Zen adapter
  sharing will be investigated against real browser differences rather than
  assumed.
- **Action history is separate from existing undo:** `u` retains its existing
  closed-tab/window restoration behavior; `Shift+u` will open an action-history
  popup for inspecting and reversing actions. This is a future feature
  (originally planned Milestone 13), not part of the immediate implementation.
- **Performance is a project-wide requirement:** every milestone must account
  for CPU, memory, rendering, input latency, allocation overhead and large tab
  collections. Milestone 9 provides dedicated baseline/optimization work, but
  earlier milestones must not introduce avoidable regressions.

# Milestone 1 — Native Blood TUI Foundation

**Status: COMPLETE**

### Objective

Establish a functioning native terminal application using Blood.

### Implemented

- Branded BloodyTabs interface.
- Header and tab count.
- Full-width responsive tab table.
- Columns for index, title, domain, memory, CPU and status.
- Selected-row highlighting.
- Mock tab dataset with explicit mock-data indicator.
- Keyboard navigation using j/k and arrow keys.
- Search activation using `/`.
- Search filtering by title, domain and status.
- Name sorting.
- Help overlay.
- Empty search and filtered states.
- Responsive column hiding and viewport scrolling.
- Terminal restoration on exit and Ctrl-C.
- Retained rendering and allocation-conscious draw path.
- No busy polling loop.

### Verified

- Blood compiler: 0.0.23.
- `blood pkg lock --offline`
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- PTY launch and keyboard smoke tests.

All reported checks passed.

### Git

Commit:

`9c0cdfb73ff54d3a3028668590c5d536bc0599fb`

Message:

`feat(tui): implement Milestone 1 native TUI foundation`

### Completion criteria

- [x] Native Blood application compiles.
- [x] TUI launches.
- [x] Keyboard interactions work.
- [x] Terminal restores correctly.
- [x] Tests pass.
- [x] Git commit created.

---

# Milestone 2 — Browser Protocol and Mock Adapter

**Status: COMPLETE**

### Objective

Design the communication layer between BloodyTabs and browser adapters.

Before connecting an actual browser, establish a stable protocol that allows the core application to work independently of browser implementation details.

### 2.1 Define the browser-independent tab model

Each tab should support fields such as:

- Stable tab identifier.
- Browser identifier.
- Window identifier.
- Tab title.
- URL.
- Domain.
- Favicon metadata, when available.
- Active state.
- Pinned state.
- Discarded/sleeping state.
- Audible state.
- Loading state.
- Last-accessed timestamp, when available.
- Optional resource metrics.

Do not assume every browser provides every field.

Represent unavailable information explicitly rather than inventing defaults.

### 2.2 Define the versioned protocol

Create a documented protocol for communication between the Blood application and browser adapters.

Every message should support:

- Protocol version.
- Message type.
- Request identifier, where applicable.
- Payload.
- Error information, where applicable.

Define messages for:

- Initial browser connection.
- Browser capability discovery.
- Full tab snapshot.
- Tab creation.
- Tab update.
- Tab activation.
- Tab closure.
- Tab movement.
- Pin/unpin.
- Discard/wake.
- Window focus.
- Resource metric updates.
- Command responses.
- Errors and disconnections.

The protocol must be versioned so future browser adapters can evolve without breaking the core.

### 2.3 Implement a mock browser adapter

Create a mock transport that behaves like a real browser connection.

It should:

- Supply tab snapshots.
- Emit tab lifecycle events.
- Respond to tab commands.
- Simulate browser disconnection.
- Simulate failed commands.
- Simulate stale tab IDs.
- Simulate unsupported capabilities.
- Simulate delayed responses.

This allows the application to be developed and tested without requiring a browser connection for every change.

### 2.4 Error handling

Handle:

- Invalid messages.
- Invalid JSON.
- Unsupported protocol versions.
- Missing fields.
- Unknown message types.
- Disconnected adapters.
- Request timeouts.
- Failed browser commands.
- Stale tab identifiers.

The TUI must remain responsive when an adapter is unavailable.

### 2.5 Tests

Add tests for:

- Protocol serialization and parsing.
- Message validation.
- Request/response correlation.
- Tab model updates.
- Event ordering.
- Adapter disconnection.
- Error handling.
- Capability negotiation.

### Implemented

- Browser-independent `Tab` model with explicit optional metadata, state flags,
  favicon information, last-accessed timestamps and optional resource metrics.
- Metric samples record value, unit, scope, timestamp, estimated and shared flags.
- Versioned v1 JSON protocol envelope with `version`, tagged `payload`,
  optional `request_id`, `sequence`, and `error`.
- Messages for connection, capability discovery, snapshots, tab lifecycle
  events, commands, command responses, errors and disconnections.
- Strict decode validation for invalid JSON, unknown/missing fields, unknown
  message types and unsupported protocol versions.
- Non-blocking request correlation and timeout tracking helpers.
- Deterministic `MockTransport` with snapshot/tab lifecycle emitters, command
  handling, capability checks, failed commands, stale tab IDs, delayed
  responses, virtual clock and disconnection simulation.
- TUI now consumes mock adapter envelopes through the protocol JSON boundary
  and displays the adapter link state while preserving Milestone 1 behavior.
- Protocol documentation in `docs/PROTOCOL.md`.
- No Chromium extension or native messaging host was implemented.

### Verified

- Blood compiler: 0.0.23.
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- PTY launch, keyboard interaction, resize and terminal-restoration smoke test.

All reported checks passed.

### Git

Commit message:

`feat(protocol): implement Milestone 2 browser protocol and mock adapter`

### Completion criteria

- [x] Browser-independent tab model implemented.
- [x] Protocol documented and versioned.
- [x] Mock adapter implemented.
- [x] Command request/response flow works.
- [x] Error handling tested.
- [x] TUI can consume mock adapter data.
- [x] Existing Milestone 1 functionality remains intact.
- [x] Tests and Blood checks pass.
- [x] Git commit created.

---

# Milestone 3 — Chromium Extension and Native Messaging

**Status: COMPLETE**

### Objective

Connect BloodyTabs to a real Chromium browser.

The extension must be a thin browser adapter, not a second application.

### 3.1 Chromium extension

Build a Manifest V3 extension.

Use browser APIs to:

- Query open tabs.
- Retrieve titles and URLs.
- Retrieve window identifiers.
- Identify active and pinned tabs.
- Listen for tab creation.
- Listen for tab updates.
- Listen for tab removal.
- Listen for tab activation.
- Listen for tab movement.
- Listen for window changes.

The extension must send events to BloodyTabs instead of forcing the application to repeatedly request the complete tab list.

### 3.2 Native Messaging host

Implement the native messaging bridge.

Requirements:

- Communicate over stdin/stdout.
- Use the browser's length-prefixed JSON message format.
- Validate incoming messages.
- Send structured responses.
- Handle browser disconnection.
- Handle application shutdown.
- Avoid writing debug logs to protocol stdout.
- Support reconnecting cleanly.

Keep the bridge as small as possible.

Investigate whether Blood can implement the host directly using its current standard-library capabilities. Do not introduce another runtime without demonstrating that Blood cannot reasonably support the required functionality.

### 3.3 Connect the Blood application

BloodyTabs should:

- Discover a connected Chromium adapter.
- Receive the initial tab snapshot.
- Update its state from browser events.
- Display real tabs.
- Show connection status.
- Handle browser restart and reconnection.

### Implemented

- Manifest V3 Chromium extension (fixed extension ID, minimal `tabs`,
  `nativeMessaging`, `storage`, and `alarms` permissions, no content scripts
  or browser UI).
- Event-driven initial snapshot and lifecycle events: tab creation, updates,
  activation, closure, movement within and between windows, pin changes,
  discard state, and window focus.
- Browser-instance-scoped tab and window identifiers backed by
  `chrome.storage.session`; stale identifiers and old browser instances are
  safely rejected.
- Reconnect logic using a short timer plus a service-worker alarm fallback and
  fresh-snapshot resynchronization after host/browser disconnection.
- Blood native messaging host (`bloodytabs-host`) with 4-byte little-endian
  length framing, strict protocol validation in both directions, stderr-only
  diagnostics, message-size limits, malformed-frame handling, clean EOF
  shutdown, and a mode-0600 Unix-domain bridge socket.
- Blood TUI `--chromium` mode with background poller task, bounded inbox
  channel, connection status display, malformed-message handling, and
  disconnect/reconnect behavior while preserving responsive rendering.
- `--mock` default mode and Chromium/mock environment and CLI selection.
- Installation script, Chromium documentation, and pipe/Chromium integration
  smoke harnesses.
- Resource metrics remain explicitly unavailable in Chromium mode rather than
  being fabricated.

### Verified

- Blood compiler: 0.0.23; Chromium 159.0.8154.112 on Arch Linux x86-64.
- `blood check`
- `blood test`
- `blood lint`
- `blood build`
- `blood build bloodytabs.host.main -o bloodytabs-host`
- Native host pipe test: `python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host`
- Real Chromium adapter test: `python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host`
- Real Chromium + BloodyTabs PTY smoke test:
  `python3 tests/integration/tui_chromium_pty_smoke.py` — initial real tab
  displayed, created tab appeared, Chromium disconnect showed disconnected,
  terminal restored, clean TUI exit.
- Native host manifest installed and loaded by real Chromium from the fixed
  extension origin.

All reported checks passed.

### Git

Commit message:

`feat(chromium): integrate Chromium extension and native messaging bridge`

### Completion criteria

- [x] Chromium extension loads successfully.
- [x] Native Messaging host registers correctly.
- [x] Blood application connects to Chromium.
- [x] Real tabs appear in the TUI.
- [x] Tab lifecycle events update the display.
- [x] Browser disconnection is handled.
- [x] Mock adapter remains available for tests.
- [x] Git commit created.

---

# Milestone 4 — Real Tab Management Operations

**Status: COMPLETE**

### Objective

Make BloodyTabs a real tab manager rather than a read-only browser monitor.

### Operations

Implement:

- Enter: activate selected tab.
- x: close selected tab.
- p: pin/unpin selected tab.
- s: discard selected tab.
- w: activate/wake selected tab.
- m: move selected tab to another browser window.
- Space: toggle multi-selection.
- Bulk close.
- Bulk pin/unpin.
- Bulk discard, subject to safety checks.

### Important behavior

Activating a tab should:

1. Activate the selected tab in the browser.
2. Focus its browser window.
3. Request platform-level focus/workspace switching where supported.

Do not assume that browser tab activation automatically changes the operating-system workspace.

### Safety

Before discarding tabs:

- Protect the active tab.
- Protect audible tabs.
- Protect tabs with active downloads where detectable.
- Handle unsupported browser states.
- Clearly communicate failed operations.

Manual user actions should be distinguishable from automatic policies.

### Implemented

- Asynchronous command lifecycle with unique request IDs, pending-operation
  tracking, request timeouts, correlation with `command_response`, and
  confirmation from authoritative browser events or fresh snapshots.
- Enter activation + window focus, `x` close, `p` pin/unpin, `s` safe discard,
  `w` wake-via-activation, `m` destination-window picker, Space stable-ID
  multi-selection, and Esc cancel/clear behavior.
- Bulk close with confirmation, bulk pin/unpin, and bulk discard with aggregate
  success/failure/skipped counts. Partial failures do not abort other tabs.
- Capability checks before sending commands; concise TUI status feedback for
  pending, confirming, success, failure, skipped, selection count, and overlays.
- Safe discard guards for active, audible, loading, and already-discarded tabs
  in both the Blood core and the Chromium extension.
- Chromium `tab_replaced` v1 event (emitted from `tabs.onReplaced`) to remap
  selection, marks, and pending operations when Chromium changes a tab ID on
  discard (observed in Chromium 159 and documented in `docs/PROTOCOL.md`).
- Mock adapter support for deterministic response/event ordering, per-tab
  failures, discard safety, move validation, wake state updates, and a
  background mock worker using the same JSON protocol boundary as Chromium.
- Updated help overlay, responsive footer hints, move picker, confirmation
  overlay, status line, and selection indicator.
- Bulk move, Firefox, resource metrics, and cross-platform launcher work remain
  in later milestones.

### Verified

- Blood compiler: 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`
- `blood check` — ok.
- `blood test` — 62 tests passed, 0 failed.
- `blood lint` — 0 findings.
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host`.
- Native host pipe smoke test passed.
- Mock PTY operations smoke test passed (keys → protocol → mock worker →
  status/list updates → terminal restoration).
- Real Chromium adapter smoke test passed activation, pin/unpin, discard with
  tab-ID replacement, wake, cross-window move, close, stale-ID errors, and
  reconnect.
- Real Chromium TUI operations PTY test passed activation, pin/unpin, discard,
  wake, single close, bulk selection confirmation/close, actual browser target
  verification, and terminal restoration.

### Completion criteria

- [x] All supported single-tab operations work.
- [x] Multi-selection works.
- [x] Bulk operations work safely.
- [x] Browser responses update the TUI.
- [x] Failed operations show useful feedback.
- [x] Tests cover command success and failure.
- [x] Git commit created.

---

# Milestone 5 — Search, Sorting and Advanced Interaction

**Status: COMPLETE**

### Objective

Make managing large numbers of tabs fast and intuitive.

### Search

Implement fuzzy search.

Search should support:

- Tab title.
- Domain.
- URL.
- Browser name.
- Window information.

Requirements:

- Immediate filtering.
- Case-insensitive matching.
- Useful fuzzy ranking.
- Keyboard-driven search editing.
- Clear search without losing the selected record unnecessarily.
- Responsive behavior with large tab collections.

### Sorting

Support:

- Memory: highest first.
- CPU: highest first.
- Name: alphabetical.
- Recent activity.
- Browser.
- Window.

Unavailable metrics must sort consistently and remain distinguishable from zero.

### Interaction

Implement:

- Direct keyboard actions.
- Multi-selection.
- Selection persistence across sorting.
- Clear visual operation feedback.
- A help overlay.
- A command palette, if it improves discoverability.
- Configurable keybindings.

### Implemented

- Deterministic fuzzy search over title, full URL, domain, browser name/id,
  window id, and status with case-insensitive Unicode-lowercased cached fields.
- Explicit ranking tiers: exact > prefix > consecutive substring > ordered
  subsequence, with field weights keeping title matches above incidental URL
  matches and domain matches useful without overwhelming title matches.
- Lightweight search operators `is:pinned`, `is:active`, `is:discarded`
  (`is:sleeping`), `is:audible`, `is:loading`, `domain:`, and `window:` with
  AND combination, fuzzy text, and explicit invalid-filter errors.
- Live filtering while typing, Backspace editing, active-filter editing with
  `/`, search-result navigation, Enter-to-activate, result counts, empty-state
  guidance, and stable-ID selection preservation.
- Sort modes: Manual, Name A-Z, Name Z-A, Domain, Recent, Pinned, and Active,
  with deterministic tie-breaking, missing-metadata-last behavior, selectable
  sort labels/indicators, and no mutation of browser tab order.
- Navigation fixes: hidden selected tabs move to the top-ranked result; closed
  tabs move to a neighboring result; overlays consume keys before normal
  actions; selection/multi-selection remain tied to stable IDs.
- Presentation improvements: pinned `★` indicator, window short-id column at
  wide widths, window count in summary, status/pin/selection clarity, and
  documented search filters/sort modes in the help overlay and `docs/SEARCH.md`.
- Bug backlog established in `BUGS.md` from user-reported issues, with P0
  issues to be fixed immediately if discovered and other reports tracked for
  stabilization.
- Performance benchmark covering 100, 500, 1000, and 5000 synthetic tabs.

### Verified

- Blood compiler: 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`
- `blood check` — ok.
- `blood test` — all tests passed (0 failed/skipped/refused).
- `blood lint` — 0 findings.
- `blood build` and `blood build bloodytabs.host.main -o bloodytabs-host`.
- `python3 tests/integration/native_host_pipe_smoke.py ./bloodytabs-host`
- `python3 tests/integration/chromium_adapter_smoke.py ./bloodytabs-host`
- `python3 tests/integration/tui_mock_pty_smoke.py`
- `python3 tests/integration/tui_chromium_pty_smoke.py`
- `python3 tests/integration/tui_operations_chromium_pty_smoke.py`
- `python3 tests/integration/tui_search_sort_chromium_pty_smoke.py` — real
  Chromium fuzzy search, filters, Enter activation, sorting modes and selection
  stability verified.
- Release benchmark (`blood test --release -k "search and sorting latency"
  --show-output`): 5000 synthetic tabs — fuzzy search ~1.31 ms, filter search
  ~50 µs, average sort mode ~1.12 ms.

### Completion criteria

- [x] Fuzzy search implemented.
- [x] Sorting works.
- [x] Selection remains stable.
- [x] Large collections remain responsive.
- [x] Keyboard interactions are consistent.
- [x] Tests cover search and sorting.
- [x] Git commit created.

---

# Milestone 6 — Stabilization, Bug Fixes and Vim-Style Visual Selection

**Status: COMPLETE**

### Objective

Stabilize existing Milestone 1–5 behavior, fix reported bugs using
`bugs.md`/`BUGS.md` as the source of truth, add Vim-style visual selection, and
verify risky browser operations against real Chromium.

### Implemented

- Consolidated backlog in `BUGS.md` preserving original user wording from
  `bugs.md` (kept untouched) and tracking reproduction/verification per issue.
- Vim-style visual selection: `v` enters visual mode selecting the current tab
  (stable ID anchor + immediate red `●` dot), `j/k`/arrows extend/shrink the
  range from the stable anchor, `v` exits retaining selected tabs, `Esc`
  cancels only the visual session while preserving pre-existing Space marks.
  Header/footer display `VISUAL`, selection IDs survive sorting/replacement,
  and search filtering never selects hidden/unrelated rows.
- Discard/sleep investigation and hardening: real Chromium discard verified
  (unpinned and pinned inactive tabs become `discarded: true`/unloaded, active
  tabs are refused with a clear reason, tab-ID replacement is remapped through
  `tab_replaced`, wake via activation works). Extension verification now
  checks discard results even when Chromium returns an ambiguous/replaced tab.
- Physical tab reordering: `J`/`K` (Shift+J/Shift+K) move the selected tab
  down/up in its Chromium window via `move_tab`, respecting pinned boundaries
  and window edges. Core `TabUpdated`/`TabMoved` reconciliation and stable
  window order make Manual sort follow real browser tab order; verified in
  mock and real Chromium.
- Move picker gained a `New Window` option backed by the minimal
  `move_tab_to_new_window` command (`chrome.windows.create({tabId})`), with
  failure handling and authoritative `tab_moved` reconciliation.
- Undo close: `u` sends minimal `restore_closed_tab`; Chromium uses
  `chrome.sessions` (`sessions` permission added) and mock keeps a closed-tab
  stack. Clear errors when no closed tab exists; verified real Chromium.
- Fixed pin/unpin after discard ID replacement path and reconciled full
  `tab_updated` index changes; added real Chromium regression coverage for
  "tab no longer exists" pin/pin-after-discard behavior.
- Search quality fix: URL matching requires exact/prefix/substring (no loose
  subsequence over URL boilerplate such as `data:text/html`).
- Workspace focus investigation documented in `docs/PLATFORM.md`: Chromium
  browser-window focus works; compositor workspace switching requires a future
  platform adapter (no Hyprland coupling in core; BUG-008 deferred).
- Protocol additions (backwards-compatible): `move_tab_to_new_window`,
  `restore_closed_tab`, optional capability `restore_closed` (defaults false
  for older adapters). Help overlay documents `v`, `u`, `J/K`, and new window.

### Verified

- Blood compiler 0.0.23; Chromium 159 on Arch Linux x86-64.
- `blood pkg lock --offline`, `blood check`, `blood test` (113 passed),
  `blood lint` (0 findings), `blood build`,
  `blood build bloodytabs.host.main -o bloodytabs-host`.
- All existing integration harnesses passed.
- New real Chromium adapter test `stabilization_chromium_smoke.py`: active
  protection, real discard/unload, tab-ID replacement, pinned discard,
  pin/unpin replacement ID, wake, same-window reorder, new-window move,
  restore/undo.
- New real Chromium TUI test `tui_stabilization_chromium_pty_smoke.py`:
  visual red dots/VISUAL/range/cancel, pinned discard + pin replaced ID, J/K
  reorder rows, New Window picker, undo close, terminal restoration.

### Completion criteria

- [x] Both bug files inspected and entries handled/tracked.
- [x] P0/P1 issues investigated or fixed where reproducible.
- [x] Visual selection implemented with stable-ID ranges and Esc/`v` semantics.
- [x] Discard path verified against real Chromium state.
- [x] Physical reordering implemented and verified.
- [x] New-window move implemented and verified.
- [x] Undo closed tab implemented and verified.
- [x] Workspace focus investigation documented.
- [x] Regression and new tests pass.
- [x] Git commit created.

---

### Milestone 6.1 — Real Chromium Failure Audit and Integration Repair

**Status: COMPLETE**

**Trigger:** user testing of the Milestone 6 build still reported Sleep,
Undo, New Window, and protocol failures despite passing repository tests.

**Root cause:** the user's long-running normal Chromium profile had cached an
older loaded unpacked extension (0.1.0 / Milestone 3) and never picked up the
Milestone 4/M6 extension handlers or the new `sessions` manifest permission.
Evidence: Preferences lacked the `sessions` granted API and the service-worker
ScriptCache script lacked `tab_replaced`, `restore_closed`, and
`move_tab_to_new_window`. Sleep/pin failures followed from the missing
`tab_replaced` remap after Chromium replaced the discarded tab ID; Undo failed
because old capabilities lacked `restore_closed`; New Window/Undo commands were
rejected as unknown payload types. The rebuilt Blood TUI/host binaries and host
manifest were current, and clean-profile real Chromium 159 tests passed.

**Repairs and hardening:**

- Extension version bumped to `0.2.0` with versioned adapter name
  `bloodytabs-chromium-extension/0.2.0`; adapter advertised capabilities check
  live `chrome.sessions` and `chrome.windows.create` APIs.
- Added backwards-compatible `move_tab_to_new_window` capability (default
  `false`); New Window picker option is hidden and command rejected clearly on
  older adapters instead of emitting an unknown payload.
- Unknown payload type errors now include the offending type and validation
  context and log it; protocol errors leave the connection usable.
- Native host forwards rejected/malformed browser frame errors to both browser
  and TUI (and logs TUI-side rejections), instead of dropping them silently.
- Added `protocol_compat_smoke.py` (27 payload types / 13 capabilities static
  check), `native_host_pipe_smoke.py` error-forwarding checks, real Chromium
  capability/unknown-command checks, and a fake legacy-adapter capability test.
- Documented mandatory unpacked-extension Reload in `docs/CHROMIUM.md`,
  protocol compatibility matrix in `docs/PROTOCOL.md`, and added reminder to
  `install-chromium-host.sh`.

### Milestone 6.2 — Full Application Bug and Gap Audit

**Status: COMPLETE**

A systematic follow-up audit covered keybindings, selection/visual mode,
search/sort, tab identity/lifecycle, window/move overlays, protocol/capability
negotiation, native messaging/reconnection, async timeouts/errors, Chromium
extension lifecycle, TUI rendering/resizing/terminal restoration, status/error
messages, and documentation. Confirmed fixes (see `BUGS.md` for full details):

- **BUG-015 (P1):** `tab_created` / `tab_closed` did not shift peer physical
  indices; duplicate/gapped index labels and broken `J`/`K` bounds after tab
  insert/close. Fixed in Blood model; verified with real Chromium TUI test.
- **BUG-016 (P1):** move picker could silently retarget Enter to another
  window or `New Window` after the target list changed; now preserves target
  identity or cancels cleanly.
- **BUG-017 (P2):** stale `Browser disconnected` status remained after
  reconnect; now shows `Browser reconnected` and clears stale error state.
- **BUG-018 (P2):** sort tie-breakers used array arrival order instead of
  physical manual order; all modes now use physical `window_rank`/`index` tie
  order.
- **BUG-019 (P2):** snapshot during pending restore failed it as stale tab;
  restore now stays pending.
- **BUG-020 (P2):** close confirmation retained externally closed tab IDs;
  confirmations now prune/cancel cleanly on close/snapshot.
- **BUG-021 (P2):** mock new-window command checked wrong capability and
  omitted activation events; fixed and covered by mock tests.
- **BUG-023 (P3):** immediate disconnect overwrote specific bridge protocol
  error status; error now preserved.
- **BUG-022 (P3, deferred):** mock pin command does not physically reorder
  pinned tabs like Chromium; fixture/test redesign needed, real Chromium path
  is correct.

Potential races recorded as BUG-024..026 were resolved in Milestone 6.3;
missing features/gaps and intentional limitations are separated in `BUGS.md`.

**Verified:** all Blood checks/tests/lint/build, native-host and protocol
compatibility tests, all real Chromium adapter/TUI suites including discard
(pinned/unpinned/active-refusal/ID replacement), undo, reorder, New Window,
unknown-command handling, and middle tab insert/close peer-index reconciliation.
See `BUGS.md` BUG-013..023 and audit inventories.

---

### Milestone 6.3 — Race Conditions, Mock Fidelity and Lifecycle Correctness

**Status: COMPLETE**

Resolved every outstanding finding from the Milestone 6.2 audit without
starting Resource Monitoring or adding unrelated features:

- **BUG-024 (P1, fixed):** pending Move confirmation no longer accepts
  unrelated browser moves or rewrites the requested target; New Window
  confirmation requires an observed new-window destination (or snapshot
  window-set proof) rather than any window change. Deterministic controlled
  ordering tests cover external moves and snapshot reconciliation.
- **BUG-025 (P1, fixed):** restore confirmation now uses optional
  `CommandResponse.restored` metadata (`kind`, new `tab_ids`, optional
  `window_id`). Unrelated `tab_created` events cannot confirm undo; matching
  restored IDs through events or snapshots do. Legacy metadata-less responses
  fall back to correlated response success rather than unrelated events.
- **BUG-026 (P1, fixed):** out-of-order `tab_discarded`/`tab_replaced`,
  deferred closures, duplicate events, missing replacement events reconciled
  by snapshot ID inference, aliases and closure during replacement are handled
  without duplicate tabs, stale IDs, lost selection or lost pending operations.
- **BUG-027 (P2, fixed):** undo captures the exact recently-closed `sessionId`,
  restores that session, reports restored tab vs window with tab count, and no
  longer mislabels a restored window as a single tab. Real Chromium probe/test
  verified tab and multi-tab window restoration metadata; Chromium does not
  expose reliable group-vs-window distinction through `sessions` in 159.
- **BUG-022 (P3, fixed):** mock fixture now has a valid contiguous pinned
  block; mock pin/unpin physically reorders tabs with `tab_pinned` followed by
  `tab_moved`, peer index reconciliation and stable selection IDs, matching
  real Chromium probe behavior. Existing fixture/test expectations updated
  deliberately.

**Verified:** `blood check`, `blood test` (113 passed), lint 0, builds, native
host/protocol integration, mock PTY smoke, all real Chromium adapter/TUI suites
including real tab + closed-window restore metadata, pin ordering and existing
discard/reorder/new-window/visual tests. See `BUGS.md` BUG-022, BUG-024..027.

---

### Milestone 6.4 — Multi-Tab Operations and Visual Mode

**Status: COMPLETE**

*(Originally delivered on the Milestone 7 task track; retained as completed
Milestone 6.4 history before Resource Monitoring.)*

Extended the Milestone 6 selection/visual foundation without changing the
browser protocol or starting Resource Monitoring:

- Direct visual-mode actions: `v` enters visual mode; `x`, `p`, `s`, `m`, `u`,
  and `J`/`K` operate immediately on the selected stable IDs. Confirmation
  guards and discard safety remain intact, and selection clears back to base
  mode after the action completes (from lowercase `bugs.md` feedback).
- Visual range and independent Space marks are visually distinct (red vs
  amber `●`); selection survives sorting/filtering by stable ID; externally
  disappearing anchors/ranges are reconciled without silently discarding
  visible selections.
- Bulk close/pin/discard use existing protocol commands with aggregate
  success/failure/skip reporting, duplicate-dispatch guards, and coherent
  selection lifecycle during pending/confirmation.
- Bulk move moves all selected tabs in physical source order to an existing
  window or groups them into one newly created window using one
  `move_tab_to_new_window` plus sequential appends. Destination/window
  disappearance, external moves/closures, delayed responses and partial
  failures are handled with progress status and authoritative final state.
- Bulk reorder (`J`/`K`) preserves selected relative order for contiguous and
  non-contiguous selections and stops at pinned/unpinned boundaries. A
  Blood-side `MoveSequence` coordinator runs existing single-tab protocol
  commands one at a time, waiting for matching browser events; no protocol
  change was required.
- Mock adapter gained deterministic peer-index reconciliation for external
  moves, and tests cover bulk workflows, partial failures, delayed /
  response-before-event ordering, external moves/closures, and index changes.
- Real Chromium 159 PTY integration (`tui_multitab_chromium_pty_smoke.py`)
  verifies visual pin/unpin/discard/close, bulk move to existing and new
  windows, and bulk reorder.

**Verified:** `blood check`, `blood test`, `blood lint`, builds, native host and
protocol compatibility integration, mock/PTY smoke suites, and real Chromium
multi-tab PTY smoke. See `docs/SEARCH.md` and `BUGS.md` BUG-028.

---

# Milestone 7 — Resource Monitoring and Performance Dashboard

**Status: COMPLETE**

### Objective

Display useful browser resource information and enable resource-based sorting
without fabricating per-tab or per-window attribution.

### Implemented

- **Feasibility verified on Chromium 159:** extension APIs expose no
  `chrome.processes`/`chrome.system` in this context and no reliable tab↔renderer
  PID mapping (`performance.memory` is undefined in the MV3 service worker).
  Per-tab/per-window metrics remain unavailable and are shown as `N/A`/`—`.
- **Linux native-host collector:** `/proc` process-tree collection rooted at the
  native host's parent Chromium browser process; browser CPU from schedstat
  deltas in permille of one core; browser memory as process-tree RSS sum (marked
  estimated/shared; individual process RSS values shared); verified process
  count and process types (browser/zygote/gpu/utility/renderer/other).
- **Protocol additions:** `set_metrics_sampling` (App→host/adapter control),
  `metrics_snapshot` (host/adapter→App), `ResourceMetrics`/`ProcessMetrics`
  using existing `MetricSample`, and optional backwards-compatible
  `host_metrics` capability (default false; Linux host supplies true).
- **Low-overhead sampling:** host timer only runs while resource view is open;
  default 2000 ms (clamped env override 500–60000 ms), no busy polling or
  process scans while disabled; ~0.2% of one core measured at default interval.
- **Resource dashboard (`r`):** browser CPU/memory, process count, freshness
  (`LIVE`/`STALE`/`WAITING`/`DISCONNECTED`/`UNSUPPORTED`), unavailable
  explanations, process table sorted by `m` memory / `c` CPU / `t` PID with
  missing/stale values last, responsive narrow/wide layout, per-tab attribution
  limitation note. Mock adapter provides deterministic synthetic snapshots only
  on demand and no fabricated fixture tab metrics.
- **Tests/docs:** Blood tests for CPU deltas/first sample/counter reset/process
  restart/zero/invalid intervals, metric freshness/units/flags, parsers, mock
  missing/stale/estimated/delayed sampling, sorting, dashboard states,
  disconnect/reconnect/restart, large tab lists and redraw throttling; native
  host pipe test; real Chromium/Linux `/proc` collector integration and PTY
  dashboard test; updated `docs/CHROMIUM.md`, `docs/SEARCH.md`, `BUGS.md`.

### Deferred / limitations

- Reliable per-tab and per-window resource attribution remains unsupported by
  Chromium's public APIs; no fake tab metrics are displayed.
- Browser memory is a process-tree RSS sum upper bound (estimated due shared
  pages), not PSS/private memory; CPU is sampled over the interval, not
  cumulative counters.
- Non-Linux native hosts do not supply host resource metrics yet.

### Completion criteria

- [x] Available browser metrics investigated.
- [x] Measurement scope documented.
- [x] Reliable memory display implemented.
- [x] Reliable CPU display implemented where possible.
- [x] Unsupported measurements handled honestly.
- [x] Resource sorting works where data is available.
- [x] Performance impact measured.
- [x] Git commit created.

---

# Milestone 8 — Reliability, Navigation and UX Refinement

**Status: COMPLETE (sub-milestones 8.1–8.8 delivered; 8.8 baseline recorded and follow-on performance audits completed in Milestone 9)**

### Objective

Harden correctness and everyday usability before architectural expansion. This
milestone resolves known reliability/selection issues, refines navigation and
sorting, adds window separators and settles move-picker consistency, then
records an honest performance baseline for Milestone 9.

### Sub-milestones

#### Milestone 8.1 — External discard/wake reliability

- Reproduce the reported external discard → wake failure against real
  Chromium, not only mock fixtures.
- Inspect lifecycle ordering (`tab_discarded`, `tab_replaced`, `tab_updated`,
  `tab_activated`, snapshots), tab ID replacement, discarded state, activation
  behavior and pending-operation confirmation.
- Identify and fix the actual root cause before changing UI behavior.
- Preserve active-tab discard guards, pinned discard behavior, stable IDs and
  existing wake-by-activation semantics.
- Add deterministic mock regression coverage plus a real Chromium integration
  test for externally discarded tabs woken through BloodyTabs.
- **Completed:** Root cause fixed for active/focused externally discarded tabs
  (activation/focus were no-ops, so extension 0.4.1 explicitly reloads a tab
  still discarded; active+discarded status displays Sleeping). Added Blood
  pending-wake regression, real Chromium
  `external_discard_wake_chromium_smoke.py`, and real TUI PTY coverage in
  `tui_stabilization_chromium_pty_smoke.py`. See `BUGS.md` BUG-029.

#### Milestone 8.2 — Project Foundations, Modularization and Open-Source Readiness

**Status: COMPLETE (MIT `LICENSE` added with copyright-holder placeholder tracked in Current Next Action)**

- **8.2.1 Architecture audit:** document current structure, boundaries, problems,
  proposed target structure, migration plan and risks in
  `docs/ARCHITECTURE.md`. Preserve completed history and outstanding future
  plans (Domain Tree, multi-browser, browser tab groups, action history,
  distribution).
- **8.2.2 Modularization:** organize Blood sources into clear
  `core/`, `domain/`, `protocol/`, `transport/`, `adapters/`, `platform/` and
  `ui/` folders; extract embedded mock adapter tests; split oversized
  operations/state/UI files; separate Blood tests into unit/protocol/mock/bench
  directories without behavior or protocol changes.
- **8.2.3 Open-source documentation and repository hygiene:** add `README.md`,
  `CONTRIBUTING.md`, `CHANGELOG.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`,
  `docs/ARCHITECTURE.md`, `docs/TESTING.md`, `docs/VERSIONING.md`,
  `docs/LICENSING.md`, `.editorconfig`, issue/PR templates and `.gitignore`
  updates. Keep documentation accurate to implemented behavior only.
- **8.2.4 Licensing audit and approval gate:** audited Blood toolchain/dependency
  licensing, extension dependencies and third-party notices; maintainer approved
  MIT and `LICENSE` was added with the exact placeholder
  `[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]` (no inferred copyright
  holder; 2026 matches first-publication history). Dependency/source/binary
  redistribution policy documented in `docs/LICENSING.md`; source repository
  currently redistributes no third-party components, so no bundled notice file
  is required yet. Copyright-holder confirmation remains pending before the
  license is finalized.
- **8.2.5 CI and quality gates:** add CI-safe workflow for Blood check, tests,
  lint, TUI/host builds, version validation, protocol compatibility, native
  host pipe tests and mock PTY smoke; document real-Chromium tests as local
  Linux/browser checks with temporary profiles.
- **8.2.6 Versioning and release management:** document SemVer policy,
  application vs extension vs protocol compatibility, changelog rules, tag and
  release checklist, version consistency script and future reproducible
  artifact workflow. Do not publish a release or create a tag without approval.
- **8.2.7 Performance sanity check:** compare post-refactor startup, idle CPU/RSS,
  input-to-render, search/sort, snapshot/event and metrics-collector baselines
  against the initial baseline; modularization must not introduce runtime
  overhead.

#### Milestone 8.3 — Selection lifecycle correctness

**Status: COMPLETE**

- Audit visual mode, Space marks, effective selection and pending/confirmed
  bulk operations across sort/filter/event/rebuild changes.
- Ensure actions auto-return to base mode only after completion, cancellation
  preserves correct pre-existing marks, partial failures report accurately and
  externally closed/replaced IDs never leave phantom selection.
- Cover hidden/filtered selections, duplicate action keys, browser
  disconnect/reconnect and destination disappearance.
- **Completed:** Replaced blanket `clear_selection` behavior with consumed-ID
  lifecycle tracking on single pending operations, bulk batches and move/
  reorder sequences (including replacement remapping and visual session
  tokens). Full success consumes only succeeded IDs and returns to base mode;
  partial success removes successful IDs and preserves failed/skipped
  selections as marks; total failure/cancel/pending preserve retryable
  selection; restore exits visual mode without clearing independent Space
  marks; unrelated marks stay untouched. Close/move overlays isolate keys,
  cancels preserve selection, repeated confirmation Enter/action keys cannot
  duplicate-dispatch or fall through, pending move targets reject duplicate
  overlays, and disconnect/reconnect/snapshot/external-closure/pending races
  keep stable selection IDs and clear status outcomes. Added focused
  deterministic coverage in `tests/unit/selection_lifecycle_tests.blood`,
  updated existing partial-failure expectations, and extended real Chromium
  PTY coverage for confirmation cancel + external closure pruning. See
  `BUGS.md` BUG-030/BUG-031 and `docs/SEARCH.md`.

#### Milestone 8.4 — Navigation improvements

**Status: COMPLETE**

- Improve large-list keyboard navigation and scroll predictability while
  preserving existing `j`/`k`, arrow, search and overlay behavior.
- Define and document deliberate movement/jump keys where useful (for example
  boundary/page movement) after inspecting current gaps; avoid accidental key
  conflicts with tab actions.
- Keep selection visible and stable across filtering, sorting, window
  boundaries, visual extension and terminal resizing.
- **Completed:** Audited existing `j`/`k`/arrows/search/overlay navigation and
  added non-conflicting `gg`/`G` + Home/End first/last jumps plus viewport-
  derived overlapping PageUp/PageDown movement shared with the real draw layout
  (including status-line and terminal resize changes). Visual navigation
  extends/shrinks stable-ID ranges through line/page/jump keys without exiting
  visual mode; Space marks remain independent. Filtering remembers the
  pre-filter cursor tab and restores it when search is cleared/edited empty,
  with explicit navigation/activation/click committing the chosen result and
  replacement/closure remapping or clearing safely. Search-mode and move-picker
  navigation are consistent and overlay keys stay isolated. Optimized selection
  union counting/IDs to avoid full-tab scans during visual navigation, added
  focused deterministic tests (`tests/unit/navigation_tests.blood`), a real PTY
  navigation smoke (`tests/integration/tui_navigation_mock_pty_smoke.py`), and
  repeatable 100–5000-tab navigation benchmarks (`tests/bench/navigation_bench_tests.blood`).
  See `BUGS.md` BUG-032/BUG-033 and `docs/SEARCH.md`.

#### Milestone 8.5 — Chronological sorting in both directions

**Status: COMPLETE**

- Add clear oldest-to-latest and newest-to-oldest chronological sorting based
  on available timestamps, in addition to preserving existing sort modes.
- Missing timestamps sort consistently last; ties use physical browser order
  and never mutate browser tab order or selection IDs.
- Document sort labels/keys/help and update search/sort tests and benchmarks.
- **Completed:** Audited timestamp semantics: chronological sorting uses the
  optional browser-supplied `last_accessed_ms` (`chrome.tabs.Tab.lastAccessed`
  in Chromium), not a creation timestamp, and never fabricates missing values.
  Preserved existing `Recent` newest-first meaning with clearer `recent ↓`
  label and added `Oldest` oldest-first `oldest ↑` immediately after it in the
  `n` cycle (`manual → name A-Z → name Z-A → domain → recent ↓ → oldest ↑ →
  pinned → active → manual`). Both directions use physical manual order as
  deterministic tie-breaker and place missing timestamps last (`Some(0)` valid).
  Sorting remains view-only: cursor/visual/Space-mark identities survive,
  pinned flags/order are untouched (only Pinned mode groups pinned tabs first),
  filtered/fuzzy results respect active mode, and no separators/creation-time
  mode were added. Audit found Chromium refreshes `lastAccessed` on
  activation/restore in authoritative snapshots while `tab_activated` carries
  no timestamp; no extra browser calls or fabricated timestamps were added
  (documented as BUG-035 deferred). Added `tests/unit/sort_tests.blood`,
  `tests/bench/sort_bench_tests.blood`, real Chromium
  `tests/integration/sort_timestamps_chromium_smoke.py`, updated existing
  cycle/PTY expectations and docs. See `BUGS.md` BUG-034/BUG-035 and
  `docs/SEARCH.md`/`docs/PERFORMANCE.md`.

#### Milestone 8.6 — Window separators

**Status: COMPLETE**

- Add clear visual separators between browser windows in the flat tab view,
  including pinned/sorted modes and wide/narrow layouts.
- Separators must not be selectable phantom tabs, must not break index labels,
  stable-ID selection, visual ranges, search/sort/actions or layout lint.
- Handle window creation/closure/move and sorted views incrementally without
  excessive redraws or allocations.
- **Completed:** Added compact one-line cached window section headers before
  each contiguous visible window run with stable `WINDOW <short id>` fallback
  labels (no fabricated titles; Chromium exposes no window title in the current
  protocol), visible/total tab counts, optional pinned counts, text `ACTIVE`
  markers using `window_focused`/active-tab fallback, and `continued` markers
  when a global sort splits a window into multiple runs. Preserved global sort
  semantics explicitly: only Manual order naturally forms contiguous window
  sections; other modes never reorder tabs by window merely for presentation.
  Headers never create selectable rows or alter stable cursor/visual/Space-mark
  identity; `j`/`k`/jumps skip headers and PageUp/PageDown follow cached display
  lines including headers. Window sections/display rows are derived caches
  rebuilt on tab/window/filter/sort events and rendering walks only the visible
  slice. No domain grouping, native tab groups or extra browser polling were
  added. Added `tests/unit/window_sections_tests.blood`,
  `tests/integration/tui_window_sections_mock_pty_smoke.py`,
  `tests/bench/window_sections_bench_tests.blood`, updated navigation/visual/layout
  expectations and documentation. See `BUGS.md` BUG-036, `docs/SEARCH.md` and
  `docs/PERFORMANCE.md`.

#### Milestone 8.7 — Move window picker consistency

**Status: COMPLETE**

- Make the `New Window` destination presentation consistent with existing
  window entries (clear window styling/ID/iconography rather than an
  inconsistent special-case row) while keeping it unmistakably new.
- Preserve target identity when windows close/open, bulk source/count display,
  single/bulk confirmation behavior and capability gating for older adapters.
- Verify navigation, Esc cancellation, narrow layout and real Chromium
  new-window moves.
- **Completed:** Unified existing-window and `New Window` destination rows with
  shared alignment, selection marker, stable identity, source/active context,
  cached tab/pinned metadata and responsive narrow-width columns (no fabricated
  window titles; Chromium keeps `WINDOW <short id>` fallback labels). Picker
  navigation supports `j`/`k`, arrows, `gg`/`G`, Home/End and picker-viewport
  PageUp/PageDown while consuming overlay keys without touching list selection.
  Live refresh preserves selected destination identity on window focus/pin/tab
  changes, updates active/count metadata, and explicitly falls back with a
  warning (or cancels) when the selected destination disappears instead of
  silently retargeting. Single/bulk moves skip tabs already in the destination
  and report the result clearly; sequential `MoveSequence` ordering, partial
  failure selection semantics, duplicate Enter/pending guards, disconnect safety
  and capability-gated `New Window` remain intact. Existing-window lookup and
  picker targets use cached window metadata rather than full tab scans.
  Added `tests/unit/move_picker_tests.blood`,
  `tests/integration/tui_move_picker_mock_pty_smoke.py`,
  `tests/bench/move_picker_bench_tests.blood`, updated existing move/PTY
  expectations, and re-ran real Chromium single/multi-window and new-window
  move suites. See `BUGS.md` BUG-037, `docs/SEARCH.md`,
  `docs/CHROMIUM.md` and `docs/PERFORMANCE.md`.

#### Milestone 8.8 — Performance baseline measurements (initial baseline recorded under original 8.7)

- Establish a repeatable baseline without inventing numbers: startup, idle
  CPU/memory, input-to-render latency, redraw count, search/sort latency,
  event/snapshot reconciliation, large tab collections and metrics collection
  overhead.
- Record exact commands, environment and measured results in repository
  documentation/tests so Milestone 9 can compare before/after changes.
- Do not optimize blindly inside Milestone 8; use findings to prioritize
  Milestone 9 work.
- **Initial baseline complete:** originally delivered as old Milestone 8.7;
  `tests/integration/performance_baseline.py`,
  `tests/bench/event_bench_tests.blood`, `tests/bench/search_bench_tests.blood`
  and `docs/PERFORMANCE.md` record measured startup/idle/input/search/sort/
  event/metrics-collector baselines. Redraw-count instrumentation and broader
  multi-browser/large-real-session scenarios remain before closing 8.8.

### Verified so far

- Milestone 8.1 fixed and verified with Blood regression + real Chromium
  external discard/wake integration + real TUI PTY.
- Milestone 8.2 architecture audit, modularization, open-source docs/CI,
  versioning policy and post-refactor sanity checks verified with `blood check`,
  `blood test`, `blood lint`, builds, protocol/native/mock integration tests,
  full local real-Chromium harness suite and measured performance comparison.
- Milestone 8.3 selection lifecycle correctness verified with `blood check`,
  `blood test` (full unit/protocol/mock/bench scope including new selection
  lifecycle regressions), `blood lint`, builds, protocol/native/mock
  integration tests, real Chromium stabilization PTY coverage and repeatable
  performance baseline comparison.
- Milestone 8.4 navigation improvements verified with `blood check`,
  `blood test` (including `navigation_tests.blood` and release navigation
  benchmark), `blood lint`, builds, mock and navigation-key PTY tests,
  protocol/native integration, real Chromium PTY regression suites and
  before/after performance comparisons recorded in `docs/PERFORMANCE.md`.
- Milestone 8.5 chronological sorting verified with `blood check`,
  `blood test` (including `sort_tests.blood` and release chronological sort
  benchmark), `blood lint`, TUI/host builds, mock PTY sort cycle, real Chromium
  sorting/timestamp integration and PTY regression suites, and recorded
  100–5000-tab benchmark results in `docs/PERFORMANCE.md`.
- Milestone 8.6 window sections verified with `blood check`, `blood test`
  (including `window_sections_tests.blood` and release window-section
  benchmark), `blood lint`, TUI/host builds, mock/window-section/navigation PTY
  tests, real Chromium PTY and metadata suites, and recorded 100/1000/5000-tab
  multi-window render/navigation/filter/sort measurements in
  `docs/PERFORMANCE.md`.
- Milestone 8.7 move picker verified with `blood check`, `blood test`
  (including `move_picker_tests.blood` and release move-picker benchmark),
  `blood lint`, TUI/host builds, mock move-picker/navigation/window-section PTY
  tests, real Chromium single/multi-window and new-window move suites, and
  recorded 1/5/20/100-window and 100/1000/5000-tab opening/navigation/destination
  switching/bulk-initiation measurements in `docs/PERFORMANCE.md`.
- Licensing: MIT selected by maintainer, `LICENSE` added with exact
  copyright-holder placeholder, dependency/source/binary notice policy audited
  and documented; copyright-holder legal name confirmation still pending.
- CI workflow audited (pinned Blood 0.0.23, build prerequisites, lock/check/test/
  lint/build/protocol/native-host/mock-PTY/release benchmark smoke); hosted CI
  could not be triggered in this environment because `gh` is unauthenticated;
  closest equivalent local and clean-worktree checks passed.
- Each remaining sub-milestone must leave the build, Blood tests, lint and
  relevant integration tests passing.

### Completion criteria

- [x] External discard/wake root cause reproduced and fixed with regression
      tests (mock + real Chromium).
- [x] Project foundations modularization, documentation, CI and quality gates
      implemented; MIT license file added with copyright-holder placeholder
      pending maintainer confirmation (8.2).
- [x] Selection lifecycle correctness audited and covered (8.3).
- [x] Navigation improvements implemented and tested (8.4).
- [x] Chronological sorting both directions implemented (8.5).
- [x] Window separators implemented without breaking selectable rows (8.6).
- [x] Move window picker consistent and covered (8.7).
- [x] Initial performance baseline recorded with repeatable commands/results
      (old 8.7; now 8.8 remaining redraw/broader scenarios).
- [x] Existing tab/multi-tab/visual/search/sort/metrics behavior preserved
      through remaining Milestone 8 changes.
- [x] `blood check`, `blood test`, `blood lint`, builds and integration tests
      pass for completed 8.1/8.2/8.3/8.4/8.5/8.6/8.7 work.
- [x] Git commit(s) created for completed work.

---

# Milestone 9 — Performance Engineering

**Status: COMPLETE — Milestones 9.1–9.5 complete**

### Objective

Make BloodyTabs feel instantaneous and keep its resource footprint low through
measured optimization, using the baseline established at the end of Milestone 8.

### Focus areas

- Profile rendering and redraws, including responsive resizing and large tab
  collections.
- Optimize input-to-render latency and retained-frame updates.
- Optimize fuzzy search, filtering and sorting (including chronological/window
  behavior added earlier).
- Reduce unnecessary allocations, copies and display-label formatting.
- Optimize event processing and snapshot reconciliation without weakening
  authoritative browser confirmation.
- Measure large tab collections (100/500/1000/5000+ tabs).
- Reduce idle CPU and memory overhead, including worker/polling behavior and
  metric-sampling lifecycle.
- Record before-and-after benchmarks for every substantive optimization.

### Performance work

Measure:

- Cold startup time.
- Warm startup time.
- Idle memory consumption.
- CPU usage while idle.
- Input-to-render latency.
- Browser event processing latency.
- Search performance.
- Rendering performance with large tab collections.
- Resource monitoring overhead.

### Optimization

Investigate:

- Incremental rendering.
- Event batching.
- Bounded message queues.
- Efficient tab indexing.
- Cached display labels.
- Allocation reduction.
- Efficient fuzzy search.
- Avoiding unnecessary full snapshots.
- Avoiding unnecessary redraws.
- Copy-on-write or borrow-friendly hot paths where supported by Blood.
- Avoiding repeated process/file scans outside active monitoring.

Optimize measured bottlenecks rather than guessing, and retain correctness and
honest metric scoping.

### Completion criteria

- [x] Performance baseline from Milestone 8 reproduced and compared (M9.1).
- [x] Major bottlenecks profiled (M9.1).
- [x] Measured optimizations implemented (M9.2–M9.5 complete).
- [x] Before-and-after benchmarks recorded for every optimization.
- [x] No regressions in correctness, async confirmation or UI behavior.
- [x] Large tab collections tested (100/500/1000/5000/10000-tab M9.1 baseline;
      revalidate after each optimization).
- [x] Idle overhead and input-to-render latency measured (M9.1).
- [x] Git commit(s) created for completed work (M9.1–M9.5).

#### Milestone 9.1 — Comprehensive Performance Audit and Profiling

**Status: COMPLETE**

- **Completed audit:** Inspected the hot paths in `core/state.blood`,
  `core/events.blood`, `core/operations.blood`, `core/selection.blood`,
  `core/move.blood`, `core/search.blood`, `core/metrics.blood`, `ui/app.blood`,
  `ui/input.blood`, `ui/resource_view.blood`, transport/IPC and mock runtime;
  added measurement-only Blood benchmarks, a real-PTY lifecycle/input/soak
  harness and a fake-bridge TUI IPC harness; reproduced the Milestone 8
  baseline and recorded all results/methodology/limitations in
  `docs/PERFORMANCE.md`.
- **Measured findings:** Snapshot re-application is quadratic (`infer_snapshot_replacements`
  O(n²); 5k tabs ~80 ms vs ~7 ms initial; 10k ~329 ms vs ~18 ms). Every tab
  event rebuilds all rows/labels and visible/window caches (5k event ~5 ms,
  10k ~11 ms; real IPC 5k event avg ~4 ms; 100-event burst ~335 ms). Sort/search
  over full lists costs ~2–16 ms at 5k–10k tabs depending on mode/shape.
  Stable-ID lookup is linear causing O(k×n) selection cleanup (256 marks
  3.9/7.4 ms at 5k/10k) and position-dependent move-picker latency. Full-list
  visual draw is 1.2/2.1 ms vs ~0.2–0.3 ms normal. Large snapshot protocol
  decode is 30–33 ms at 10k. Realistic resource metrics are already cheap;
  normal rendering is effectively flat across tab scales. PTY lone-Esc actions
  show ~26–29 ms terminal escape-disambiguation latency; mock shutdown waits
  ~34–50 ms due to a 50 ms worker timeout. Idle RSS/cpu/threads/fds are stable
  with zero idle output bytes in mock and fake-bridge sessions.
- **Deliverables:** `tests/bench/performance_audit_bench_tests.blood`,
  `tests/bench/performance_stress_tests.blood`,
  `tests/integration/performance_audit.py`,
  `tests/integration/performance_ipc_audit.py`, and the M9.1 evidence/plan
  section in `docs/PERFORMANCE.md`. No production optimization was performed
  in this audit milestone.
- **Evidence-backed priorities:** See M9.2–M9.5 below and the detailed ranking,
  evidence, complexity/risk and validation matrix in `docs/PERFORMANCE.md`.

#### Milestone 9.2 — Snapshot/event reconciliation and row-cache pipeline

**Status: COMPLETE**

- **Completed:** Replaced quadratic snapshot replacement detection with linear
  temporary ID sets + collision-free replacement candidate map; removed the
  full old-tab snapshot clone; added an unchanged-snapshot fast path that
  still preserves deferred cleanup/pending reconciliation; optimized
  `refresh_rows` with presence/rank maps and per-window label/lowercase
  computation; added incremental changed-field row updates and direct
  pin/discard/metrics/activation cache updates; avoided redundant mark pruning
  on non-removal events. Structural create/close/move/replace still use full
  reconciliation by design.
- **Measured results (preserved M9.1 baseline vs M9.2):** Snapshot reapply
  5000 tabs 79.1 ms → 2.36 ms (-97.0%), 10000 tabs 326.0 ms → 6.88 ms (-97.9%);
  changed snapshot 5000 68.8 → 6.17 ms, 10000 372.3 → 18.4 ms; 16-replacement
  snapshot 5000 1,093 ms → 10.7 ms (-99.0%), 10000 6,067 ms → 16.1 ms
  (-99.7%); row-cache 5000 4.59 → 2.60 ms, 10000 7.96 → 5.45 ms; changed-title
  `TabUpdated` 5000 4.93 ms → 16 µs and 10000 11.7 ms → 39 µs; pin/discard/
  metrics/activation events ~99%+ faster at 5000/10000; 100-event/5000-tab
  burst 561 ms → 0.27 ms (-99.95%), 1000-event burst 5.97 s → 11.9 ms
  (-99.80%); real fake-bridge 101-event burst 335.3 ms → 1.41 ms and event
  delivery 4.04 → 0.68 ms. Structural create/close/move remain ~3.8–10.9 ms at
  5k–10k and are documented as deferred. No event batching/coalescing added;
  protocol event decode was not the bottleneck and FIFO/confirmation semantics
  remain intact. Idle/input/memory tests show no regressions; snapshot ingest/
  protocol decode remains for M9.5.
- **Validation:** `tests/bench/reconciliation_bench_tests.blood`,
  `tests/unit/snapshot_reconciliation_tests.blood`, full existing unit/mock/
  protocol/move/selection/stabilization suites, all mock PTY suites, release
  audit benchmarks, real IPC/PTY audit harnesses and all real Chromium
  integration suites. See `docs/PERFORMANCE.md` M9.2 section for tables,
  commands, complexity changes, trade-offs and residual risks.

#### Milestone 9.3 — Stable-ID index, selection and visual membership

**Status: COMPLETE**

- **Completed:** Added persistent `tab_indices: Map<str,u64>` rebuilt/cleared
  with tabs during structural reconciliation (`refresh_rows`/`clear_tabs`);
  `find_tab_index` is now O(1) with defensive bounds/ID validation and replaces
  linear `find_tab_by_id` call sites. Selection pruning and consumed-ID cleanup
  compact in place in a single pass; visual-to-marks conversion uses temporary
  membership sets and index lookups; effective selection dedup/count use set
  membership; move physical ordering dedups with `Set<u64>` and uses O(1)
  lookups. Large-selection rendering builds temporary visible-row membership
  sets per frame (small selections keep direct checks) so rendered membership
  is O(1) per row without persistent selection-cache staleness risk.
- **Measured results (M9.2 baseline vs M9.3):** stable-ID lookup at end of
  10000 tabs 57.96 µs → 27 ns (~2100×); middle lookup 26.0 µs → 28 ns; move
  open at middle/end 99–162 µs at 5000–10000 tabs → ~3.6 µs constant; bulk
  64-ID order 2.19 ms → 15.1 µs at 10000 (-99.3%); full 10000-mark prune
  416.3 ms → 0.66 ms (-99.84%); visual-to-marks exit 608.3 ms → 2.19 ms at
  10000; full visual render 1.81 ms → 0.34 ms and full marked render 1.72 ms →
  0.50 ms at 10000. Structural event timings remained neutral within noise
  (~2.9–4.6 ms at 5000, ~8–13 ms at 10000); M9.2 non-structural event/snapshot
  gains preserved and TabUpdated burst improved further (1000-event/5000-tab
  11.9 ms → 1.25 ms). IPC RSS/mock idle RSS/startup/input all within shared-host
  variance (no material regression; one map entry per unique tab ID).
- **Validation:** `tests/bench/selection_index_bench_tests.blood`,
  `tests/unit/stable_id_index_tests.blood`, all existing unit/protocol/mock/
  selection/visual/move/snapshot/stabilization tests, mock PTY suites, M9.1/M9.2
  audit benchmarks, IPC/PTY/baseline audits and all real Chromium integration
  suites. See `docs/PERFORMANCE.md` M9.3 section for full tables, complexity,
  trade-offs and residual risks.
- **Deferred:** structural `TabCreated`/`TabClosed`/`TabMoved`/`TabReplaced`
  still use full row/visible reconciliation and can revisit incremental row
  splicing after M9.4/M9.5 if still a priority; direct standalone
  `is_visual_tab`/`is_marked_tab` calls remain O(k) (render path is optimized);
  visual range extension still materializes ranges per step.

#### Milestone 9.4 — Search, filter and sort hot paths

**Status: COMPLETE**

- **Completed:** cached exact query/SearchPlan reuse in `AppState` without
  caching tab-dependent results; precomputed per-window filter matches and
  cheap status/domain/window filtering before fuzzy scoring; fast empty-query
  path; tier-preserving scoring shortcuts (title dominance, URL-only
  substring scanning, early field exits, first/last-byte substring prechecks)
  and per-rebuild browser/status/window score preparation; compact title/domain
  prefix keys with exact byte fallback and lazily cached rank groups; sortedness
  prechecks to skip already-sorted sorts; explicit per-field query relevance for
  active-search `TabUpdated`/`TabPinned`/`TabActivated`/`TabDiscarded` events.
  Preserved exact match tiers/weights, deterministic ties, missing/zero
  timestamps, pinned/active/chronological ordering, stable selection and
  window-section behavior; no protocol or dependency changes.
- **Measured results (M9.1/M9.4 baseline vs M9.4, release 1000–10000 tabs):**
  multi-term/substring/subsequence/no-match search improved ~1.7–2.7× and
  repeated/typing improved ~1.7–2.2× at 5k–10k; browser ~1.4–1.5×, URL
  ~1.6–1.8×; long fuzzy 10k 9.94→4.64 ms, long URL 10.75→7.73 ms, domain text
  8.52→5.78 ms. Name/domain sorting improved ~2.0–3.8× at 5k–10k with exact
  tie semantics; chronological/pinned/active modes were neutral within shared
  host variance. Active-search irrelevant timestamp/audible events at 5000
  dropped ~1.4–1.5 ms→~1.1–1.4 µs, irrelevant pin toggles ~1.6 ms→~26 µs,
  while relevant title updates still re-rank (~1.66→0.95 ms). Simple operator
  filters and parse microbenchmarks stayed within shared-host noise; no
  benchmark-only hacks were added. Full tables/caveats/commands are in
  `docs/PERFORMANCE.md`.
- **Validation:** `tests/unit/search_sort_optimization_tests.blood` and
  `tests/bench/search_sort_bench_tests.blood` plus all unit/protocol/mock tests
  (244 passed), `blood lint` (0 findings), builds, version check,
  protocol/native-host/mock PTY suites, all 11 real Chromium suites, IPC/PTY/
  baseline audits, and M9.1–M9.3 search/sort, reconciliation and selection
  benchmarks.
- **Deferred/remaining:** structural lifecycle events still use full row/
  visible reconciliation; long cached-string scans and single-filter operator
  paths remain; lifecycle/shutdown, protocol/memory polish are M9.5.

#### Milestone 9.5 — Lifecycle, protocol/memory and polish

**Status: COMPLETE**

- **Completed:** added a strict single-pass `std.json.Pull` fast path for
  `tab_snapshot` envelopes with exact fallback to the existing generic decoder
  for unhandled/invalid shapes; byte-preserving validated forwarding in the
  native host (retaining capability rewrites); early skips in snapshot
  replacement inference for empty/same-ID-order snapshots; move-based compaction
  of oversized decoded tab vectors; exact-capacity row caches; release/trim of
  oversized row/map/visible/selection storage on significant shrink/clear; and
  wakeable mock shutdown via command-sink closure plus deadline-based worker
  waits (200 ms tick cap, ~5 idle wakes/s instead of 20/s). Lone-Esc timeout
  investigation confirmed the fixed private 25 ms `pkg/terminal` decoder
  constant with no application configuration; documented without hacks.
- **Measured results (pre-M9.5 vs M9.5):** 10k snapshot decode ~30.4 ms →
  ~9.4 ms (~3.2×); native-host 10k browser→TUI forward ~49.2 ms → ~24–27 ms;
  host shutdown ~3.2 ms; 10k apply initial ~13.3 → ~8.8 ms and unchanged
  reapply ~4.2 → ~2.6 ms; reconnect+changed-snapshot 10k ~20.9 → ~9.0 ms;
  1k real IPC reconnect avg ~7.38 → ~5.33 ms; retained estimated state at 10k
  ~12.67 → ~8.64 MB (-32%), fresh-process 10k RSS ~21.1 → ~17.3–18.0 MB;
  large→small replacement RSS 22.73→22.73 MB (unchanged) → 17.13→10.52 MB
  (-6.6 MB) with retained estimate 5.30 MB → 85 KB; cleared selection
  capacities 16,384 → 8; mock shutdown ~33.8–49.9 ms → 0.51–0.66 ms normal
  (0.86 ms after stress); IPC 10k snapshot ingest ~38.0 → ~22.7 ms and
  bridge shutdown ~8.2 → ~2.0 ms. Repeated reconnect cycles plateau at
  ~15.3 MB RSS (no unbounded leak); VmHWM remains historical peak. Escape
  latency remains ~26–28 ms legacy-mode decoder timeout.
- **Validation:** `tests/bench/protocol_lifecycle_bench_tests.blood`,
  `tests/unit/protocol_lifecycle_optimization_tests.blood`, fast/generic
  protocol equivalence tests, `tests/integration/performance_memory_audit.py`,
  `tests/integration/performance_host_audit.py`, all existing M9.1–M9.4
  benchmarks, full `blood check`/`blood test` (251 passed)/`blood lint`
  (0 findings), both builds, version check, protocol/native-host/mock PTY and
  all 11 real Chromium suites, IPC/PTY/baseline audits.
- **Deliberately deferred/remaining:** structural lifecycle events still rebuild
  rows/visible order; long-string search scans and generic non-snapshot protocol
  decoding remain; lone-Esc timeout remains dependency-owned; no heap-profiler
  attribution or multi-hour soak; resource metrics path remains opportunistic.
  Full M9 cumulative summary, caveats and commands are in
  `docs/PERFORMANCE.md`.

---

# Milestone 10 — Domain Tree and Group Operations

**Status: COMPLETE**

### Objective

Add a dedicated Domain Tree Mode without replacing or compromising the existing
Flat Mode.

### Confirmed behavior

- Domain Tree must be a separate view/mode.
- The existing flat tab list remains intact.
- Users can switch between Flat Mode and Tree Mode.
- Tree Mode groups tabs by registrable domain and supports expand/collapse,
  group selection and group-level operations.
- Native browser tab groups (Milestone 12) remain distinct from the virtual
  domain tree.

### Requirements

- Registrable-domain grouping (eTLD+1 where practical, with explicit handling
  for localhost/IP/file/internal URLs and unknown domains).
- Expand/collapse with predictable keyboard navigation and clear visual
  hierarchy.
- Group selection and group-level close, pin/unpin, discard and move using
  existing safety guards, confirmations and aggregate partial-failure reporting.
- Stable selection and filtering across mode switches, sort/search changes,
  external tab creation/closure/move/replacement and refresh events.
- Preserve Flat Mode behavior, visual selection, Space marks and existing
  keybindings; define mode-switch and tree keys without conflicts.
- Efficient incremental updates and caching for large tab collections; avoid
  rebuilding the entire tree or allocating unnecessary labels on every event or
  render.
- Resource-monitoring dashboard remains available and unaffected.
- Clear documentation/help for Tree Mode and group operation semantics.

### Completion criteria

- [x] Flat Mode and Tree Mode switchable with existing flat behavior preserved.
- [x] Registrable-domain grouping implemented with edge-case handling.
- [x] Expand/collapse and tree navigation work.
- [x] Group selection and group-level close/pin/discard/move implemented safely.
- [x] Stable selection/filtering across mode changes and live updates.
- [x] Incremental updates/caching keep large collections responsive.
- [x] Help/docs updated and tests cover mock + real Chromium.
- [x] Performance measured against Milestone 8/9 baselines.
- [x] Git commit(s) created.

### Implemented

- **Prerequisite fixes:** BUG-038 (browser metadata search invalidation) and
  BUG-039 (optional-index structural reconciliation) fixed with regression
  tests before building the tree; BUG-044 remains documented unchanged.
- **Domain identity (`domain/domain.blood`):** `std.url` URL/IDNA host
  normalization, curated multi-label public/private suffix table with
  deterministic fallback, explicit `localhost`, IPv4/IPv6, non-HTTP scheme, and
  `(no domain)` handling.
- **Derived model (`core/domain_tree.blood`):** browser-scoped stable group
  identities, groups for all tabs with visible filtered counts, flattened node
  cache, stable selection keys with filter restoration, collapsed set, and
  explicit invalidation. Pin/discard/active events update counts in place; URL
  changes within the same registrable domain do not rebuild groups; structural
  and domain changes rebuild lazily/while active; expand/collapse splices only
  the affected nodes.
- **Separate view (`ui/domain_tree_view.blood`, `ui/input.blood`):** file-
  explorer style domain folders with indented tab leaves, expand/collapse,
  group counts/pinned/sleeping/ACTIVE metadata, tree header/badge, responsive
  narrow rendering, tree-specific help/footer, isolated key dispatch, flat
  mode selection/marks preserved across `t`/`Esc` switching.
- **Group operations:** close, pin/unpin, discard and move reuse existing
  batch/confirmation/pending/move-sequence systems; 256-cap and partial
  failures are reported; `Space` marks all tabs in a domain (or one leaf) for
  existing bulk operations. Group actions operate on all tabs in the domain.
- **Search/sort integration:** existing query syntax/scoring/filtering rebuilds
  filtered tree membership; empty parent groups disappear; visible/total counts
  are shown; tabs inside groups follow existing sort modes; flat search/sort
  behavior is unchanged.
- **Coverage:** `tests/unit/domain_tree_tests.blood` (normalization, grouping,
  navigation, rendering, filtering, cache invalidation, group ops, 300-tab cap,
  randomized 160-step invariants), mock and real Chromium PTY smoke tests,
  `tests/bench/domain_tree_bench_tests.blood`, and docs including
  `docs/DOMAIN_TREE.md`. Actual measurements are recorded in
  `docs/PERFORMANCE.md`.

---

# Milestone 11 — Multi-Browser Architecture

**Status: COMPLETE**

### Objective

Evolve BloodyTabs into a unified TUI for Chromium, Firefox and Zen Browser
without hardcoding browser-specific logic into the application core.

### Architecture requirements

- Browser-neutral core with explicit browser adapter boundaries.
- Browser-instance identity so multiple browser instances can connect
  independently and coexist.
- Unified search and tab management across connected browsers.
- Capability-aware operations across browsers: perform an operation when the
  relevant adapter supports it; report unsupported operations accurately rather
  than hiding or faking success.
- Independent connection, reconnection, timeout and failure handling per
  browser instance; one browser failing must not freeze or corrupt others.
- Preserve existing Chromium integration, protocol compatibility,
  v1 extensions and mock tests; evolve protocol minimally and compatibly.
- Resource metrics remain scope-honest per browser/host; do not attribute one
  browser's totals to another.

### Firefox integration

Add Firefox without changing the core application.

Implement a Firefox-specific browser adapter using its supported extension and
native communication APIs using the same browser-independent protocol.

Requirements:

- Firefox tab discovery.
- Tab lifecycle events.
- Tab activation.
- Tab closure.
- Pin/unpin.
- Tab movement.
- Discard/wake where supported.
- Capability reporting.
- Error handling.
- Native Messaging integration.
- Real Firefox verification and clear reporting of unsupported operations.

### Zen Browser investigation and integration

Investigate whether Firefox and Zen Browser can share an adapter, accounting for
actual browser-specific differences rather than assuming identical APIs.

- Compare extension API support, native messaging host registration/paths,
  process model, window/tab/group behavior, discard/tab lifecycle behavior and
  capabilities in real Firefox and Zen builds.
- Decide and document whether a shared adapter with capability/profile
  detection or separate thin adapters is justified.
- Integrate Zen Browser with the same unified browser-neutral core and
  capability semantics.
- Add mock/deterministic fixtures where browser APIs permit, and real integration
  tests where available in the test environment; document what cannot be
  verified locally.

### Completion criteria

- [x] Browser-neutral core and adapter boundaries documented/implemented.
- [x] Browser-instance identity and multiple concurrent instance connections work.
- [x] Firefox adapter implemented and verified with real Firefox tabs.
- [x] Zen Browser adapter-sharing investigation documented and integration
      implemented where feasible.
- [x] Unified search/management works across connected browsers.
- [x] Capability-aware cross-browser operations report unsupported actions
      accurately.
- [x] Independent per-browser connection/failure handling tested.
- [x] Chromium remains functional and all prior tests pass.
- [x] Git commit(s) created.

### Implemented

- **Core identity/state:** added `core/browsers.blood` (`BrowserInstance`),
  per-instance capabilities/connection/focus/error/metrics/sampling state and
  browser-scoped tabs/windows/indices. Legacy single-browser mirror fields are
  preserved and synchronized for existing callers/tests. `browser_filter_id`
  supports per-instance UI filtering; tab/window IDs from different instances
  cannot corrupt each other even when raw IDs collide.
- **Source-aware events and snapshots:** `apply_envelope_from` /
  `apply_adapter_frame_from` attribute snapshots, capabilities, tab events,
  focus, metrics, errors and disconnects to their owning instance. Targeted
  snapshots replace only that instance's tabs; legacy untargeted snapshots still
  replace all tabs. A new browser ID while another instance remains connected is
  an additional instance; disconnect followed by restart replaces the old
  single instance compatibly.
- **Per-instance operations/metrics:** pending operations, move sequences and
  outbound targets own their browser ID; disconnect cancels/fails only that
  instance. Capability checks are per owning tab/browser. Mixed-browser bulk
  operations execute supported tabs and explicitly report skipped/unsupported/
  disconnected tabs while retaining selection. Metrics storage/sampling and
  dashboard mirror are per instance; sampling subscriptions are sent per
  supported connected browser.
- **Concurrent transport:** `transport/chromium_client.blood` now multiplexes
  multiple native-host Unix connections in one poller with independent
  input/output buffers and partial-write handling, learns `browser_id` from
  `browser_connected`, sends source-attributed UI messages and routes targeted
  TUI outbound commands per instance. Internal routing prefix never changes the
  v1 wire protocol. `main.blood` accepts `--multi` (legacy `--chromium` alias).
- **Protocol compatibility:** added optional omitted-when-unset
  `browser_connected.browser_family` field; all v1 payloads/errors/framing are
  compatible. `browser_family` fallback derives family from browser/adapter
  metadata for older adapters. Chromium also declares `chromium`; Firefox/Zen
  declare `firefox`/`zen`.
- **UI:** multi-instance count badge, `LINK n/m connected`, browser filter
  indicator and `b` cycling in flat/tree/visual/resource views, `[chr1]`/
  `[ffx2]` ownership badges on rows and Domain Tree groups so identical domains
  across instances are distinguishable; resource dashboard names current
  instance.
- **Firefox/Zen adapter:** shared `adapters/firefox/` Gecko MV3 extension
  (`background.scripts`, stable Gecko ID, permissions tabs/sessions/storage/
  alarms/nativeMessaging) with runtime `getBrowserInfo().zen` family detection,
  profile-scoped storage.local identity, Gecko pin/discard/restore behavior,
  reconnect/disconnect handling and no reliance on `tabs.onReplaced`. Setup:
  `docs/FIREFOX.md`, `docs/ZEN.md`, `scripts/install-firefox-host.sh`,
  `scripts/install-zen-host.sh`.
- **Real-browser verification:** `tests/integration/gecko_adapter_smoke.py`
  passed against real Firefox 162.0.2 and real Zen 1.28b (temporary extension
  via Marionette, real native host, BrowserConnected family/ID/capabilities,
  snapshot, tab creation/update, correlated snapshot request, pin command and
  event). `tests/integration/multi_browser_worker_smoke.py` passed with two
  concurrent bridge connections through the real TUI (simultaneous snapshots,
  filter cycling, targeted command routing, independent disconnect).
  `tests/integration/multi_chromium_profiles_smoke.py` verified two real
  headless Chromium profiles/extensions/native hosts connected simultaneously
  with distinct snapshots, `[chr1]`/`[chr2]` ownership badges and browser filter
  cycling.
- **Coverage/docs:** `tests/unit/multi_browser_tests.blood` covers identity,
  snapshots, duplicate IDs, source events, focus, disconnect isolation,
  per-instance capabilities/mixed skip reporting, filter/metrics isolation,
  per-tab search, Domain Tree badges and protocol `browser_family`/fallback.
  Updated `README.md`, `BUGS.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md`,
  `docs/PROTOCOL.md`, `docs/TESTING.md`, `docs/PERFORMANCE.md`,
  `docs/BROWSERS.md`, `docs/FIREFOX.md`, `docs/ZEN.md`, `docs/CHROMIUM.md`,
  `tests/integration/README.md` and version-check/protocol-compat scripts.
- **Compatibility gaps:** Zen default window-sync/workspace behavior
  (mirrored tabs, cross-window move ID changes, noisy events) is documented as
  experimental in `docs/ZEN.md` and BUGS.md; mixed cross-browser move/reorder
  skips tabs owned by another browser instance rather than pretending a window
  destination is shared. Per-instance resource metrics are shown for the
  selected/current instance, not as a combined cross-browser total.

---

# Milestone 12 — Native Browser Tab Groups

**Status: COMPLETE (Phases 1–4: protocol, core/mock, real Chromium/Firefox/Zen adapters, Native Groups TUI)**

### Objective

Support browser-native tab groups where the browser exposes them, while keeping
them distinct from BloodyTabs' virtual Domain Tree (Milestone 10).

### Requirements

- Discover and display native browser groups with their metadata/state where
  available.
- Create, rename and remove native groups where supported.
- Move tabs between native groups where supported.
- Browser-specific capability handling: unavailable operations fail clearly or
  stay hidden; never fabricate group support.
- Clearly distinguish native browser groups from virtual registrable-domain
  groups and support showing both without conflating their semantics.
- Preserve stable tab/group selection, filtering, move/reorder safety,
  confirmations and aggregate partial-failure reporting.
- Extend protocol/mock adapter minimally and compatibly; add capability flags
  and real Chromium tests (and Firefox/Zen where supported by their adapters).

### Progress

- [x] Phase 1 protocol/domain contracts (`NativeTabGroup`, palette, `Tab.group_id`, capability flags, group events/commands/errors, strict Blood + JS validation).
- [x] Phase 2 core/mock: browser-scoped state and reconciliation, pending group operations, capability gating, deterministic mock Chromium/Gecko behavior, group search filters, tests/benchmarks/docs. (Real adapter implementation completed in Phase 3 below.)
- [x] Phase 3 real Chromium/Firefox/Zen adapters: `tabGroups` permission + runtime capability detection (permission/no-permission verified), scoped metadata/membership snapshots, event mapping/ordering/intermediate convergence, all five commands with same-window validation/revalidation, structured error mapping and strict validation, real integration/performance harnesses, installation/compatibility docs. Verified on Chromium 159.0.8154.112, Firefox 162.0.2 and Zen 1.28b; Zen workspace mirroring remains experimental/BUG-056.
- [x] Phase 4 Native Groups TUI: separate `T` view with hierarchy, TUI-only vs native folding, search/sort/selection integration, capability-gated create/add/remove-tabs/rename/color/collapse/remove-group overlays, metadata-unavailable membership-only flow, ambiguous Zen-group blocking, honest empty/offline states, real Chromium/Firefox/Zen + mock/bridge PTY coverage, unit suite and 1,000/5,000/multi-browser performance measurements.

### Completion criteria

- [x] Native group discovery/display implemented for supported browsers.
- [x] Create/rename/remove group operations implemented where supported.
- [x] Move tabs between groups implemented where supported.
- [x] Capability handling and unsupported-browser reporting verified.
- [x] Native groups clearly separated from virtual domain tree in UI/docs.
- [x] Mock + real browser integration tests pass.
- [x] Git commit(s) created.

---

# Post-M12 Engineering Milestone 13 — Lifecycle and Resource-Bound Reliability

**Status: COMPLETE (stabilization; no feature milestone)**

- Resolved BUG-063: explicit browser Connected/Disconnected-grace/Retired
  lifecycle with monotonic deadlines, same-instance reconnect recovery, bounded
  retirement cleanup and duplicate-raw-ID isolation. Default grace 30,000 ms
  (`BLOODYTABS_DISCONNECT_GRACE_MS`, clamped 100–3,600,000 ms).
- Resolved BUG-064: hard bridge limits for live connections (default 16,
  `BLOODYTABS_MAX_BRIDGE_CONNECTIONS`, clamped 2–64) and per-connection queued
  outgoing bytes (default 2 MiB, `BLOODYTABS_MAX_BRIDGE_QUEUED_BYTES`, clamped
  4 KiB–64 MiB), bounded accept/outbound work, chunked input reads, existing
  16 MiB frame limit documented, slow-peer disconnect isolation and cleanup.
- Added deterministic Blood unit tests (`browser_lifecycle_tests.blood`,
  `bridge_limits_tests.blood`), framing boundary tests and controlled-socket
  PTY integration smokes; preserved protocol v1, multi-browser isolation, real
  Chromium/Firefox/Zen behavior and no new feature work. BUG-056 and BUG-057
  remain unchanged documented limitations. Planned Milestone 13 Action History
  and Undo remains PLANNED and was not started.

---

# Milestone 13 — Action History and Undo

> Historical planning record (deferred; see reconciled Roadmap §7/M20). This is not the completed post-M12 engineering M13.

**Status: PLANNED**

### Objective

Provide inspectable, reversible action history beyond the existing quick
closed-tab/window restoration.

### Confirmed key behavior

- `u` retains its existing closed-tab/window restoration behavior.
- `Shift+u` opens an action-history popup.
- The user selects an action to inspect and reverse.
- This is a future feature, not part of the immediate Milestone 8 work.

### Requirements

- Track reversible operations across single-tab, bulk, visual/multi-selection,
  move/reorder, pin/unpin, discard/wake and close actions where reversal is
  supported by the adapter.
- Record action metadata required for inspection: action type, affected stable
  IDs/titles/window/destination, timestamp/sequence, before/after state,
  partial-failure outcome and capability requirements.
- Implement `Shift+u` action-history popup with keyboard navigation, inspection
  details and explicit reverse confirmation.
- Preserve `u` restoration semantics and help/documentation distinctions.
- Handle external changes, missing/replaced IDs, closed windows, changed tab
  state and partial failures safely; never claim undo succeeded without
  authoritative browser confirmation.
- Avoid persistent storage/database unless separately justified; keep session
  history bounded and allocation-conscious.
- Coordinate with async pending-operation lifecycle to prevent duplicate
  dispatch or conflicting in-flight reversals.

### Completion criteria

- [ ] Existing `u` closed-tab/window restore behavior unchanged and verified.
- [ ] `Shift+u` action-history popup implemented and documented.
- [ ] Reversible actions tracked with inspectable details.
- [ ] Reversal implemented with authoritative confirmation and partial-failure
      reporting.
- [ ] External changes/replaced IDs/window closure handled safely.
- [ ] Mock + real browser tests cover success, failure, stale targets and
      duplicate dispatch.
- [ ] Git commit(s) created.

---

# Milestone 14 — Platform Support and Distribution

> Historical planning record (deferred; distribution/release readiness is now M18 and platform/polish items are split across M18/M21/long-term). Actual M14 was the cross-instance/workspace investigation.

**Status: PLANNED**

### Objective

Allow BloodyTabs to be launched conveniently from any workspace, support
platform-specific behavior where feasible, and prepare the project for daily use
and distribution.

### Cross-platform launcher and focus integration

Allow BloodyTabs to be opened globally from any workspace without depending on
one window manager or desktop environment.

The application must remain independent of the launch mechanism.

Implement platform adapters for:

- Global shortcut registration or integration.
- Opening the user's preferred terminal.
- Identifying the BloodyTabs window.
- Focusing the browser window.
- Workspace switching where supported.
- Returning to the previous application when BloodyTabs closes.

#### Linux

Investigate:

- Hyprland.
- KDE Plasma.
- GNOME.
- Other common window managers.

Do not hardcode Hyprland-specific logic into the core.

Provide documented manual shortcut configuration where universal registration
is unavailable.

#### macOS

Investigate:

- Supported global shortcut mechanisms.
- Terminal launching.
- Browser-window focus.
- Space switching limitations.

#### Windows

Investigate:

- Global shortcut mechanisms.
- Terminal launching.
- Browser-window focus.
- Virtual desktop behavior.

Windows support must be tested against the actual Blood toolchain and platform
APIs.

### Native host, browser and platform installation

- Extend native-host installation automation beyond the current Linux/Chromium
  scope to supported browsers/platforms where feasible.
- Browser extension packaging/installation instructions for Chromium, Firefox
  and Zen.
- Non-Linux native-host resource metrics/platform collectors where justified
  and feasible, preserving honest unavailable states.
- Platform-specific shortcuts/terminal integration documentation.

### Configuration and UI polish

Consider preserving existing planned polish/configuration tasks:

- Themes.
- Configurable colors.
- Compact and detailed layouts.
- Browser indicators across multi-browser instances.
- Favicon support where practical.
- Better status indicators.
- Optional detail pane.
- Optional command palette.
- Configuration file.
- Persistent preferences.
- Configurable keybindings where it improves discoverability without breaking
  existing defaults.

### Release and packaging

Prepare BloodyTabs for actual daily use and distribution.

Deliverables:

- Installation instructions.
- Build instructions.
- Configuration documentation.
- Browser extension installation instructions.
- Native Messaging registration instructions.
- Platform-specific launcher instructions.
- Troubleshooting guide.
- Architecture documentation.
- Supported browser/platform matrix.
- Versioned release artifacts.

Quality checks:

- Fresh installation.
- Clean startup.
- Browser connection and reconnection.
- All supported operations.
- Error handling.
- Shutdown and terminal restoration.
- Platform-specific behavior.
- Performance regression checks.

### Completion criteria

- [ ] Platform abstraction defined.
- [ ] Linux launcher/global shortcut implemented and tested.
- [ ] macOS support investigated and implemented where feasible.
- [ ] Windows support investigated and implemented where feasible.
- [ ] Browser focus/workspace switching works where supported; unsupported
      behavior documented.
- [ ] Installation/packaging supports documented browser/platform targets.
- [ ] Configuration/UI polish tasks reconciled and implemented where planned.
- [ ] README complete.
- [ ] Installation documented.
- [ ] Browser setup documented.
- [ ] Platform setup documented.
- [ ] Release build tested.
- [ ] Known limitations documented.
- [ ] Versioned release created.
- [ ] Git commit(s) created.

---

# Development Rules

## Blood-first development

Blood is the primary application language.

Do not move application logic into another language because it is more familiar or convenient.

Before using an unfamiliar Blood feature:

1. Read the official documentation.
2. Inspect installed examples.
3. Verify the actual API.
4. Test the smallest example.
5. Integrate it into BloodyTabs.

Keep the compiler version pinned once a working baseline is established.

## Architecture

Keep these layers separate:

1. Application core.
2. Browser protocol.
3. Browser adapters.
4. Platform adapters.
5. Terminal UI.

The core must not directly depend on Chromium, Firefox, Hyprland or a specific terminal emulator.

## Performance

Performance is a project-wide requirement. Every milestone must account for CPU,
memory, rendering, input latency, allocation overhead and large tab
collections; Milestone 9 provides dedicated baseline/optimization work but is
not the only milestone responsible for performance.

- Avoid busy loops.
- Prefer event-driven updates.
- Avoid unnecessary allocations in hot paths.
- Cache tab state.
- Use incremental rendering.
- Keep I/O out of blocking UI operations.
- Avoid excessive browser polling.
- Measure before optimizing.
- Record repeatable before-and-after benchmarks for substantive changes.

## Git

Git commits are mandatory at every completed milestone.

Use Conventional Commits.

Examples:

- `feat(tui): implement native tab interface`
- `feat(protocol): define browser communication protocol`
- `feat(chromium): connect browser tab events`
- `feat(tabs): implement tab management commands`
- `perf(search): optimize fuzzy filtering`
- `fix(platform): handle browser window focus`

Before each commit:

1. Inspect `git status`.
2. Review `git diff`.
3. Run relevant tests and checks.
4. Stage only relevant files.
5. Create a descriptive commit.

Never:

- Force-push.
- Rewrite published history.
- Use destructive Git commands without approval.
- Discard unexpected user changes.
- Commit secrets or personal browser data.
- Claim a milestone is complete without testing it.

After each task, report:

- Files changed.
- Tests executed.
- Test results.
- Commit hash.
- Commit message.
- Remaining uncommitted changes.

## Milestone discipline

Implement one milestone at a time.

Do not start later milestones prematurely.

Each milestone must preserve existing functionality.

If a feature cannot be implemented using the current Blood capabilities, investigate the limitation and explain it before introducing another language or dependency.

---

# How to Run and Inspect BloodyTabs

Run commands from the project root.

## Launch the application

```bash
blood run
```

Or build and execute:

```bash
blood build
./bloodytabs
```

## Run checks

```bash
blood check
blood test
blood lint
blood build
```

## Inspect the latest changes

```bash
git status
git diff
git diff --stat
```

## Inspect recent commits

```bash
git log --oneline --decorate -10
```

## Inspect the latest commit

```bash
git show --stat HEAD
git show HEAD
```

## Compare against the previous milestone

```bash
git diff HEAD~1..HEAD
```

## Run the application after every UI change

```bash
blood run
```

Verify the actual interface and keyboard interactions, not just compilation.

---

# Current Next Action

Milestone 17 is complete (see `docs/M17_END_TO_END_RELIABILITY_AUDIT.md` and
commit `ea1cf11`). BloodyTabs is in pre-release development at `0.1.0`; no tag
or release artifact has been published. **M18 — Release Readiness and
Production Hardening engineering verification is complete for the available
Linux environment and project licensing/notices are finalized from pinned
evidence, but M18 overall is INCOMPLETE and not release-ready**:
installer hardening, JSON manifest validation, diagnostics, deterministic
packaging tooling, real-browser temporary-profile install/upgrade/uninstall
verification, clean-checkout build/test/lint/CI validation, deterministic
packaging reproducibility, license/notice finalization and provenance
investigation, CI checks, troubleshooting guide, and documentation corrections
are implemented/verified; signed distribution, actual release artifact/tag/
publication approval, and final notice-scope limitations remain (see
`docs/M18_RELEASE_READINESS_AUDIT.md` §18–§19). Do not mark M18 complete or
start M19–M21 release feature work without resolving the blockers and
maintainer decisions below.

Also completed since the M18 verification: **M19 Phase 1 TUI usability
investigation** is complete as a documentation-only audit, **M19 Phase 2 fixed
BUG-082** (short-terminal modal safety), **M19 Phase 3 fixed
help/footer/key/search consistency** (M19-F02/F03/F04/F10), **M19 Phase 4
fixed responsive layout/footer/status consistency and selection visibility**
(M19-F05/F06/F08), **M19 Phase 5 fixed multi-browser identity/filter/
roster/window/move discoverability** (M19-F07/PI-09), **M19 Phase 6 fixed
Domain Tree/Native Groups hierarchy clarity** (M19-F09) while evaluating PI-07
and retaining the expanded default, and **M19 Phase 7 completed the
accessibility/terminal-compatibility scope** (M19-F11 shape markers/legends,
CJK/combining width budgeting, NO_COLOR/monochrome verification, unused mouse
capture disabled, terminal assumptions documented) while evaluating PI-05/
PI-06/PI-10 and deferring theme/ASCII preferences, broad optional mouse and
per-view sorts to explicit M20/M21/maintainer decisions. Deterministic unit,
mock/bridge/NO_COLOR/Unicode PTY and performance regression coverage added;
see `docs/M19_TUI_USABILITY_INVESTIGATION.md` §10.1–§10.6 and `BUGS.md`
BUG-082 (fixed — M19 Phase 2). **M19 overall is COMPLETE (Phases 1–7); M18
release blockers remain unchanged and M18 is not complete/release-ready.**
This does not alter any M18 release blocker or approval requirement above.

Also completed: **M20 product-direction/UX/architecture investigation** is
complete (`docs/M20_PRODUCT_DIRECTION_INVESTIGATION.md`, commit `75d7c86`):
it reconciles M19 PI-01–PI-11, classifies all 21 existing issues with
current-code/test/PTY evidence, documents the browser capability matrix and
seven target wireframes, and defines the M20/M21/M22+ priority matrix,
unresolved maintainer decisions and staged roadmap. **M20 Phases 1–3 are
IMPLEMENTED AND VERIFIED** (report §9–§11): Phase 1 delivered Backspace
edit/empty-exit with cursor/filter/modal preservation, deterministic Escape
priority transition table, search result `ACTIONS` mode via `Tab` preserving
Enter activation and non-activating actions, and Domain Tree visual/multi-
selection parity; Phase 2 delivered bottom-only Search/filter with no idle
search row, footer browser roster and boundary identity, automatic metric-
column visibility, non-manual `Win` window ownership without repeated headers,
clear local-window labels, one-cell ASCII `+ New Window`, indentation-only
hierarchy, default-collapsed Tree/Native branches, H/L all controls and filter
auto-reveal/manual restore with selection preservation; Phase 3 delivered
probed non-activating background wake on Chromium/Firefox/Zen via existing
`set_discarded`, explicit scope-labelled close confirmations, context-gated
Native footer `c`/`a`/`d` hints (PI-04 resolved), and Flat same-window native-
group/`+ New Group` move destinations with ownership/ambiguity/pending/retry
guards, plus reproducible real-browser wake/group-move probes and Phase 3
unit/PTY/benchmarks. New Phase 1–3 unit and mock/bridge PTY fixtures added;
Help/README/DOMAIN_TREE/NATIVE_GROUPS/SEARCH/TESTING/M20 report/ROADMAP updated;
benchmarks compared against prior baseline; `BUGS.md` unchanged; no protocol,
config, benchmark directory, media/copy, mouse or release artifacts were
added. **M20 is complete; M21 and M22+ have not started.** The subsequent
**Post-M20 Stabilization + Correctness Recovery** phases are complete
(`docs/STABILIZATION.md`): safe background single/bulk/group undo + `U` direct
restore with vanished-window relocation and partial-failure history retention,
bulk background wake, Search Enter focus/action completion/Esc priority, one
`●` marked/unmarked state with whole group/window toggles, restrained stable
browser-instance accents, `is:idle`, Ctrl+Tab/bracket recent TABS, per-view
sorting with Domain Tree group count, capability matrix, Zen single-window
restore with multi-window refusal, and expanded unit/PTY/mock/real-browser
coverage. Protocol v1 and all existing M18/M19 records, blockers, deferred
workflows and `BUGS.md` entries are preserved; BUG-056/065 remain
open/experimental and whole-group move/close-window/general action-history stay
deferred.

Release blocker reminders: project `LICENSE` is finalized MIT (Copyright (c)
2026 Hamzah Shahbaz Khan) and `THIRD_PARTY_NOTICES.md` is present; keep packaging
refusal gates for placeholder/missing/empty notices and document final
stripped-link-map/notcurses-NOTICE limitations. Review completed clean-checkout
engineering/performance verification and obtain explicit release sign-off;
resolve Firefox/Zen signed-XPI distribution and release version/tag decisions;
do not create/publish artifacts without approval; keep BUG-056/BUG-057/BUG-065
documented and Zen experimental. Preserve all completed M1–M19 behavior, the
M20 Phase 1 interaction/selection contract, protocol v1 compatibility, M13
lifecycle/resource bounds, M15 Zen snapshot safety, M16 adapter semantics and
M17 reliability invariants.
