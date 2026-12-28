This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.

## Git and Version Control — Mandatory

Git is part of the development workflow, not optional.

### Initial setup

- Initialize Git if the repository is not already initialized.
- Ensure `.gitignore` excludes build artifacts, temporary files,
  editor state, local configuration and generated binaries.
- Never commit secrets, credentials, browser profiles or personal data.
- Keep the repository clean and organized.

### Commit policy

The agent MUST create Git commits at meaningful milestones.

Before committing:

1. Inspect `git status`.
2. Review the changes with `git diff`.
3. Run relevant tests and compiler checks.
4. Ensure no generated binaries, secrets or unrelated files are staged.
5. Stage only the files belonging to the completed task.
6. Create a descriptive commit.

Use Conventional Commits:

- feat: new functionality
- fix: bug fixes
- refactor: structural changes
- perf: performance improvements
- test: tests
- docs: documentation
- build: build system or tooling

Examples:

- feat(tui): implement initial tab table
- feat(search): add interactive fuzzy filtering
- feat(chromium): connect browser tab events
- fix(tui): restore terminal state on exit
- perf(tui): reduce unnecessary screen redraws

### Commit frequency

- Commit after each independently working milestone.
- Commit small, logically complete features when appropriate.
- Do not accumulate large, unrelated changes in one commit.
- Do not create empty commits.
- Do not commit broken or untested implementations as completed work.

### Safety rules

- Never use `git reset --hard` without explicit user approval.
- Never use `git clean -fd` without explicit user approval.
- Never force-push.
- Never rewrite published history.
- Never amend existing commits unless explicitly requested.
- Never discard user changes.
- Never commit directly over an unexpected dirty working tree.

### Reporting

After each task, report:

- Files changed.
- Tests and checks performed.
- Whether they passed.
- Commit hash.
- Commit message.
- Remaining uncommitted changes, if any.

If a task cannot be committed safely, explain why.
Run `blood check` and `blood test` after edits (both auto-sync disk).
