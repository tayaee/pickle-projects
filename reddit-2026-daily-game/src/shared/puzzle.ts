/**
 * RelayGrid — shared puzzle engine.
 *
 * The same module runs on the Devvit server (authoritative validation) and in
 * the web view (rendering + live rules), so a puzzle only ever exists in one
 * canonical form. Everything below is deterministic: a UTC date string maps to
 * exactly one puzzle, on every machine, forever.
 */

export const GRID_SIZE = 6;
export const WAYPOINT_COUNT = 5;
/** Extra moves granted on top of par so a single detour does not fail the day. */
export const PAR_SLACK = 4;
/** Moves granted by each energy cell the player routes through. */
export const BOOST_BUDGET = 2;

const DAY_MS = 86_400_000;
/** Day #1 is 2026-01-01 (UTC). */
const PUZZLE_EPOCH_MS = Date.UTC(2026, 0, 1);

export type Puzzle = {
  date: string;
  dayIndex: number;
  size: number;
  walls: number[];
  /** Five cell indexes, in order: waypoint 1 .. waypoint 5. */
  waypoints: number[];
  /** Energy cells: stepping on one grants BOOST_BUDGET extra moves. */
  boosts: number[];
  /** Fewest moves that visit every waypoint in order (walls only). */
  par: number;
  /** Moves the player may spend before the day fails (par + PAR_SLACK). */
  budget: number;
};

export type SolutionCheck =
  | { ok: true; moves: number; boosts: number; budget: number }
  | { ok: false; reason: string };

// ---------------------------------------------------------------------------
// Dates and randomness
// ---------------------------------------------------------------------------

export const utcDateKey = (date: Date): string => date.toISOString().slice(0, 10);

export const dateKeyFromDayIndex = (dayIndex: number): string =>
  new Date(PUZZLE_EPOCH_MS + (dayIndex - 1) * DAY_MS).toISOString().slice(0, 10);

export const dayIndexFor = (dateKey: string): number => {
  const ms = Date.parse(`${dateKey}T00:00:00.000Z`);
  if (Number.isNaN(ms)) {
    return 1;
  }
  return Math.floor((ms - PUZZLE_EPOCH_MS) / DAY_MS) + 1;
};

/** FNV-1a 32-bit hash — stable across runtimes. */
export const hashString = (input: string): number => {
  let hash = 0x811c9dc5;
  for (let i = 0; i < input.length; i += 1) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash >>> 0;
};

/** mulberry32 — small, fast, deterministic PRNG. */
export const mulberry32 = (seed: number): (() => number) => {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

const pick = <T>(rng: () => number, items: readonly T[]): T | null => {
  if (items.length === 0) {
    return null;
  }
  const index = Math.floor(rng() * items.length);
  const value = items[index];
  return value === undefined ? null : value;
};

const shuffled = <T>(rng: () => number, items: readonly T[]): T[] => {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    const a = copy[i];
    const b = copy[j];
    if (a === undefined || b === undefined) {
      continue;
    }
    copy[i] = b;
    copy[j] = a;
  }
  return copy;
};

// ---------------------------------------------------------------------------
// Grid helpers
// ---------------------------------------------------------------------------

export const rowOf = (cell: number, size: number = GRID_SIZE): number => Math.floor(cell / size);

export const colOf = (cell: number, size: number = GRID_SIZE): number => cell % size;

export const cellAt = (row: number, col: number, size: number = GRID_SIZE): number =>
  row * size + col;

export const neighborsOf = (cell: number, size: number = GRID_SIZE): number[] => {
  const row = rowOf(cell, size);
  const col = colOf(cell, size);
  const result: number[] = [];
  if (row > 0) {
    result.push(cellAt(row - 1, col, size));
  }
  if (row < size - 1) {
    result.push(cellAt(row + 1, col, size));
  }
  if (col > 0) {
    result.push(cellAt(row, col - 1, size));
  }
  if (col < size - 1) {
    result.push(cellAt(row, col + 1, size));
  }
  return result;
};

export const areNeighbors = (a: number, b: number, size: number = GRID_SIZE): boolean => {
  const rowDelta = Math.abs(rowOf(a, size) - rowOf(b, size));
  const colDelta = Math.abs(colOf(a, size) - colOf(b, size));
  return rowDelta + colDelta === 1;
};

/** Breadth-first shortest path over open cells; null when no route exists. */
const bfsPath = (
  size: number,
  walls: ReadonlySet<number>,
  from: number,
  to: number
): number[] | null => {
  if (from === to) {
    return [from];
  }
  const previous = new Map<number, number>();
  const seen = new Set<number>([from]);
  const queue: number[] = [from];
  for (let head = 0; head < queue.length; head += 1) {
    const current = queue[head];
    if (current === undefined) {
      continue;
    }
    for (const next of neighborsOf(current, size)) {
      if (seen.has(next) || walls.has(next)) {
        continue;
      }
      seen.add(next);
      previous.set(next, current);
      if (next === to) {
        const route: number[] = [to];
        let cursor = to;
        while (cursor !== from) {
          const parent = previous.get(cursor);
          if (parent === undefined) {
            return null;
          }
          route.push(parent);
          cursor = parent;
        }
        return route.reverse();
      }
      queue.push(next);
    }
  }
  return null;
};

/** Shortest route through the waypoints, in order. null when any leg is blocked. */
export const optimalRoute = (size: number, walls: number[], waypoints: number[]): number[] | null => {
  const route: number[] = [];
  for (let i = 0; i < waypoints.length - 1; i += 1) {
    const from = waypoints[i];
    const to = waypoints[i + 1];
    if (from === undefined || to === undefined) {
      return null;
    }
    // Later waypoints count as blocked: a leg must not run through checkpoint
    // 4 on its way to checkpoint 3, which the order rule forbids.
    const blocked = new Set(walls);
    for (let j = i + 2; j < waypoints.length; j += 1) {
      const later = waypoints[j];
      if (later !== undefined) {
        blocked.add(later);
      }
    }
    const leg = bfsPath(size, blocked, from, to);
    if (!leg) {
      return null;
    }
    // Drop the shared joint so the concatenated route has no duplicate step.
    route.push(...(route.length === 0 ? leg : leg.slice(1)));
  }
  return route.length > 0 ? route : null;
};

export const parFor = (size: number, walls: number[], waypoints: number[]): number | null => {
  const route = optimalRoute(size, walls, waypoints);
  return route ? route.length - 1 : null;
};

export const distanceBetween = (
  size: number,
  walls: ReadonlySet<number>,
  from: number,
  to: number
): number | null => {
  const route = bfsPath(size, walls, from, to);
  return route ? route.length - 1 : null;
};

// ---------------------------------------------------------------------------
// Generation
// ---------------------------------------------------------------------------

const chooseWalls = (rng: () => number, size: number, count: number): number[] => {
  const cells = Array.from({ length: size * size }, (_, i) => i);
  const pool = shuffled(rng, cells);
  return pool.slice(0, count).sort((a, b) => a - b);
};

const chooseWaypoints = (rng: () => number, size: number, walls: number[]): number[] | null => {
  const wallSet = new Set(walls);
  const open = Array.from({ length: size * size }, (_, i) => i).filter((c) => !wallSet.has(c));
  if (open.length < 14) {
    return null;
  }
  for (let attempt = 0; attempt < 60; attempt += 1) {
    const start = pick(rng, open);
    if (start === null) {
      return null;
    }
    const far = open.filter((cell) => {
      if (cell === start) {
        return false;
      }
      const d = distanceBetween(size, wallSet, start, cell);
      return d !== null && d >= 7;
    });
    const end = pick(rng, far);
    if (end === null) {
      continue;
    }
    const middle: number[] = [];
    let cursor = start;
    let ok = true;
    for (let step = 0; step < 3; step += 1) {
      const candidates = open.filter((cell) => {
        if (cell === start || cell === end || middle.includes(cell)) {
          return false;
        }
        const fromCursor = distanceBetween(size, wallSet, cursor, cell);
        const toEnd = distanceBetween(size, wallSet, cell, end);
        return fromCursor !== null && fromCursor >= 2 && toEnd !== null && toEnd >= 2;
      });
      const next = pick(rng, candidates);
      if (next === null) {
        ok = false;
        break;
      }
      middle.push(next);
      cursor = next;
    }
    if (!ok) {
      continue;
    }
    return [start, ...middle, end];
  }
  return null;
};

const chooseBoosts = (
  rng: () => number,
  size: number,
  walls: number[],
  waypoints: number[],
  route: number[],
  dayIndex: number
): number[] => {
  const wallSet = new Set(walls);
  const routeSet = new Set(route);
  const reserved = new Set(waypoints);
  const onRouteEdge = Array.from({ length: size * size }, (_, i) => i).filter((cell) => {
    if (wallSet.has(cell) || routeSet.has(cell) || reserved.has(cell)) {
      return false;
    }
    return neighborsOf(cell, size).some((n) => routeSet.has(n) && !reserved.has(n));
  });
  const offRoute = Array.from({ length: size * size }, (_, i) => i).filter(
    (cell) => !wallSet.has(cell) && !routeSet.has(cell) && !reserved.has(cell)
  );
  const target = dayIndex % 4 === 0 ? 2 : 1;
  const chosen: number[] = [];
  const first = pick(rng, onRouteEdge) ?? pick(rng, offRoute);
  if (first !== null) {
    chosen.push(first);
  }
  if (target === 2) {
    const rest = offRoute.filter((cell) => !chosen.includes(cell) && !neighborsOf(cell, size).some((n) => chosen.includes(n)));
    const second = pick(rng, rest);
    if (second !== null) {
      chosen.push(second);
    }
  }
  return chosen.sort((a, b) => a - b);
};

const fallbackPuzzle = (dateKey: string, dayIndex: number): Puzzle => {
  const size = GRID_SIZE;
  const walls: number[] = [];
  const waypoints = [0, 5, 17, 30, 35];
  const par = parFor(size, walls, waypoints) ?? 20;
  return {
    date: dateKey,
    dayIndex,
    size,
    walls,
    waypoints,
    boosts: [9],
    par,
    budget: par + PAR_SLACK,
  };
};

export const generatePuzzle = (dateKey: string): Puzzle => {
  const size = GRID_SIZE;
  const dayIndex = dayIndexFor(dateKey);
  const baseSeed = hashString(`relaygrid:v1:${dateKey}`);
  const wallTarget = 7 + (((dayIndex % 5) + 5) % 5);

  for (let attempt = 0; attempt < 160; attempt += 1) {
    const rng = mulberry32((baseSeed + Math.imul(attempt, 0x9e3779b1)) >>> 0);
    const walls = chooseWalls(rng, size, wallTarget);
    const waypoints = chooseWaypoints(rng, size, walls);
    if (!waypoints) {
      continue;
    }
    const route = optimalRoute(size, walls, waypoints);
    if (!route) {
      continue;
    }
    // The web view draws a route without retracing a cell, so par has to be
    // reachable that way: reject boards whose shortest route crosses itself.
    if (new Set(route).size !== route.length) {
      continue;
    }
    const par = route.length - 1;
    if (par < 10 || par > 21) {
      continue;
    }
    const boosts = chooseBoosts(rng, size, walls, waypoints, route, dayIndex);
    return {
      date: dateKey,
      dayIndex,
      size,
      walls,
      waypoints,
      boosts,
      par,
      budget: par + PAR_SLACK,
    };
  }
  return fallbackPuzzle(dateKey, dayIndex);
};

export const puzzleForDate = (date: Date): Puzzle => generatePuzzle(utcDateKey(date));

// ---------------------------------------------------------------------------
// Rules
// ---------------------------------------------------------------------------

/** Index of the waypoint label for a cell, or -1 when the cell is not a waypoint. */
export const waypointLabelAt = (puzzle: Puzzle, cell: number): number =>
  puzzle.waypoints.indexOf(cell);

/**
 * How many waypoints after #1 the given path has collected, in order (0..4).
 * Returns -1 when the path breaks the order rule (it entered a later waypoint too early).
 */
const waypointsReached = (puzzle: Puzzle, path: number[]): number => {
  let next = 1;
  for (const cell of path) {
    const label = waypointLabelAt(puzzle, cell);
    if (label === next) {
      next += 1;
    } else if (label > next) {
      return -1;
    }
  }
  return next - 1;
};

export const nextWaypointIndex = (puzzle: Puzzle, path: number[]): number => {
  if (path.length === 0) {
    return 0;
  }
  const reached = waypointsReached(puzzle, path);
  if (reached < 0) {
    return 1;
  }
  return Math.min(reached + 1, WAYPOINT_COUNT - 1);
};

export const nextTargetCell = (puzzle: Puzzle, path: number[]): number | null => {
  const target = puzzle.waypoints[nextWaypointIndex(puzzle, path)];
  return target === undefined ? null : target;
};

export const boostsInPath = (puzzle: Puzzle, path: number[]): number => {
  const boosts = new Set(puzzle.boosts);
  return new Set(path.filter((cell) => boosts.has(cell))).size;
};

export const validateSolution = (puzzle: Puzzle, path: number[]): SolutionCheck => {
  const size = puzzle.size;
  const wallSet = new Set(puzzle.walls);
  const start = puzzle.waypoints[0];
  const finish = puzzle.waypoints[WAYPOINT_COUNT - 1];

  if (path.length < 2) {
    return { ok: false, reason: 'too-short' };
  }
  if (path[0] !== start) {
    return { ok: false, reason: 'must-start-at-1' };
  }
  if (path.length > size * size * 2) {
    return { ok: false, reason: 'too-long' };
  }

  for (let i = 0; i < path.length; i += 1) {
    const cell = path[i];
    if (cell === undefined || !Number.isInteger(cell) || cell < 0 || cell >= size * size) {
      return { ok: false, reason: 'bad-cell' };
    }
    if (wallSet.has(cell)) {
      return { ok: false, reason: 'wall' };
    }
    if (i > 0) {
      const previous = path[i - 1];
      if (previous === undefined || !areNeighbors(previous, cell, size)) {
        return { ok: false, reason: 'not-adjacent' };
      }
    }
  }

  if (waypointsReached(puzzle, path) !== WAYPOINT_COUNT - 1) {
    return { ok: false, reason: 'missed-waypoint' };
  }
  if (path[path.length - 1] !== finish) {
    return { ok: false, reason: 'must-end-at-5' };
  }

  const boostSet = new Set(puzzle.boosts);
  const boostsHit = new Set(path.filter((cell) => boostSet.has(cell))).size;
  const budget = puzzle.budget + boostsHit * BOOST_BUDGET;
  const moves = path.length - 1;
  if (moves > budget) {
    return { ok: false, reason: 'over-budget' };
  }
  return { ok: true, moves, boosts: boostsHit, budget };
};

/** The next cell of the best remaining route — used by the single daily hint. */
export const hintCell = (puzzle: Puzzle, path: number[]): number | null => {
  const last = path[path.length - 1];
  if (last === undefined) {
    const first = puzzle.waypoints[0];
    return first === undefined ? null : first;
  }
  const reached = waypointsReached(puzzle, path);
  const fromIndex = reached < 0 ? 1 : reached + 1;
  let cursor = last;
  for (let index = fromIndex; index < puzzle.waypoints.length; index += 1) {
    const target = puzzle.waypoints[index];
    if (target === undefined) {
      continue;
    }
    if (target === cursor) {
      continue;
    }
    const blocked = new Set(puzzle.walls);
    for (const cell of path) {
      if (cell !== cursor) {
        blocked.add(cell);
      }
    }
    for (let later = index + 1; later < puzzle.waypoints.length; later += 1) {
      const cell = puzzle.waypoints[later];
      if (cell !== undefined) {
        blocked.add(cell);
      }
    }
    const leg = bfsPath(puzzle.size, blocked, cursor, target);
    if (!leg) {
      continue;
    }
    const step = leg[1];
    if (step !== undefined) {
      return step;
    }
    cursor = target;
  }
  return null;
};

// ---------------------------------------------------------------------------
// Sharing
// ---------------------------------------------------------------------------

const EMOJI = {
  route: '🟩',
  open: '⬜',
  wall: '🟦',
  waypoint: '🟨',
  boost: '🟧',
} as const;

export const cellEmoji = (puzzle: Puzzle, cell: number, route: ReadonlySet<number>): string => {
  if (puzzle.walls.includes(cell)) {
    return EMOJI.wall;
  }
  if (puzzle.waypoints.includes(cell)) {
    return EMOJI.waypoint;
  }
  if (route.has(cell)) {
    return EMOJI.route;
  }
  if (puzzle.boosts.includes(cell)) {
    return EMOJI.boost;
  }
  return EMOJI.open;
};

export type ShareInput = {
  moves: number | null;
  streak: number;
  seconds?: number | null;
};

export const shareGrid = (puzzle: Puzzle, path: number[] | null, input: ShareInput): string => {
  const route = new Set(path ?? []);
  const rows: string[] = [];
  for (let row = 0; row < puzzle.size; row += 1) {
    let line = '';
    for (let col = 0; col < puzzle.size; col += 1) {
      line += cellEmoji(puzzle, cellAt(row, col, puzzle.size), route);
    }
    rows.push(line);
  }
  const headline =
    input.moves === null
      ? `RelayGrid #${puzzle.dayIndex} · par ${puzzle.par} · 🔥${input.streak}`
      : `RelayGrid #${puzzle.dayIndex} · ${input.moves} moves (par ${puzzle.par}) · 🔥${input.streak}`;
  return [headline, ...rows].join('\n');
};

/** Full comment text: emoji grid plus a one-line invitation. */
export const shareComment = (puzzle: Puzzle, path: number[] | null, input: ShareInput): string =>
  `${shareGrid(puzzle, path, input)}\n\nPlay today's RelayGrid 🧩`;
