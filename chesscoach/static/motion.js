/* Pure motion / geometry / sound logic for the board.
 *
 * Kept free of DOM access so it can be exercised by node (tests/motion.test.js)
 * and reused by app.js.  Numbers come from the researched chess.com/lichess
 * behaviour: rAF tweens with easeInOutCubic, 3 px drag threshold, arrow
 * geometry on an 8x8 viewBox, san-driven sound selection.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.ChessMotion = api;
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const FILES = 'abcdefgh';
  const PROMO_LETTERS = 'qrbn';

  /** Animation speed preferences (ms). 200 ms is the historical default. */
  const ANIMATION_MS = Object.freeze({
    default: 200, none: 0, fast: 120, normal: 250, slow: 500
  });
  const DEFAULT_ANIMATION_MS = 200;

  /** Arrow layer geometry on the 0..8 viewBox. */
  const ARROW_HEAD_CLEARANCE = 0.16; // room for the marker tip at the target centre
  const ARROW_DEST_SHIFT = 20 / 64; // second arrow sharing a destination is shortened

  /** Sounds the vendored themes do not ship fall back to a sibling event. */
  const SOUND_FALLBACK = Object.freeze({
    checkmate: 'move-check',
    victory: 'game-end',
    defeat: 'game-end'
  });

  /** Long-press that starts a touch drag, and the mouse drag threshold. */
  const DRAG_THRESHOLD_PX = 3;
  const LONG_PRESS_MS = 120;

  /** Coach voice throttles: one clip per 2 s, same intent max every 4 s. */
  const TTS_MIN_GAP_MS = 2000;
  const TTS_REPEAT_MS = 4000;
  /** every_move narrates each move, so it may speak twice as often. */
  const TTS_GAP_EVERY_MOVE_MS = 900;

  /** Speech cadence modes mirrored from the server's SPEECH_MODES. */
  const SPEECH_MODES = Object.freeze(['every_move', 'teaching', 'off']);

  /** Cadence mode, falling back to `every_move` for junk input (matches the server). */
  function speechMode(mode) {
    const value = String(mode || '');
    return SPEECH_MODES.includes(value) ? value : 'every_move';
  }

  /** Minimum gap between two clips for a cadence mode (ms). */
  function speechGap(mode) {
    return speechMode(mode) === 'every_move' ? TTS_GAP_EVERY_MOVE_MS : TTS_MIN_GAP_MS;
  }

  /**
   * Does the cadence mode speak in this section?
   * `teaching` stays inside lessons and puzzles; `every_move` speaks everywhere
   * (verdict of every player move plus coach tips); `off` is silent.
   */
  function speechAllowed(mode, section) {
    const current = speechMode(mode);
    if (current === 'off') return false;
    if (current === 'every_move') return true;
    const where = String(section || '');
    return where === 'lessons' || where === 'puzzles';
  }

  /** Review summary intents chosen by `reviewIntent(accuracy)`. */
  const REVIEW_INTENTS = Object.freeze([
    'review.good', 'review.mixed', 'review.bad'
  ]);

  /**
   * The 23 base intents pinned by the frontend: the move-event intents plus the
   * game-review summary. The manifest itself ships 134 intents / 223 clips: the
   * rest come from `commentaryIntent` (tips, praise, warnings, captures, game
   * end), from `announceEloShift` (`elo.*`) and from the server-driven
   * lesson/puzzle flows.
   */
  const TTS_INTENTS = Object.freeze([
    'game.start', 'move.brilliant', 'move.great', 'move.best', 'move.good',
    'move.miss', 'move.inaccuracy', 'move.mistake', 'move.blunder',
    'capture.good', 'check', 'checkmate.win', 'checkmate.loss', 'draw',
    'castle', 'promotion', 'lesson.correct', 'lesson.wrong', 'elo.up', 'elo.down',
    'review.good', 'review.mixed', 'review.bad'
  ]);

  /**
   * Spoken review summary for a finished game: >= 85 % accuracy is `good`,
   * >= 65 % is `mixed`, anything lower is `bad`. Non-finite input is null.
   */
  function reviewIntent(accuracy) {
    if (accuracy === null || accuracy === undefined || typeof accuracy === 'boolean') {
      return null;
    }
    if (typeof accuracy === 'string' && !accuracy.trim()) return null;
    const value = Number(accuracy);
    if (!Number.isFinite(value)) return null;
    if (value >= 85) return 'review.good';
    if (value >= 65) return 'review.mixed';
    return 'review.bad';
  }

  /** Review verdicts mapped onto the spoken coach intents. */
  const VERDICT_INTENT = Object.freeze({
    brilliant: 'move.brilliant',
    great: 'move.great',
    best: 'move.best',
    good: 'move.good',
    book: 'move.good',
    inaccuracy: 'move.inaccuracy',
    mistake: 'move.mistake',
    miss: 'move.miss',
    blunder: 'move.blunder'
  });

  /** Piece names for screen readers; coordinates are prefixed by the caller. */
  const PIECE_COLORS = Object.freeze({
    cs: Object.freeze({ w: 'bílý', b: 'černý' }),
    en: Object.freeze({ w: 'white', b: 'black' })
  });
  const PIECE_FEMININE = Object.freeze({ cs: Object.freeze({ w: 'bílá', b: 'černá' }) });
  const PIECE_ROLES = Object.freeze({
    cs: Object.freeze({
      p: 'pěšec', n: 'jezdec', b: 'střelec', r: 'věž', q: 'dáma', k: 'král'
    }),
    en: Object.freeze({
      p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king'
    })
  });
  /** Czech roles that are feminine take the -á colour form ("bílá věž"). */
  const FEMININE_ROLES = Object.freeze(['r', 'q']);

  const EMPTY_SQUARE = Object.freeze({ cs: 'prázdné pole', en: 'empty square' });

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function easeInOutCubic(t) {
    const x = clamp(Number(t) || 0, 0, 1);
    return x < 0.5 ? 4 * x * x * x : (x - 1) * (2 * x - 2) * (2 * x - 2) + 1;
  }

  function animationMs(speed) {
    return Object.prototype.hasOwnProperty.call(ANIMATION_MS, String(speed))
      ? ANIMATION_MS[String(speed)]
      : DEFAULT_ANIMATION_MS;
  }

  function winPercent(cp) {
    const value = clamp(Number(cp) || 0, -2000, 2000);
    return 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * value)) - 1);
  }

  /**
   * Gradient stop used by the eval bar.  The CSS gradient paints dark from the
   * top down to `--eval-percent`, so white-at-bottom needs 100 - whitePct.
   */
  function evalFillPercent(whitePct, orientation) {
    const p = clamp(Number(whitePct) || 0, 0, 100);
    return orientation === 'black' ? p : 100 - p;
  }

  function fileOf(square) {
    return FILES.indexOf(String(square || '')[0]);
  }

  function gridOf(square) {
    const text = String(square || '');
    return { fx: FILES.indexOf(text[0]), ry: 8 - Number(text[1]) };
  }

  function squareAtGrid(fx, ry, orientation) {
    if (!(fx >= 0 && fx < 8 && ry >= 0 && ry < 8)) return null;
    const file = orientation === 'white' ? fx : 7 - fx;
    const rank = orientation === 'white' ? 7 - ry : ry;
    return FILES[file] + String(rank + 1);
  }

  /**
   * FEN placement -> Map(absolute square -> code).  Absolute squares never
   * depend on board orientation; flipping belongs to the display layer only.
   */
  function fenToMap(fen) {
    const map = new Map();
    const rows = String(fen || '').split(' ')[0].split('/');
    rows.forEach((row, ry) => {
      let fx = 0;
      for (const ch of row) {
        if (ch >= '1' && ch <= '8') { fx += Number(ch); continue; }
        map.set(squareAtGrid(fx, ry, 'white'),
          (ch === ch.toUpperCase() ? 'w' : 'b') + ch.toLowerCase());
        fx += 1;
      }
    });
    return map;
  }

  /** Square under a pointer, or null outside the board rect. */
  function squareFromPoint(clientX, clientY, rect, orientation) {
    if (!rect || !rect.width || !rect.height) return null;
    const fx = Math.floor(((clientX - rect.left) / rect.width) * 8);
    const ry = Math.floor(((clientY - rect.top) / rect.height) * 8);
    return squareAtGrid(fx, ry, orientation || 'white');
  }

  /** Piece translate origin so the cursor sits in the middle of the piece. */
  function dragCentre(clientX, clientY, rect) {
    return {
      x: clientX - rect.left - rect.width / 16,
      y: clientY - rect.top - rect.height / 16
    };
  }

  function gridDistance(a, b) {
    const ga = gridOf(a);
    const gb = gridOf(b);
    return Math.max(Math.abs(ga.fx - gb.fx), Math.abs(ga.ry - gb.ry));
  }

  function entriesOf(map) {
    if (!map) return [];
    if (typeof map.entries === 'function') return [...map.entries()];
    return Object.entries(map);
  }

  function slideCompatible(oldCode, newCode) {
    if (!oldCode || !newCode) return false;
    if (oldCode === newCode) return true;
    // pawn -> queen/rook/bishop/knight on the last rank
    return oldCode[0] === newCode[0] && oldCode[1] === 'p' && newCode[1] !== 'p';
  }

  /**
   * Diff two positions into the minimal set of slides/stays/added/removed.
   *
   * Order of preference:
   *  1. the move actually played (so castling rooks and promotions look right),
   *  2. pieces that did not move (same square, same code),
   *  3. the nearest vanished same-role piece (this is what makes a capture look
   *     like the capturing piece sliding from its real origin),
   *  4. anything else is added or removed.
   *
   * @param {Array<{square:string, code:string}>} oldPieces
   * @param {Map|Object} newMap square -> code
   * @param {{from:string, to:string}|null} lastMove
   */
  function diffPosition(oldPieces, newMap, lastMove) {
    const olds = (oldPieces || []).map((piece) => ({
      square: String(piece.square), code: String(piece.code), used: false
    }));
    const news = entriesOf(newMap)
      .map(([square, code]) => ({ square: String(square), code: String(code) }))
      .sort((a, b) => (a.square < b.square ? -1 : a.square > b.square ? 1 : 0));
    const matched = new Set();
    const slides = [];
    const stays = [];
    const added = [];

    const newsCode = (square) => {
      const hit = news.find((entry) => entry.square === square);
      return hit ? hit.code : null;
    };
    const freeOld = (square) => olds.find((entry) => !entry.used && entry.square === square);
    const take = (oldEntry, square, code) => {
      oldEntry.used = true;
      matched.add(square);
      return { from: oldEntry.square, to: square, code };
    };

    if (lastMove && lastMove.from && lastMove.to) {
      const source = freeOld(String(lastMove.from));
      const code = newsCode(String(lastMove.to));
      if (source && code && slideCompatible(source.code, code)) {
        slides.push(take(source, String(lastMove.to), code));
      }
    }

    for (const entry of news) {
      if (matched.has(entry.square)) continue;
      const source = freeOld(entry.square);
      if (source && source.code === entry.code) {
        take(source, entry.square, entry.code);
        stays.push({ square: entry.square, code: entry.code });
      }
    }

    for (const entry of news) {
      if (matched.has(entry.square)) continue;
      let best = null;
      let bestDistance = Infinity;
      for (const candidate of olds) {
        if (candidate.used) continue;
        if (candidate.code[1] !== entry.code[1]) continue;
        const distance = gridDistance(candidate.square, entry.square);
        if (distance < bestDistance
          || (distance === bestDistance && best && candidate.square < best.square)) {
          best = candidate;
          bestDistance = distance;
        }
      }
      if (best) {
        slides.push(take(best, entry.square, entry.code));
      } else {
        matched.add(entry.square);
        added.push({ square: entry.square, code: entry.code });
      }
    }

    const removed = olds.filter((entry) => !entry.used).map((entry) => ({
      square: entry.square,
      code: entry.code,
      captureAt: slides.some((slide) => slide.to === entry.square) ? entry.square : null
    }));

    return { slides, stays, added, removed };
  }

  /** Right-click mark palette: arrow stroke and translucent square fill. */
  const MARK_COLORS = Object.freeze({
    yellow: Object.freeze({ arrow: '#d9a400', square: 'rgba(255, 204, 0, .58)' }),
    red: Object.freeze({ arrow: '#a52a2a', square: 'rgba(190, 38, 38, .58)' }),
    blue: Object.freeze({ arrow: '#1b4fc4', square: 'rgba(30, 79, 196, .55)' }),
    green: Object.freeze({ arrow: '#15781B', square: 'rgba(21, 120, 27, .55)' })
  });

  /**
   * Tone for a right-click mark. Chess.com defaults differ by kind: arrows are
   * yellow and squares red, while Ctrl/Alt/Shift map to red/yellow/blue/green.
   * Modifier priority: ctrl, then alt, then shift.
   */
  function markTone(kind, mods = {}) {
    const square = kind === 'square';
    if (mods.ctrl) return square ? 'yellow' : 'red';
    if (mods.alt) return 'blue';
    if (mods.shift) return 'green';
    return square ? 'red' : 'yellow';
  }

  /**
   * Arrow line endpoints in viewBox units (the SVG uses viewBox 0 0 8 8).
   * `shorten` is in squares and used when two arrows share a destination.
   */
  function arrowGeometry(from, to, options = {}) {
    const a = typeof from === 'string' ? gridOf(from) : from;
    const b = typeof to === 'string' ? gridOf(to) : to;
    const x1 = a.fx + 0.5;
    const y1 = a.ry + 0.5;
    const x2 = b.fx + 0.5;
    const y2 = b.ry + 0.5;
    const dx = x2 - x1;
    const dy = y2 - y1;
    const length = Math.hypot(dx, dy);
    if (length < 0.01) return null;
    const ux = dx / length;
    const uy = dy / length;
    const clearance = options.clearance === undefined
      ? ARROW_HEAD_CLEARANCE : Number(options.clearance) || 0;
    const shorten = Number(options.shorten) || 0;
    const end = length - clearance - shorten;
    if (end <= 0.05) return null;
    return {
      x1,
      y1,
      x2: x1 + ux * end,
      y2: y1 + uy * end,
      ux,
      uy,
      length,
      angle: Math.atan2(dy, dx) * 180 / Math.PI
    };
  }

  /**
   * Sound event for a move, derived from san first (x = capture, # = mate,
   * + = check) and the server flags as a safety net.
   */
  function soundForMove(move, myColor) {
    const item = move || {};
    const san = String(item.san || '');
    const flags = item.flags || {};
    if (flags.promotion || /=[QRBN]/.test(san)) return 'promote';
    if (flags.castle || san === 'O-O' || san === 'O-O-O') return 'castle';
    if (san.includes('#')) return 'checkmate';
    if (san.includes('+')) return 'move-check';
    if (flags.capture || san.includes('x')) return 'capture';
    return item.color && item.color === myColor ? 'move-self' : 'move-opponent';
  }

  function soundFallback(event) {
    return SOUND_FALLBACK[String(event)] || String(event);
  }

  /* ── coach voice (pure mapping + throttles) ───────────────────────────── */

  /**
   * Mouth box per avatar as fractions of the square avatar image (256×256).
   * Viktor is the cartoon portrait: the mouth sits at ~40 % x / 78 % y, a
   * narrow 9.5 % × 3.6 % slot. Scholar is an owl (no beak drawn), so the flap
   * stays a subtle lower-middle hint. Coach is a knight piece — `null` means
   * no overlay at all. Unknown ids fall back to Viktor's box.
   */
  const AVATAR_MOUTH = Object.freeze({
    viktor: Object.freeze({ x: 0.400, y: 0.780, w: 0.095, h: 0.036 }),
    scholar: Object.freeze({ x: 0.440, y: 0.700, w: 0.120, h: 0.045 }),
    coach: null
  });

  /** Mouth box for an avatar id; null for pieces, Viktor's box when unknown. */
  function mouthBox(id) {
    const key = String(id || '');
    if (Object.prototype.hasOwnProperty.call(AVATAR_MOUTH, key)) return AVATAR_MOUTH[key];
    return AVATAR_MOUTH.viktor;
  }

  /**
   * Spoken intent for a finished move or lesson step.
   *
   * Priority goes from the most specific game event (a lesson verdict, the end
   * of the game) down to the coach's opinion about the move, so "check" is
   * never lost behind "good move" and mate is never announced as a check.
   *
   * @param {{lessonCorrect?:boolean|null, start?:boolean, over?:boolean,
   *   result?:string|null, myColor?:string, promotion?:boolean,
   *   castle?:boolean, capture?:boolean, check?:boolean,
   *   verdict?:string|null}} event
   * @returns {string|null} one of TTS_INTENTS
   */
  function ttsIntent(event) {
    const item = event || {};
    if (item.lessonCorrect === true) return 'lesson.correct';
    if (item.lessonCorrect === false) return 'lesson.wrong';
    if (item.start) return 'game.start';
    if (item.over) {
      if (item.result === '1/2-1/2' || !item.result) return 'draw';
      const won = (item.result === '1-0') === (item.myColor !== 'black');
      return won ? 'checkmate.win' : 'checkmate.loss';
    }
    if (item.promotion) return 'promotion';
    if (item.castle) return 'castle';
    if (item.check) return 'check';
    const verdict = VERDICT_INTENT[String(item.verdict || '')] || null;
    if (item.capture && verdict === 'move.best') return 'capture.good';
    return verdict;
  }

  /** Rotating fallback tips (tip.1 … tip.24) for an unremarkable move. */
  const TIP_INTENTS = Object.freeze(
    Array.from({ length: 24 }, (_, index) => `tip.${index + 1}`)
  );

  /** A rotating tip intent; any seed works, the index wraps. */
  function tipIntent(seed) {
    const index = Math.abs(Math.floor(Number(seed) || 0)) % TIP_INTENTS.length;
    return TIP_INTENTS[index];
  }

  /**
   * Coaching aside for an analysed player move: streaks, captures, sacrifices,
   * opening theory, the clock, the end of the game and a rotating tip when the
   * move itself says nothing special. Returns null only when nothing applies.
   */
  function commentaryIntent(event) {
    const item = event || {};
    if (item.over) {
      if (!item.result || item.result === '1/2-1/2') return 'game.end.draw';
      const won = (item.result === '1-0') === (item.myColor !== 'black');
      return won ? 'game.end.win' : 'game.end.loss';
    }
    const streak = Number(item.streak) || 0;
    if (streak >= 5) return 'praise.streak5';
    if (streak >= 3 && streak % 3 === 0) return 'praise.streak3';
    if (item.hanging && (!item.verdict || BAD_VERDICTS.includes(item.verdict))) {
      return 'warn.hanging';
    }
    if (item.capture && Number(item.gain) >= 200) return 'capture.big';
    if (item.capture && item.verdict && !BAD_VERDICTS.includes(item.verdict)) {
      return 'capture.good';
    }
    if (item.book) return 'move.book';
    const seconds = Number(item.seconds);
    if (Number.isFinite(seconds) && seconds <= 10) return 'tenseconds';
    if (Number.isFinite(seconds) && seconds <= 30) return 'warn.time';
    return tipIntent(item.tipSeed);
  }

  /** Verdicts that keep or extend a good streak. */
  const GOOD_VERDICTS = Object.freeze([
    'brilliant', 'great', 'best', 'good', 'book'
  ]);
  const BAD_VERDICTS = Object.freeze(['inaccuracy', 'mistake', 'miss', 'blunder']);

  /**
   * Who owns an intent: the frontend speaks `frontend` families, the server
   * drives the lesson/puzzle flows. Used by the manifest coverage test.
   */
  const INTENT_OWNERS = Object.freeze({
    frontend: Object.freeze([
      'move.', 'capture.', 'castle', 'check', 'checkmate.', 'draw', 'promotion',
      'game.', 'tip.', 'praise.', 'warn.', 'tenseconds', 'elo.', 'review.'
    ]),
    server: Object.freeze(['lesson.', 'puzzle.'])
  });

  /** 'frontend' | 'server' | null for a manifest intent. */
  function intentOwner(intent) {
    const value = String(intent || '');
    for (const owner of Object.keys(INTENT_OWNERS)) {
      for (const prefix of INTENT_OWNERS[owner]) {
        if (value === prefix || value.startsWith(prefix)) return owner;
      }
    }
    return null;
  }

  /**
   * Throttle gate for the coach voice.  `history` is
   * `{lastAt, intents: {[intent]: timestamp}}`; timestamps are milliseconds.
   */
  function shouldSpeak(now, history, intent, options = {}) {
    if (!intent) return false;
    const minGap = options.minGap === undefined ? TTS_MIN_GAP_MS : Number(options.minGap);
    const repeatGap = options.repeatGap === undefined
      ? TTS_REPEAT_MS : Number(options.repeatGap);
    const h = history || {};
    if (typeof h.lastAt === 'number' && now - h.lastAt < minGap) return false;
    const at = h.intents ? h.intents[intent] : undefined;
    if (typeof at === 'number' && now - at < repeatGap) return false;
    return true;
  }

  /**
   * Normalise both manifest shapes into `{intent: [{clip, text}]}`.
   *
   * v1: `{intent: ['<clip file>', ...]}` (a bare string counts as one clip).
   * v2: `{version: 2, clips: [{intent, file, text}]}`.
   * Anything unreadable is skipped, so a broken manifest never throws.
   */
  function normaliseClips(payload) {
    const out = {};
    if (!payload || typeof payload !== 'object') return out;
    const list = Array.isArray(payload)
      ? payload
      : (Array.isArray(payload.clips) ? payload.clips : null);
    const push = (intent, clip, text) => {
      if (!intent || !clip) return;
      if (!out[intent]) out[intent] = [];
      out[intent].push({ clip: String(clip), text: text ? String(text) : '' });
    };
    if (list) {
      list.forEach((item) => {
        if (!item || typeof item !== 'object') return;
        push(item.intent, item.file || item.clip, item.text);
      });
      return out;
    }
    Object.keys(payload).forEach((intent) => {
      if (intent === 'version' || intent === 'voice' || intent === 'lang') return;
      const value = payload[intent];
      const items = Array.isArray(value) ? value : [value];
      items.forEach((item) => {
        if (typeof item === 'string') push(intent, item, '');
        else if (item && typeof item === 'object') push(intent, item.file || item.clip, item.text);
      });
    });
    return out;
  }

  /**
   * Pick `{clip, text, index}` from a manifest (raw or normalised); null when
   * the intent has no usable entry. When `avoidClip` is given and the list has
   * more than one clip, a repeat of that clip advances to the next index.
   */
  function pickVariant(clips, intent, seed, avoidClip) {
    if (!clips || typeof clips !== 'object') return null;
    const list = clips[intent];
    if (!Array.isArray(list) || !list.length) return null;
    const entryAt = (i) => {
      const item = list[i];
      if (typeof item === 'string') {
        return item ? { clip: String(item), text: '' } : null;
      }
      if (!item || typeof item !== 'object') return null;
      const clip = item.clip || item.file;
      if (!clip) return null;
      return { clip: String(clip), text: item.text ? String(item.text) : '' };
    };
    let index = Math.abs(Math.floor(Number(seed) || 0)) % list.length;
    let entry = entryAt(index);
    if (!entry) return null;
    if (list.length > 1 && avoidClip && entry.clip === String(avoidClip)) {
      const nextIndex = (index + 1) % list.length;
      const next = entryAt(nextIndex);
      if (next) {
        index = nextIndex;
        entry = next;
      }
    }
    return { clip: entry.clip, text: entry.text, index };
  }

  /** One `{clip, text}` entry from a manifest (raw or normalised); null if none. */
  function pickEntry(clips, intent, seed, avoidClip) {
    const variant = pickVariant(clips, intent, seed, avoidClip);
    return variant ? { clip: variant.clip, text: variant.text } : null;
  }

  /** Clip path from the manifest; null when the intent has no audio. */
  function pickClip(clips, intent, seed, avoidClip) {
    const entry = pickEntry(clips, intent, seed, avoidClip);
    return entry ? entry.clip : null;
  }

  /** Comic-bubble text of the clip that would play; '' for v1 manifests. */
  function pickText(clips, intent, seed, avoidClip) {
    const entry = pickEntry(clips, intent, seed, avoidClip);
    return entry ? entry.text : '';
  }

  /**
   * Playback priority: 3 for game-critical announcements, 2 for move/verdict
   * feedback, 1 for rotating tips/praise and unknown intents.
   */
  function intentPriority(intent) {
    const value = String(intent || '');
    if (value === 'check' || value.startsWith('checkmate.')
      || value.startsWith('game.') || value.startsWith('lesson.')
      || value.startsWith('puzzle.')) return 3;
    if (value.startsWith('move.') || value.startsWith('capture.')
      || value === 'castle' || value === 'promotion' || value === 'draw'
      || value.startsWith('elo.') || value.startsWith('warn.')
      || value === 'tenseconds') return 2;
    return 1;
  }

  /** SFX gain, ducked while the coach voice is speaking. */
  function sfxGain(speaking) {
    return speaking ? 0.25 : 0.7;
  }

  /**
   * Does a manifest language fit the UI language? Empty on either side is
   * treated as compatible (v1 manifests carry no language).
   */
  function manifestMatchesLang(manifestLang, uiLang) {
    const a = String(manifestLang || '').trim().toLowerCase();
    const b = String(uiLang || '').trim().toLowerCase();
    return !(a && b && a !== b);
  }

  /** Intent whose clip text equals `text` (coach tips); null when none matches. */
  function intentForText(clips, text) {
    const wanted = String(text || '').trim();
    if (!wanted || !clips || typeof clips !== 'object') return null;
    for (const intent of Object.keys(clips)) {
      const list = clips[intent];
      if (!Array.isArray(list)) continue;
      for (const item of list) {
        if (!item || typeof item !== 'object' || !item.text) continue;
        if (String(item.text).trim() === wanted) return intent;
      }
    }
    return null;
  }

  /* ── accessibility helpers ────────────────────────────────────────────── */

  /** "bílý pěšec" / "bílá věž" / "white pawn" for a wq/br style board code. */
  function pieceLabel(code, lang) {
    const key = String(code || '');
    const language = PIECE_COLORS[lang] ? lang : 'cs';
    if (key.length < 2) return EMPTY_SQUARE[language];
    const role = PIECE_ROLES[language][key[1]];
    if (!role) return EMPTY_SQUARE[language];
    const feminine = language === 'cs' && FEMININE_ROLES.includes(key[1]);
    const colors = feminine ? PIECE_FEMININE[language] : PIECE_COLORS[language];
    const color = colors && colors[key[0]];
    if (!color) return EMPTY_SQUARE[language];
    return `${color} ${role}`;
  }

  /** Full screen-reader label for one square: "e4, bílý pěšec". */
  function squareLabel(square, code, lang) {
    return `${String(square || '')}, ${pieceLabel(code, lang)}`;
  }

  /**
   * Target ply for a key pressed inside the move list. `current` is the ply the
   * list shows (0 = starting position), `total` the number of plies.
   * Returns null for keys the list does not own, so the caller ignores them.
   */
  function listPly(key, current, total) {
    const max = Math.max(0, Math.floor(Number(total) || 0));
    const at = clamp(Math.floor(Number(current) || 0), 0, max);
    switch (String(key || '')) {
      case 'ArrowRight': return Math.min(at + 1, max);
      case 'ArrowLeft': return Math.max(at - 1, 0);
      case 'ArrowUp':
      case 'End': return max;
      case 'ArrowDown':
      case 'Home': return 0;
      default: return null;
    }
  }

  /**
   * Next cursor square for an arrow key, honouring board orientation.
   * Returns null at the edge so the caller can keep the old cursor.
   */
  function cursorSquare(square, key, orientation) {
    const text = String(square || '');
    if (text.length < 2) return null;
    const fx = FILES.indexOf(text[0]);
    const ry = 8 - Number(text[1]);
    if (fx < 0 || !(ry >= 0 && ry < 8)) return null;
    const flipped = orientation === 'black';
    const step = { left: [-1, 0], right: [1, 0], up: [0, -1], down: [0, 1] };
    const move = {
      ArrowLeft: step[flipped ? 'right' : 'left'],
      ArrowRight: step[flipped ? 'left' : 'right'],
      ArrowUp: step[flipped ? 'down' : 'up'],
      ArrowDown: step[flipped ? 'up' : 'down']
    }[String(key)];
    if (!move) return null;
    const nextFx = fx + move[0];
    const nextRy = ry + move[1];
    if (!(nextFx >= 0 && nextFx < 8 && nextRy >= 0 && nextRy < 8)) return null;
    return squareAtGrid(nextFx, nextRy, 'white');
  }

  /** prefers-reduced-motion, safe outside a browser (node tests). */
  function reducedMotion() {
    try {
      const root = typeof globalThis !== 'undefined' ? globalThis : null;
      if (!root || typeof root.matchMedia !== 'function') return false;
      return Boolean(root.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (error) {
      return false;
    }
  }

  /**
   * UCI to send for a queued premove, or null when it must never leave the
   * browser: the piece has to still be there, the target has to be legal in
   * the current state, and a promotion letter is only allowed for a pawn that
   * reaches the last rank.
   */
  function premoveUci(premove, legal, boardCodes) {
    if (!premove || !premove.from || !premove.to) return null;
    const from = String(premove.from);
    const to = String(premove.to);
    if (fileOf(from) < 0 || fileOf(to) < 0) return null;
    const code = boardCodes && typeof boardCodes.get === 'function'
      ? boardCodes.get(from) : (boardCodes || {})[from];
    if (!code) return null;
    const targets = legal && typeof legal.get === 'function'
      ? legal.get(from) : (legal || {})[from];
    if (!Array.isArray(targets) || !targets.includes(to)) return null;
    if (code[1] === 'p' && (to[1] === '1' || to[1] === '8')) {
      const promo = String(premove.promo || '');
      const letter = promo.length === 1 && PROMO_LETTERS.includes(promo) ? promo : 'q';
      return from + to + letter;
    }
    return from + to;
  }

  return {
    FILES,
    ANIMATION_MS,
    DEFAULT_ANIMATION_MS,
    ARROW_HEAD_CLEARANCE,
    ARROW_DEST_SHIFT,
    SOUND_FALLBACK,
    DRAG_THRESHOLD_PX,
    LONG_PRESS_MS,
    TTS_MIN_GAP_MS,
    TTS_REPEAT_MS,
    TTS_GAP_EVERY_MOVE_MS,
    TTS_INTENTS,
    REVIEW_INTENTS,
    TIP_INTENTS,
    SPEECH_MODES,
    AVATAR_MOUTH,
    VERDICT_INTENT,
    MARK_COLORS,
    clamp,
    easeInOutCubic,
    animationMs,
    winPercent,
    evalFillPercent,
    gridOf,
    squareAtGrid,
    fenToMap,
    squareFromPoint,
    dragCentre,
    gridDistance,
    diffPosition,
    markTone,
    arrowGeometry,
    soundForMove,
    soundFallback,
    premoveUci,
    ttsIntent,
    reviewIntent,
    shouldSpeak,
    pickVariant,
    pickClip,
    pickEntry,
    pickText,
    intentPriority,
    sfxGain,
    manifestMatchesLang,
    intentForText,
    normaliseClips,
    speechMode,
    speechGap,
    speechAllowed,
    mouthBox,
    tipIntent,
    commentaryIntent,
    intentOwner,
    GOOD_VERDICTS,
    BAD_VERDICTS,
    INTENT_OWNERS,
    pieceLabel,
    squareLabel,
    cursorSquare,
    listPly,
    reducedMotion
  };
}));
