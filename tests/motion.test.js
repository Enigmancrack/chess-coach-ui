/* Node test suite for static/motion.js (run through pytest or directly). */
'use strict';

const assert = require('node:assert/strict');
const M = require('../chesscoach/static/motion.js');

const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR';
const FILES = 'abcdefgh';

function fenMap(fen) {
  const map = new Map();
  const [placement] = fen.split(' ');
  placement.split('/').forEach((row, index) => {
    let file = 0;
    for (const token of row) {
      if (token >= '1' && token <= '8') { file += Number(token); continue; }
      const color = token === token.toUpperCase() ? 'w' : 'b';
      map.set(FILES[file] + (8 - index), color + token.toLowerCase());
      file += 1;
    }
  });
  return map;
}

function moveOn(map, from, to, code) {
  const next = new Map(map);
  next.delete(from);
  next.set(to, code || map.get(from));
  return next;
}

let passed = 0;
let total = 0;

function test(name, fn) {
  total += 1;
  try {
    fn();
    passed += 1;
  } catch (error) {
    console.error(`FAIL ${name}: ${error.message}`);
    process.exitCode = 1;
  }
}

test('easeInOutCubic endpoints and midpoint', () => {
  assert.equal(M.easeInOutCubic(0), 0);
  assert.equal(M.easeInOutCubic(0.5), 0.5);
  assert.equal(M.easeInOutCubic(1), 1);
  assert.equal(M.easeInOutCubic(0.25), 4 * 0.25 ** 3);
  assert.ok(M.easeInOutCubic(0.75) > 0.5);
  assert.equal(M.easeInOutCubic(2), 1);
  assert.equal(M.easeInOutCubic(-1), 0);
});

test('animation speed map matches the researched values', () => {
  assert.equal(M.animationMs('default'), 200);
  assert.equal(M.animationMs('none'), 0);
  assert.equal(M.animationMs('fast'), 120);
  assert.equal(M.animationMs('normal'), 250);
  assert.equal(M.animationMs('slow'), 500);
  assert.equal(M.animationMs('nonsense'), M.DEFAULT_ANIMATION_MS);
  assert.equal(M.DEFAULT_ANIMATION_MS, 200);
});

test('drag centre uses half a square and no scale', () => {
  const rect = { left: 10, top: 20, width: 800, height: 800 };
  assert.deepEqual(M.dragCentre(110, 120, rect), { x: 50, y: 50 });
  assert.deepEqual(M.dragCentre(790, 20, rect), { x: 730, y: -50 });
});

test('squareFromPoint respects orientation and bounds', () => {
  const rect = { left: 0, top: 0, width: 800, height: 800 };
  assert.equal(M.squareFromPoint(50, 50, rect, 'white'), 'a8');
  assert.equal(M.squareFromPoint(50, 750, rect, 'white'), 'a1');
  assert.equal(M.squareFromPoint(750, 750, rect, 'white'), 'h1');
  assert.equal(M.squareFromPoint(50, 50, rect, 'black'), 'h1');
  assert.equal(M.squareFromPoint(750, 750, rect, 'black'), 'a8');
  assert.equal(M.squareFromPoint(-1, 50, rect, 'white'), null);
  assert.equal(M.squareFromPoint(900, 50, rect, 'white'), null);
});

test('grid distance is Chebyshev', () => {
  assert.equal(M.gridDistance('e2', 'e4'), 2);
  assert.equal(M.gridDistance('a1', 'c3'), 2);
  assert.equal(M.gridDistance('a1', 'a1'), 0);
});

test('eval bar fill inverts for white at the bottom', () => {
  assert.equal(M.evalFillPercent(70, 'white'), 30);
  assert.equal(M.evalFillPercent(70, 'black'), 70);
  assert.equal(M.evalFillPercent(0, 'white'), 100);
  assert.equal(M.evalFillPercent(100, 'white'), 0);
  assert.equal(M.evalFillPercent(120, 'black'), 100);
  assert.equal(M.winPercent(0), 50);
});

test('arrow geometry and shared-destination shortening', () => {
  const plain = M.arrowGeometry('a1', 'a8');
  assert.equal(plain.x1, 0.5);
  assert.equal(plain.y1, 7.5);
  assert.equal(plain.x2, 0.5);
  assert.ok(Math.abs(plain.y2 - 0.66) < 1e-9);
  const shifted = M.arrowGeometry('a1', 'a8', { shorten: M.ARROW_DEST_SHIFT });
  assert.ok(Math.abs(shifted.y2 - 0.9725) < 1e-9);
  assert.equal(M.arrowGeometry('e4', 'e4'), null);
});

test('fenToMap uses absolute squares (orientation independent)', () => {
  const map = M.fenToMap('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
  assert.equal(map.get('a8'), 'br');
  assert.equal(map.get('e1'), 'wk');
  assert.equal(map.get('d1'), 'wq');
  assert.equal(map.get('c7'), 'bp');
  assert.equal(map.get('h2'), 'wp');
  assert.equal(map.size, 32);
});

test('diffPosition reports the played move as a slide', () => {
  const start = fenMap(START);
  const after = moveOn(start, 'e2', 'e4');
  const diff = M.diffPosition([...start].map(([square, code]) => ({ square, code })),
    after, { from: 'e2', to: 'e4' });
  assert.equal(diff.slides.length, 1);
  assert.deepEqual(diff.slides[0], { from: 'e2', to: 'e4', code: 'wp' });
  assert.equal(diff.stays.length, 31);
  assert.equal(diff.added.length, 0);
  assert.equal(diff.removed.length, 0);
});

test('diffPosition pairs a captured piece for the fade', () => {
  const oldMap = new Map([['a1', 'wr'], ['a8', 'br']]);
  const newMap = new Map([['a8', 'wr']]);
  const diff = M.diffPosition([...oldMap].map(([square, code]) => ({ square, code })),
    newMap, { from: 'a1', to: 'a8' });
  assert.deepEqual(diff.slides, [{ from: 'a1', to: 'a8', code: 'wr' }]);
  assert.deepEqual(diff.removed, [{ square: 'a8', code: 'br', captureAt: 'a8' }]);
});

test('diffPosition handles castling as two slides', () => {
  const oldMap = new Map([['e1', 'wk'], ['h1', 'wr']]);
  const newMap = new Map([['g1', 'wk'], ['f1', 'wr']]);
  const diff = M.diffPosition([...oldMap].map(([square, code]) => ({ square, code })),
    newMap, { from: 'e1', to: 'g1' });
  assert.equal(diff.slides.length, 2);
  assert.deepEqual(diff.slides.find((s) => s.code === 'wr'), { from: 'h1', to: 'f1', code: 'wr' });
  assert.equal(diff.removed.length, 0);
});

test('diffPosition slides a promoting pawn from its square', () => {
  const diff = M.diffPosition([{ square: 'a7', code: 'wp' }],
    new Map([['a8', 'wq']]), { from: 'a7', to: 'a8' });
  assert.deepEqual(diff.slides, [{ from: 'a7', to: 'a8', code: 'wq' }]);
  assert.equal(diff.removed.length, 0);
});

test('diffPosition picks the nearest vanished same-role piece', () => {
  const old = [{ square: 'a1', code: 'wr' }, { square: 'h1', code: 'wr' }];
  const diff = M.diffPosition(old, new Map([['b1', 'wr']]), null);
  assert.deepEqual(diff.slides, [{ from: 'a1', to: 'b1', code: 'wr' }]);
});

test('diffPosition adds pieces with no same-role origin', () => {
  const diff = M.diffPosition([], new Map([['d4', 'wq']]), null);
  assert.deepEqual(diff.added, [{ square: 'd4', code: 'wq' }]);
  assert.equal(diff.slides.length, 0);
});

test('premoveUci only emits legal, present, properly promoted moves', () => {
  const legal = { e2: ['e4'], a7: ['a8'] };
  assert.equal(M.premoveUci({ from: 'e2', to: 'e4' }, legal, { e2: 'wp' }), 'e2e4');
  assert.equal(M.premoveUci({ from: 'e2', to: 'e5' }, legal, { e2: 'wp' }), null);
  assert.equal(M.premoveUci({ from: 'd2', to: 'd4' }, legal, { e2: 'wp' }), null);
  assert.equal(M.premoveUci({ from: 'a7', to: 'a8', promo: 'n' }, legal, { a7: 'wp' }), 'a7a8n');
  assert.equal(M.premoveUci({ from: 'a7', to: 'a8' }, legal, { a7: 'wp' }), 'a7a8q');
  assert.equal(M.premoveUci({ from: 'h1', to: 'h2', promo: 'q' },
    { h1: ['h2'] }, { h1: 'wr' }), 'h1h2');
  assert.equal(M.premoveUci(null, legal, { e2: 'wp' }), null);
});

test('soundForMove follows san priority', () => {
  assert.equal(M.soundForMove({ san: 'Qxd8#', flags: { capture: true } }, 'white'), 'checkmate');
  assert.equal(M.soundForMove({ san: 'Qxd8+', flags: { capture: true } }, 'white'), 'move-check');
  assert.equal(M.soundForMove({ san: 'Qxd8', flags: { capture: true } }, 'white'), 'capture');
  assert.equal(M.soundForMove({ san: 'e8=Q+', flags: { promotion: true } }, 'white'), 'promote');
  assert.equal(M.soundForMove({ san: 'O-O', flags: { castle: true } }, 'white'), 'castle');
  assert.equal(M.soundForMove({ san: 'e4', color: 'white' }, 'white'), 'move-self');
  assert.equal(M.soundForMove({ san: 'e5', color: 'black' }, 'white'), 'move-opponent');
  assert.equal(M.soundFallback('checkmate'), 'move-check');
  assert.equal(M.soundFallback('victory'), 'game-end');
  assert.equal(M.soundFallback('defeat'), 'game-end');
  assert.equal(M.soundFallback('capture'), 'capture');
});

test('ttsIntent maps verdicts, captures, endings and lessons', () => {
  assert.equal(M.ttsIntent({ verdict: 'brilliant' }), 'move.brilliant');
  assert.equal(M.ttsIntent({ verdict: 'great' }), 'move.great');
  assert.equal(M.ttsIntent({ verdict: 'best' }), 'move.best');
  assert.equal(M.ttsIntent({ verdict: 'good' }), 'move.good');
  assert.equal(M.ttsIntent({ verdict: 'book' }), 'move.good');
  assert.equal(M.ttsIntent({ verdict: 'inaccuracy' }), 'move.inaccuracy');
  assert.equal(M.ttsIntent({ verdict: 'mistake' }), 'move.mistake');
  assert.equal(M.ttsIntent({ verdict: 'miss' }), 'move.miss');
  assert.equal(M.ttsIntent({ verdict: 'blunder' }), 'move.blunder');
  assert.equal(M.ttsIntent({ verdict: 'best', capture: true }), 'capture.good');
  assert.equal(M.ttsIntent({ verdict: 'good', capture: true }), 'move.good');
  assert.equal(M.ttsIntent({ castle: true }), 'castle');
  assert.equal(M.ttsIntent({ promotion: true }), 'promotion');
  assert.equal(M.ttsIntent({ check: true, verdict: 'good' }), 'check');
  assert.equal(M.ttsIntent({ over: true, result: '1-0', myColor: 'white' }), 'checkmate.win');
  assert.equal(M.ttsIntent({ over: true, result: '0-1', myColor: 'white' }), 'checkmate.loss');
  assert.equal(M.ttsIntent({ over: true, result: '1/2-1/2' }), 'draw');
  assert.equal(M.ttsIntent({ lessonCorrect: true }), 'lesson.correct');
  assert.equal(M.ttsIntent({ lessonCorrect: false }), 'lesson.wrong');
  assert.equal(M.ttsIntent({ start: true }), 'game.start');
  assert.equal(M.ttsIntent({}), null);
  for (const intent of Object.values(M.VERDICT_INTENT)) {
    assert.ok(M.TTS_INTENTS.includes(intent), `${intent} is not a manifest intent`);
  }
  assert.equal(M.TTS_INTENTS.length, 23);
  for (const intent of M.REVIEW_INTENTS) {
    assert.ok(M.TTS_INTENTS.includes(intent), `${intent} is not a manifest intent`);
  }
  assert.deepEqual(M.REVIEW_INTENTS, ['review.good', 'review.mixed', 'review.bad']);
  // every verdict intent is actually shipped in the v2 manifest
  const fs = require('node:fs');
  const path = require('node:path');
  const manifest = JSON.parse(fs.readFileSync(
    path.join(__dirname, '..', 'chesscoach', 'static', 'tts', 'manifest.json'), 'utf8'));
  const shipped = new Set(manifest.clips.map((clip) => clip.intent));
  for (const intent of Object.values(M.VERDICT_INTENT)) {
    assert.ok(shipped.has(intent), `${intent} missing from manifest.json`);
  }
  for (const intent of M.REVIEW_INTENTS) {
    assert.ok(shipped.has(intent), `${intent} missing from manifest.json`);
    assert.equal(M.intentOwner(intent), 'frontend');
  }
});

test('reviewIntent maps accuracy thresholds and rejects non-finite input', () => {
  assert.equal(M.reviewIntent(100), 'review.good');
  assert.equal(M.reviewIntent(85), 'review.good');
  assert.equal(M.reviewIntent(84.9), 'review.mixed');
  assert.equal(M.reviewIntent(65), 'review.mixed');
  assert.equal(M.reviewIntent(64.9), 'review.bad');
  assert.equal(M.reviewIntent(0), 'review.bad');
  assert.equal(M.reviewIntent('72.5'), 'review.mixed');
  assert.equal(M.reviewIntent(NaN), null);
  assert.equal(M.reviewIntent(Infinity), null);
  assert.equal(M.reviewIntent(-Infinity), null);
  assert.equal(M.reviewIntent(null), null);
  assert.equal(M.reviewIntent(undefined), null);
  assert.equal(M.reviewIntent(''), null);
  assert.equal(M.reviewIntent('abc'), null);
  assert.equal(M.reviewIntent(true), null);
  assert.equal(M.reviewIntent({}), null);
});

test('shouldSpeak enforces the 2 s gap and the 4 s repeat window', () => {
  const empty = {};
  assert.equal(M.shouldSpeak(0, empty, 'check'), true);
  assert.equal(M.shouldSpeak(1999, { lastAt: 0, intents: {} }, 'check'), false);
  assert.equal(M.shouldSpeak(2000, { lastAt: 0, intents: {} }, 'check'), true);
  assert.equal(M.shouldSpeak(3000, { lastAt: 0, intents: { check: 1000 } }, 'check'), false);
  assert.equal(M.shouldSpeak(5000, { lastAt: 0, intents: { check: 1000 } }, 'check'), true);
  assert.equal(M.shouldSpeak(3000, { lastAt: 0, intents: { check: 1000 } }, 'move.best'), true);
  assert.equal(M.shouldSpeak(0, empty, null), false);
  assert.equal(M.shouldSpeak(10, empty, 'check', { minGap: 5 }), true);
});

test('pickClip only returns manifest paths', () => {
  const clips = { check: ['tts/cs/check-1.mp3', 'tts/cs/check-2.mp3'] };
  assert.equal(M.pickClip(clips, 'check', 0), 'tts/cs/check-1.mp3');
  assert.equal(M.pickClip(clips, 'check', 1), 'tts/cs/check-2.mp3');
  assert.equal(M.pickClip(clips, 'check', 2), 'tts/cs/check-1.mp3');
  assert.equal(M.pickClip(clips, 'draw', 0), null);
  assert.equal(M.pickClip(null, 'check', 0), null);
  assert.equal(M.pickClip({ draw: [] }, 'draw', 0), null);
});

test('pieceLabel / squareLabel describe pieces for screen readers', () => {
  assert.equal(M.pieceLabel('wp', 'cs'), 'bílý pěšec');
  assert.equal(M.pieceLabel('bk', 'cs'), 'černý král');
  assert.equal(M.pieceLabel('wr', 'cs'), 'bílá věž');
  assert.equal(M.pieceLabel('bq', 'cs'), 'černá dáma');
  assert.equal(M.pieceLabel('wq', 'en'), 'white queen');
  assert.equal(M.pieceLabel(null, 'cs'), 'prázdné pole');
  assert.equal(M.pieceLabel('xx', 'cs'), 'prázdné pole');
  assert.equal(M.squareLabel('e4', 'wp', 'cs'), 'e4, bílý pěšec');
  assert.equal(M.squareLabel('e4', null, 'cs'), 'e4, prázdné pole');
  assert.equal(M.squareLabel('a1', 'br', 'en'), 'a1, black rook');
});

test('cursorSquare follows the board orientation and stops at edges', () => {
  assert.equal(M.cursorSquare('e4', 'ArrowLeft', 'white'), 'd4');
  assert.equal(M.cursorSquare('e4', 'ArrowRight', 'white'), 'f4');
  assert.equal(M.cursorSquare('e4', 'ArrowUp', 'white'), 'e5');
  assert.equal(M.cursorSquare('e4', 'ArrowDown', 'white'), 'e3');
  assert.equal(M.cursorSquare('e4', 'ArrowLeft', 'black'), 'f4');
  assert.equal(M.cursorSquare('e4', 'ArrowUp', 'black'), 'e3');
  assert.equal(M.cursorSquare('a4', 'ArrowLeft', 'white'), null);
  assert.equal(M.cursorSquare('a4', 'ArrowRight', 'black'), null);
  assert.equal(M.cursorSquare('e8', 'ArrowUp', 'white'), null);
  assert.equal(M.cursorSquare('e4', 'Enter', 'white'), null);
  assert.equal(M.cursorSquare('', 'ArrowLeft', 'white'), null);
});

test('reducedMotion is false outside a browser', () => {
  assert.equal(M.reducedMotion(), false);
  assert.equal(M.LONG_PRESS_MS, 120);
  assert.equal(M.DRAG_THRESHOLD_PX, 3);
});

/* ── 1.1.0 r2: ARIA grid indices the board wrapper relies on ─────────────── */

test('every square gets a unique, stable sq-<square> cell id', () => {
  const ids = [];
  for (let fx = 0; fx < 8; fx += 1) {
    for (let ry = 0; ry < 8; ry += 1) {
      const square = M.squareAtGrid(fx, ry, 'white');
      ids.push(`sq-${square}`);
      assert.ok(/^sq-[a-h][1-8]$/.test(`sq-${square}`));
    }
  }
  assert.equal(ids.length, 64);
  assert.equal(new Set(ids).size, 64);
  assert.ok(ids.includes('sq-e2'));
});

test('visual row/column indices stay 1..8 for both orientations', () => {
  for (let fx = 0; fx < 8; fx += 1) {
    for (let ry = 0; ry < 8; ry += 1) {
      for (const orientation of ['white', 'black']) {
        const square = M.squareAtGrid(fx, ry, orientation);
        const col = orientation === 'white' ? fx : 7 - fx;
        const row = orientation === 'white' ? ry : 7 - ry;
        // the grid reports 1-based indices in the DOM
        assert.ok(col + 1 >= 1 && col + 1 <= 8);
        assert.ok(row + 1 >= 1 && row + 1 <= 8);
        const back = M.squareAtGrid(col, row, 'white');
        assert.equal(back, square);
      }
    }
  }
  // a DOM row (one absolute rank) maps to one visual row under a given flip
  for (const orientation of ['white', 'black']) {
    for (let ry = 0; ry < 8; ry += 1) {
      const visual = new Set();
      for (let fx = 0; fx < 8; fx += 1) {
        visual.add(M.gridOf(M.squareAtGrid(fx, ry, orientation)).ry);
      }
      assert.equal(visual.size, 1);
    }
  }
});

/* ── 1.2.0: manifest v2, comic bubble, speech cadence, avatar mouth ──────── */

test('normaliseClips reads the v2 list and keeps clip + text', () => {
  const clips = M.normaliseClips({
    version: 2,
    clips: [
      { intent: 'move.best', file: 'tts/cs/best-1.mp3', text: 'Nejlepší tah.' },
      { intent: 'move.best', file: 'tts/cs/best-2.mp3', text: 'Výborně.' },
      { intent: 'check', file: 'tts/cs/check-1.mp3', text: 'Šach.' },
    ],
  });
  assert.equal(clips['move.best'].length, 2);
  assert.equal(M.pickClip(clips, 'move.best', 1), 'tts/cs/best-2.mp3');
  assert.equal(M.pickText(clips, 'move.best', 1), 'Výborně.');
  assert.equal(M.pickText(clips, 'check', 0), 'Šach.');
});

test('normaliseClips still plays every v1 entry as a clip without text', () => {
  const clips = M.normaliseClips({
    check: ['tts/cs/check-1.mp3', 'tts/cs/check-2.mp3'],
    castle: 'tts/cs/castle-1.mp3'
  });
  assert.equal(M.pickClip(clips, 'castle', 0), 'tts/cs/castle-1.mp3');
  assert.equal(M.pickText(clips, 'castle', 0), '');
  assert.equal(M.pickEntry(clips, 'missing', 0), null);
  assert.deepEqual(M.normaliseClips(null), {});
});

test('a v1 map still answers pickClip/pickText directly', () => {
  const raw = { check: ['a.mp3', 'b.mp3'] };
  assert.equal(M.pickClip(raw, 'check', 3), 'b.mp3');
  assert.equal(M.pickText(raw, 'check', 3), '');
  assert.equal(M.pickClip(raw, 'nope', 0), null);
});

test('intentForText finds the intent whose clip text matches', () => {
  const clips = M.normaliseClips({
    clips: [
      { intent: 'tip.1', file: 'a.mp3', text: 'Než táhneš, zkontroluj šachy.' },
      { intent: 'tip.2', file: 'b.mp3', text: '  Kryj si krále.  ' }
    ]
  });
  assert.equal(M.intentForText(clips, 'Kryj si krále.'), 'tip.2');
  assert.equal(M.intentForText(clips, 'Nic takového'), null);
  assert.equal(M.intentForText(clips, ''), null);
});

test('speech cadence: 900 ms in every_move, 2 s otherwise, off is silent', () => {
  assert.equal(M.TTS_GAP_EVERY_MOVE_MS, 900);
  assert.equal(M.speechGap('every_move'), 900);
  assert.equal(M.speechGap('teaching'), 2000);
  assert.equal(M.speechGap('off'), 2000);
  assert.equal(M.speechGap('junk'), 900); // junk falls back to every_move, like the server
  assert.equal(M.speechAllowed('every_move', 'play'), true);
  assert.equal(M.speechAllowed('every_move', 'practice'), true);
  assert.equal(M.speechAllowed('teaching', 'play'), false);
  assert.equal(M.speechAllowed('teaching', 'lessons'), true);
  assert.equal(M.speechAllowed('teaching', 'puzzles'), true);
  assert.equal(M.speechAllowed('off', 'lessons'), false);
  assert.deepEqual(M.SPEECH_MODES, ['every_move', 'teaching', 'off']);
});

test('mouth boxes follow the shipped avatars and fall back to viktor', () => {
  const viktor = M.mouthBox('viktor');
  assert.equal(viktor.x, 0.4);
  assert.equal(viktor.y, 0.78);
  assert.equal(viktor.w, 0.095);
  assert.equal(viktor.h, 0.036);
  assert.equal(M.mouthBox('nope'), viktor);
  assert.equal(M.mouthBox(), viktor);
  assert.equal(M.mouthBox('coach'), null, 'a knight piece has no mouth');
  for (const id of ['viktor', 'scholar']) {
    const box = M.mouthBox(id);
    assert.ok(box.x > 0 && box.x + box.w <= 1);
    assert.ok(box.y > 0 && box.y + box.h <= 1);
  }
});

test('listPly maps move-list keys to a ply inside 0..total', () => {
  assert.equal(M.listPly('ArrowRight', 3, 34), 4);
  assert.equal(M.listPly('ArrowLeft', 3, 34), 2);
  assert.equal(M.listPly('ArrowLeft', 0, 34), 0);
  assert.equal(M.listPly('ArrowRight', 34, 34), 34);
  assert.equal(M.listPly('ArrowUp', 3, 34), 34);
  assert.equal(M.listPly('End', 3, 34), 34);
  assert.equal(M.listPly('ArrowDown', 12, 34), 0);
  assert.equal(M.listPly('Home', 12, 34), 0);
  assert.equal(M.listPly('Enter', 12, 34), null);
  assert.equal(M.listPly('ArrowRight', 2, 0), 0);
});

test('commentaryIntent reaches tips, praise, warnings and the game end', () => {
  assert.equal(M.commentaryIntent({ over: true, result: '1-0', myColor: 'white' }), 'game.end.win');
  assert.equal(M.commentaryIntent({ over: true, result: '0-1', myColor: 'white' }), 'game.end.loss');
  assert.equal(M.commentaryIntent({ over: true, result: '1/2-1/2' }), 'game.end.draw');
  assert.equal(M.commentaryIntent({ streak: 3 }), 'praise.streak3');
  assert.match(M.commentaryIntent({ streak: 4, seconds: 300, tipSeed: 2 }), /^tip\./);
  assert.equal(M.commentaryIntent({ streak: 5 }), 'praise.streak5');
  assert.equal(M.commentaryIntent({ hanging: true }), 'warn.hanging');
  assert.equal(M.commentaryIntent({ capture: true, gain: 300 }), 'capture.big');
  assert.equal(M.commentaryIntent({ capture: true, verdict: 'good' }), 'capture.good');
  assert.equal(M.commentaryIntent({ book: true }), 'move.book');
  assert.equal(M.commentaryIntent({ seconds: 8 }), 'tenseconds');
  assert.equal(M.commentaryIntent({ seconds: 25 }), 'warn.time');
  const tip = M.commentaryIntent({ seconds: 300, tipSeed: 3 });
  assert.match(tip, /^tip\.([1-9]|1[0-9]|2[0-4])$/);
  assert.equal(M.tipIntent(0), 'tip.1');
  assert.equal(M.tipIntent(23), 'tip.24');
  assert.equal(M.tipIntent(24), 'tip.1');
  // every commentary intent is a real manifest family the UI owns
  for (const intent of [tip, 'game.end.win', 'praise.streak5', 'warn.hanging', 'capture.big']) {
    assert.equal(M.intentOwner(intent), 'frontend');
  }
  assert.equal(M.intentOwner('lesson.01-board.hint'), 'server');
  assert.equal(M.intentOwner('nonsense'), null);
});

/* ── 1.2.2: language guard, variant rotation, priority, SFX ducking ───────── */

test('commentaryIntent warns about hanging pieces only on bad verdicts', () => {
  assert.equal(M.commentaryIntent({ hanging: true }), 'warn.hanging');
  assert.equal(M.commentaryIntent({ hanging: true, verdict: 'blunder' }), 'warn.hanging');
  assert.equal(M.commentaryIntent({ hanging: true, verdict: 'mistake' }), 'warn.hanging');
  assert.equal(M.commentaryIntent({ hanging: true, verdict: 'miss' }), 'warn.hanging');
  assert.equal(M.commentaryIntent({ hanging: true, verdict: 'inaccuracy' }), 'warn.hanging');
  for (const verdict of ['brilliant', 'great', 'best', 'good', 'book']) {
    const aside = M.commentaryIntent({ hanging: true, verdict, seconds: 300, tipSeed: 2 });
    assert.notEqual(aside, 'warn.hanging', `${verdict} must not warn about hanging`);
    assert.match(aside, /^tip\./);
  }
});

test('pickVariant avoids an immediate repeat when the list has more clips', () => {
  const clips = {
    check: [
      { clip: 'tts/cs/check-1.mp3', text: 'Šach.' },
      { clip: 'tts/cs/check-2.mp3', text: 'Šach!' }
    ],
    single: [{ clip: 'tts/cs/single.mp3', text: 'Jednou.' }]
  };
  const first = M.pickVariant(clips, 'check', 0, null);
  assert.deepEqual(first, { clip: 'tts/cs/check-1.mp3', text: 'Šach.', index: 0 });
  const avoidFirst = M.pickVariant(clips, 'check', 0, 'tts/cs/check-1.mp3');
  assert.deepEqual(avoidFirst, { clip: 'tts/cs/check-2.mp3', text: 'Šach!', index: 1 });
  const avoidSecond = M.pickVariant(clips, 'check', 1, 'tts/cs/check-2.mp3');
  assert.deepEqual(avoidSecond, { clip: 'tts/cs/check-1.mp3', text: 'Šach.', index: 0 });
  const other = M.pickVariant(clips, 'check', 0, 'tts/cs/check-2.mp3');
  assert.equal(other.clip, 'tts/cs/check-1.mp3');
  const single = M.pickVariant(clips, 'single', 0, 'tts/cs/single.mp3');
  assert.deepEqual(single, { clip: 'tts/cs/single.mp3', text: 'Jednou.', index: 0 });
  assert.equal(M.pickVariant(clips, 'missing', 0, 'x'), null);
  assert.equal(M.pickVariant(null, 'check', 0, 'x'), null);
  assert.equal(M.pickVariant({ empty: [] }, 'empty', 0, 'x'), null);
  // v1-style string clips and backwards-compatible pickers still work
  const raw = { check: ['a.mp3', 'b.mp3'] };
  assert.equal(M.pickClip(raw, 'check', 0, 'a.mp3'), 'b.mp3');
  assert.equal(M.pickText(raw, 'check', 0, 'a.mp3'), '');
  assert.deepEqual(M.pickEntry(raw, 'check', 1, 'b.mp3'), { clip: 'a.mp3', text: '' });
});

test('intentPriority orders critical, move and generic intents', () => {
  for (const intent of ['check', 'checkmate.win', 'checkmate.loss', 'game.end.win',
    'lesson.correct', 'puzzle.next']) {
    assert.equal(M.intentPriority(intent), 3, intent);
  }
  for (const intent of ['move.best', 'move.brilliant', 'capture.big', 'castle',
    'promotion', 'draw', 'elo.up', 'warn.hanging', 'tenseconds']) {
    assert.equal(M.intentPriority(intent), 2, intent);
  }
  for (const intent of ['tip.1', 'praise.streak3', 'praise.streak5', 'unknown', '', null]) {
    assert.equal(M.intentPriority(intent), 1, String(intent));
  }
  assert.ok(M.intentPriority('check') > M.intentPriority('move.best'));
  assert.ok(M.intentPriority('move.best') > M.intentPriority('tip.1'));
});

test('sfxGain ducks sound effects while the coach voice speaks', () => {
  assert.equal(M.sfxGain(true), 0.25);
  assert.equal(M.sfxGain(false), 0.7);
  assert.equal(M.sfxGain(1), 0.25);
  assert.equal(M.sfxGain(0), 0.7);
});

test('manifestMatchesLang rejects only two differing non-empty languages', () => {
  assert.equal(M.manifestMatchesLang('cs', 'en'), false);
  assert.equal(M.manifestMatchesLang('en', 'cs'), false);
  assert.equal(M.manifestMatchesLang('cs', 'cs'), true);
  assert.equal(M.manifestMatchesLang('', 'en'), true);
  assert.equal(M.manifestMatchesLang('cs', ''), true);
  assert.equal(M.manifestMatchesLang(null, 'en'), true);
  assert.equal(M.manifestMatchesLang('', ''), true);
});

/* ── 1.4.0: right-click board marks ─────────────────────────────────────── */

test('markTone gives arrows yellow by default and colours for modifiers', () => {
  assert.equal(M.markTone('arrow'), 'yellow');
  assert.equal(M.markTone('arrow', {}), 'yellow');
  assert.equal(M.markTone('arrow', { ctrl: true }), 'red');
  assert.equal(M.markTone('arrow', { alt: true }), 'blue');
  assert.equal(M.markTone('arrow', { shift: true }), 'green');
  // modifier priority: ctrl, then alt, then shift
  assert.equal(M.markTone('arrow', { ctrl: true, alt: true, shift: true }), 'red');
  assert.equal(M.markTone('arrow', { alt: true, shift: true }), 'blue');
});

test('markTone gives squares red by default and colours for modifiers', () => {
  assert.equal(M.markTone('square'), 'red');
  assert.equal(M.markTone('square', {}), 'red');
  assert.equal(M.markTone('square', { ctrl: true }), 'yellow');
  assert.equal(M.markTone('square', { alt: true }), 'blue');
  assert.equal(M.markTone('square', { shift: true }), 'green');
  assert.equal(M.markTone('square', { ctrl: true, alt: true, shift: true }), 'yellow');
});

test('MARK_COLORS ships all four tones with arrow and square values', () => {
  for (const tone of ['yellow', 'red', 'blue', 'green']) {
    assert.ok(M.MARK_COLORS[tone], `${tone} missing`);
    assert.ok(/^#[0-9a-fA-F]{6}$/.test(M.MARK_COLORS[tone].arrow), `${tone} arrow`);
    assert.ok(M.MARK_COLORS[tone].square.startsWith('rgba('), `${tone} square`);
  }
  assert.equal(Object.keys(M.MARK_COLORS).length, 4);
  assert.equal(M.MARK_COLORS.yellow.arrow, '#d9a400');
  assert.equal(M.MARK_COLORS.red.arrow, '#a52a2a');
  assert.equal(M.MARK_COLORS.blue.arrow, '#1b4fc4');
  assert.equal(M.MARK_COLORS.green.arrow, '#15781B');
});

console.log(`motion: ${passed}/${total} ok`);
if (process.exitCode) {
  console.error('motion tests failed');
  process.exit(1);
}
