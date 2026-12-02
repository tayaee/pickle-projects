import { Hono } from 'hono';
import { context, redis } from '@devvit/web/server';
import type { UiResponse } from '@devvit/web/shared';

import { createDailyPost } from '../core/post';

export const menu = new Hono();

const postKey = (date: string): string => `rg:post:${date}`;

/** Moderator menu: post today's RelayGrid right now. */
menu.post('/post-create', async (c) => {
  try {
    const { id, puzzle } = await createDailyPost();
    await redis.set(postKey(puzzle.date), id);
    return c.json<UiResponse>(
      {
        showToast: `RelayGrid #${puzzle.dayIndex} is live`,
        navigateTo: `https://reddit.com/r/${context.subredditName}/comments/${id}`,
      },
      200
    );
  } catch (error) {
    console.error('RelayGrid post-create failed', error);
    return c.json<UiResponse>({ showToast: 'Could not create the RelayGrid post' }, 400);
  }
});
