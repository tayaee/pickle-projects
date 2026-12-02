import './index.css';

import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';

import type { InitResponse } from '../shared/api';
import { nextWaypointIndex } from '../shared/puzzle';
import { Board } from './components/Board';
import { Leaderboard } from './components/Leaderboard';
import { ShareButton } from './components/ShareButton';
import { clock } from './lib/clock';
import { useGame } from './hooks/useGame';
import { useInit } from './hooks/useInit';
import { watchTheme } from './theme';

const Stat = ({ label, value }: { label: string; value: string }) => (
  <div className="flex flex-col items-center leading-none">
    <span className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: 'var(--rg-muted)' }}>
      {label}
    </span>
    <span className="mt-1 text-[17px] font-extrabold tabular-nums">{value}</span>
  </div>
);

const Loading = () => (
  <div className="rg-wrap flex min-h-screen flex-col items-center justify-center gap-3">
    <div className="text-3xl">🧩</div>
    <p className="text-sm font-semibold" style={{ color: 'var(--rg-muted)' }}>
      Wiring today&apos;s grid…
    </p>
  </div>
);

const LoadError = ({ message }: { message: string | null }) => (
  <div className="rg-wrap flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
    <div className="text-3xl">⚡</div>
    <p className="text-sm font-semibold">{message ?? 'Something broke on the board'}</p>
    <button
      type="button"
      className="rg-btn rg-cta min-h-11 px-5 text-[14px]"
      onClick={() => window.location.reload()}
    >
      Try again
    </button>
  </div>
);

const GameScreen = ({ init }: { init: InitResponse }) => {
  const game = useGame(init.puzzle, init.solved);
  const [modalDismissed, setModalDismissed] = useState(false);
  const modalOpen = game.status === 'won' && init.solved === null && !modalDismissed;

  const nextNode = Math.min(nextWaypointIndex(init.puzzle, game.path) + 1, 5);
  const streak = game.result?.streak ?? init.streak;
  const leaderboard = game.result?.leaderboard ?? init.leaderboard;
  const players = game.result?.players ?? init.players;
  const solved = game.status === 'won';
  const perfect = solved && game.moves === init.puzzle.par;
  const moveRatio = Math.min(1, game.moves / Math.max(game.budget, 1));

  const headline = solved
    ? perfect
      ? 'Perfect route'
      : 'Cleared'
    : game.status === 'playing'
      ? `Node ${nextNode} next`
      : 'Start on node 1';

  return (
    <div className="rg-wrap flex min-h-screen flex-col">
      <header className="mx-auto flex w-full max-w-4xl items-center justify-between gap-2 px-4 pt-3">
        <div className="flex items-center gap-2">
          <span
            className="grid h-9 w-9 place-items-center rounded-xl text-[16px]"
            style={{ background: 'var(--rg-waypoint)', color: '#fff' }}
          >
            ⚡
          </span>
          <div className="leading-tight">
            <div className="text-[15px] font-extrabold">RelayGrid</div>
            <div className="text-[11px] font-semibold" style={{ color: 'var(--rg-muted)' }}>
              #{init.dayIndex} · {init.date}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="rg-chip">🔥 {streak}</span>
          <span className="rg-chip">⏱ {clock(game.elapsed)}</span>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-4xl flex-1 gap-4 px-3 pb-6 pt-3 md:grid-cols-[minmax(0,1fr)_260px] md:items-start">
        <section className="flex flex-col items-center gap-3">
          <div
            className="rg-surface flex w-full max-w-[480px] items-center justify-between rounded-2xl px-4 py-2"
            aria-live="polite"
          >
            <Stat label="Moves" value={`${game.moves}/${game.budget}`} />
            <Stat label="Par" value={String(init.puzzle.par)} />
            <Stat label="Left" value={String(game.movesLeft)} />
            <Stat label="Next" value={solved ? '✓' : String(nextNode)} />
          </div>

          <div className="relative w-full max-w-[480px]">
            <div
              className="mb-2 h-1.5 w-full overflow-hidden rounded-full"
              style={{ background: 'var(--rg-line)' }}
            >
              <div
                className="h-full rounded-full transition-[width] duration-200"
                style={{
                  width: `${Math.round(moveRatio * 100)}%`,
                  background: game.movesLeft === 0 ? '#ef4444' : 'var(--rg-route)',
                }}
              />
            </div>
            <p className="mb-2 text-center text-[12px] font-bold" style={{ color: 'var(--rg-muted)' }}>
              {headline}
            </p>
            <Board
              puzzle={init.puzzle}
              path={game.path}
              hint={game.hint}
              nextTarget={game.nextTarget}
              locked={solved}
              onStep={game.step}
            />
            <div className="pointer-events-none absolute inset-x-0 -bottom-1 flex justify-center">
              {game.nudge !== null ? (
                <span
                  className="pointer-events-none rounded-full px-3 py-1 text-[12px] font-bold text-white shadow-lg"
                  style={{ background: '#b91c1c' }}
                >
                  {game.nudge}
                </span>
              ) : null}
            </div>
          </div>

          <div className="flex w-full max-w-[480px] items-center gap-2">
            <button
              type="button"
              className="rg-btn min-h-11 flex-1 text-[13px]"
              onClick={game.undo}
              disabled={solved || game.path.length === 0}
            >
              ↩ Undo
            </button>
            <button
              type="button"
              className="rg-btn min-h-11 flex-1 text-[13px]"
              onClick={game.reset}
              disabled={solved || game.path.length === 0}
            >
              ⟲ Reset
            </button>
            <button
              type="button"
              className="rg-btn min-h-11 flex-1 text-[13px]"
              onClick={game.requestHint}
              disabled={solved || game.hintUsed}
            >
              💡 {game.hintUsed ? 'Hint used' : 'Hint'}
            </button>
          </div>

          {solved ? (
            <div className="flex w-full max-w-[480px] flex-col gap-2">
              <p className="text-center text-[12px] font-semibold" style={{ color: 'var(--rg-muted)' }}>
                {game.moves} moves · par {init.puzzle.par} · {clock(game.elapsed)}
                {game.result?.rank ? ` · #${game.result.rank} today` : ''}
              </p>
              <ShareButton
                puzzle={init.puzzle}
                path={game.path}
                moves={game.moves}
                streak={streak}
                label="Copy Reddit comment grid"
              />
              {game.status === 'won' && game.result === null && init.solved === null ? (
                <p className="text-center text-[11px]" style={{ color: 'var(--rg-muted)' }}>
                  Saving your score…
                </p>
              ) : null}
            </div>
          ) : null}
        </section>

        <aside className="flex w-full flex-col gap-3">
          <section className="rg-surface rounded-2xl p-3">
            <h2 className="mb-2 text-[11px] font-extrabold uppercase tracking-wide" style={{ color: 'var(--rg-muted)' }}>
              Today&apos;s grid · {players} played
            </h2>
            <Leaderboard entries={leaderboard} me={init.username} />
          </section>

          <section className="rg-surface rounded-2xl p-3">
            <h2 className="mb-2 text-[11px] font-extrabold uppercase tracking-wide" style={{ color: 'var(--rg-muted)' }}>
              How to play
            </h2>
            <ul className="flex flex-col gap-1.5 text-[12px] leading-snug" style={{ color: 'var(--rg-muted)' }}>
              <li>· Drag from node 1 and touch 1 → 2 → 3 → 4 → 5 in order.</li>
              <li>· Blue blocks are walls; your route cannot enter them.</li>
              <li>· Finish within the move budget. Par is the shortest route.</li>
              <li>· 🟧 energy cells add +2 moves to the budget.</li>
              <li>· One hint a day. Fewest moves tops the leaderboard.</li>
            </ul>
          </section>

          {init.solved !== null ? (
            <section className="rg-surface rounded-2xl p-3">
              <h2 className="mb-1 text-[11px] font-extrabold uppercase tracking-wide" style={{ color: 'var(--rg-muted)' }}>
                Your finish
              </h2>
              <p className="text-[13px] font-bold">
                {init.solved.moves} moves · {clock(init.solved.seconds)} · #{init.solved.rank}
              </p>
              <p className="mt-1 text-[11px]" style={{ color: 'var(--rg-muted)' }}>
                A new grid lands every day at 00:05 UTC.
              </p>
            </section>
          ) : null}
        </aside>
      </main>

      {modalOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/55 p-3 sm:items-center"
          role="dialog"
          aria-modal="true"
        >
          <div
            className="rg-surface rg-scroll max-h-[88vh] w-full max-w-[420px] overflow-y-auto rounded-3xl p-5"
            style={{ paddingBottom: 'calc(1.25rem + env(safe-area-inset-bottom))' }}
          >
            <p className="text-[11px] font-extrabold uppercase tracking-widest" style={{ color: 'var(--rg-muted)' }}>
              RelayGrid #{init.dayIndex}
            </p>
            <h2 className="mt-1 text-2xl font-extrabold">{perfect ? 'Perfect route 🏅' : 'Cleared 🧩'}</h2>
            <p className="mt-1 text-[13px] font-semibold" style={{ color: 'var(--rg-muted)' }}>
              {game.moves} moves · par {init.puzzle.par} · {clock(game.elapsed)}
              {game.result?.rank ? ` · #${game.result.rank} of ${players} today` : ''}
            </p>

            <div className="mt-4 flex items-center gap-2">
              <span className="rg-chip">🔥 {streak} day streak</span>
              {game.result?.improved === true ? <span className="rg-chip">personal best kept</span> : null}
            </div>

            <div className="mt-4">
              <h3 className="mb-2 text-[11px] font-extrabold uppercase tracking-wide" style={{ color: 'var(--rg-muted)' }}>
                Today&apos;s leaderboard
              </h3>
              <Leaderboard entries={leaderboard} me={init.username} />
            </div>

            <div className="mt-5 flex flex-col gap-2">
              <ShareButton
                puzzle={init.puzzle}
                path={game.path}
                moves={game.moves}
                streak={streak}
                label="Copy Reddit comment grid"
              />
              <button
                type="button"
                className="rg-btn min-h-11 text-[14px]"
                onClick={() => {
                  setModalDismissed(true);
                  game.dismissResult();
                }}
              >
                Close
              </button>
            </div>
            <p className="mt-3 text-center text-[11px]" style={{ color: 'var(--rg-muted)' }}>
              Paste the grid in the post comments and come back tomorrow.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
};

const App = () => {
  const init = useInit();

  useEffect(() => {
    watchTheme();
  }, []);

  if (init.loading) {
    return <Loading />;
  }
  if (init.data === null) {
    return <LoadError message={init.error} />;
  }
  return <GameScreen init={init.data} />;
};

const root = document.getElementById('root');
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>
  );
}
