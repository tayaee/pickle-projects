import assert from 'node:assert/strict';
import test from 'node:test';

import {
  BOOST_BUDGET,
  PAR_SLACK,
  dayIndexFor,
  dateKeyFromDayIndex,
  generatePuzzle,
  hintCell,
  optimalRoute,
  shareGrid,
  validateSolution,
  utcDateKey,
  type Puzzle,
} from '../src/shared/puzzle.ts';

const dates = (count: number): string[] =>
  Array.from({ length: count }, (_, i) => dateKeyFromDayIndex(i + 1));

const collect = (puzzles: Puzzle[]) => {
  let minPar = Number.POSITIVE_INFINITY;
  let maxPar = 0;
  let totalPar = 0;
  let boostPuzzles = 0;
  let walled = 0;
  for (const puzzle of puzzles) {
    minPar = Math.min(minPar, puzzle.par);
    maxPar = Math.max(maxPar, puzzle.par);
    totalPar += puzzle.par;
    if (puzzle.boosts.length > 0) {
      boostPuzzles += 1;
    }
    walled += puzzle.walls.length;
  }
  return {
    minPar,
    maxPar,
    avgPar: Number((totalPar / puzzles.length).toFixed(2)),
    boostPuzzles,
    avgWalls: Number((walled / puzzles.length).toFixed(1)),
  };
};

test('every daily puzzle is solvable at par within the move budget', () => {
  const puzzles = dates(730).map(generatePuzzle);
  for (const puzzle of puzzles) {
    assert.equal(puzzle.size, 6);
    assert.equal(puzzle.waypoints.length, 5);
    assert.equal(new Set(puzzle.waypoints).size, 5, `duplicate waypoint on ${puzzle.date}`);
    assert.equal(puzzle.budget, puzzle.par + PAR_SLACK);

    const route = optimalRoute(puzzle.size, puzzle.walls, puzzle.waypoints);
    assert.ok(route, `no route on ${puzzle.date}`);
    assert.equal(route.length - 1, puzzle.par, `par mismatch on ${puzzle.date}`);

    const check = validateSolution(puzzle, route);
    assert.ok(check.ok, `par route rejected on ${puzzle.date}: ${check.ok ? '' : check.reason}`);
    if (check.ok) {
      assert.equal(check.moves, puzzle.par);
      assert.ok(check.moves <= check.budget);
    }

    for (const wall of puzzle.walls) {
      assert.ok(!puzzle.waypoints.includes(wall), `wall on waypoint ${puzzle.date}`);
    }
    for (const boost of puzzle.boosts) {
      assert.ok(!puzzle.walls.includes(boost), `boost on wall ${puzzle.date}`);
      assert.ok(!puzzle.waypoints.includes(boost), `boost on waypoint ${puzzle.date}`);
    }
  }
});

test('puzzle shape stays inside the designed difficulty band', () => {
  const stats = collect(dates(365).map(generatePuzzle));
  assert.ok(stats.minPar >= 10, `par too easy: ${stats.minPar}`);
  assert.ok(stats.maxPar <= 21, `par too hard: ${stats.maxPar}`);
  assert.ok(stats.avgPar > 13 && stats.avgPar < 19, `avg par ${stats.avgPar}`);
  assert.ok(stats.avgWalls >= 6.5, `too few walls: ${stats.avgWalls}`);
  assert.ok(stats.boostPuzzles > 300, `energy cells too rare: ${stats.boostPuzzles}/365`);
});

test('generation is deterministic and date-driven', () => {
  const a = generatePuzzle('2026-12-08');
  const b = generatePuzzle('2026-12-08');
  assert.deepEqual(a, b);
  const c = generatePuzzle('2026-12-09');
  assert.notDeepEqual(a.waypoints, c.waypoints);
  assert.equal(dayIndexFor('2026-01-01'), 1);
  assert.equal(dayIndexFor('2026-12-08'), 342);
  assert.equal(dateKeyFromDayIndex(342), '2026-12-08');
  assert.equal(utcDateKey(new Date('2026-12-02T11:50:00Z')), '2026-12-02');
});

test('rules reject broken paths', () => {
  const puzzle = generatePuzzle('2026-12-08');
  const route = optimalRoute(puzzle.size, puzzle.walls, puzzle.waypoints) ?? [];

  assert.equal(validateSolution(puzzle, []).ok, false);
  assert.equal(validateSolution(puzzle, [route[0] ?? 0]).ok, false);
  assert.equal(validateSolution(puzzle, [0, 1]).ok, false);

  // A path that stops before waypoint 5 fails.
  const truncated = route.slice(0, Math.max(2, route.length - 1));
  assert.equal(validateSolution(puzzle, truncated).ok, false);

  // A jump between non-neighbours fails.
  const first = route[0];
  const third = route[2];
  if (first !== undefined && third !== undefined) {
    const jumped = validateSolution(puzzle, [first, third]);
    assert.equal(jumped.ok, false);
  }

  // Wall cells are never enterable.
  const wall = puzzle.walls[0];
  if (wall !== undefined) {
    assert.equal(validateSolution(puzzle, [puzzle.waypoints[0] ?? 0, wall]).ok, false);
  }
});

test('energy cells extend the budget', () => {
  const puzzle = dates(120).map(generatePuzzle).find((p) => p.boosts.length > 0);
  assert.ok(puzzle, 'expected at least one puzzle with an energy cell');
  if (!puzzle) {
    return;
  }
  const route = optimalRoute(puzzle.size, puzzle.walls, puzzle.waypoints) ?? [];
  const check = validateSolution(puzzle, route);
  assert.ok(check.ok);
  if (check.ok) {
    assert.equal(check.budget, puzzle.par + PAR_SLACK + check.boosts * BOOST_BUDGET);
  }
});

test('hint points at a legal next step', () => {
  const puzzle = generatePuzzle('2026-12-05');
  const route = optimalRoute(puzzle.size, puzzle.walls, puzzle.waypoints) ?? [];
  let path: number[] = [];
  const first = hintCell(puzzle, path);
  assert.equal(first, puzzle.waypoints[0]);
  path = [first ?? 0];
  for (let i = 1; i < route.length; i += 1) {
    const next = hintCell(puzzle, path);
    assert.ok(next !== null, `hint missing at step ${i}`);
    assert.equal(next, route[i], `hint diverged at step ${i}`);
    if (next === null) {
      return;
    }
    path.push(next);
  }
  assert.ok(validateSolution(puzzle, path).ok);
});

test('share grid renders the route and the legend', () => {
  const puzzle = generatePuzzle('2026-12-08');
  const route = optimalRoute(puzzle.size, puzzle.walls, puzzle.waypoints) ?? [];
  const text = shareGrid(puzzle, route, { moves: puzzle.par, streak: 3 });
  const lines = text.split('\n');
  assert.equal(lines.length, 7);
  assert.match(lines[0] ?? '', /^RelayGrid #\d+ · \d+ moves \(par \d+\) · 🔥3$/);
  for (const line of lines.slice(1)) {
    assert.equal([...line].length, 6);
  }
  const emoji = lines.slice(1).join('');
  assert.ok([...emoji].every((char) => '🟩⬜🟦🟨🟧'.includes(char)));
  assert.ok(emoji.includes('🟨'));
});
