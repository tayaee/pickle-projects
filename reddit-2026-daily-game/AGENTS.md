You are working on RelayGrid, a Devvit Web application that runs on Reddit.

## Stack

- Frontend: React 19, Tailwind CSS 4, Vite (entrypoints `splash.html`, `game.html`)
- Backend: Node serverless on Devvit, Hono (`src/server/index.ts`)
- Storage: Devvit Redis (`@devvit/web/server`)
- Shared logic: `src/shared/puzzle.ts` (pure, deterministic, no DOM, no Redis)

## Rules of the codebase

- `src/shared/puzzle.ts` is the single source of truth for the puzzle. The server validates with
  it, the web view draws with it, and `demo/index.html` mirrors it line for line. Change all
  three together and run `npm test` — `tests/demo-parity.mjs` fails if they drift.
- Never weaken the solvability guarantees: every generated board must have a par route that is a
  simple path (no repeated cell), reachable within `par + PAR_SLACK`.
- The server must stay authoritative: `POST /api/complete` re-validates the submitted path.
- Keep `splash.html` light — it loads inline inside the Reddit feed before the player taps.
- Use `showToast` / `navigateTo` from `@devvit/web/client`; there is no `window.alert`.

## Commands

- `npm run build` — vite build (client + server bundles)
- `npm run test:types` — tsc --build
- `npm run test` — engine tests + demo/app parity
- `npm run lint` — eslint
- `npm run dev` — devvit playtest
- `./start.sh` — serve `demo/` at http://127.0.0.1:4103

## Devvit notes

- Entry points are declared in `devvit.json`; a new HTML file needs a matching entrypoint key.
- Internal endpoints must start with `/internal/` and be registered in `devvit.json`.
- Docs: https://developers.reddit.com/docs/llms.txt
