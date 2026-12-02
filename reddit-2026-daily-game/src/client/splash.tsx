import './index.css';

import { StrictMode, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { requestExpandedMode } from '@devvit/web/client';

import type { InitResponse } from '../shared/api';
import { Leaderboard } from './components/Leaderboard';
import { MiniBoard } from './components/MiniBoard';
import { useInit } from './hooks/useInit';
import { watchTheme } from './theme';

const Splash = ({ init }: { init: InitResponse | null }) => {
  const solved = init?.solved ?? null;
  const puzzle = init?.puzzle ?? null;

  return (
    <div className="rg-wrap flex min-h-[512px] flex-col gap-2 p-3">
      <header className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className="grid h-8 w-8 place-items-center rounded-lg text-[14px]"
            style={{ background: 'var(--rg-waypoint)', color: '#fff' }}
          >
            ⚡
          </span>
          <div className="leading-tight">
            <div className="text-[14px] font-extrabold">RelayGrid</div>
            <div className="text-[11px] font-semibold" style={{ color: 'var(--rg-muted)' }}>
              {init ? `#${init.dayIndex} · daily logic circuit` : 'daily logic circuit'}
            </div>
          </div>
        </div>
        <span className="rg-chip">🔥 {init?.streak ?? 0}</span>
      </header>

      <div className="grid flex-1 items-center gap-3 sm:grid-cols-[150px_minmax(0,1fr)]">
        <div className="mx-auto w-full max-w-[132px] sm:max-w-none">
          {puzzle ? (
            <MiniBoard puzzle={puzzle} path={solved?.path ?? null} />
          ) : (
            <div className="rg-mini" style={{ gridTemplateColumns: 'repeat(6, minmax(0, 1fr))' }}>
              {Array.from({ length: 36 }, (_, index) => (
                <div key={index} className="rg-mini-cell" />
              ))}
            </div>
          )}
        </div>

        <div className="min-w-0">
          <h1 className="text-[17px] font-extrabold leading-tight">
            {solved ? `Cleared in ${solved.moves} moves` : 'Connect 1 → 5 in one route'}
          </h1>
          <p className="mt-1 text-[12px] leading-snug" style={{ color: 'var(--rg-muted)' }}>
            {puzzle
              ? `Par ${puzzle.par} moves · ${puzzle.walls.length} blocks · ${puzzle.boosts.length} energy cell${puzzle.boosts.length === 1 ? '' : 's'}`
              : 'A new 6×6 grid every day.'}
          </p>
          {init ? (
            <div className="mt-2">
              <Leaderboard entries={init.leaderboard.slice(0, 3)} me={init.username} compact />
            </div>
          ) : null}
        </div>
      </div>

      <button
        type="button"
        className="rg-btn rg-cta min-h-12 w-full text-[15px] font-extrabold"
        onClick={(event) => {
          requestExpandedMode(event.nativeEvent, 'game');
        }}
      >
        {solved ? 'See today’s result' : 'Play today’s puzzle'}
      </button>
      <p className="text-center text-[10px]" style={{ color: 'var(--rg-muted)' }}>
        Draw a path · beat par · post your grid in the comments
      </p>
    </div>
  );
};

const App = () => {
  const init = useInit();

  useEffect(() => {
    watchTheme();
  }, []);

  return <Splash init={init.data} />;
};

const root = document.getElementById('root');
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>
  );
}
