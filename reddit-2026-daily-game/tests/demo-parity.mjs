/**
 * Guard: the standalone demo must generate exactly the same puzzles as the
 * Devvit app, otherwise a grid copied from the demo would not match Reddit.
 *
 *   node --experimental-strip-types tests/demo-parity.mjs
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, '..', 'demo', 'index.html'), 'utf8');

const start = html.indexOf('const SIZE = 6;');
const end = html.indexOf('// Demo storage');
assert.ok(start > 0 && end > start, 'could not locate the demo engine block');
const source = html.slice(start, end);

const factory = new Function(
  `${source}\nreturn { generatePuzzle, hintCell, shareComment, optimalRoute, nextWaypointIndex, boostsInPath, areNeighbors, dateKeyFromDayIndex, dayIndexFor };`
);
const demo = factory();

const shared = await import('../src/shared/puzzle.ts');

let checked = 0;
let hintChecked = 0;

for (let day = 1; day <= 400; day += 1) {
  const dateKey = shared.dateKeyFromDayIndex(day);
  const a = shared.generatePuzzle(dateKey);
  const b = demo.generatePuzzle(dateKey);
  assert.deepEqual(JSON.parse(JSON.stringify(b)), JSON.parse(JSON.stringify(a)), `puzzle mismatch on ${dateKey}`);
  checked += 1;

  const route = shared.optimalRoute(a.size, a.walls, a.waypoints) ?? [];
  const demoRoute = demo.optimalRoute(b.walls, b.waypoints) ?? [];
  assert.deepEqual(demoRoute, route, `route mismatch on ${dateKey}`);

  // The hint must advance along the same optimal route in both engines.
  const path = [];
  for (let i = 0; i < route.length - 1; i += 1) {
    const stepA = shared.hintCell(a, path);
    const stepB = demo.hintCell(b, path);
    assert.equal(stepB, stepA, `hint mismatch on ${dateKey} at step ${i}`);
    hintChecked += 1;
    if (stepA === null) {
      break;
    }
    path.push(stepA);
  }

  const textA = shared.shareComment(a, route, { moves: a.par, streak: 4 });
  const textB = demo.shareComment(b, route, a.par, 4);
  assert.equal(textB, textA, `share text mismatch on ${dateKey}`);
}

console.log(`parity OK — ${checked} puzzles, ${hintChecked} hint steps, share text identical`);
