/* Pure tests for annotations.js (no DOM). Run: node tests/annotations.test.js */
'use strict';

const assert = require('assert');
const A = require('../chesscoach/static/annotations.js');

let passed = 0;
let total = 0;

function test(name, fn) {
  total += 1;
  try {
    fn();
    passed += 1;
  } catch (error) {
    process.exitCode = 1;
    console.error(`FAIL ${name}\n  ${error.message}`);
  }
}

test('COLORS is one config object with the four required colors', () => {
  assert.deepEqual(Object.keys(A.COLORS).sort(), ['blue', 'green', 'red', 'yellow']);
  for (const name of Object.keys(A.COLORS)) {
    assert.ok(/^#[0-9a-fA-F]{6}$/.test(A.COLORS[name].stroke), `${name} stroke`);
    assert.ok(A.COLORS[name].fill.startsWith('rgba('), `${name} fill`);
  }
});

test('colorFor mirrors the modifier mapping (red default, Shift green, Ctrl blue, Alt yellow)', () => {
  assert.equal(A.colorFor(), 'red');
  assert.equal(A.colorFor({}), 'red');
  assert.equal(A.colorFor({ shift: true }), 'green');
  assert.equal(A.colorFor({ ctrl: true }), 'blue');
  assert.equal(A.colorFor({ alt: true }), 'yellow');
});

test('toggleSquare toggles same color off and replaces different color', () => {
  const s = A.createState();
  s.toggleSquare('e4', 'red');
  assert.equal(s.squares.get('e4'), 'red');
  s.toggleSquare('e4', 'red');
  assert.equal(s.squares.has('e4'), false);
  s.toggleSquare('e4', 'green');
  s.toggleSquare('e4', 'blue');
  assert.equal(s.squares.get('e4'), 'blue');
  s.toggleSquare('bad', 'red');
  assert.equal(s.squares.has('bad'), false);
});

test('toggleArrow toggles the same from/to arrow off regardless of color', () => {
  const s = A.createState();
  assert.equal(s.toggleArrow('e2', 'e4', 'red'), true);
  assert.equal(s.arrows.size, 1);
  assert.equal(s.arrows.get('e2e4').color, 'red');
  assert.equal(s.arrows.get('e2e4').corner, null);
  assert.equal(s.toggleArrow('e2', 'e4', 'red'), false);
  assert.equal(s.arrows.size, 0);
  s.toggleArrow('e2', 'e4', 'green');
  s.toggleArrow('e2', 'e4', 'blue');
  assert.equal(s.arrows.size, 0);
  // same square is never an arrow; reverse direction is a distinct arrow
  s.toggleArrow('e4', 'e4', 'red');
  assert.equal(s.arrows.size, 0);
  s.toggleArrow('e2', 'e4', 'red', { x: 6, y: 4 });
  assert.deepEqual(s.arrows.get('e2e4').corner, { x: 6, y: 4 });
  s.toggleArrow('e4', 'e2', 'red');
  assert.equal(s.arrows.size, 2);
});

test('clear clears arrows, squares and preview', () => {
  const s = A.createState();
  s.toggleSquare('d5', 'yellow');
  s.toggleArrow('a1', 'h8', 'green');
  s.setPreview({ from: 'e2', color: 'red', point: { x: 4, y: 4 } });
  assert.equal(s.isEmpty(), false);
  s.clear();
  assert.equal(s.isEmpty(), true);
  assert.equal(s.arrows.size + s.squares.size, 0);
  assert.equal(s.preview, null);
});

test('squareCentre uses square coordinates and respects orientation', () => {
  assert.deepEqual(A.squareCentre('a8', 'white'), { x: 0.5, y: 0.5 });
  assert.deepEqual(A.squareCentre('h1', 'white'), { x: 7.5, y: 7.5 });
  assert.deepEqual(A.squareCentre('a8', 'black'), { x: 7.5, y: 7.5 });
  assert.deepEqual(A.squareCentre('h1', 'black'), { x: 0.5, y: 0.5 });
});

test('squareAtPoint maps pixels to squares and respects orientation', () => {
  const rect = { left: 100, top: 50, width: 800, height: 800 };
  assert.equal(A.squareAtPoint(150, 100, rect, 'white'), 'a8');
  assert.equal(A.squareAtPoint(850, 800, rect, 'white'), 'h1');
  assert.equal(A.squareAtPoint(150, 100, rect, 'black'), 'h1');
  assert.equal(A.squareAtPoint(850, 800, rect, 'black'), 'a8');
  assert.equal(A.squareAtPoint(50, 100, rect, 'white'), null);
  assert.equal(A.squareAtPoint(900, 100, rect, 'white'), null);
});

test('pointFromClient normalises to the 8x8 viewBox and clamps', () => {
  const rect = { left: 100, top: 50, width: 800, height: 800 };
  assert.deepEqual(A.pointFromClient(500, 450, rect), { x: 4, y: 4 });
  assert.deepEqual(A.pointFromClient(0, 0, rect), { x: 0, y: 0 });
  assert.deepEqual(A.pointFromClient(999, 999, rect), { x: 8, y: 8 });
});

test('arrowLine computes center-to-center endpoints shortened for the head', () => {
  const line = A.arrowLine({ x: 1, y: 1 }, { x: 5, y: 1 });
  assert.ok(line);
  assert.equal(line.x1, 1);
  assert.equal(line.y1, 1);
  assert.ok(line.x2 < 5);
  assert.ok(Math.abs(line.y2 - 1) < 1e-9);
  assert.equal(A.arrowLine({ x: 1, y: 1 }, { x: 1, y: 1 }), null);
});

test('isKnightMove accepts all eight knight moves and rejects others', () => {
  assert.equal(A.isKnightMove('d4', 'b3'), true);
  assert.equal(A.isKnightMove('d4', 'b5'), true);
  assert.equal(A.isKnightMove('d4', 'c2'), true);
  assert.equal(A.isKnightMove('d4', 'c6'), true);
  assert.equal(A.isKnightMove('d4', 'e2'), true);
  assert.equal(A.isKnightMove('d4', 'e6'), true);
  assert.equal(A.isKnightMove('d4', 'f3'), true);
  assert.equal(A.isKnightMove('d4', 'f5'), true);
  assert.equal(A.isKnightMove('d4', 'd5'), false);
  assert.equal(A.isKnightMove('d4', 'f4'), false);
  assert.equal(A.isKnightMove('d4', 'e5'), false);
  assert.equal(A.isKnightMove('d4', 'd4'), false);
});

test('bentArrowPath makes a rounded L path for a knight move in every direction', () => {
  const from = A.squareCentre('d4', 'white');
  const targets = ['b3', 'b5', 'c2', 'c6', 'e2', 'e6', 'f3', 'f5'];
  const seen = new Set();
  for (const square of targets) {
    const to = A.squareCentre(square, 'white');
    const bent = A.bentArrowPath(from, to);
    assert.ok(bent, `${square} should bend`);
    assert.ok(bent.d.startsWith('M '), `${square} path start`);
    assert.ok(bent.d.includes(' Q '), `${square} rounded elbow`);
    assert.ok(bent.d.includes(' L '), `${square} has straight legs`);
    // corner sits on the long leg first: horizontal for 2-file moves, vertical for 2-rank moves
    const dx = Math.abs(to.x - from.x);
    const dy = Math.abs(to.y - from.y);
    if (dx > dy) assert.equal(bent.corner.y, from.y);
    else assert.equal(bent.corner.x, from.x);
    // arrow tip stops just short of the target centre
    const endDist = Math.hypot(to.x - bent.x2, to.y - bent.y2);
    assert.ok(Math.abs(endDist - 0.12) < 1e-6, `${square} head clearance ${endDist}`);
    seen.add(bent.d);
  }
  assert.equal(seen.size, 8, 'all eight directions have distinct paths');
  // a knight move on a black-flipped board mirrors the geometry
  const blackFrom = A.squareCentre('d4', 'black');
  const blackBent = A.bentArrowPath(blackFrom, A.squareCentre('b3', 'black'));
  assert.ok(blackBent && blackBent.d.includes(' Q '));
});

test('bentArrowPath accepts any explicit L corner, not only knight geometry', () => {
  const bent = A.bentArrowPath({ x: 0.5, y: 7.5 }, { x: 5.5, y: 3.5 }, { x: 5.5, y: 7.5 });
  assert.ok(bent);
  assert.deepEqual(bent.corner, { x: 5.5, y: 7.5 });
  assert.ok(bent.d.includes(' Q '));
  // the elbow sits at the middle point of the first leg -> path starts right
  assert.ok(bent.d.startsWith('M 0.5 7.5'));
});

test('detectElbow detects any L gesture in all rotations and ignores straight drags', () => {
  const start = { x: 1, y: 1 };
  const end = { x: 5, y: 5 };
  const pathL = [
    { x: 1.5, y: 1.02 }, { x: 2, y: 1.01 }, { x: 3, y: 1 }, { x: 4, y: 1 },
    { x: 5, y: 1.02 }, { x: 5.02, y: 2 }, { x: 5, y: 3 }, { x: 5, y: 4 }, { x: 5, y: 5 }
  ];
  const hit = A.detectElbow(start, end, pathL);
  assert.ok(hit);
  assert.ok(Math.hypot(hit.corner.x - 5, hit.corner.y - 1) < 0.1);
  assert.ok(hit.detour > 0.35);
  // mirrored L
  const pathL2 = pathL.map((p) => ({ x: p.y, y: p.x }));
  const hit2 = A.detectElbow(start, end, pathL2);
  assert.ok(hit2);
  assert.ok(Math.hypot(hit2.corner.x - 1, hit2.corner.y - 5) < 0.1);
  // straight drag with tiny jitter is not an L
  const straight = pathL.map((p) => ({ x: p.x, y: p.x, j: p.y * 0 }));
  assert.equal(A.detectElbow(start, end, straight), null);
  // empty or too-short path
  assert.equal(A.detectElbow(start, end, []), null);
  assert.equal(A.detectElbow(start, end, [{ x: 1.1, y: 1.1 }]), null);
});

test('canonicalPoint mirrors points on a flipped board and is an involution', () => {
  const p = { x: 2, y: 6 };
  assert.deepEqual(A.canonicalPoint(p, 'white'), p);
  const flipped = A.canonicalPoint(p, 'black');
  assert.deepEqual(flipped, { x: 6, y: 2 });
  assert.deepEqual(A.canonicalPoint(flipped, 'black'), p);
});

console.log(`annotations: ${passed}/${total} ok`);
if (process.exitCode) {
  console.error('annotations tests failed');
  process.exit(1);
}
