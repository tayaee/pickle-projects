import type { Puzzle } from '../../shared/puzzle';

type MiniBoardProps = {
  puzzle: Puzzle;
  path?: number[] | null;
};

/** A thumbnail of the day's board for the feed card. */
export const MiniBoard = ({ puzzle, path }: MiniBoardProps) => {
  const route = new Set(path ?? []);
  const cells = Array.from({ length: puzzle.size * puzzle.size }, (_, index) => index);
  return (
    <div
      className="rg-mini w-full"
      style={{ gridTemplateColumns: `repeat(${puzzle.size}, minmax(0, 1fr))` }}
      aria-hidden="true"
    >
      {cells.map((cell) => (
        <div
          key={cell}
          className="rg-mini-cell"
          data-wall={puzzle.walls.includes(cell) ? 'true' : 'false'}
          data-waypoint={puzzle.waypoints.includes(cell) ? 'true' : 'false'}
          data-boost={puzzle.boosts.includes(cell) ? 'true' : 'false'}
          data-route={route.has(cell) ? 'true' : 'false'}
        />
      ))}
    </div>
  );
};
