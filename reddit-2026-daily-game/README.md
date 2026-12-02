# RelayGrid — a daily logic circuit for Reddit 🧩⚡

A 6×6 logic puzzle that ships as a Reddit post every day at 00:05 UTC. Draw **one continuous
route** from node 1 to node 5, touching 2, 3 and 4 in order, without entering a blue block, and
finish inside the move budget. Fewest moves wins the subreddit's daily leaderboard; everyone
posts their emoji grid in the comments.

Built with **Devvit Web** (`@devvit/web` 0.15, React 19, Hono, Vite, Tailwind 4, Redis).

```
RelayGrid #336 · 12 moves (par 12) · 🔥4
🟦⬜⬜⬜🟦⬜
⬜🟦🟦🟨🟩🟩
⬜⬜🟧🟩🟨🟨
⬜🟦⬜🟧🟩🟦
🟦⬜⬜⬜🟩🟦
🟨🟩🟩🟩🟨⬜
```

## 왜 매일 다시 오게 되는가 (Korean summary)

- **매일 00:05 UTC에 새 퍼즐 포스트가 자동 발행**됩니다 (`devvit.json` scheduler).
- 퍼즐은 **UTC 날짜로 결정**됩니다 — 서버와 브라우저가 완전히 같은 보드를 계산합니다.
- **모든 퍼즐은 풀 수 있음이 보장**됩니다: 생성기가 최단 경로를 먼저 계산해 par를 정하고,
  그 경로가 자기 자신을 지나지 않는 경우에만 보드로 채택합니다 (아래 *Engine* 참고).
- **연속 출석(streak)**, **서브레딧 일일 리더보드**, **원탭 코멘트용 이모지 그리드**가 기본 제공됩니다.
- 로컬 데모(`demo/index.html`)는 Reddit 앱과 **동일한 퍼즐 엔진**을 쓰는 단일 HTML 파일입니다.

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
