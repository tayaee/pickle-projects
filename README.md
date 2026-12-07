# pickle-projects

Monorepo for hackathon submissions and interactive project demos.

## Structure

- Keep only this `README.md` at the repository root.
- Each project lives in its own subdirectory.
- Every demo project subdirectory includes standardized demo control scripts: `start.sh`, `stop.sh`, `status.sh`, and `restart.sh`. Utility projects ship their own service or pipeline scripts instead.
- All source code, UI strings, comments, and documentation in this repository are written in English.

## Projects

| Directory | Description | Status |
| --- | --- | --- |
| `kiroween-2026-necroterm/` | NecroTerm 94 — 1994 CRT terminal resurrection local demo (Kiroween 2026 concept) | Local demo |
| `codegeist-2026-contextforge/` | ContextForge — Teamwork Graph & Rovo/MCP simulator (Codegeist 2026 concept) | Local demo |
| `reddit-2026-daily-game/` | RelayGrid — Daily 6x6 logic circuit puzzle (Reddit Game of the Day, Devvit Web + local demo) | Submission-ready |
| `halo-2026-grpo/` | Halo Post-Training Competition starter — GRPO datasets, verifiable reward stack with tests, Halo training configs and submission scaffold | Starter |
| `pickle-files-webdav/` | WebDAV file inbox exposed over Tailscale Funnel — `rclone serve webdav` with htpasswd Basic auth and optional Google SSO through `oauth2-proxy` | Utility |
| `santa-karina-pet/` | Santa Karina desktop pet — transparent PySide6 Windows pet that peeks around the active window, fed by a yt-dlp/rembg cutout pipeline and built with PyInstaller | Utility |
