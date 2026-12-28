# BloodyTabs Development Skill

## Before every task

1. Read AGENTS.md.
2. Read this skill.
3. Inspect the existing implementation.
4. Identify the current milestone.
5. Read the relevant Blood documentation.
6. Confirm API signatures before implementation.

## Blood references

Use the installed compiler as the source of truth:

- blood guide
- blood guide language
- blood guide ui
- blood guide effects
- blood guide bytes
- blood guide ffi
- blood guide perf
- blood guide traps

Also read the official Blood skill:
https://github.com/anomalyco/blood/blob/dev/skills/blood/SKILL.md

## Implementation workflow

For each task:

1. State the smallest useful implementation.
2. Identify affected modules.
3. Implement only that scope.
4. Add tests for behavior.
5. Run focused tests.
6. Report files changed and test results.
7. Identify remaining limitations.

## Repository structure

Read `docs/ARCHITECTURE.md` for the current module tree and dependency
direction. Production Blood sources live under `core/`, `domain/`, `protocol/`,
`transport/`, `adapters/` and `platform/`; TUI code lives under `ui/`. Blood
tests are separated into `tests/unit/`, `tests/protocol/`, `tests/mock/` and
`tests/bench/`; Python integration/PTY/browser harnesses live in
`tests/integration/`. Docs are in `docs/` and project policies in root
`README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md` and
`docs/VERSIONING.md`.

## Application boundaries

The core application owns:

- Tab data model
- Selection
- Search
- Sorting
- Keybindings
- UI state
- Browser-independent commands
- Browser protocol abstraction

Browser adapters own:

- Querying browser tabs
- Receiving tab lifecycle events
- Activating tabs
- Closing tabs
- Pinning tabs
- Moving tabs
- Discarding tabs
- Browser-specific metadata

Platform adapters own:

- Global shortcuts
- Opening the terminal application
- Focusing browser windows
- Workspace integration

## Browser protocol

Use a versioned, documented protocol.

Every message should have:

- Protocol version
- Message type
- Request identifier when applicable
- Payload

Handle:

- Unknown message types
- Invalid JSON
- Missing fields
- Disconnected browser
- Stale tab identifiers
- Timeouts
- Unsupported capabilities

Do not block the TUI waiting for a browser response.

## Resource monitoring

Treat metrics as capabilities, not assumptions.

For every metric, record:

- Value
- Unit
- Measurement scope
- Timestamp
- Availability
- Whether it is estimated

Never map a browser process measurement to every tab as if
each tab independently consumes that amount of memory.

## Performance

Prefer:

- Event-driven state updates
- Bounded message queues
- Cached tab records
- Incremental rendering
- Reusable buffers where appropriate
- Minimal allocations in hot paths

Avoid:

- Busy loops
- Unbounded polling
- Repeated full tab-list requests
- Unnecessary cloning
- Blocking I/O in the render loop

## Definition of done

A feature is complete only when:

- It works in the actual application.
- Errors are handled.
- Relevant tests pass.
- No unsupported API assumptions remain.
- Documentation reflects actual behavior.
