# NecroTerm 94 — App Spec

| Field | Value |
| --- | --- |
| Spec ID | KIROWEEN-1994-001 |
| Revision | 3 (final) |
| Status | EXORCISED — implemented |
| Category | Kiroween Resurrection + Costume Contest |
| First written | 1994-10-31 23:59 |
| Resurrected | 2026-12-02 |

## 1. One-line definition

A CRT terminal workbench that resurrects an MS-DOS terminal shut down in 1994 and digs out the ghost processes still running inside it.

## 2. Problem

Legacy code is never deleted. It stays in the process table under a different file name,
holding onto memory, ignoring termination signals, and still writing the same 30-year-old log.
NecroTerm 94 turns that debris into an interface called "ghosts" and lets the
user exorcise them by hand.

## 3. User stories

US-1  As a user, I want to type commands into the terminal and see the list of ghost processes.
US-2  As a user, I want to pick one ghost and read its state, memory and last log.
US-3  As a user, I want to run the exorcism ritual, free the ghost and get feedback right away.
US-4  As a user, I want to open the .kiro folder and see which spec and hooks built this app.
US-5  As a user, I want to break the seal with a mini puzzle that decodes hex within 30 seconds.
US-6  As a user, I want to change the screen theme (phosphor green / amber) and the CRT effect to my taste.

## 4. Acceptance criteria (EARS)

AC-1  WHEN the user types `help` THEN the system prints every available command with a one-line description.
AC-2  WHEN the user types `ls` THEN the system shows the virtual root and the `.kiro` subtree as a tree.
AC-3  WHEN the user types `cat <path>` THEN the system prints that file verbatim, and for a missing file suggests the closest path.
AC-4  WHEN the user types `scan` THEN the system detects 7 ghost processes and refreshes the process table within 1.2 seconds.
AC-5  WHEN the user types `exorcise <pid>` THEN the system prints the exorcism sequence and sets that process to EXORCISED.
AC-6  WHEN the user tries to exorcise an already freed pid THEN the system reports "already freed" and leaves the state unchanged.
AC-7  WHEN the user types `theme green` or `theme amber` THEN the system switches the phosphor color immediately and saves the choice.
AC-8  WHEN the user types `crt off` THEN the system turns off scanlines, flicker and vignette and raises text contrast.
AC-9  WHEN the user answers a puzzle correctly THEN the system adds souls according to the time left and the combo.
AC-10 WHEN the remaining time reaches 0 THEN the system shows the result screen and updates the best record.
AC-11 WHEN the user frees every ghost THEN the system prints the ending sequence.
AC-12 WHEN the screen width is 920px or more THEN the system lays out the terminal and the work panel in two columns.

## 5. Screen structure

    +--------------------------------------------------+
    |  APP BAR   NECROTERM 94   [GRN][AMB][CRT][♪]     |
    +---------------------------+----------------------+
    |  TERMINAL                 |  WORKBENCH           |
    |  C:\NECRO94> _            |  GHOSTS / .KIRO / HEX|
    |                           |                      |
    +---------------------------+----------------------+
    |  TAB BAR (switches between 4 tabs on mobile only) |
    +--------------------------------------------------+

Mobile (portrait): one panel at a time. Switch with the bottom tab bar.
Desktop/tablet (landscape): terminal always on the left, the selected work panel on the right.

## 6. Command contract

| Command | Argument | Behavior | On failure |
| --- | --- | --- | --- |
| help | [command] | full command list / detail for one command | unknown command hint |
| ls | [path] | virtual file system listing | "no such directory" |
| cat | <path> | print the file verbatim | suggest a close path |
| scan | - | ghost detection sequence | - |
| ps | - | print the process table | - |
| exorcise | <pid> | run the exorcism ritual | no such pid / already freed |
| theme | green\|amber | switch the phosphor color | print usage |
| crt | on\|off | toggle the CRT effect | print usage |
| sound | on\|off | toggle the beep | print usage |
| kiro | - | summary of .kiro spec, steering and hooks | - |
| hex | - | open the HEX EXORCISM panel | - |
| clear | - | clear the terminal | - |
| reset | [--force] | clear saved state | print the confirmation line |

## 7. State model

    [DORMANT] --scan--> [HAUNTED] --exorcise--> [SEALING] --1.4s--> [EXORCISED]
                            |                                          |
                            +--(PID 4096 sealed)--> [SEALED] --souls>=3--> [EXORCISED]

- Saved keys: `necroterm94:exorcised`, `necroterm94:best`, `necroterm94:souls`, `necroterm94:theme`, `necroterm94:crt`, `necroterm94:sound`
- The boot log goes to `sessionStorage` only, so a revisit does not repeat it.
- Saved values are kept per item. Never overwrite a whole array at once.

## 8. Implementation tasks

- [x] T1  CRT bezel + scanline + flicker layers
- [x] T2  phosphor green / amber theme token switching
- [x] T3  command parser + history + tab completion
- [x] T4  virtual file system and `.kiro` viewer
- [x] T5  ghost process table + live memory/CPU sparklines
- [x] T6  exorcism sequence and glitch feedback
- [x] T7  HEX EXORCISM 30-second puzzle (decode / address match)
- [x] T8  mobile tab bar + desktop two columns + safe-area padding
- [x] T9  ending sequence and best-score saving

## 9. Kiro usage record

- `.kiro/steering/theme.md` — theme and copy rules included in every task
- `.kiro/specs/app-spec.md` — this document. Requirements → acceptance criteria → tasks, in that order
- `.kiro/hooks/exorcise-guard.json` — when a ghost record file changes, has the agent check it against the spec
- `.kiro/hooks/hex-seal.json` — a hook the user triggers by hand to verify the seal
- `.kiro/hooks/spec-sync.json` — when the spec changes, re-check the implementation task list

## 10. What this does not do

- No external API calls. Every ghost is a local simulation.
- It never terminates a real process. `exorcise` only changes state inside the screen.
- No submission demo video was shot. This app is for local play.
