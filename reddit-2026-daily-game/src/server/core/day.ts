import { context } from '@devvit/web/server';

import {
  dateKeyFromDayIndex,
  generatePuzzle,
  utcDateKey,
  type Puzzle,
} from '../../shared/puzzle';

const MAX_POST_DAY_INDEX = 100_000;

/**
 * The post carries its own day in `postData`, so yesterday's post keeps
 * yesterday's puzzle instead of silently turning into today's.
 */
export const resolvePuzzle = (): Puzzle => {
  const raw = context.postData?.['dayIndex'];
  if (typeof raw === 'number' && Number.isInteger(raw) && raw >= 1 && raw <= MAX_POST_DAY_INDEX) {
    return generatePuzzle(dateKeyFromDayIndex(raw));
  }
  return generatePuzzle(utcDateKey(new Date()));
};

export const todayPuzzle = (): Puzzle => generatePuzzle(utcDateKey(new Date()));
