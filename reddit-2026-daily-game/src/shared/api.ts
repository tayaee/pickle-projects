import type { Puzzle } from './puzzle';

export type LeaderboardEntry = {
  username: string;
  moves: number;
  seconds: number;
};

export type SolvedState = {
  moves: number;
  seconds: number;
  par: number;
  rank: number;
  /** The route that was submitted, so a returning player sees their own path. */
  path: number[];
};

export type InitResponse = {
  type: 'init';
  postId: string | null;
  username: string;
  subreddit: string;
  date: string;
  dayIndex: number;
  puzzle: Puzzle;
  streak: number;
  solved: SolvedState | null;
  leaderboard: LeaderboardEntry[];
  players: number;
};

export type CompleteRequest = {
  path: number[];
  seconds: number;
};

export type CompleteResponse = {
  type: 'complete';
  ok: boolean;
  message: string;
  moves: number;
  par: number;
  seconds: number;
  streak: number;
  improved: boolean;
  rank: number;
  leaderboard: LeaderboardEntry[];
  players: number;
};

export type ErrorResponse = {
  type: 'error';
  message: string;
};
