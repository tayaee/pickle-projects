# NecroTerm 94 — local demo

A local demo that lets you walk through the cancelled **Kiroween 2026** (Resurrection + Costume Contest) concept without submitting it.
It is not a real Kiroween entry. It runs the app the way it would have been built at the time.

## How to open it

- Open the **NecroTerm 94** mini-app tab in the Pickle app (phone or desktop).
- If you only need the file, `index.html` is complete on its own. No external scripts, fonts or images.

## What it does

| Area | Controls |
| --- | --- |
| Terminal | `help` `ls` `cat <file>` `scan` `ps` `exorcise <pid>` `theme green\|amber` `crt on\|off` `kiro` `hex` `clear` `reset` |
| GHOST DAEMON | Tap any of the 7 ghost cards to read its log and memory, then free it with `EXORCISE` |
| .KIRO | Browse the spec, steering and hook JSON in tabs (same content as the real `.kiro/` files) |
| HEX EXORCISM | Decode hex / match addresses within 30 seconds. Combo x2 from a streak of 3 |

- PID `4096` is sealed, so it can only be exorcised after 3 souls are freed in the HEX puzzle.
- Free all 7 and the ending prints.

## Verification

```bash
python3 tools/embed_files.py          # inject the .kiro files into index.html (rerun after edits)
python3 tools/dom_smoke_test.py       # 38 DOM smoke assertions (needs quickjs)
```

`tools/dom_smoke_test.py` runs the real script through boot → help → ls/cat → scan → exorcise → kiro browsing →
solving the puzzle → breaking the seal → ending → theme/CRT → reset.

## Layout

    index.html              self-contained page (about 90KB)
    .kiro/specs/app-spec.md  requirements · acceptance criteria AC-1..AC-12 · tasks
    .kiro/steering/theme.md  theme, copy and prohibition rules
    .kiro/hooks/*.json       three Kiro hooks
    AUTOEXEC.BAT GHOSTS.LOG README.TXT  files the terminal can read with cat
