import { context, reddit } from '@devvit/web/server';

import { todayPuzzle } from './day';
import type { Puzzle } from '../../shared/puzzle';

const fallbackText = (puzzle: Puzzle): string => {
  const lines = [
    `**RelayGrid #${puzzle.dayIndex}** — a daily logic circuit.`,
    '',
    'Draw one continuous path from **1 → 2 → 3 → 4 → 5**. You may not cross a blue block, and you can only touch the numbered nodes in order.',
    '',
    `Par: **${puzzle.par} moves** · Budget: **${puzzle.budget} moves** · 🟧 energy cells add +2 moves.`,
    `Cells: ${puzzle.size}×${puzzle.size}. Today has ${puzzle.walls.length} blocks and ${puzzle.boosts.length} energy cell(s).`,
    '',
    'Open this post on new Reddit (app or desktop) to play. Fewest moves wins the daily leaderboard.',
  ];
  return lines.join('\n');
};

export type CreatedPost = {
  id: string;
  puzzle: Puzzle;
};

/** Creates today's custom post in the subreddit where the app is installed. */
export const createDailyPost = async (): Promise<CreatedPost> => {
  const puzzle = todayPuzzle();
  const post = await reddit.submitCustomPost({
    subredditName: context.subredditName,
    title: `RelayGrid #${puzzle.dayIndex} — Daily Logic Circuit`,
    entry: 'default',
    postData: { dayIndex: puzzle.dayIndex, date: puzzle.date },
    textFallback: { text: fallbackText(puzzle) },
    styles: {
      backgroundColor: '#FFF7EDFF',
      backgroundColorDark: '#0B1220FF',
    },
  });
  return { id: post.id, puzzle };
};
