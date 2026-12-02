import { useRef } from 'react';

import { cellAt, type Puzzle } from '../../shared/puzzle';

type Direction = 'up' | 'down' | 'left' | 'right';

const directionTo = (from: number, to: number, size: number): Direction | null => {
  const delta = to - from;
  if (delta === -size) {
    return 'up';
  }
  if (delta === size) {
    return 'down';
  }
  if (delta === -1) {
    return 'left';
  }
  if (delta === 1) {
    return 'right';
  }
  return null;
};

type BoardProps = {
  puzzle: Puzzle;
  path: number[];
  hint: number | null;
  nextTarget: number | null;
  locked: boolean;
  onStep: (cell: number) => void;
};

/** The 6×6 board. Drag (mouse or finger) to lay the route down cell by cell. */
export const Board = ({ puzzle, path, hint, nextTarget, locked, onStep }: BoardProps) => {
  const gridRef = useRef<HTMLDivElement | null>(null);
  const dragging = useRef(false);

  const cellFromPoint = (clientX: number, clientY: number): number | null => {
    const grid = gridRef.current;
    if (!grid) {
      return null;
    }
    const rect = grid.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) {
      return null;
    }
    const size = puzzle.size;
    const col = Math.min(size - 1, Math.max(0, Math.floor(((clientX - rect.left) / rect.width) * size)));
    const row = Math.min(size - 1, Math.max(0, Math.floor(((clientY - rect.top) / rect.height) * size)));
    return cellAt(row, col, size);
  };

  const handlePointer = (clientX: number, clientY: number) => {
    const cell = cellFromPoint(clientX, clientY);
    if (cell !== null) {
      onStep(cell);
    }
  };

  const cells = Array.from({ length: puzzle.size * puzzle.size }, (_, index) => index);
  const walls = new Set(puzzle.walls);
  const boosts = new Set(puzzle.boosts);

  return (
    <div
      ref={gridRef}
      role="grid"
      aria-label="RelayGrid board"
      className="rg-board w-full select-none"
      style={{ gridTemplateColumns: `repeat(${puzzle.size}, minmax(0, 1fr))` }}
      onPointerDown={(event) => {
        if (locked) {
          return;
        }
        dragging.current = true;
        try {
          event.currentTarget.setPointerCapture(event.pointerId);
        } catch {
          // Older web views do not implement pointer capture; dragging still
          // works while the pointer stays over the board.
        }
        handlePointer(event.clientX, event.clientY);
      }}
      onPointerMove={(event) => {
        if (!dragging.current || locked) {
          return;
        }
        handlePointer(event.clientX, event.clientY);
      }}
      onPointerUp={() => {
        dragging.current = false;
      }}
      onPointerCancel={() => {
        dragging.current = false;
      }}
    >
      {cells.map((cell) => {
        const label = puzzle.waypoints.indexOf(cell);
        const routeIndex = path.indexOf(cell);
        const onRoute = routeIndex >= 0;
        const isWall = walls.has(cell);
        const prev = routeIndex > 0 ? path[routeIndex - 1] : undefined;
        const next = routeIndex >= 0 ? path[routeIndex + 1] : undefined;
        const bars: Direction[] = [];
        if (prev !== undefined) {
          const back = directionTo(cell, prev, puzzle.size);
          if (back !== null) {
            bars.push(back);
          }
        }
        if (next !== undefined) {
          const forward = directionTo(cell, next, puzzle.size);
          if (forward !== null) {
            bars.push(forward);
          }
        }
        return (
          <div
            key={cell}
            role="gridcell"
            aria-label={
              isWall
                ? 'block'
                : label >= 0
                  ? `node ${label + 1}`
                  : onRoute
                    ? 'your route'
                    : 'open'
            }
            className="rg-cell"
            data-cell={cell}
            data-wall={isWall ? 'true' : 'false'}
            data-route={onRoute ? 'true' : 'false'}
            data-head={routeIndex === path.length - 1 && path.length > 0 ? 'true' : 'false'}
            data-next={cell === nextTarget ? 'true' : 'false'}
            data-done={label >= 0 && onRoute && cell !== nextTarget ? 'true' : 'false'}
            data-hint={cell === hint ? 'true' : 'false'}
            style={{ aspectRatio: '1' }}
          >
            {bars.map((direction) => (
              <span key={direction} className={`rg-bar rg-bar-${direction}`} />
            ))}
            {label >= 0 ? <span className="rg-node">{label + 1}</span> : null}
            {label < 0 && boosts.has(cell) ? <span className="rg-bolt">⚡</span> : null}
          </div>
        );
      })}
    </div>
  );
};
