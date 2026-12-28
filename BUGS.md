# BloodyTabs Bug Backlog

Status values: `open`, `investigating`, `fixed`, `deferred`.

Severity values:

- **P0 — Critical:** wrong tab closed/moved/modified, data loss or dangerous
  state corruption, crashes or unrecoverable failures, security/permission
  problems.
- **P1 — Functional:** incorrect keyboard behavior, search or selection bugs,
  incorrect displayed state, inconsistent operations, broken navigation.
- **P2 — UX and polish:** visual imperfections, spacing/layout issues,
  interaction preferences, presentation issues.

Most Milestone 4 bug reports are intentionally deferred to a dedicated
stabilization milestone; Milestone 5 work does not silently expand into a
general bug-fixing pass.

## Reported issues

### BUG-001 — Tab identity behavior reported as "Tab ID not changing"

- **Description:** User report: "Workings: Tab ID not changing" (reported
  wording preserved; needs a concrete reproduction to disambiguate whether a
  tab identifier was expected to change, stay stable, or remap).
- **Expected behavior:** Tab identifiers should remain consistent across
  operations and accurately follow browser-side tab replacement.
- **Actual behavior:** User reported tab ID behavior not changing as expected.
- **Severity:** P1 — Functional
- **Affected component:** Chromium adapter tab identity / core model
- **Status:** open

### BUG-002 — Tab reordering does not work

- **Description:** User report: "reording not workign".
- **Expected behavior:** Reordering tabs through the TUI should update the
  visible order and/or browser tab order as supported by the adapter.
- **Actual behavior:** User reported that reordering is not working.
- **Severity:** P1 — Functional
- **Affected component:** TUI navigation / model / Chromium adapter
- **Status:** open

### BUG-003 — Space multi-selection should use a visual-mode interaction

- **Description:** User report: "space thing is not good instaed it should be
  visual mode".
- **Expected behavior:** Selection should provide a clear visual-mode style
  interaction rather than only a direct Space toggle.
- **Actual behavior:** Space toggles stable-ID mark selection directly.
- **Severity:** P2 — UX and polish
- **Affected component:** TUI selection interaction
- **Status:** open

### BUG-004 — Move should support creating a new window and moving to it

- **Description:** User report: "should create a new window and move to it".
- **Expected behavior:** The move flow should allow creating a new browser
  window and moving the selected tab into it.
- **Actual behavior:** The move picker lists only existing destination windows
  other than the source window.
- **Severity:** P2 — UX and polish (feature interaction gap)
- **Affected component:** Move overlay / core operations / Chromium adapter
- **Status:** deferred

### BUG-005 — Chromium memory and CPU columns are not populated

- **Description:** User report: "memory and cpu display".
- **Expected behavior:** Resource columns should show real browser resource
  values when the browser exposes them.
- **Actual behavior:** Chromium reports `resource_metrics: false`; the TUI
  displays `—` rather than fabricating per-tab values.
- **Severity:** P2 — UX and polish
- **Affected component:** Resource metrics / Chromium adapter
- **Status:** deferred (Milestone 6 — Resource Monitoring)

### BUG-006 — Better sorting modes are needed

- **Description:** User report: "better sorrings".
- **Expected behavior:** Provide useful, predictable sort modes beyond
  manual/name ordering.
- **Actual behavior:** Previously only Manual, Name A-Z and Name Z-A were
  available.
- **Severity:** P2 — UX and polish
- **Affected component:** TUI / model sorting
- **Status:** fixed — Milestone 5 adds Domain, Recent, Pinned and Active sort
  modes with deterministic ties and stable selection.

### BUG-007 — Sleep/discard does not sleep any tab

- **Description:** User report: "sleep bugs not sleeping any tab".
- **Expected behavior:** Pressing `s` on an eligible inactive tab should
  discard/sleep it and confirm the new state from browser events.
- **Actual behavior:** User reported no tab being put to sleep.
- **Severity:** P1 — Functional
- **Affected component:** Discard operation / Chromium adapter
- **Status:** open — needs reproduction during the stabilization milestone.

### BUG-008 — Enter does not switch the desktop workspace and focus there

- **Description:** User report: "enter does not take me to the workspac eand
  focurs there. but to be honest is it even possible in hyprland".
- **Expected behavior:** Activating a tab should focus its browser window and,
  where supported by the desktop environment, switch to that window's
  workspace.
- **Actual behavior:** Enter activates the tab and focuses the browser window,
  but does not switch the compositor/workspace to it.
- **Severity:** P1 — Functional
- **Affected component:** Platform/window-manager focus integration
- **Status:** deferred (platform integration; environment-dependent)

## Known limitations observed in code and tests

These are not confirmed defects; they are honest current limitations recorded
for follow-up planning.

- Bulk move is not implemented; only single-tab move is available.
- Configurable keybindings and a command palette are not implemented.
- Platform/window-manager focus switching is not implemented; only Chromium
  browser-level window focus is requested.
- Chromium does not expose per-tab memory/CPU metrics through the extension
  APIs; those columns remain unavailable rather than estimated.
- Native host installation automation targets Linux/Chromium.
