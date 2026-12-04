# Devpost submission draft — RelayGrid

Copy these fields into the Devpost form. Deployment status (2026-12-04):

- Uploaded version: **0.1.0** (private, as the hackathon asks — no `devvit publish`)
- App listing: https://developers.reddit.com/apps/relaygrid-daily
- Test subreddit: https://www.reddit.com/r/relaygrid_daily_dev (private, Devvit Admin Helper App v0.0.6 installed)
- Demo post: https://www.reddit.com/r/relaygrid_daily_dev/comments/1ycptqx/relaygrid_338_daily_logic_circuit/

Before submitting, decide whether the test subreddit should be made **public** (two taps in
Mod Tools → Community Type). The rules accept a private subreddit when the Devvit Admin Helper
App (devvit-dev-bot) is installed, which it already is, but judges see a public subreddit
without friction.

**Project name**
RelayGrid — a daily logic circuit for Reddit

**Elevator pitch (≤ 200 chars)**
One 6×6 circuit a day: connect node 1 to 5 in the fewest moves, beat par, keep your streak, and
drop your emoji grid in the comments.

**Category / tags**
Games · Puzzle · Daily game · Devvit Web · React · TypeScript

**Inspiration**
Daily games work because everyone solves the *same* board and then talks about it. Reddit is
already the place that conversation happens, so we wanted a puzzle that lives natively in the
feed: no second app, no account, no download — open a post, drag a route, paste your result.

**What it does**
RelayGrid posts a fresh 6×6 grid every day at 00:05 UTC. Draw one continuous route from node 1
through 2, 3, 4 and 5 in order, without entering a block, and finish within the move budget
(`par + 4`). Par is the shortest legal route, so "fewest moves" is a real skill ladder rather than
a speed contest; time only breaks ties. Orange energy cells add +2 moves, which turns a bad
opening into a recovery puzzle. One hint per day. Finishing shows your streak, the subreddit's
top five, and a one-tap copy of the day's emoji grid for the comment thread.

**How we built it**
Devvit Web (React 19 + Vite + Tailwind 4 for the web view, Hono for the server, Redis for the
leaderboard, streaks and each player's route). The puzzle is a pure function of the UTC date:

- seed a mulberry32 PRNG from the date, scatter walls, place five checkpoints;
- compute par with BFS over every leg, treating *later* checkpoints as walls so a route cannot
  "cheat" by touching 4 on the way to 3;
- reject any board whose shortest route crosses itself, so par is always reachable by the
  non-retracing drag the UI allows;
- keep par inside a 10–21 band and place energy cells just off the optimal route.

The same module runs on the server and in the browser, and the server re-validates the submitted
path cell by cell — a patched client cannot post a fake score. A cron task publishes the day's
post, the install trigger seeds the subreddit, and a moderator menu item posts on demand. Each
post carries its day in `postData`, so yesterday's post keeps yesterday's board.

**Challenges**
Making "solvable" a guarantee rather than a hope: the generator only accepts boards where a
provably-optimal route exists and that route is drawable under the UI's move rules. Also keeping
the touch drag honest on mobile — pointer capture, backtracking by dragging backwards, and a
budget that is enforced identically in three places (shared engine, server, standalone demo).

**Accomplishments**
- 730 days tested: every board solvable at par, par 10–21, hints follow the optimal route to the end.
- The standalone demo and the Devvit app generate byte-identical boards, hints and comment text.
- The feed card is a real interactive preview, not a static image: mini grid, top three, one tap in.

**What we learned**
Daily games are a scheduling and trust problem as much as a design one: the board has to be the
same for everyone, appear without a moderator, and refuse scores that were not actually played.
Reddit's comment culture does the rest — the emoji grid is the share button.

**What's next**
Weekly "circuit" boards that chain seven days of routes, per-subreddit leaderboard seasons, and
flair rewards for streaks.

**Built with**
Devvit Web, TypeScript, React 19, Vite, Tailwind CSS, Hono, Redis, Node.js

**Try it**
- App listing: https://developers.reddit.com/apps/relaygrid-daily
- Subreddit: https://www.reddit.com/r/relaygrid_daily_dev
- Demo post: https://www.reddit.com/r/relaygrid_daily_dev/comments/1ycptqx/relaygrid_338_daily_logic_circuit/

## Remaining steps on Devpost (deadline Dec 8, 2026 6:00pm PT / 9:00pm ET)

On the submission form at https://devpost.com/submit-to/31644-reddit-s-game-of-the-day-hackathon/manage/submissions
(join the hackathon with the Devpost account first):

| # | Item | Status |
| --- | --- | --- |
| 1 | Join the hackathon on Devpost, open "Submit project" | Needs the Devpost account (not automatable) |
| 2 | Project name + tagline + description | Draft above, ready to paste |
| 3 | App listing link | https://developers.reddit.com/apps/relaygrid-daily |
| 4 | Demo post: subreddit + a post running the game | https://www.reddit.com/r/relaygrid_daily_dev + the post above |
| 5 | README in the app root | Done (`README.md`) |
| 6 | Optional demo video ≤ 60 s (YouTube/Vimeo) | Not recorded |
| 7 | Optional public repository link | https://github.com/tayaee/pickle-projects/tree/main/reddit-2026-daily-game |
| 8 | Optional developer feedback survey ($200 bonus) | https://forms.gle/dW45UgK6SctevE756 |
| 9 | Do **not** submit the app for publishing (`devvit publish`) | Respected — version 0.1.0 stays private |

Entry category: **Best Daily Game** (not the "Ported" subcategory — RelayGrid is original).

