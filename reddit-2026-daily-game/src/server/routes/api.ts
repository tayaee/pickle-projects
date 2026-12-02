import { Hono } from 'hono';
import type { Context } from 'hono';
import { context, reddit } from '@devvit/web/server';

import {
  readDayScore,
  readLeaderboard,
  readPlayer,
  readPlayerCount,
  readRank,
  savePlayer,
  submitScore,
} from '../core/leaderboard';
import { readSavedPath, savePath } from '../core/paths';
import { resolvePuzzle } from '../core/day';
import { validateSolution, dateKeyFromDayIndex } from '../../shared/puzzle';
import type {
  CompleteRequest,
  CompleteResponse,
  ErrorResponse,
  InitResponse,
  SolvedState,
} from '../../shared/api';

export const api = new Hono();

const MAX_SECONDS = 3_600;
const MAX_PATH = 72;

const currentUsername = async (): Promise<string> => {
  if (context.username) {
    return context.username;
  }
  try {
    const name = await reddit.getCurrentUsername();
    return name ?? 'anonymous';
  } catch {
    return 'anonymous';
  }
};

const fail = (c: Context, status: 400 | 500, message: string) =>
  c.json<ErrorResponse>({ type: 'error', message }, status);

api.get('/init', async (c) => {
  const puzzle = resolvePuzzle();
  const username = await currentUsername();

  try {
    const [streakRecord, dayScore, leaderboard, players] = await Promise.all([
      readPlayer(username),
      readDayScore(puzzle.date, username),
      readLeaderboard(puzzle.date),
      readPlayerCount(puzzle.date),
    ]);

    let solved: SolvedState | null = null;
    if (dayScore) {
      const [rank, savedPath] = await Promise.all([
        readRank(puzzle.date, username),
        readSavedPath(puzzle.date, username),
      ]);
      solved = {
        moves: dayScore.moves,
        seconds: dayScore.seconds,
        par: puzzle.par,
        rank,
        path: savedPath,
      };
    }

    return c.json<InitResponse>({
      type: 'init',
      postId: context.postId ?? null,
      username,
      subreddit: context.subredditName ?? '',
      date: puzzle.date,
      dayIndex: puzzle.dayIndex,
      puzzle,
      streak: streakRecord?.streak ?? 0,
      solved,
      leaderboard,
      players,
    });
  } catch (error) {
    console.error('RelayGrid init failed', error);
    return fail(c, 500, 'Could not load today\'s puzzle');
  }
});

api.post('/complete', async (c) => {
  const puzzle = resolvePuzzle();
  const username = await currentUsername();

  let body: CompleteRequest;
  try {
    body = await c.req.json<CompleteRequest>();
  } catch {
    return fail(c, 400, 'Malformed request');
  }

  const path = Array.isArray(body.path) ? body.path : [];
  const rawSeconds = typeof body.seconds === 'number' ? body.seconds : 0;
  const seconds = Number.isFinite(rawSeconds)
    ? Math.min(Math.max(Math.round(rawSeconds), 1), MAX_SECONDS)
    : MAX_SECONDS;

  if (path.length > MAX_PATH || path.some((cell) => !Number.isInteger(cell))) {
    return fail(c, 400, 'That route is not a RelayGrid route');
  }

  const check = validateSolution(puzzle, path);
  if (!check.ok) {
    const message =
      check.reason === 'over-budget'
        ? 'Out of moves — the day needs a tighter route'
        : check.reason === 'must-end-at-5'
          ? 'The route has to finish on node 5'
          : check.reason === 'missed-waypoint'
            ? 'The route has to touch nodes 1-5 in order'
            : check.reason === 'out-of-order'
              ? 'Nodes have to be touched in order'
              : 'That route is not a RelayGrid route';
    return c.json<CompleteResponse>(
      {
        type: 'complete',
        ok: false,
        message,
        moves: Math.max(path.length - 1, 0),
        par: puzzle.par,
        seconds,
        streak: 0,
        improved: false,
        rank: 0,
        leaderboard: [],
        players: 0,
      },
      200
    );
  }

  try {
    const [outcome, streakRecord] = await Promise.all([
      submitScore(puzzle.date, username, check.moves, seconds),
      readPlayer(username),
    ]);

    // A streak counts consecutive UTC days with at least one finish.
    let streak = 1;
    if (streakRecord && streakRecord.date === puzzle.date) {
      streak = Math.max(streakRecord.streak, 1);
    } else if (streakRecord && streakRecord.date === dateKeyFromDayIndex(puzzle.dayIndex - 1)) {
      streak = streakRecord.streak + 1;
    }
    await savePlayer(username, { date: puzzle.date, streak });
    if (outcome.improved) {
      await savePath(puzzle.date, username, path);
    }

    return c.json<CompleteResponse>({
      type: 'complete',
      ok: true,
      message: check.moves === puzzle.par ? 'Perfect route' : 'Cleared',
      moves: check.moves,
      par: puzzle.par,
      seconds,
      streak,
      improved: outcome.improved,
      rank: outcome.rank,
      leaderboard: outcome.leaderboard,
      players: outcome.players,
    });
  } catch (error) {
    console.error('RelayGrid complete failed', error);
    return fail(c, 500, 'Could not save your score, try again');
  }
});
