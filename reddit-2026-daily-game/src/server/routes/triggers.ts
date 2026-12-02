import { Hono } from 'hono';
import { redis } from '@devvit/web/server';
import type { OnAppInstallRequest, TriggerResponse } from '@devvit/web/shared';

import { createDailyPost } from '../core/post';

export const triggers = new Hono();

const postKey = (date: string): string => `rg:post:${date}`;

/** First install: publish today's board so the subreddit is never empty. */
triggers.post('/on-app-install', async (c) => {
  try {
    const { id, puzzle } = await createDailyPost();
    await redis.set(postKey(puzzle.date), id);
    const input = await c.req.json<OnAppInstallRequest>();
    return c.json<TriggerResponse>(
      {
        status: 'success',
        message: `RelayGrid #${puzzle.dayIndex} posted (${id}, trigger: ${input.type})`,
      },
      200
    );
  } catch (error) {
    console.error('RelayGrid install trigger failed', error);
    return c.json<TriggerResponse>({ status: 'error', message: 'Could not create the first post' }, 400);
  }
});
