import { useEffect, useState } from 'react';

import type { InitResponse } from '../../shared/api';

export type InitState = {
  data: InitResponse | null;
  error: string | null;
  loading: boolean;
};

const isInitResponse = (value: unknown): value is InitResponse => {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  if (!('type' in value) || value.type !== 'init') {
    return false;
  }
  if (!('puzzle' in value) || typeof value.puzzle !== 'object' || value.puzzle === null) {
    return false;
  }
  if (!('leaderboard' in value) || !Array.isArray(value.leaderboard)) {
    return false;
  }
  if (!('streak' in value) || typeof value.streak !== 'number') {
    return false;
  }
  return true;
};

/** Loads the day's board, the player's streak and the subreddit standings. */
export const useInit = (): InitState => {
  const [state, setState] = useState<InitState>({ data: null, error: null, loading: true });

  useEffect(() => {
    let alive = true;
    const load = async (): Promise<void> => {
      try {
        const response = await fetch('/api/init');
        if (!response.ok) {
          throw new Error(`init HTTP ${response.status}`);
        }
        const payload: unknown = await response.json();
        if (!isInitResponse(payload)) {
          throw new Error('Unexpected init response');
        }
        if (alive) {
          setState({ data: payload, error: null, loading: false });
        }
      } catch (error) {
        console.error('RelayGrid init failed', error);
        if (alive) {
          setState({ data: null, error: "Could not load today's board", loading: false });
        }
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, []);

  return state;
};
