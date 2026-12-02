import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import {
  BOOST_BUDGET,
  areNeighbors,
  boostsInPath,
  hintCell,
  nextTargetCell,
  nextWaypointIndex,
  type Puzzle,
} from '../../shared/puzzle';
import type { CompleteResponse, SolvedState } from '../../shared/api';

export type GameStatus = 'idle' | 'playing' | 'won';

export type GameApi = {
  path: number[];
  status: GameStatus;
  moves: number;
  budget: number;
  movesLeft: number;
  elapsed: number;
  hint: number | null;
  hintUsed: boolean;
  nextTarget: number | null;
  result: CompleteResponse | null;
  nudge: string | null;
  step: (cell: number) => void;
  undo: () => void;
  reset: () => void;
  requestHint: () => void;
  dismissResult: () => void;
};

const isCompleteResponse = (value: unknown): value is CompleteResponse => {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  if (!('type' in value) || value.type !== 'complete') {
    return false;
  }
  if (!('ok' in value) || typeof value.ok !== 'boolean') {
    return false;
  }
  if (!('leaderboard' in value) || !Array.isArray(value.leaderboard)) {
    return false;
  }
  return true;
};

const secondsNow = (startedAt: number | null): number =>
  startedAt === null ? 1 : Math.max(1, Math.round((Date.now() - startedAt) / 1000));

export const useGame = (puzzle: Puzzle, solved: SolvedState | null): GameApi => {
  const walls = useMemo(() => new Set(puzzle.walls), [puzzle]);
  const [path, setPathState] = useState<number[]>(() => solved?.path ?? []);
  const pathRef = useRef<number[]>(path);
  const [status, setStatus] = useState<GameStatus>(solved ? 'won' : 'idle');
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [elapsed, setElapsed] = useState<number>(solved?.seconds ?? 0);
  const [hint, setHint] = useState<number | null>(null);
  const hintRef = useRef<number | null>(null);
  const [hintUsed, setHintUsed] = useState(false);
  const [result, setResult] = useState<CompleteResponse | null>(null);
  const [nudge, setNudge] = useState<string | null>(null);

  const setHintCell = useCallback((value: number | null) => {
    hintRef.current = value;
    setHint(value);
  }, []);

  const apply = useCallback(
    (next: number[]) => {
      pathRef.current = next;
      setPathState(next);
      const currentHint = hintRef.current;
      if (currentHint !== null && next.includes(currentHint)) {
        setHintCell(null);
      }
    },
    [setHintCell]
  );

  useEffect(() => {
    if (nudge === null) {
      return;
    }
    const timer = window.setTimeout(() => setNudge(null), 2400);
    return () => window.clearTimeout(timer);
  }, [nudge]);

  useEffect(() => {
    if (status !== 'playing' || startedAt === null) {
      return;
    }
    const timer = window.setInterval(() => {
      setElapsed(Math.max(1, Math.round((Date.now() - startedAt) / 1000)));
    }, 500);
    return () => window.clearInterval(timer);
  }, [status, startedAt]);

  const submit = useCallback(async (finalPath: number[], seconds: number): Promise<void> => {
    try {
      const response = await fetch('/api/complete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: finalPath, seconds }),
      });
      const payload: unknown = await response.json();
      if (!isCompleteResponse(payload)) {
        throw new Error(`complete HTTP ${response.status}`);
      }
      setResult(payload);
      if (!payload.ok) {
        setNudge(payload.message);
      }
    } catch (error) {
      console.error('RelayGrid complete failed', error);
      setNudge('Score not saved — check your connection');
    }
  }, []);

  const finish = useCallback(
    (finalPath: number[], seconds: number) => {
      setStatus('won');
      setElapsed(seconds);
      setHintCell(null);
      void submit(finalPath, seconds);
    },
    [setHintCell, submit]
  );

  const step = useCallback(
    (cell: number) => {
      if (status === 'won') {
        return;
      }
      if (cell < 0 || cell >= puzzle.size * puzzle.size || walls.has(cell)) {
        return;
      }
      const current = pathRef.current;

      if (current.length === 0) {
        if (cell !== puzzle.waypoints[0]) {
          setNudge('Start on node 1');
          return;
        }
        apply([cell]);
        setStatus('playing');
        setStartedAt(Date.now());
        setElapsed(1);
        return;
      }

      const last = current[current.length - 1];
      if (last === undefined || cell === last) {
        return;
      }
      if (current.length >= 2 && cell === current[current.length - 2]) {
        apply(current.slice(0, -1));
        return;
      }
      if (!areNeighbors(last, cell, puzzle.size) || current.includes(cell)) {
        return;
      }

      const label = puzzle.waypoints.indexOf(cell);
      const nextIndex = nextWaypointIndex(puzzle, current);
      if (label >= 0 && label > nextIndex) {
        setNudge(`Touch node ${nextIndex + 1} first`);
        return;
      }

      const next = [...current, cell];
      const allowance = puzzle.budget + boostsInPath(puzzle, next) * BOOST_BUDGET;
      if (next.length - 1 > allowance) {
        setNudge('Out of moves — undo or reset');
        return;
      }

      apply(next);

      const allNodes = puzzle.waypoints.every((waypoint) => next.includes(waypoint));
      if (cell === puzzle.waypoints[4] && allNodes) {
        finish(next, secondsNow(startedAt));
      }
    },
    [apply, finish, puzzle, startedAt, status, walls]
  );

  const undo = useCallback(() => {
    if (status === 'won') {
      return;
    }
    const current = pathRef.current;
    if (current.length <= 1) {
      apply([]);
      setStatus('idle');
      setStartedAt(null);
      setElapsed(0);
      return;
    }
    apply(current.slice(0, -1));
  }, [apply, status]);

  const reset = useCallback(() => {
    if (status === 'won') {
      return;
    }
    apply([]);
    setStatus('idle');
    setStartedAt(null);
    setElapsed(0);
    setHintCell(null);
    setNudge(null);
  }, [apply, setHintCell, status]);

  const requestHint = useCallback(() => {
    if (status === 'won' || hintUsed) {
      return;
    }
    setHintCell(hintCell(puzzle, pathRef.current));
    setHintUsed(true);
  }, [hintUsed, puzzle, setHintCell, status]);

  const dismissResult = useCallback(() => {
    setResult(null);
  }, []);

  const moves = Math.max(path.length - 1, 0);
  const budget = puzzle.budget + boostsInPath(puzzle, path) * BOOST_BUDGET;
  const nextTarget = status === 'won' ? null : nextTargetCell(puzzle, path);

  return {
    path,
    status,
    moves,
    budget,
    movesLeft: Math.max(budget - moves, 0),
    elapsed,
    hint,
    hintUsed,
    nextTarget,
    result,
    nudge,
    step,
    undo,
    reset,
    requestHint,
    dismissResult,
  };
};
