# .kiro/

This folder mirrors the structure of a Kiroween 2026 (Resurrection + Costume Contest) submission.
The `KIRO` tab inside the app opens these files exactly as they sit on disk.

## Layout

    .kiro/
    |-- specs/
    |   `-- app-spec.md        requirements, acceptance criteria, tasks
    |-- steering/
    |   `-- theme.md           theme rules included in every task
    `-- hooks/
        |-- exorcise-guard.json  checks ghost records against the spec (fileEdited)
        |-- hex-seal.json        manual seal verification (userTriggered)
        `-- spec-sync.json       checks tasks against spec changes (fileEdited)

## Flow

1. `steering/theme.md` is always in context and pins the color, copy and prohibition rules.
2. The acceptance criteria in `specs/app-spec.md` (AC-1 to AC-12) decide whether the implementation passes.
3. Hooks watch for file changes and ask the agent to check them.
4. When the work is done, the task checklist in section 8 is updated.

## Notes

- This app is a simulation. No command terminates a real process.
- It uses no external network. A single file is the whole build.
