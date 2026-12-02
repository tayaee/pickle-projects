import { redis } from '@devvit/web/server';

import type { LeaderboardEntry } from '../../shared/api';

/**
 * One number sorts the leaderboard: fewer moves always beat a faster clock,
 * and the clock only breaks ties inside the same move count.
 */
const TIME_UNIT = 10_000;
const TIME_CAP = 9_999;

export const leaderboardKey = (date: string): string => `rg:lb:${date}`;

export const scoreFor = (moves: number, seconds: number): number =>
  moves * TIME_UNIT + Math.min(Math.max(Math.round(seconds), 0), TIME_CAP);

const decodeEntry = (member: string, score: number): LeaderboardEntry => ({
  username: member,
  moves: Math.floor(score / TIME_UNIT),
  seconds: score % TIME_UNIT,
});

export const readLeaderboard = async (date: string, limit = 5): Promise<LeaderboardEntry[]> => {
  const rows = await redis.zRange(leaderboardKey(date), 0, limit - 1, { by: 'rank' });
  return rows.map((row) => decodeEntry(row.member, row.score));
};

export const readPlayerCount = async (date: string): Promise<number> =>
  redis.zCard(leaderboardKey(date));

export type SubmitOutcome = {
  improved: boolean;
  rank: number;
  leaderboard: LeaderboardEntry[];
  players: number;
};

/** Keeps each player's best attempt of the day and returns the fresh standings. */
export const submitScore = async (
  date: string,
  username: string,
  moves: number,
  seconds: number
): Promise<SubmitOutcome> => {
  const key = leaderboardKey(date);
  const score = scoreFor(moves, seconds);
  const previous = await redis.zScore(key, username);
  let improved = false;
  if (previous === undefined || score < previous) {
    await redis.zAdd(key, { member: username, score });
    improved = true;
  }
  const rank = await redis.zRank(key, username);
  const [leaderboard, players] = await Promise.all([readLeaderboard(date), readPlayerCount(date)]);
  return {
    improved,
    rank: rank === undefined ? players : rank + 1,
    leaderboard,
    players,
  };
};

/** The player's finish for one date, or null when they have not solved it. */
export const readDayScore = async (
  date: string,
  username: string
): Promise<LeaderboardEntry | null> => {
  const key = leaderboardKey(date);
  const score = await redis.zScore(key, username);
  if (score === undefined) {
    return null;
  }
  return decodeEntry(username, score);
};

export const readRank = async (date: string, username: string): Promise<number> => {
  const rank = await redis.zRank(leaderboardKey(date), username);
  return rank === undefined ? 0 : rank + 1;
};

// ---------------------------------------------------------------------------
// Player record (streak)
// ---------------------------------------------------------------------------

export type PlayerRecord = {
  date: string;
  streak: number;
};

const playerKey = (username: string): string => `rg:player:${username}`;

export const readPlayer = async (username: string): Promise<PlayerRecord | null> => {
  if (username === '' || username === 'anonymous') {
    return null;
  }
  const raw = await redis.get(playerKey(username));
  if (!raw) {
    return null;
  }
  try {
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      'date' in parsed &&
      'streak' in parsed &&
      typeof parsed.date === 'string' &&
      typeof parsed.streak === 'number'
    ) {
      return { date: parsed.date, streak: parsed.streak };
    }
  } catch {
    return null;
  }
  return null;
};

export const savePlayer = async (username: string, record: PlayerRecord): Promise<void> => {
  if (username === '' || username === 'anonymous') {
    return;
  }
  await redis.set(playerKey(username), JSON.stringify(record));
};
