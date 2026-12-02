import type { LeaderboardEntry } from '../../shared/api';

type LeaderboardProps = {
  entries: LeaderboardEntry[];
  me: string;
  compact?: boolean;
};

const medal = (index: number): string => {
  if (index === 0) {
    return '🥇';
  }
  if (index === 1) {
    return '🥈';
  }
  if (index === 2) {
    return '🥉';
  }
  return `${index + 1}`;
};

const clock = (seconds: number): string => {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return `${minutes}:${String(rest).padStart(2, '0')}`;
};

export const Leaderboard = ({ entries, me, compact = false }: LeaderboardProps) => {
  if (entries.length === 0) {
    return (
      <p className="text-[12px] leading-relaxed" style={{ color: 'var(--rg-muted)' }}>
        No one has finished today yet. The first route takes the top spot.
      </p>
    );
  }
  return (
    <ol className="flex flex-col gap-1">
      {entries.map((entry, index) => (
        <li
          key={entry.username}
          className="flex items-center gap-2 rounded-lg px-1.5 py-1 text-[12px]"
          style={{
            background: entry.username === me ? 'var(--rg-bg-deep)' : 'transparent',
          }}
        >
          <span className="w-4 text-center">{medal(index)}</span>
          <span className="min-w-0 flex-1 truncate font-semibold">
            {entry.username}
            {entry.username === me ? ' (you)' : ''}
          </span>
          {!compact ? (
            <span className="tabular-nums" style={{ color: 'var(--rg-muted)' }}>
              {clock(entry.seconds)}
            </span>
          ) : null}
          <span className="tabular-nums font-bold">{entry.moves}</span>
        </li>
      ))}
    </ol>
  );
};
