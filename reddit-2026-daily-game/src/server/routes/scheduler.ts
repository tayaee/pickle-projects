import { Hono } from 'hono';
import { redis } from '@devvit/web/server';
import type { TaskRequest, TaskResponse } from '@devvit/web/server';

import { createDailyPost } from '../core/post';
import { todayPuzzle } from '../core/day';

export const scheduler = new Hono();

const postKey = (date: string): string => `rg:post:${date}`;

/**
 * Daily cron (00:05 UTC): publish the new board. Runs once per UTC day; if the
 * moderators already posted today's board by hand, the stored post id stops a
 * duplicate post.
 */
scheduler.post('/daily-post', async (c) => {
  const puzzle = todayPuzzle();
  const body = await c.req.json<TaskRequest>().catch(() => undefined);
  console.log(`RelayGrid daily post tick for ${puzzle.date}`, body?.name ?? 'no-payload');

  try {
    const already = await redis.get(postKey(puzzle.date));
    if (already) {
      return c.json<TaskResponse>({}, 200);
    }
    const { id } = await createDailyPost();
    await redis.set(postKey(puzzle.date), id);
    return c.json<TaskResponse>({}, 200);
  } catch (error) {
    console.error('RelayGrid daily post failed', error);
    return c.json<TaskResponse>({}, 500);
  }
});
