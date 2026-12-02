import { redis } from '@devvit/web/server';

const pathsKey = (date: string): string => `rg:paths:${date}`;

export const readSavedPath = async (date: string, username: string): Promise<number[]> => {
  if (username === '' || username === 'anonymous') {
    return [];
  }
  try {
    const raw = await redis.hGet(pathsKey(date), username);
    if (!raw) {
      return [];
    }
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.every((cell) => typeof cell === 'number')) {
      return parsed;
    }
  } catch {
    return [];
  }
  return [];
};

export const savePath = async (
  date: string,
  username: string,
  path: number[]
): Promise<void> => {
  if (username === '' || username === 'anonymous') {
    return;
  }
  await redis.hSet(pathsKey(date), { [username]: JSON.stringify(path) });
};
