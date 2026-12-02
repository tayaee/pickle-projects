---
inclusion: always
---
# Theme & Voice — NecroTerm 94

This document applies to every response and every screen. When a style call is close, this document wins.

## 1. Color

Phosphor green (P1) is the default. It comes from the afterglow of a 1994 monochrome VGA monitor.

| Token | Value | Use |
| --- | --- | --- |
| --phosphor | #7dffa8 | body text |
| --phosphor-bright | #d8ffe6 | emphasis, prompt |
| --phosphor-dim | #2f8a58 | secondary copy, timestamps |
| --danger | #ff6b6b | errors, warning tags |
| --warn | #ffd479 | caution, locked state |
| --screen | #04120a | screen background |

The amber theme uses the same brightness steps: `#ffb84d / #ffe6b3 / #8a5a1f / #1a0f00`.
Colors change only through CSS variables. Never hard-code them in a component.

## 2. Typography

- Terminal: `JetBrains Mono`, `monospace`. Hangul falls back to `Pretendard`.
- Labels/logo: `Press Start 2P` (English capitals only).
- No letter-spacing on terminal text. The fixed width of a mono font already sets the rhythm.
- Body copy stops at 72 characters. Widen it and the reading rhythm breaks.

## 3. CRT rules

- Scanline period 3px, opacity 0.18. Darker and the letters smear.
- Flicker at or below 0.4%. If it is noticeable, it fails.
- Vignette on the corners only. Leave the middle 80% of the screen alone.
- Turning CRT off removes glow and scanlines both and raises contrast. Accessibility first.
- Under `prefers-reduced-motion`, turn flicker and glitch off.

## 4. Copy tone

Write dry, the way a 1994 system message reads.

- Good: `[OK] PID 0666 freed. Souls remaining 4/7.`
- Bad: `Wow! You beat a ghost! That is amazing!`
- System tags are uppercase in brackets: `[SCAN] [SEAL] [ERR] [OK] [WARN]`
- Add a note only where something needs explaining. Leave commands and paths exactly as they read.
- No exclamation marks. End with a period.

## 5. Prohibited

- No browser dialogs (`alert`, `confirm`, `prompt`). When something needs confirming, do it inside the screen in two steps.
- No external CDN, fonts or images. One file is the whole build.
- No autoplaying sound. Sound plays only after the user turns it on.
- No real process termination, no real file deletion. Everything is a simulation.

## 6. Layout

- Portrait phone: one panel at a time, bottom tab bar, `env(safe-area-inset-bottom)` padding required.
- Landscape/desktop (920px and up): terminal pinned left, work panel right. Both scroll independently.
- Every touch target is at least 32px high (bottom tabs 44px). 10px text reads fine but is hard to hit.
