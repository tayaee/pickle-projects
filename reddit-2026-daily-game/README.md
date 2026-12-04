# RelayGrid — a daily logic circuit for Reddit 🧩⚡

A 6×6 logic puzzle that ships as a Reddit post every day at 00:05 UTC. Draw **one continuous
route** from node 1 to node 5, touching 2, 3 and 4 in order, without entering a blue block, and
finish inside the move budget. Fewest moves wins the subreddit's daily leaderboard; everyone
posts their emoji grid in the comments.

Built with **Devvit Web** (`@devvit/web` 0.15, React 19, Hono, Vite, Tailwind 4, Redis).

**Live on Reddit** — uploaded as private version `0.1.0` for judging (not published, per the hackathon rules):

- App listing: https://developers.reddit.com/apps/relaygrid-daily
- Test subreddit: https://www.reddit.com/r/relaygrid_daily_dev
- Today's demo post: https://www.reddit.com/r/relaygrid_daily_dev/comments/1ycptqx/relaygrid_338_daily_logic_circuit/

```
RelayGrid #336 · 12 moves (par 12) · 🔥4
🟦⬜⬜⬜🟦⬜
⬜🟦🟦🟨🟩🟩
⬜⬜🟧🟩🟨🟨
⬜🟦⬜🟧🟩🟦
🟦⬜⬜⬜🟩🟦
🟨🟩🟩🟩🟨⬜
```

## Why players come back every day

- **Automated daily post** at `00:05 UTC` via the `devvit.json` scheduler.
- **Deterministic UTC date seeding** — server and client always compute the exact same board.
- **Guaranteed solvable** — the generator verifies the shortest path first and accepts a board only when its par path is simple/non-revisiting (see *Engine* below).
- **Daily streak**, **subreddit leaderboard**, and **one-tap Reddit comment emoji grid** built in.
- **Local demo (`demo/index.html`)** uses the exact same puzzle engine as the Reddit Devvit app in a single self-contained HTML file.

## Rules

| Element | Meaning |
| --- | --- |
| 🟨 / numbered chip | Checkpoint. Must be touched **1 → 2 → 3 → 4 → 5 in order**. |
| 🟦 | Wall. The route cannot enter it. |
| 🟧 / ⚡ | Energy cell. Stepping on it grants **+2 moves** for the day. |
| 🟩 | Your route. |
| Par | Shortest legal route length, computed by BFS across all five legs. |
| Budget | `par + 4` moves (plus 2 per energy cell you collect). |

- Drag from node 1 (mouse or finger). Dragging back over the previous cell removes it.
- Re-entering a cell of your own route is not allowed, so par is always drawable.
- One hint per day: outlines the next cell of the best remaining route.
- Finishing shows the streak, today's leaderboard, and a **Copy Reddit comment grid** button.

## Quick start (local machine)

Requires **Node 24+** (`.nvmrc` pins it).

```bash
npm install
npm run login          # devvit login — needs a Reddit account linked to developers.reddit.com
npm run build          # vite build -> dist/client, dist/server
npm run dev            # devvit playtest: installs into a test subreddit and live-reloads
npm run deploy         # type-check + lint + devvit upload (private app, no publish)
```

`npm run dev` prints a playtest URL. Open a post there, or use the subreddit menu
**Post Today's RelayGrid** to publish today's board.

### No Devvit account yet?

`npm run login` opens the Reddit developer login. After that, `npm run dev` asks for a test
subreddit (create e.g. `r/relaygrid_test`) — the app installs there, and judging can use the post
link from that public subreddit.

## Local demo (no Reddit account needed)

`demo/index.html` is a single self-contained file — no CDN, no build step, no backend. It uses the
same generator, the same rules and the same comment text as the app, with `localStorage` standing
in for Redis.

```bash
./start.sh      # http://127.0.0.1:4103  (PORT / HOST env optional)
./status.sh
./restart.sh
./stop.sh
```

It includes a day stepper (◀ ▶) so you can preview any future board, plus "Reset demo data".

## Project layout

```
devvit.json                  app config: entrypoints, menu, trigger, daily cron
src/shared/puzzle.ts         deterministic engine: generator, BFS par, rules, hint, share text
src/shared/api.ts            request/response types shared by server and web view
src/server/index.ts          Hono app (serves /api and /internal)
src/server/core/day.ts       resolves the puzzle for the post (postData.dayIndex)
src/server/core/post.ts      creates the daily custom post
src/server/core/leaderboard.ts  Redis sorted-set leaderboard + streak records
src/server/core/paths.ts     stores each player's route so they see it again
src/server/routes/api.ts     GET /api/init, POST /api/complete
src/server/routes/menu.ts    moderator menu: Post Today's RelayGrid
src/server/routes/triggers.ts   onAppInstall: first board
src/server/routes/scheduler.ts  cron 5 0 * * *: daily board
src/client/splash.tsx        inline feed card (mini grid, top 3, PLAY)
src/client/game.tsx          full game screen (board, HUD, controls, win sheet)
src/client/components/*      Board, MiniBoard, Leaderboard, ShareButton
demo/index.html              standalone playable demo (= the Pickle mini-app preview)
tests/puzzle.test.ts         engine tests (solvability, par, rules, hint, share)
tests/demo-parity.mjs        proves demo and app produce identical boards/text
```

## Engine

`generatePuzzle(dateKey)` is a pure function of the UTC date:

1. Seed `mulberry32` with `fnv1a("relaygrid:v1:" + dateKey)` (retry seeds per attempt).
2. Scatter 7–11 walls, then pick five waypoints, each leg at least 2 moves apart, start and end at
   least 7 moves apart.
3. Compute par by BFS over each leg **with later checkpoints treated as walls**, so the shortest
   route can never touch 4 on its way to 3.
4. Reject the board when the shortest route crosses itself — that keeps par reachable by a
   non-retracing drag, which is the only thing the web view lets a player draw.
5. Keep par in the 10–21 band; place 1–2 energy cells just off the par route.
6. Budget = par + 4.

Both the server (`POST /api/complete`) and the client run the same rule check; the server
re-validates the submitted path cell by cell, so a modified client cannot post a fake score.

Scores are stored as one sorted-set number: `moves * 10000 + min(seconds, 9999)`, so fewer moves
always beats a faster clock and time only breaks ties.

## Daily loop in production

| Trigger | What happens |
| --- | --- |
| `onAppInstall` | publishes today's board so the subreddit is never empty |
| moderator menu "Post Today's RelayGrid" | posts today's board on demand, returns a toast + link |
| scheduler `5 0 * * *` | posts the new board once per UTC day (skips if today's post id is already in Redis) |

Each post carries `postData: { dayIndex }`, so a post from yesterday keeps yesterday's board.

## Submitting to Reddit's Game of the Day Hackathon

Deadline: **Dec 8, 2026, 6:00pm PST**. Publishing is explicitly **not** required.

1. `npm install && npm run login`, then `npm run dev` against a public test subreddit
   (< 200 members) and playtest on phone and desktop.
2. `npm run deploy` → the app appears at `https://developers.reddit.com/apps/relaygrid-daily`.
   Leave it private; do **not** submit for publishing.
3. Make sure the subreddit is public, and keep the post that runs the game live for judging.
4. Devpost submission needs: the app listing link, the subreddit + demo post link, this README,
   and (optional) a <1 min video and a public repo link.
5. Optional: complete the developer satisfaction survey for the feedback award.

## Verification

Run on the build machine (Node 24):

```bash
npm run test:types      # tsc --build across client / server / shared / vite
npm run lint            # eslint
npm run build           # vite build
node --experimental-strip-types --test tests/puzzle.test.ts
node --experimental-strip-types tests/demo-parity.mjs
```

- 730 generated days: every board solvable at par, par inside 10–21, waypoints and walls never
  overlap, hint follows the optimal route to the end.
- 400 days: the demo and the app produce byte-identical boards, routes, hints and comment text.
- `devvit.json` validates against `@devvit/shared-types/schemas/config-file.v1.json`.

## Troubleshooting

- **`npm run dev` fails on Node < 24** — the template requires Node 24 (`nvm use`).
- **Inline card looks empty** — the inline entrypoint needs the built `splash.html`; run
  `npm run build` first (`devvit playtest` runs `vite build --watch` for you).
- **Leaderboard empty** — Redis is per-installation; play a full day in the subreddit where the
  app is installed.
- **Old post shows today's board** — posts carry `postData.dayIndex`; if you posted before that
  was set, repost with the menu item.

## License

BSD-3-Clause, following the Devvit React starter this project was built from.
