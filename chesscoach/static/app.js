(() => {
'use strict';

const $ = (id) => document.getElementById(id);
const FILES = 'abcdefgh';
const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const CATEGORIES = ['brilliant', 'great', 'best', 'good', 'book',
  'inaccuracy', 'mistake', 'blunder', 'miss'];
const LABEL = {
  brilliant: 'Brilliant', great: 'Great', best: 'Best', good: 'Good',
  book: 'Book', inaccuracy: 'Inaccuracy', mistake: 'Mistake',
  blunder: 'Blunder', miss: 'Miss'
};
const MODE_LABEL = { training: 'Trénink', sharp: 'Ostrá', analysis: 'Analýza', import: 'Import' };
const SECTION_LABEL = { play: 'Hrát', lessons: 'Trénink', puzzles: 'Moje puzzle', practice: 'Practice', progress: 'Pokrok' };
/* Strings added in 1.1.0 that may not exist in the server catalog yet. The
   frontend `t()` path is the documented fallback, so they live here in both
   languages instead of blocking on i18n.py. */
const FALLBACK_UI = {
  cs: {
    settings: 'Nastavení',
    skip_to_board: 'Přeskočit na desku',
    board_keyboard_hint: 'Šipky posouvají kurzor, Enter nebo mezerník vybírá a potvrzuje, Esc ruší výběr i premove.',
    selection_cleared: 'Výběr zrušen.',
    toast_settings_failed: 'Nastavení se nepodařilo uložit.',
    toast_lesson_failed: 'Lekci se nepodařilo otevřít.',
    lesson_category_basics: 'Základy',
    lesson_category_rules: 'Pravidla',
    lesson_category_tactics: 'Taktika',
    lesson_category_endgame: 'Koncovky',
    lesson_category_opening: 'Zahájení',
    lesson_category_exam: 'Zkouška',
    lesson_why: 'Proč?',
    lesson_step: 'Krok',
    speech_mode: 'Kdy mluvit',
    avatar: 'Avatar',
    bubble: 'Komiksová bublina',
    puzzle_hint: 'Nápověda u puzzlí',
    puzzle_scan_busy: 'Prohledávám tvé partie…',
    puzzle_scan_done: 'Nové puzzle: {n}.',
    puzzle_scan_none: 'Nic nového — všechny tvoje chyby už v decku jsou.',
    toast_puzzle_failed: 'Puzzle se nepodařilo otevřít.',
    toast_delete_failed: 'Puzzle se nepodařilo smazat.',
    puzzle_deck: 'Deck',
    puzzle_remaining: 'zbývá {n}',
    move_number: 'Tah {n} z {total}',
    move_start: 'Začáteční pozice'
  },
  en: {
    settings: 'Settings',
    skip_to_board: 'Skip to the board',
    board_keyboard_hint: 'Arrow keys move the cursor, Enter or Space selects and confirms, Esc cancels the selection and the premove.',
    selection_cleared: 'Selection cleared.',
    toast_settings_failed: 'The settings could not be saved.',
    toast_lesson_failed: 'The lesson could not be opened.',
    lesson_category_basics: 'Basics',
    lesson_category_rules: 'Rules',
    lesson_category_tactics: 'Tactics',
    lesson_category_endgame: 'Endgames',
    lesson_category_opening: 'Openings',
    lesson_category_exam: 'Exam',
    lesson_why: 'Why?',
    lesson_step: 'Step',
    speech_mode: 'When to speak',
    avatar: 'Avatar',
    bubble: 'Comic bubble',
    puzzle_hint: 'Puzzle hint',
    puzzle_scan_busy: 'Scanning your games…',
    puzzle_scan_done: 'New puzzles: {n}.',
    puzzle_scan_none: 'Nothing new — every mistake you made is already in the deck.',
    toast_puzzle_failed: 'The puzzle could not be opened.',
    toast_delete_failed: 'The puzzle could not be deleted.',
    puzzle_deck: 'Deck',
    puzzle_remaining: '{n} left',
    move_number: 'Move {n} of {total}',
    move_start: 'Starting position'
  }
};
const LESSON_CATEGORY = {
  basics: 'Základy', rules: 'Pravidla', tactics: 'Taktika',
  endgame: 'Koncovky', opening: 'Zahájení', exam: 'Zkouška'
};
const LESSON_ORDER = ['basics', 'rules', 'tactics', 'endgame', 'opening', 'exam'];
const TTS_MANIFEST = 'tts/manifest.json';
const BUBBLE_HIDE_MS = 6000;
const PRESETS = [
  [180, 0], [180, 2], [300, 0], [300, 5],
  [600, 0], [600, 5], [900, 10], [1800, 0]
];

const S = {
  gid: null,
  st: null,
  boardMap: new Map(),
  pieceEls: new Map(),
  orientation: 'white',
  selected: null,
  legal: {},
  lastMove: null,
  drag: null,
  premove: null,
  marks: { arrows: new Map(), squares: new Map() },
  markDrag: null,
  pendingPromo: null,
  busy: false,
  sq: 0,
  pollTimer: null,
  polling: false,
  clocks: { white: 600, black: 600 },
  lastStateAt: 0,
  ten: { white: false, black: false },
  soundOn: true,
  soundTheme: 'default',
  animSpeed: 'default',
  boardTheme: 'brown',
  pieceTheme: 'classic',
  evalVisible: true,
  playedUci: new Set(),
  moveSig: '',
  review: null,
  reviewPly: 0,
  reviewActive: false,
  reviewBusy: false,
  setup: {
    color: 'white', base: 300, inc: 0, level: 8,
    mode: 'training', player: 'me'
  },
  lang: 'cs',
  labels: {},
  ui: {},
  authToken: null,
  authRequired: false,
  installEvent: null,
  /* 1.1.0 — sections, lessons, settings, coach voice, keyboard cursor */
  section: 'play',
  lesson: null,
  lessonTask: 0,
  lessons: [],
  lessonProgress: { completed: [], total: 24 },
  settings: {
    elo: null, adaptive: false, voice: true, volume: 0.8,
    presets: [800, 1000, 1200, 1500, 1800, 2100], effective: null,
    speechMode: 'every_move', avatar: 'viktor', bubble: true, puzzleHint: true,
    avatarIds: [], avatars: [], speechBeforeMute: 'every_move'
  },
  tts: {
    clips: null, audio: null, lastAt: 0, intents: {}, pending: null, playing: false,
    lang: null, lastClip: {}, currentIntent: null, currentPriority: 0,
    reviewSpoken: new Set()
  },
  bubbleTimer: null,
  bubbleHover: false,
  puzzles: [],
  puzzle: null,
  puzzleStats: null,
  progress: null,
  puzzleProgressSig: '',
  puzzleSig: '',
  puzzleDetailSig: '',
  puzzleVerdict: null,
  scanBusy: false,
  theoryOpen: false,
  lessonVerdict: null,
  cursor: 'e2',
  announceTimer: null,
  lessonSig: '',
  lessonDetailSig: '',
  listPly: 0,
  streak: 0,
  tipSeed: 0
};

const MOTION = window.ChessMotion;
/* Mouth overlay geometry is MOTION.AVATAR_MOUTH in motion.js, so node tests cover it. */
const BOARD_TINT = {
  brown: '#b58863', blue: '#8ca2ad', bubblegum: '#e4a0b7',
  burled_wood: '#9c6b3f', dark_wood: '#5b3a1e', checkers: '#4f6b3a',
  marble: '#c9c2b6', walnut: '#7b5a3a', '8_bit': '#b0b0b0'
};

/* ── small helpers ─────────────────────────────────────────────────────── */

function clamp(value, low, high) {
  return Math.max(low, Math.min(high, value));
}

/* Category labels come from the server for the chosen language; the ids
   (best, blunder, ...) never change, so lookups stay language-neutral. */
function labelOf(name) {
  return (S.labels && S.labels[name]) || LABEL[name] || name;
}

function winPercent(cp) {
  return MOTION.winPercent(cp);
}

function fmtEval(cp) {
  const value = Number(cp) || 0;
  if (Math.abs(value) >= 9000) return value > 0 ? 'M' : '−M';
  return `${value >= 0 ? '+' : ''}${(value / 100).toFixed(1)}`;
}

function fmtClock(seconds) {
  const value = Math.max(0, Number(seconds) || 0);
  if (value >= 10) {
    const total = Math.floor(value);
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
  }
  return value.toFixed(1);
}

function formatTc(base, inc) {
  const minutes = base % 60 === 0 ? String(base / 60) : (base / 60).toFixed(1);
  return `${minutes}|${inc}`;
}

function humanize(name) {
  return name.replace(/_/g, ' ').replace(/\b3d\b/i, '3D')
    .replace(/\b8 bit\b/i, '8-bit')
    .replace(/^\w/, (c) => c.toUpperCase());
}

function fenToMap(fen) {
  return MOTION.fenToMap(fen);
}

function squareToGrid(square) {
  const file = FILES.indexOf(square[0]);
  const rank = Number(square[1]) - 1;
  return {
    fx: S.orientation === 'white' ? file : 7 - file,
    ry: S.orientation === 'white' ? 7 - rank : rank
  };
}

function myPieceColor() {
  return S.st && S.st.my_color === 'black' ? 'b' : 'w';
}

function pieceSrc(code) {
  return `vendor/chesscom/pieces/${S.pieceTheme}/${code}.png`;
}

function currentEval() {
  if (S.reviewActive && S.review && S.review.evals) {
    return S.review.evals[clamp(S.reviewPly, 0, S.review.evals.length - 1)] || 0;
  }
  return S.st ? S.st.eval_cp : 0;
}

function reviewFen() {
  if (!S.review) return START_FEN;
  if (S.reviewPly <= 0) return S.review.start_fen;
  const ply = S.review.plies[S.reviewPly - 1];
  return ply ? ply.fen_after : S.review.start_fen;
}

/* ── API ───────────────────────────────────────────────────────────────── */

async function api(path, options = {}) {
  const method = options.method || 'GET';
  const body = options.body === undefined ? null : options.body;
  const headers = {};
  if (body !== null) headers['Content-Type'] = 'application/json';
  if (S.authToken) headers.Authorization = `Bearer ${S.authToken}`;
  const response = await fetch(path, {
    method,
    cache: 'no-store',
    headers: Object.keys(headers).length ? headers : undefined,
    body: body === null ? undefined : JSON.stringify(body)
  });
  const type = response.headers.get('content-type') || '';
  let data;
  if (type.includes('json')) {
    data = await response.json();
  } else {
    data = await response.text();
  }
  if (response.status === 401) {
    S.authRequired = true;
    showAuth();
  }
  if (!response.ok) {
    const error = new Error((data && data.error) || response.statusText);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

/* Server-provided UI strings; the English catalog is the permanent fallback. */
function t(key, fallback = '') {
  const value = S.ui && S.ui[key];
  return value === undefined || value === null ? fallback : String(value);
}

/** Catalog first, then the bundled 1.1.0 table, then the Czech literal. */
function ui(key, czech = '') {
  const value = t(key);
  if (value) return value;
  const table = FALLBACK_UI[S.lang] || FALLBACK_UI.cs;
  return table[key] || czech || '';
}

function applyI18n() {
  document.documentElement.lang = S.lang;
  document.querySelectorAll('[data-i18n]').forEach((node) => {
    const value = t(node.dataset.i18n) || ui(node.dataset.i18n);
    if (value) node.textContent = value;
  });
  document.querySelectorAll('[data-i18n-title]').forEach((node) => {
    const value = t(node.dataset.i18nTitle) || ui(node.dataset.i18nTitle);
    if (value) node.title = value;
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach((node) => {
    const value = t(node.dataset.i18nPlaceholder) || ui(node.dataset.i18nPlaceholder);
    if (value) node.placeholder = value;
  });
  document.querySelectorAll('[data-i18n-aria-label]').forEach((node) => {
    const value = t(node.dataset.i18nAriaLabel) || ui(node.dataset.i18nAriaLabel);
    if (value) node.setAttribute('aria-label', value);
  });
  // The grid label carries the cursor square; placeCursor is its owner, so a
  // language switch has to rebuild it instead of leaving the bare noun behind.
  if ($('squares')) placeCursor();
}

/* ── accessibility announcements ───────────────────────────────────────── */

/** Polite screen-reader announcement; clears first so repeats are spoken. */
function announce(text) {
  if (!text) return;
  const region = $('liveRegion');
  if (!region) return;
  region.textContent = '';
  clearTimeout(S.announceTimer);
  S.announceTimer = setTimeout(() => { region.textContent = String(text); }, 30);
}

/** "e4, bílý pěšec" for the current position (absolute squares). */
function squareAriaLabel(square) {
  return MOTION.squareLabel(square, S.boardMap.get(square), S.lang);
}

/** Stable, orientation-independent DOM id for one gridcell (`sq-e4`). */
function squareId(square) {
  return `sq-${square}`;
}

/** All gridcells, flattened over the role="row" wrappers the grid owns. */
function boardCells() {
  return $('squares').querySelectorAll('.sq');
}

/**
 * Point aria-activedescendant at the keyboard cursor and re-index the cells
 * for the current orientation (row/column index always means the VISUAL
 * row/column, so a flipped board still announces the right coordinates).
 */
function placeCursor() {
  const grid = $('squares');
  if (!grid) return;
  for (const row of grid.querySelectorAll('[role="row"]')) {
    const first = row.firstElementChild;
    if (first) row.setAttribute('aria-rowindex', String(squareToGrid(first.dataset.square).ry + 1));
  }
  for (const cell of boardCells()) {
    cell.setAttribute('aria-colindex', String(squareToGrid(cell.dataset.square).fx + 1));
  }
  grid.setAttribute('aria-activedescendant', squareId(S.cursor));
  grid.setAttribute('aria-label',
    `${t('board', 'Šachovnice')} — ${t('lesson_position', 'Pozice')} ${S.cursor}`);
}

/** Refresh gridcell labels + the focused (active-descendant) keyboard cursor. */
function updateBoardAria() {
  for (const cell of boardCells()) {
    const square = cell.dataset.square;
    cell.setAttribute('aria-label', squareAriaLabel(square));
    cell.classList.toggle('cursor', square === S.cursor);
  }
  placeCursor();
}

/* ── settings: ELO presets, adaptive mode, coach voice ─────────────────── */

function applySettingsPayload(data) {
  if (!data || typeof data !== 'object') return;
  if ('lang' in data && data.lang) {
    const oldLang = S.lang;
    S.lang = String(data.lang);
    // 1.2.2 ships only the Czech voice pack: switching the UI language must
    // cut any speaking Czech clip and drop its bubble immediately.
    if (oldLang !== S.lang) {
      stopSpeech();
      const bubble = $('coachBubble');
      if (bubble && !bubble.classList.contains('hidden')) hideBubble(true);
    }
  }
  if ('elo' in data) {
    S.settings.elo = typeof data.elo === 'number' ? data.elo : null;
  }
  if ('adaptive' in data) S.settings.adaptive = Boolean(data.adaptive);
  if ('voice' in data) S.settings.voice = Boolean(data.voice);
  if ('voice_volume' in data) {
    const volume = Number(data.voice_volume);
    S.settings.volume = Number.isFinite(volume) ? clamp(volume, 0, 1) : S.settings.volume;
  }
  if (Array.isArray(data.elo_presets) && data.elo_presets.length) {
    const presets = data.elo_presets.map(Number).filter((v) => Number.isFinite(v));
    if (presets.length) S.settings.presets = presets;
  }
  if ('elo_effective' in data) {
    S.settings.effective = typeof data.elo_effective === 'number'
      ? data.elo_effective : null;
  }
  if ('speech_mode' in data) {
    S.settings.speechMode = MOTION.speechMode(data.speech_mode);
    // Remember the last audible cadence, so unmuting can restore it.
    if (S.settings.speechMode !== 'off') {
      S.settings.speechBeforeMute = S.settings.speechMode;
    }
  }
  if ('avatar' in data && data.avatar) S.settings.avatar = String(data.avatar);
  if ('bubble' in data) S.settings.bubble = Boolean(data.bubble);
  if ('puzzle_hint' in data) S.settings.puzzleHint = Boolean(data.puzzle_hint);
  if (Array.isArray(data.avatar_ids) && data.avatar_ids.length) {
    S.settings.avatarIds = data.avatar_ids.map(String);
  }
}

async function sendSettings(patch) {
  try {
    const out = await api('api/settings', { method: 'POST', body: patch });
    applySettingsPayload(out);
    if (out && out.ui) S.ui = out.ui;
    if (out && out.labels) S.labels = out.labels;
    applyI18n();
    renderSettings();
    return out;
  } catch (error) {
    renderSettings();
    showToast((error.data && error.data.error)
      || ui('toast_settings_failed', 'Nastavení se nepodařilo uložit.'));
    return null;
  }
}

function renderSettings() {
  const host = $('eloChips');
  if (host) {
    host.replaceChildren();
    const options = [{ value: null, label: t('elo_off', 'vypnuto') }]
      .concat(S.settings.presets.map((value) => ({ value, label: String(value) })));
    for (const option of options) {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'chip';
      chip.dataset.elo = option.value === null ? 'off' : String(option.value);
      chip.textContent = option.label;
      chip.setAttribute('aria-pressed', String(S.settings.elo === option.value));
      chip.classList.toggle('on', S.settings.elo === option.value);
      host.appendChild(chip);
    }
  }
  $('adaptiveToggle').checked = S.settings.adaptive;
  $('voiceToggle').checked = S.settings.voice;
  $('voiceVolume').value = String(S.settings.volume);
  $('voiceVolumeOut').textContent = S.settings.volume.toFixed(2);
  const effective = S.settings.effective;
  const tag = $('eloTag');
  if (effective === null || effective === undefined) {
    tag.textContent = t('elo_off', 'vypnuto');
  } else {
    tag.textContent = S.settings.adaptive
      ? `ELO ${effective} · ${t('adaptive', 'Adaptivní')}`
      : `ELO ${effective}`;
  }
  renderSpeechChips();
  renderAvatarChips();
  renderCoachAvatar();
}

function speechChipLabel(mode) {
  if (mode === 'every_move') return ui('speech_every_move', 'Každý tah');
  if (mode === 'off') return ui('speech_off', 'Potichu');
  return ui('speech_teaching', 'Lekce a puzzle');
}

function renderSpeechChips() {
  const host = $('speechChips');
  if (!host) return;
  host.replaceChildren();
  for (const mode of MOTION.SPEECH_MODES) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'chip';
    chip.dataset.speech = mode;
    chip.textContent = speechChipLabel(mode);
    const on = S.settings.speechMode === mode;
    chip.setAttribute('aria-pressed', String(on));
    chip.classList.toggle('on', on);
    host.appendChild(chip);
  }
  $('voiceToggle').checked = S.settings.voice;
  $('bubbleToggle').checked = S.settings.bubble;
  $('puzzleHintToggle').checked = S.settings.puzzleHint;
}

function avatarEntry(id) {
  const list = S.settings.avatars || [];
  return list.find((item) => item && String(item.id) === String(id)) || null;
}

/**
 * Avatar id the UI will actually show: anything the server does not list (a
 * stale prefs value or a rejected id) falls back to Viktor, then to the first
 * avatar the server offers.
 */
function avatarId(id) {
  const list = (S.settings.avatars || []).map((item) => String(item.id || ''));
  const wanted = String(id || '');
  if (!list.length) return wanted || 'viktor';
  if (list.includes(wanted)) return wanted;
  if (list.includes('viktor')) return 'viktor';
  return list[0];
}

function renderAvatarChips() {
  const host = $('avatarChips');
  if (!host) return;
  host.replaceChildren();
  const list = S.settings.avatars || [];
  for (const entry of list) {
    const id = String(entry.id || '');
    if (!id) continue;
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'chip';
    chip.dataset.avatar = id;
    const img = document.createElement('img');
    img.src = entry.thumb || entry.file;
    img.alt = '';
    img.loading = 'lazy';
    const label = document.createElement('span');
    label.textContent = entry.label || t(`avatar_${id}`, id);
    chip.append(img, label);
    const on = S.settings.avatar === id;
    chip.setAttribute('aria-pressed', String(on));
    chip.setAttribute('aria-label', label.textContent);
    chip.classList.toggle('on', on);
    host.appendChild(chip);
  }
}

function renderCoachAvatar() {
  const img = $('coachAvatar');
  if (!img) return;
  const id = avatarId(S.settings.avatar);
  S.settings.avatar = id;
  const entry = avatarEntry(id);
  const src = (entry && entry.file) || `avatars/${id}.png`;
  if (img.getAttribute('src') !== src) img.src = src;
  const box = MOTION.mouthBox(id);
  const mouth = $('coachMouth');
  if (!mouth) return;
  if (!box) {
    // A chess piece has no mouth: hide the overlay and drop any talking state.
    mouth.classList.add('hidden');
    mouth.classList.remove('talking');
    mouth.dataset.talking = 'false';
    return;
  }
  mouth.classList.remove('hidden');
  mouth.style.left = `${box.x * 100}%`;
  mouth.style.top = `${box.y * 100}%`;
  mouth.style.width = `${box.w * 100}%`;
  mouth.style.height = `${box.h * 100}%`;
}

/** Mouth flaps only while a clip is playing; idle means the photo's mouth. */
function setMouthTalking(on) {
  const mouth = $('coachMouth');
  if (!mouth) return;
  if (!MOTION.mouthBox(avatarId(S.settings.avatar))) {
    mouth.classList.remove('talking');
    mouth.dataset.talking = 'false';
    return;
  }
  const talking = Boolean(on);
  mouth.classList.toggle('talking', talking);
  mouth.dataset.talking = String(talking);
}

/* ── coach voice (clips come from tts/manifest.json only) ─────────────── */

async function loadTtsManifest() {
  if (S.tts.clips) return S.tts.clips;
  try {
    const response = await fetch(TTS_MANIFEST, { cache: 'force-cache' });
    if (!response.ok) return null;
    const data = await response.json();
    // v2 ships `{clips: [{intent, file, text}]}`, v1 a plain intent map; the
    // normaliser accepts both so old manifests keep playing audio.
    const clips = MOTION.normaliseClips(data);
    S.tts.lang = typeof data.lang === 'string' ? data.lang : '';
    S.tts.clips = Object.keys(clips).length ? clips : null;
  } catch (error) {
    S.tts.clips = null;
  }
  return S.tts.clips;
}

/**
 * Speaking follows the cadence mode: `every_move` in every section,
 * `teaching` only in lessons and puzzles, `off` never. The voice master toggle
 * and the sound switch still gate audio on top of that.
 */
function voiceReady() {
  if (!S.settings.voice || !S.soundOn) return false;
  // Only the cs pack ships in 1.2.2: never play a voice whose language does
  // not match the UI language.
  if (S.tts.lang && !MOTION.manifestMatchesLang(S.tts.lang, S.lang)) return false;
  return MOTION.speechAllowed(S.settings.speechMode, S.section);
}

/* ── comic bubble ──────────────────────────────────────────────────────── */

function bubbleEnabled() {
  return S.settings.bubble !== false;
}

/** Paint the line of the clip that is being played (or would play). */
function showBubble(text) {
  const el = $('coachBubble');
  if (!el) return;
  if (!bubbleEnabled() || !text) {
    hideBubble(true);
    return;
  }
  clearTimeout(S.bubbleTimer);
  S.bubbleTimer = null;
  el.textContent = String(text);
  el.classList.remove('hidden');
  el.classList.add('talk');
  const avatar = $('coachAvatar');
  if (avatar) avatar.classList.add('talk');
}

function hideBubble(force) {
  const el = $('coachBubble');
  if (!el) return;
  if (!force && (S.bubbleHover || S.tts.playing)) return;
  clearTimeout(S.bubbleTimer);
  S.bubbleTimer = null;
  el.classList.remove('talk');
  const avatar = $('coachAvatar');
  if (avatar) avatar.classList.remove('talk');
  el.classList.add('hidden');
}

/** Auto-hide starts only once the clip ended; hovering or focusing keeps it. */
function armBubbleHide() {
  clearTimeout(S.bubbleTimer);
  S.bubbleTimer = null;
  const el = $('coachBubble');
  if (!el || el.classList.contains('hidden')) return;
  if (S.bubbleHover) return;
  S.bubbleTimer = setTimeout(() => hideBubble(false), BUBBLE_HIDE_MS);
}

function setBubbleHold(on) {
  S.bubbleHover = Boolean(on);
  if (S.bubbleHover) {
    clearTimeout(S.bubbleTimer);
    S.bubbleTimer = null;
  } else {
    armBubbleHide();
  }
}

function stopSpeech() {
  S.tts.pending = null;
  S.tts.currentIntent = null;
  S.tts.currentPriority = 0;
  setMouthTalking(false);
  if (!S.tts.audio) return;
  try { S.tts.audio.pause(); } catch (error) { /* never started */ }
  S.tts.playing = false;
}

function playClip(clip, intent, now, text) {
  let audio = S.tts.audio;
  if (!audio) {
    audio = new Audio();
    audio.preload = 'auto';
    S.tts.audio = audio;
  }
  const reset = () => {
    S.tts.playing = false;
    S.tts.currentIntent = null;
    S.tts.currentPriority = 0;
    setMouthTalking(false);
    armBubbleHide();
  };
  audio.onended = () => {
    reset();
    const next = S.tts.pending;
    S.tts.pending = null;
    if (next) speak(next.intent);
  };
  audio.onerror = reset;
  audio.src = clip;
  audio.volume = clamp(S.settings.volume, 0, 1);
  S.tts.lastAt = now;
  S.tts.intents[intent] = now;
  S.tts.playing = true;
  S.tts.currentIntent = intent;
  S.tts.currentPriority = MOTION.intentPriority(intent);
  // The bubble quotes the clip that actually starts playing, never a queued one.
  if (text) showBubble(text);
  setMouthTalking(true);
  const started = audio.play();
  if (started && typeof started.catch === 'function') {
    // Browsers reject play() before a gesture or when muted: the bubble stays
    // visible, only the audio is dropped.
    started.catch(reset);
  }
}

/**
 * Speak one intent. The bubble always renders the manifest text (so a muted
 * coach still talks visually); the clip itself obeys the cadence mode, the
 * throttle and the priority queue (never cut mid-word unless a higher-priority
 * intent preempts the current clip). Returns true when it played, queued or
 * showed a bubble, false when dropped or blocked.
 */
function speak(intent) {
  if (!intent) return false;
  // 1.2.2 ships only the Czech voice pack: suppress voice + bubble whenever
  // the manifest language does not match the UI language.
  if (S.tts.lang && !MOTION.manifestMatchesLang(S.tts.lang, S.lang)) return false;
  // `off` (and `teaching` outside lessons/puzzles) is a cadence decision: the
  // coach is silent and shows no bubble.  Muted audio is different — the line
  // still appears visually, only the sound is skipped.
  if (!MOTION.speechAllowed(S.settings.speechMode, S.section)) {
    hideBubble(false);
    return false;
  }
  const seed = Math.random() * 1000;
  const variant = MOTION.pickVariant(
    S.tts.clips, intent, seed, S.tts.lastClip[intent]
  );
  if (!variant || !variant.clip) return false;
  const clip = variant.clip;
  // Same seed for clip and text, so the bubble always quotes what is heard.
  const text = variant.text;
  S.tts.lastClip[intent] = clip;
  const now = performance.now();
  const minGap = MOTION.speechGap(S.settings.speechMode);
  // In every_move a shared verdict (two "good" moves in a row) is still news;
  // only the 900 ms minimum gap applies. Teaching keeps the 4 s repeat guard.
  const repeatGap = MOTION.speechMode(S.settings.speechMode) === 'every_move'
    ? minGap : undefined;
  if (S.tts.playing) {
    const p = MOTION.intentPriority(intent);
    const current = Number(S.tts.currentPriority) || 0;
    if (p > current) {
      // Higher priority preempts the current clip; no bubble for the dropped one.
      stopSpeech();
      if (!voiceReady()) {
        showBubble(text);
        armBubbleHide();
        return true;
      }
      playClip(clip, intent, now, text);
      return true;
    }
    if (current >= 2 && p <= 1) return false;
    const pending = S.tts.pending;
    const pendingPriority = pending ? Number(pending.priority) || 0 : 0;
    if (!pending || p >= pendingPriority) {
      S.tts.pending = { intent, priority: p };
    }
    return true;
  }
  if (!MOTION.shouldSpeak(now, S.tts, intent, { minGap, repeatGap })
    || !voiceReady()) {
    // Throttled or muted: the bubble still shows, and needs its own 6 s timer
    // because no audio event will ever arm one.
    showBubble(text);
    armBubbleHide();
    return true;
  }
  playClip(clip, intent, now, text);
  return true;
}

function speakForMove(move, st) {
  if (!st || S.lesson || !MOTION.speechAllowed(S.settings.speechMode, S.section)) return;
  if (st.over) {
    const last = (st.moves || [])[(st.moves || []).length - 1];
    // A mate the player delivered is already narrated by speakPlayerVerdict.
    if (last && last.color === st.my_color) return;
    speak(MOTION.commentaryIntent({
      over: true, result: st.result, myColor: st.my_color
    }));
    return;
  }
  const item = move || {};
  const flags = item.flags || {};
  const intent = MOTION.ttsIntent({
    verdict: item.verdict,
    capture: Boolean(flags.capture),
    castle: Boolean(flags.castle),
    promotion: Boolean(flags.promotion),
    check: Boolean(st.check),
    over: Boolean(st.over),
    result: st.result,
    myColor: st.my_color
  });
  speak(intent);
}

/** Adaptive mode moved the rating: say so after a finished game. */
async function announceEloShift() {
  if (!S.settings.adaptive) return;
  const before = S.settings.effective;
  try {
    const out = await api('api/settings');
    applySettingsPayload(out);
    renderSettings();
  } catch (error) {
    return;
  }
  const after = S.settings.effective;
  if (before === null || before === undefined || after === null
    || after === undefined || after === before) return;
  speak(after > before ? 'elo.up' : 'elo.down');
  announce(`${t('elo', 'ELO')} ${before} → ${after}`);
}

/* ── lessons ───────────────────────────────────────────────────────────── */

async function loadLessons() {
  try {
    const data = await api('api/lessons');
    S.lessons = Array.isArray(data.lessons) ? data.lessons : [];
    const progress = data.progress || {};
    // The server sends the ids as `completed_ids` and a plain count as
    // `completed` (older clients only had the list, so accept both shapes).
    const doneIds = Array.isArray(progress.completed_ids)
      ? progress.completed_ids
      : (Array.isArray(progress.completed) ? progress.completed : []);
    S.lessonProgress = {
      completed: doneIds,
      total: Number(progress.total) || S.lessons.length || 24
    };
  } catch (error) {
    S.lessons = [];
  }
  renderLessonList();
}

function lessonCompleted(id) {
  return (S.lessonProgress.completed || []).includes(id);
}

function renderLessonList() {
  const host = $('lessonList');
  const signature = `${S.lang}|${S.lessons.length}|${S.lesson && S.lesson.id}|`
    + `${S.lesson && S.lesson.done}|${(S.lessonProgress.completed || []).join(',')}`;
  if (signature === S.lessonSig) return;
  S.lessonSig = signature;
  $('lessonProgress').textContent =
    `${(S.lessonProgress.completed || []).length} / ${S.lessonProgress.total}`;
  host.replaceChildren();
  if (!S.lessons.length) {
    const empty = document.createElement('p');
    empty.className = 'muted small';
    empty.textContent = t('loading', 'Načítám…');
    host.appendChild(empty);
    return;
  }
  const groups = new Map();
  for (const lesson of S.lessons) {
    const key = LESSON_ORDER.includes(lesson.category) ? lesson.category : 'basics';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(lesson);
  }
  for (const key of LESSON_ORDER) {
    const rows = groups.get(key);
    if (!rows || !rows.length) continue;
    const box = document.createElement('div');
    box.className = 'lesson-cat';
    const head = document.createElement('h3');
    head.textContent = ui(`lesson_category_${key}`, LESSON_CATEGORY[key]);
    box.appendChild(head);
    for (const lesson of rows) {
      const done = Boolean(lesson.done) || lessonCompleted(lesson.id);
      const active = Boolean(S.lesson && S.lesson.id === lesson.id);
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'lesson-row';
      button.dataset.lesson = lesson.id;
      button.classList.toggle('done', done);
      button.classList.toggle('on', active);
      button.setAttribute('aria-pressed', String(active));
      const mark = document.createElement('span');
      mark.className = 'lesson-mark';
      mark.textContent = done ? '✓' : '○';
      const order = document.createElement('span');
      order.className = 'lesson-order';
      order.textContent = String(lesson.order).padStart(2, '0');
      const name = document.createElement('span');
      name.className = 'lesson-name';
      name.textContent = lesson.title || lesson.id;
      button.append(mark, order, name);
      box.appendChild(button);
    }
    host.appendChild(box);
  }
}

function renderLessonSteps(lesson) {
  const dots = $('lessonStepDots');
  const count = $('lessonStepCount');
  const tasks = Number(lesson.tasks) || 0;
  const task = Math.max(1, Number(lesson.task) || 1);
  const position = Math.min(task, tasks || task);
  if (dots) {
    const signature = `${tasks}|${position}|${lesson.done ? 1 : 0}`;
    if (dots.dataset.sig !== signature) {
      dots.dataset.sig = signature;
      dots.replaceChildren();
      for (let step = 1; step <= tasks; step += 1) {
        const dot = document.createElement('i');
        if (lesson.done || step < position) dot.className = 'done';
        else if (step === position) dot.className = 'on';
        dots.appendChild(dot);
      }
    }
  }
  if (count) {
    count.textContent = tasks
      ? `${t('lesson_step', 'Krok')} ${position}/${tasks}` : '';
  }
}

function renderLessonDetail() {
  const lesson = S.lesson;
  const detail = $('lessonDetail');
  if (!lesson) {
    detail.classList.add('hidden');
    return;
  }
  detail.classList.remove('hidden');
  const signature = `${lesson.id}|${lesson.task}|${lesson.tasks}|`
    + `${lesson.done}|${lesson.theory ? 1 : 0}|${S.lang}`;
  if (signature !== S.lessonDetailSig) {
    S.lessonDetailSig = signature;
    $('lessonTitle').textContent = lesson.title || lesson.id;
    $('lessonGoal').textContent = lesson.goal || '';
    const theory = lesson.theory || '';
    $('lessonTheory').textContent = theory;
    $('lessonTheoryWrap').classList.toggle('hidden', !theory || !S.theoryOpen);
    $('lessonTheoryBtn').classList.toggle('hidden', !theory);
    $('lessonTheoryBtn').setAttribute('aria-expanded', String(Boolean(theory && S.theoryOpen)));
  }
  renderLessonSteps(lesson);
  const finished = Boolean(lesson.done);
  const advanced = Boolean(S.lessonVerdict && S.lessonVerdict.correct);
  const next = $('lessonNextBtn');
  next.classList.toggle('hidden', !(finished || advanced));
  next.textContent = finished
    ? t('lesson_next', 'Další lekce') : t('puzzle_next', 'Další');
  renderLessonList();
}

/** Merge the per-poll lesson info (position, task, done) into the panel. */
function applyLessonState(st) {
  if (!st || !st.lesson) return;
  const info = st.lesson;
  const merged = { ...(S.lesson || {}), ...info };
  if (S.lesson && S.lesson.theory) merged.theory = S.lesson.theory;
  S.lesson = merged;
  if (typeof info.task === 'number') {
    if (S.lessonTask && info.task !== S.lessonTask) {
      // A new task loads a different position: never tween across boards.
      S.forceRender = true;
    }
    S.lessonTask = info.task;
  }
  if (info.done && !lessonCompleted(info.id)) {
    S.lessonProgress.completed = S.lessonProgress.completed.concat([info.id]);
    loadProgress();
  }
  renderLessonDetail();
}

function showLessonVerdict(verdict) {
  if (!verdict) return;
  S.lessonVerdict = verdict;
  const host = $('lessonFeedback');
  host.classList.remove('hidden', 'ok', 'bad');
  if (verdict.correct) {
    host.classList.add('ok');
    host.textContent = verdict.explanation
      || t('lesson_correct', 'Výborně, přesně tak!');
    if (verdict.done) {
      host.textContent += ` ${t('lesson_done', 'Lekce splněna')}.`;
      if (!lessonCompleted(verdict.id)) {
        S.lessonProgress.completed = S.lessonProgress.completed.concat([verdict.id]);
        loadProgress();
      }
    }
    speak('lesson.correct');
    // Automatic spoken explanation after the correct move (queued, not cut).
    speak(`lesson.${verdict.id}.explain`);
    announce(host.textContent);
  } else {
    host.classList.add('bad');
    const hint = S.lesson && S.lesson.hint ? ` ${S.lesson.hint}` : '';
    host.textContent = `${t('lesson_wrong', 'Tohle není řešení — zkus to znovu.')}${hint}`;
    playSound('illegal');
    speak('lesson.wrong');
    announce(host.textContent);
  }
  $('lessonDetail').classList.remove('hidden');
  renderLessonDetail();
  renderLessonList();
}

async function openLesson(id) {
  if (!id) return;
  stopPolling();
  stopSpeech();
  try {
    const detail = await api(`api/lessons/${encodeURIComponent(id)}`);
    const started = await api('api/lesson',
      { method: 'POST', body: { id, lang: S.lang } });
    S.lesson = { ...(detail.lesson || {}), ...(started.lesson || {}) };
    S.lesson.theory = detail.theory || '';
    S.lessonTask = 0;
    S.theoryOpen = false;
    S.lessonVerdict = null;
    S.puzzle = null;
    S.puzzleVerdict = null;
    S.st = null;
    S.review = null;
    S.reviewActive = false;
    S.reviewBusy = false;
    S.reviewPly = 0;
    $('reviewPanel').classList.add('hidden');
    $('rvProgress').classList.add('hidden');
    S.playedUci = new Set();
    S.orientation = 'white';
    S.gid = started.gid;
    S.cursor = 'e2';
    buildSquares();
    applyState(started);
    renderLessonDetail();
    $('lessonFeedback').classList.add('hidden');
    $('lessonFeedback').textContent = '';
    hideSetup();
    history.replaceState(null, '', `#lesson=${encodeURIComponent(id)}`);
    startPolling();
    tickClocks();
    speak(`lesson.${S.lesson.id}.goal`);
    announce(`${t('lesson_position', 'Pozice')} ${S.lesson.title || id}: ${S.lesson.goal || ''}`);
  } catch (error) {
    showToast((error.data && error.data.error)
      || ui('toast_lesson_failed', 'Lekci se nepodařilo otevřít.'));
  }
}

async function showLessonHint() {
  if (!S.lesson) return;
  let hint = S.lesson.hint || '';
  if (!hint) {
    try {
      const out = await api('api/lesson/hint',
        { method: 'POST', body: { id: S.lesson.id, lang: S.lang } });
      hint = out.hint || '';
      S.lesson.hint = hint;
    } catch (error) {
      hint = '';
    }
  }
  const host = $('lessonFeedback');
  host.classList.remove('hidden', 'ok', 'bad');
  host.textContent = `${t('lesson_hint', 'Nápověda')}: ${hint}`;
  speak(`lesson.${S.lesson.id}.hint`);
  announce(host.textContent);
}

/** "Další" in the wizard: dismiss the feedback of a correct step, or move on. */
function advanceLesson() {
  if (!S.lesson) return;
  const verdict = S.lessonVerdict;
  if (verdict && verdict.correct && !verdict.done) {
    S.lessonVerdict = null;
    const host = $('lessonFeedback');
    host.classList.add('hidden');
    host.textContent = '';
    renderLessonDetail();
    speak(`lesson.${S.lesson.id}.goal`);
    announce(`${t('lesson_position', 'Pozice')} ${S.lesson.task}/${S.lesson.tasks}: `
      + `${S.lesson.goal || ''}`);
    $('squares').focus();
    return;
  }
  nextLesson();
}

function nextLesson() {
  if (!S.lesson) return;
  const index = S.lessons.findIndex((lesson) => lesson.id === S.lesson.id);
  const next = index >= 0 ? S.lessons[index + 1] : null;
  if (next) openLesson(next.id);
  else showToast(t('lesson_done', 'Lekce splněna'));
}

/* ── puzzle deck ───────────────────────────────────────────────────────── */

async function loadPuzzles(force) {
  if (S.puzzles.length && !force) {
    renderPuzzleList();
    return;
  }
  try {
    const data = await api('api/puzzles');
    S.puzzles = Array.isArray(data.puzzles) ? data.puzzles : [];
    S.puzzleStats = data.stats || null;
  } catch (error) {
    S.puzzles = [];
    S.puzzleStats = null;
  }
  renderPuzzleList();
}

function puzzleBadge(card) {
  return card.source_label || t(`puzzle_source_${card.source}`, card.source || '');
}

/** SRS due check: legacy cards with due 0 (or missing) are due immediately. */
function isPuzzleDue(card) {
  return Number((card && card.due) || 0) <= Date.now() / 1000;
}

function renderPuzzleList() {
  const host = $('puzzleList');
  if (!host) return;
  const count = $('puzzleCount');
  if (count && S.puzzleStats) {
    count.textContent = `${S.puzzleStats.solved} / ${S.puzzleStats.total}`;
  }
  const signature = `${S.lang}|${S.puzzle && S.puzzle.id}|`
    + S.puzzles.map((card) => `${card.id}:${card.attempts || 0}:${card.solved ? 1 : 0}:`
      + `${isPuzzleDue(card) ? 1 : 0}`).join(',');
  if (signature === S.puzzleSig) return;
  S.puzzleSig = signature;
  host.replaceChildren();
  if (!S.puzzles.length) {
    const empty = document.createElement('p');
    empty.className = 'puzzle-empty';
    empty.textContent = t('puzzle_empty',
      'Zatím žádné puzzle. Vzniknou z tvých partií a neřešených lekcí.');
    host.appendChild(empty);
    return;
  }
  for (const card of S.puzzles) {
    const active = Boolean(S.puzzle && S.puzzle.id === card.id);
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'puzzle-row';
    row.dataset.puzzle = card.id;
    row.classList.toggle('solved', Boolean(card.solved));
    row.classList.toggle('on', active);
    const due = isPuzzleDue(card);
    row.classList.toggle('due', due);
    row.setAttribute('aria-pressed', String(active));
    const mark = document.createElement('span');
    mark.className = 'puzzle-mark';
    mark.textContent = card.solved ? '✓' : '○';
    const name = document.createElement('span');
    name.className = 'puzzle-name';
    const label = card.verdict_label || '';
    name.textContent = card.origin ? `${label} · ${card.origin}`.trim() : (label || card.id);
    const badge = document.createElement('span');
    badge.className = 'puzzle-badge';
    badge.textContent = puzzleBadge(card);
    const dueTag = document.createElement('span');
    dueTag.className = due ? 'puzzle-due' : 'puzzle-due later';
    dueTag.textContent = due
      ? t('due_now', 'K opakování') : t('due_later', 'Naplánováno');
    row.append(mark, name, dueTag, badge);
    host.appendChild(row);
  }
}

function renderPuzzleCompare() {
  const host = $('puzzleCompare');
  if (!host) return;
  const card = S.puzzle;
  const verdict = S.puzzleVerdict;
  if (!card || (!verdict && !S.puzzleReveal)) {
    host.classList.add('hidden');
    host.textContent = '';
    return;
  }
  const best = (verdict && verdict.best_san) || card.best_san || '';
  const playedSan = verdict && verdict.played_san;
  host.classList.remove('hidden', 'ok', 'bad');
  host.classList.add(verdict && verdict.correct ? 'ok' : 'bad');
  host.replaceChildren();
  if (verdict && verdict.text) {
    const line = document.createElement('span');
    line.textContent = verdict.text;
    host.appendChild(line);
  }
  if (playedSan) {
    const your = document.createElement('span');
    your.textContent = `${t('puzzle_your_move', 'Tvůj tah')}: `;
    const value = document.createElement('b');
    value.textContent = playedSan;
    your.appendChild(value);
    host.appendChild(your);
  }
  const bestLine = document.createElement('span');
  bestLine.textContent = `${t('puzzle_best', 'nejlepší')}: `;
  const bestValue = document.createElement('b');
  bestValue.textContent = best || '—';
  bestLine.appendChild(bestValue);
  host.appendChild(bestLine);
}

function renderPuzzleDetail() {
  const detail = $('puzzleDetail');
  if (!detail) return;
  const card = S.puzzle;
  if (!card) {
    detail.classList.add('hidden');
    return;
  }
  detail.classList.remove('hidden');
  $('puzzleTitle').textContent = card.verdict_label || card.id;
  const parts = [puzzleBadge(card)];
  if (card.solved) parts.unshift(t('puzzle_solved', 'Vyřešeno'));
  parts.push(`${t('puzzle_attempts', 'pokusů')} ${card.attempts || 0}`);
  parts.push(isPuzzleDue(card)
    ? t('due_now', 'K opakování') : t('due_later', 'Naplánováno'));
  $('puzzleMeta').textContent = parts.filter(Boolean).join(' · ');
  $('puzzleRevealBtn').textContent = ui('puzzle_show_solution', 'Ukázat řešení');
  const done = Boolean((S.puzzleVerdict && S.puzzleVerdict.correct) || card.solved);
  $('puzzleRevealBtn').classList.toggle('hidden', done);
  renderPuzzleCompare();
  renderPuzzleList();
}

/** `POST /api/move` on a puzzle gid carries the verdict block. */
function applyPuzzleState(st) {
  if (!st || !st.puzzle) return;
  S.puzzleVerdict = st.puzzle;
  if (!S.puzzle || S.puzzle.id === st.puzzle.id) {
    S.puzzle = { ...(S.puzzle || {}), ...st.puzzle };
  }
  const sig = `${st.puzzle.id || ''}:${st.puzzle.attempts || 0}:`
    + `${st.puzzle.correct ? 1 : 0}:${st.puzzle.due || 0}`;
  if (sig !== S.puzzleProgressSig) {
    S.puzzleProgressSig = sig;
    loadProgress();
  }
  renderPuzzleDetail();
  speak(st.puzzle.correct ? 'puzzle.correct' : 'puzzle.wrong');
}

async function openPuzzle(id) {
  if (!id) return;
  stopPolling();
  stopSpeech();
  try {
    const data = await api(`api/puzzles/${encodeURIComponent(id)}`);
    S.puzzle = data.puzzle || null;
    S.puzzleVerdict = null;
    S.puzzleReveal = false;
    S.lesson = null;
    S.lessonVerdict = null;
    S.st = null;
    S.review = null;
    S.reviewActive = false;
    S.reviewBusy = false;
    S.reviewPly = 0;
    $('reviewPanel').classList.add('hidden');
    $('rvProgress').classList.add('hidden');
    S.playedUci = new Set();
    S.orientation = 'white';
    S.gid = data.state ? data.state.gid : null;
    S.cursor = 'e2';
    buildSquares();
    if (data.state) applyState(data.state);
    renderPuzzleDetail();
    hideSetup();
    history.replaceState(null, '', `#puzzle=${encodeURIComponent(id)}`);
    startPolling();
    tickClocks();
    speak('puzzle.intro');
    announce(`${t('puzzles', 'Moje puzzle')}: ${S.puzzle ? (S.puzzle.verdict_label || id) : id}`
      + (S.puzzle && S.puzzle.origin ? ` — ${S.puzzle.origin}` : ''));
  } catch (error) {
    showToast((error.data && error.data.error)
      || ui('toast_puzzle_failed', 'Puzzle se nepodařilo otevřít.'));
  }
}

async function nextPuzzle() {
  try {
    const data = await api('api/puzzles/next');
    if (!data || !data.puzzle) {
      showToast(t('puzzle_none_due',
        'Žádné puzzle k opakování.'));
      return;
    }
    await openPuzzle(data.puzzle.id);
  } catch (error) {
    if (error.status === 404) {
      showToast(t('puzzle_none_due', 'Žádné puzzle k opakování.'));
      return;
    }
    showToast((error.data && error.data.error)
      || ui('toast_puzzle_failed', 'Puzzle se nepodařilo otevřít.'));
  }
}

async function practiceFromReview(ply) {
  if (!S.gid) return;
  const value = Number(ply);
  if (!Number.isFinite(value)) return;
  try {
    const data = await api('api/puzzles/practice', {
      method: 'POST',
      body: { gid: S.gid, ply: value }
    });
    const id = data && (data.puzzle_id || (data.puzzle && data.puzzle.id));
    if (!id) {
      showToast(t('toast_puzzle_failed', 'Puzzle se nepodařilo otevřít.'));
      return;
    }
    setSection('puzzles');
    await loadPuzzles(true);
    await openPuzzle(id);
    loadProgress();
  } catch (error) {
    showToast((error.data && error.data.error)
      || t('toast_puzzle_failed', 'Puzzle se nepodařilo otevřít.'));
  }
}

function showPuzzleHint() {
  if (!S.puzzle) return;
  const host = $('puzzleCompare');
  if (!host) return;
  if (S.settings.puzzleHint === false) {
    announce(t('puzzle_hint', 'Nápověda u puzzlí'));
    return;
  }
  const bits = [t('puzzle_hint', 'Nápověda')];
  if (S.puzzle.verdict_label) bits.push(S.puzzle.verdict_label);
  if (S.puzzle.played_san) bits.push(`${t('puzzle_your_move', 'Tvůj tah')} ${S.puzzle.played_san}`);
  host.classList.remove('hidden');
  host.classList.add('bad');
  host.textContent = bits.join(' · ');
  announce(host.textContent);
}

function revealPuzzle() {
  if (!S.puzzle) return;
  S.puzzleReveal = true;
  renderPuzzleDetail();
  speak('puzzle.reveal');
}

async function deletePuzzle() {
  if (!S.puzzle) return;
  const id = S.puzzle.id;
  const question = `${t('confirm_delete', 'Opravdu smazat?')} ${S.puzzle.origin || id}`;
  if (typeof window.confirm === 'function' && !window.confirm(question)) return;
  try {
    await api(`api/puzzles/${encodeURIComponent(id)}`, { method: 'DELETE' });
  } catch (error) {
    showToast((error.data && error.data.error)
      || ui('toast_delete_failed', 'Puzzle se nepodařilo smazat.'));
    return;
  }
  S.puzzles = S.puzzles.filter((card) => card.id !== id);
  S.puzzle = null;
  S.puzzleVerdict = null;
  S.puzzleReveal = false;
  S.gid = null;
  S.st = null;
  stopPolling();
  $('puzzleDetail').classList.add('hidden');
  $('puzzleCompare').classList.add('hidden');
  resetGameView();
  rerenderBoard();
  renderPuzzleDetail();
  loadPuzzles(true);
}

async function scanPuzzles() {
  if (S.scanBusy) return;
  S.scanBusy = true;
  const button = $('puzzleScanBtn');
  if (button) {
    button.disabled = true;
    button.textContent = t('puzzle_scan_busy', 'Prohledávám tvé partie…');
  }
  try {
    const out = await api('api/puzzles/scan', { method: 'POST', body: {} });
    const added = Number(out && out.added) || 0;
    showToast(added
      ? t('puzzle_scan_done', 'Nové puzzle: {n}.').replace('{n}', String(added))
      : t('puzzle_scan_none',
        'Nic nového — všechny tvoje chyby už v decku jsou.'));
    await loadPuzzles(true);
  } catch (error) {
    showToast((error.data && error.data.error)
      || ui('puzzle_scan_none', 'Sken se nepodařil.'));
  } finally {
    S.scanBusy = false;
    if (button) {
      button.disabled = false;
      button.textContent = t('puzzle_scan', 'Prohledat moje partie');
    }
  }
  loadProgress();
}

/* ── progress dashboard ────────────────────────────────────────────────── */

async function loadProgress() {
  try {
    const data = await api('api/progress');
    S.progress = data && typeof data === 'object' ? data : null;
  } catch (error) {
    S.progress = null;
  }
  renderProgress();
  return S.progress;
}

function renderProgress() {
  const panel = $('progressPanel');
  if (!panel) return;
  panel.classList.toggle('hidden', S.section !== 'progress');
  const data = S.progress || {};
  const lessons = data.lessons || {};
  const puzzles = data.puzzles || {};
  const lc = Number(lessons.completed) || 0;
  const lt = Number(lessons.total) || 0;
  const ld = Number(lessons.due) || 0;
  const ps = Number(puzzles.solved) || 0;
  const pt = Number(puzzles.total) || 0;
  const pd = Number(puzzles.due) || 0;
  const pl = Number(puzzles.learning) || 0;
  const source = puzzles.by_source || {};
  const dueWord = t('progress_due', 'K opakování');
  const lessonsEl = $('progressLessons');
  if (lessonsEl) {
    lessonsEl.textContent = `${lc} / ${lt} · ${dueWord} ${ld}`;
  }
  const puzzlesEl = $('progressPuzzles');
  if (puzzlesEl) {
    puzzlesEl.textContent = `${ps} / ${pt} · ${dueWord} ${pd}`;
  }
  const dueEl = $('progressDue');
  if (dueEl) dueEl.textContent = String(ld + pd);
  const learningEl = $('progressLearning');
  if (learningEl) learningEl.textContent = String(pl);
  const completedEl = $('progressCompleted');
  if (completedEl) completedEl.textContent = String(lc);
  const sourcesEl = $('progressSources');
  if (sourcesEl) {
    sourcesEl.textContent =
      `game ${Number(source.game) || 0} · lesson ${Number(source.lesson) || 0}`;
  }
}

/* ── sections: Hrát / Trénink / Moje puzzle / Practice / Pokrok ───────── */

function setSection(section) {
  const next = ['play', 'lessons', 'puzzles', 'practice', 'progress'].includes(section)
    ? section : 'play';
  const leavingLesson = S.section === 'lessons' && next !== 'lessons';
  const leavingPuzzles = S.section === 'puzzles' && next !== 'puzzles';
  S.section = next;
  document.body.dataset.section = next;
  for (const button of $('modeSwitch').querySelectorAll('.mode-btn')) {
    const active = button.dataset.section === next;
    button.classList.toggle('on', active);
    button.setAttribute('aria-pressed', String(active));
  }
  $('lessonPanel').classList.toggle('hidden', next !== 'lessons');
  $('puzzlePanel').classList.toggle('hidden', next !== 'puzzles');
  const progressPanel = $('progressPanel');
  if (progressPanel) progressPanel.classList.toggle('hidden', next !== 'progress');
  if (leavingLesson) leaveLesson();
  if (leavingPuzzles) leavePuzzles();
  if (next === 'lessons') {
    hideSetup();
    if (!S.lessons.length) loadLessons();
  } else if (next === 'puzzles') {
    hideSetup();
    loadPuzzles();
    if (S.puzzle) renderPuzzleDetail();
  } else if (next === 'progress') {
    hideSetup();
    renderProgress();
    loadProgress();
  } else if (next === 'practice' && !S.gid) {
    showSetup();
  }
  savePrefs();
}

function leaveLesson() {
  if (!S.lesson) return;
  stopPolling();
  stopSpeech();
  S.lesson = null;
  S.lessonTask = 0;
  S.lessonVerdict = null;
  S.theoryOpen = false;
  S.gid = null;
  S.st = null;
  $('lessonDetail').classList.add('hidden');
  $('lessonFeedback').classList.add('hidden');
  $('lessonFeedback').textContent = '';
  history.replaceState(null, '', location.pathname);
  resetGameView();
  rerenderBoard();
}

function leavePuzzles() {
  if (!S.puzzle) return;
  stopPolling();
  stopSpeech();
  S.puzzle = null;
  S.puzzleVerdict = null;
  S.puzzleReveal = false;
  S.gid = null;
  S.st = null;
  $('puzzleDetail').classList.add('hidden');
  $('puzzleCompare').classList.add('hidden');
  history.replaceState(null, '', location.pathname);
  resetGameView();
  rerenderBoard();
}

function showAuth(message = '') {
  $('authOverlay').classList.remove('hidden');
  $('authError').textContent = message;
  setTimeout(() => $('authToken').focus(), 0);
}

function hideAuth() {
  $('authOverlay').classList.add('hidden');
  $('authError').textContent = '';
}

async function submitAuth() {
  const token = $('authToken').value.trim();
  if (!token) {
    $('authError').textContent = t('token_required', 'Token is required.');
    return;
  }
  S.authToken = token;
  try {
    await api('api/games'); // a token-protected endpoint proves the token
    const settings = await api('api/settings');
    applySettingsPayload({ lang: settings.lang || S.lang });
    S.labels = settings.labels || S.labels;
    S.ui = settings.ui || S.ui;
    applyI18n();
    hideAuth();
    savePrefs();
    await bootRoute();
  } catch (error) {
    S.authToken = null;
    $('authError').textContent = t('token_invalid', 'Token was refused.');
  }
}

function showToast(text, ms = 4000) {
  const toast = $('toast');
  toast.textContent = text;
  toast.classList.remove('hidden');
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.add('hidden'), ms);
}

/* ── board rendering ───────────────────────────────────────────────────── */

function buildSquares() {
  const host = $('squares');
  const fragment = document.createDocumentFragment();
  for (let ry = 0; ry < 8; ry += 1) {
    // A grid may only own role="row" elements; the wrapper is layout-neutral
    // (display: contents), so the absolute cell coordinates stay byte-identical.
    const row = document.createElement('div');
    row.className = 'sq-row';
    row.setAttribute('role', 'row');
    row.setAttribute('aria-rowindex', String(ry + 1));
    row.style.display = 'contents';
    for (let fx = 0; fx < 8; fx += 1) {
      // Cells always carry the ABSOLUTE square; orientation only moves them
      // inside the grid, so highlights and legal moves stay readable.
      const square = `${FILES[fx]}${8 - ry}`;
      const cell = document.createElement('div');
      cell.className = 'sq';
      cell.id = squareId(square);
      cell.dataset.square = square;
      cell.setAttribute('role', 'gridcell');
      cell.setAttribute('aria-colindex', String(fx + 1));
      cell.setAttribute('aria-label', squareAriaLabel(square));
      const grid = squareToGrid(square);
      cell.style.order = String(grid.ry * 8 + grid.fx);
      row.appendChild(cell);
    }
    fragment.appendChild(row);
  }
  host.replaceChildren(fragment);
  placeCursor();
}

/* ── transform tweens (requestAnimationFrame, never left/top) ─────────── */

const TWEENS = new Map();
let rafId = null;

function animMs() {
  return MOTION.reducedMotion() ? 0 : MOTION.animationMs(S.animSpeed);
}

/** Re-read the board box; pieces are placed in pixels so 12.5% stays exact. */
function measure() {
  const rect = $('boardWrap').getBoundingClientRect();
  if (rect.width) S.sq = rect.width / 8;
  return rect;
}

function gridPx(square) {
  const { fx, ry } = squareToGrid(square);
  return { x: fx * S.sq, y: ry * S.sq };
}

function setXY(el, x, y) {
  el._x = x;
  el._y = y;
  el.style.transform = `translate(${x}px, ${y}px)`;
}

function placeEl(el, square) {
  const { x, y } = gridPx(square);
  setXY(el, x, y);
}

function tick(now) {
  rafId = null;
  for (const [el, tw] of TWEENS) {
    const t = tw.dur > 0 ? Math.min(1, (now - tw.t0) / tw.dur) : 1;
    const eased = MOTION.easeInOutCubic(t);
    setXY(el, tw.x0 + (tw.x1 - tw.x0) * eased,
      tw.y0 + (tw.y1 - tw.y0) * eased);
    if (t >= 1) {
      TWEENS.delete(el);
      el.classList.remove('sliding');
      if (tw.done) tw.done();
    }
  }
  if (TWEENS.size && rafId === null) rafId = requestAnimationFrame(tick);
}

function tweenTo(el, x, y, dur, done) {
  if (dur <= 0) {
    TWEENS.delete(el);
    setXY(el, x, y);
    el.classList.remove('sliding');
    if (done) done();
    return;
  }
  const x0 = typeof el._x === 'number' ? el._x : x;
  const y0 = typeof el._y === 'number' ? el._y : y;
  el.classList.add('sliding');
  TWEENS.set(el, { x0, y0, x1: x, y1: y, t0: performance.now(), dur, done });
  if (rafId === null) rafId = requestAnimationFrame(tick);
}

function cancelTweens() {
  if (rafId !== null) cancelAnimationFrame(rafId);
  rafId = null;
  const pending = [...TWEENS.values()];
  for (const el of TWEENS.keys()) el.classList.remove('sliding');
  TWEENS.clear();
  // Let fade batches finish so interrupted captures do not leak elements.
  for (const tw of pending) if (tw.done) tw.done();
}

function updateEl(el, square, code) {
  el.dataset.square = square;
  if (el.dataset.code !== code) {
    el.dataset.code = code;
    el.style.backgroundImage = `url("${pieceSrc(code)}")`;
  }
}

function createPiece(square, code) {
  const el = document.createElement('div');
  el.className = 'piece';
  el.dataset.square = square;
  el.dataset.code = code;
  el.setAttribute('role', 'img');
  el.setAttribute('aria-label', code);
  el.style.backgroundImage = `url("${pieceSrc(code)}")`;
  placeEl(el, square);
  $('pieces').appendChild(el);
  return el;
}

function addPiece(square, code) {
  S.pieceEls.set(square, { el: createPiece(square, code), code });
}

function cancelDrag() {
  if (S.drag && S.drag.cancel) S.drag.cancel();
  S.drag = null;
}

function layoutPieces() {
  cancelDrag();
  cancelTweens();
  measure();
  for (const [square, entry] of S.pieceEls) {
    updateEl(entry.el, square, entry.code);
    placeEl(entry.el, square);
  }
}

function renderPosition(fen, options = {}) {
  const newMap = fenToMap(fen);
  const host = $('pieces');
  cancelDrag();
  measure();
  const dur = options.instant ? 0 : animMs();

  if (dur === 0) {
    cancelTweens();
    host.replaceChildren();
    S.pieceEls.clear();
    for (const [square, code] of newMap) addPiece(square, code);
    return;
  }

  const oldEls = new Map(S.pieceEls);
  const oldList = [...oldEls].map(([square, entry]) => ({ square, code: entry.code }));
  const diff = MOTION.diffPosition(oldList, newMap, options.lastMove || null);
  S.pieceEls.clear();

  // Captured pieces stay visible (z-index 1, opacity .5) until the slide ends.
  const batch = { left: 0, els: [] };
  const finish = () => {
    if (batch.left > 0) return;
    for (const el of batch.els) el.remove();
    batch.els.length = 0;
  };

  for (const stay of diff.stays) {
    const entry = oldEls.get(stay.square);
    if (!entry) { addPiece(stay.square, stay.code); continue; }
    updateEl(entry.el, stay.square, stay.code);
    S.pieceEls.set(stay.square, { el: entry.el, code: stay.code });
  }

  for (const slide of diff.slides) {
    const entry = oldEls.get(slide.from);
    if (!entry) { addPiece(slide.to, slide.code); continue; }
    updateEl(entry.el, slide.to, slide.code);
    S.pieceEls.set(slide.to, { el: entry.el, code: slide.code });
    const goal = gridPx(slide.to);
    batch.left += 1;
    tweenTo(entry.el, goal.x, goal.y, dur, () => {
      batch.left -= 1;
      finish();
    });
  }

  for (const added of diff.added) addPiece(added.square, added.code);

  for (const gone of diff.removed) {
    const entry = oldEls.get(gone.square);
    if (!entry) continue;
    if (gone.captureAt) {
      entry.el.classList.add('fading');
      batch.els.push(entry.el);
    } else {
      entry.el.remove();
    }
  }
  finish();
}

/* ── chess.com-style user marks (right-click arrows & square highlights) ── */

function clearUserMarks() {
  if (!S.marks.arrows.size && !S.marks.squares.size) return;
  S.marks.arrows.clear();
  S.marks.squares.clear();
  renderHighlights();
}

function toggleMarkSquare(square, tone) {
  const color = MOTION.MARK_COLORS[tone] && MOTION.MARK_COLORS[tone].square;
  if (!color) return;
  const existing = S.marks.squares.get(square);
  if (existing === color) S.marks.squares.delete(square);
  else S.marks.squares.set(square, color);
  renderHighlights();
}

function setMarkArrow(from, to, tone) {
  if (!from || !to || from === to) return;
  if (!/^[a-h][1-8]$/.test(from) || !/^[a-h][1-8]$/.test(to)) return;
  if (!MOTION.MARK_COLORS[tone]) return;
  S.marks.arrows.set(`${from}${to}`, { from, to, tone });
  renderHighlights();
}

function ensureMarkArrowDefs() {
  const host = $('markArrows');
  if (!host) return;
  const existing = host.querySelector('defs');
  if (existing) existing.remove();
  const ns = 'http://www.w3.org/2000/svg';
  const defs = document.createElementNS(ns, 'defs');
  for (const tone of Object.keys(MOTION.MARK_COLORS)) {
    const marker = document.createElementNS(ns, 'marker');
    marker.setAttribute('id', `mark-${tone}`);
    marker.setAttribute('markerWidth', '4');
    marker.setAttribute('markerHeight', '4');
    marker.setAttribute('markerUnits', 'strokeWidth');
    marker.setAttribute('viewBox', '0 0 4 4');
    marker.setAttribute('refX', '2.05');
    marker.setAttribute('refY', '2');
    marker.setAttribute('orient', 'auto');
    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', 'M0,0 V4 L3,2 Z');
    path.setAttribute('fill', MOTION.MARK_COLORS[tone].arrow);
    path.setAttribute('fill-opacity', '.85');
    marker.appendChild(path);
    defs.appendChild(marker);
  }
  host.appendChild(defs);
}

function drawUserMarks() {
  const host = $('markArrows');
  if (!host) return;
  host.replaceChildren();
  if (!S.marks.arrows.size) return;
  ensureMarkArrowDefs();
  const ns = 'http://www.w3.org/2000/svg';
  for (const arrow of S.marks.arrows.values()) {
    const from = squareToGrid(arrow.from);
    const to = squareToGrid(arrow.to);
    const geo = MOTION.arrowGeometry(from, to, { shorten: 0, clearance: 0.12 });
    if (!geo) continue;
    const tone = MOTION.MARK_COLORS[arrow.tone] ? arrow.tone : 'yellow';
    const line = document.createElementNS(ns, 'line');
    line.setAttribute('x1', String(geo.x1));
    line.setAttribute('y1', String(geo.y1));
    line.setAttribute('x2', String(geo.x2));
    line.setAttribute('y2', String(geo.y2));
    line.setAttribute('stroke', MOTION.MARK_COLORS[tone].arrow);
    line.setAttribute('stroke-width', '0.14');
    line.setAttribute('stroke-linecap', 'round');
    line.setAttribute('stroke-opacity', '.8');
    line.setAttribute('marker-end', `url(#mark-${tone})`);
    host.appendChild(line);
  }
}

function modsOf(event) {
  return {
    ctrl: Boolean(event.ctrlKey),
    alt: Boolean(event.altKey),
    shift: Boolean(event.shiftKey)
  };
}

function startMarkDrag(square, event) {
  event.preventDefault();
  event.stopPropagation();
  const drag = {
    from: square,
    x: event.clientX,
    y: event.clientY,
    mods: modsOf(event),
    pointerId: event.pointerId
  };
  S.markDrag = drag;
  const wrap = $('boardWrap');
  if (wrap) wrap.classList.add('marking');

  function cleanup() {
    window.removeEventListener('pointerup', onUp);
    window.removeEventListener('pointercancel', onCancel);
    if (S.markDrag === drag) S.markDrag = null;
    if (wrap) wrap.classList.remove('marking');
  }

  function onUp(ev) {
    if (S.markDrag !== drag) return;
    cleanup();
    const rect = $('boardWrap').getBoundingClientRect();
    const to = MOTION.squareFromPoint(ev.clientX, ev.clientY, rect, S.orientation);
    const moved = Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) >= 4;
    if (moved && to && to !== drag.from) {
      setMarkArrow(drag.from, to, MOTION.markTone('arrow', drag.mods));
    } else if (!moved || (to && to === drag.from)) {
      toggleMarkSquare(drag.from, MOTION.markTone('square', drag.mods));
    }
  }

  function onCancel() {
    cleanup();
  }

  window.addEventListener('pointerup', onUp, { once: true });
  window.addEventListener('pointercancel', onCancel, { once: true });
}

function renderHighlights() {
  const last = S.lastMove;
  const selected = S.selected;
  const targets = selected ? new Set(S.legal[selected] || []) : new Set();
  const selectedPiece = selected ? S.boardMap.get(selected) : null;
  const premove = S.premove;
  const premovePiece = premove ? S.boardMap.get(premove.from) : null;
  const premoveCapture = premove
    ? Boolean(S.boardMap.get(premove.to))
      || (Boolean(premovePiece) && premovePiece[1] === 'p'
        && premove.from[0] !== premove.to[0])
    : false;

  for (const cell of boardCells()) {
    const square = cell.dataset.square;
    const occupant = S.boardMap.get(square);
    const isTarget = targets.has(square);
    let dot = false;
    let cap = false;
    if (isTarget) {
      const enemy = occupant && occupant[0] !== myPieceColor();
      dot = !enemy;
      cap = Boolean(enemy);
      if (!occupant && selectedPiece && selectedPiece[1] === 'p'
        && square[0] !== selected[0]) {
        cap = true; // en passant ring (a pawn only moves diagonally to an empty square)
      }
    }
    const isPremove = Boolean(premove && square === premove.to);
    cell.classList.toggle('last', Boolean(last && (square === last.from || square === last.to)));
    cell.classList.toggle('sel', square === selected);
    cell.classList.toggle('dot', dot);
    cell.classList.toggle('cap', cap);
    cell.classList.toggle('check', !S.reviewActive && S.st
      && square === S.st.check_square);
    cell.classList.toggle('pm-from', Boolean(premove && square === premove.from));
    cell.classList.toggle('pm-to', isPremove);
    cell.classList.toggle('pdot', isPremove && !premoveCapture);
    cell.classList.toggle('pcap', isPremove && premoveCapture);
    cell.classList.toggle('origin', Boolean(S.drag && S.drag.moved
      && square === S.drag.square));
    cell.classList.toggle('cursor', square === S.cursor);
    const markColor = S.marks.squares.get(square);
    cell.classList.toggle('mark', Boolean(markColor));
    if (markColor) cell.style.setProperty('--mark-color', markColor);
    else cell.style.removeProperty('--mark-color');
    cell.setAttribute('aria-label', squareAriaLabel(square));
  }
  drawUserMarks();
  placeCursor();
}

/* ── state application ─────────────────────────────────────────────────── */

function applyState(st) {
  if (!st || st.error) return;
  if (st.engine_error && (!S.st || S.st.engine_error !== st.engine_error)) {
    showToast(`${t('engine_error', 'Engine error')}: ${st.engine_error}`);
  }
  const prev = S.st;
  const sameGame = prev && prev.gid === st.gid;
  const fenChanged = !sameGame || !prev || prev.fen !== st.fen;
  const forceRender = Boolean(S.forceRender);
  S.forceRender = false;
  S.st = st;
  S.gid = st.gid || S.gid;
  S.clocks = { ...st.clocks };
  S.legal = st.legal || {};
  S.lastStateAt = performance.now();

  // Lesson progress must land before the board renders: a new task swaps the
  // position and needs the instant (no-tween) path.
  if (st.lesson) applyLessonState(st);
  else if (S.lesson && !st.lesson) S.lesson = null;
  if (st.puzzle) applyPuzzleState(st);

  if (!S.reviewActive) {
    const takeback = sameGame && prev.moves.length > st.moves.length;
    S.boardMap = fenToMap(st.fen);
    if (fenChanged || forceRender) {
      renderPosition(st.fen, {
        instant: !sameGame || takeback || forceRender,
        lastMove: st.last_move
      });
      S.lastMove = st.last_move || null;
      S.selected = null;
    }
    if (st.last_move && st.last_move.to) S.cursor = st.last_move.to;
    renderHighlights();
  }

  if (!sameGame) {
    S.ten = { white: false, black: false };
  }

  updateSideLabels(st);
  renderEvalBar();
  renderMoves(st.moves || []);
  renderCoach(st);
  if (st.note && st.note.text
    && (!prev || !prev.note || prev.note.text !== st.note.text)) {
    announce(st.note.text);
  }
  speakPlayerVerdict(st, prev);
  updateStatus(st);
  updateButtons(st);
  playMoveSounds(sameGame ? prev : null, st);
  updateBoardAria();

  if (st.over) {
    S.premove = null;
    if (!st.imported && (!sameGame || !prev.over)) {
      // Victory/defeat lands 600 ms after the final move, never mid-slide.
      setTimeout(() => playResultSound(st), 600);
      announce(`${
        st.result === '1/2-1/2' ? t('draw', 'Remíza')
          : `${t('end', 'Konec')}: ${st.result || ''}`}`);
      speakForMove((st.moves || [])[st.moves.length - 1], st);
      announceEloShift();
    }
  } else {
    tryPremove(st);
  }
}

function renderMoves(moves) {
  const signature = `${S.st ? S.st.mode : ''}|${S.st && S.st.over}|${moves.length}|`
    + moves.map((m) => `${m.ply}${m.uci}${m.verdict || ''}`).join(',');
  if (signature === S.moveSig) {
    if (S.reviewActive) markActiveMove(S.reviewPly);
    return;
  }
  S.moveSig = signature;
  $('moveCount').textContent = moves.length
    ? `${moves.length} ${t('moves_word', 'plies')}` : '';
  const host = $('moveList');
  host.replaceChildren();
  if (!moves.length) {
    const empty = document.createElement('div');
    empty.className = 'muted small';
    empty.textContent = t('no_moves', 'No moves yet.');
    host.appendChild(empty);
    return;
  }

  for (let i = 0; i < moves.length; i += 2) {
    const row = document.createElement('div');
    row.className = 'move-row';
    const number = document.createElement('div');
    number.className = 'move-no';
    number.textContent = `${Math.floor(i / 2) + 1}.`;
    row.appendChild(number);
    for (const move of moves.slice(i, i + 2)) {
      const span = document.createElement('span');
      span.className = 'move-san';
      span.dataset.ply = String(move.ply);
      if (S.reviewActive) span.classList.add('clickable');
      const san = document.createElement('span');
      san.textContent = move.san;
      span.appendChild(san);
      if (move.verdict) {
        const badge = document.createElement('span');
        badge.className = `badge v-${move.verdict}`;
        badge.textContent = labelOf(move.verdict);
        badge.title = move.loss !== undefined && move.loss !== null
          ? `${t('loss', 'loss')} ${move.loss} cp` : '';
        span.appendChild(badge);
      }
      row.appendChild(span);
    }
    host.appendChild(row);
  }
  if (S.reviewActive) markActiveMove(S.reviewPly);
  else if (S.listPly) markActiveMove(S.listPly);
  else host.scrollTop = host.scrollHeight;
}

function renderCoach(st) {
  $('modeTag').textContent = st.mode === 'import' ? t('import_label', 'Import')
    : t(st.mode, MODE_LABEL[st.mode] || st.mode);
  const host = $('coachBody');
  host.replaceChildren();
  if (st.engine_error) {
    const err = document.createElement('div');
    err.className = 'coach-line';
    err.textContent = `${t('engine_error', 'Engine error')}: ${st.engine_error}`;
    host.appendChild(err);
    return;
  }
  if (st.mode === 'sharp' && !st.over) {
    const line = document.createElement('div');
    line.className = 'coach-empty';
    line.textContent = t('sharp_note', 'Sharp game — no advice until the end.');
    const sub = document.createElement('div');
    sub.className = 'coach-line';
    sub.textContent = t('review_after', 'Everything appears in the review after the game.');
    host.append(line, sub);
    return;
  }
  const note = st.note;
  if (note) {
    const badge = document.createElement('span');
    badge.className = `coach-badge v-${note.verdict}`;
    badge.textContent = labelOf(note.verdict);
    host.appendChild(badge);
    const text = document.createElement('span');
    text.textContent = note.text;
    host.appendChild(text);
    if (note.loss) {
      const loss = document.createElement('div');
      loss.className = 'coach-line muted';
      loss.textContent = note.best && note.best !== note.san
        ? `${t('loss', 'Loss')} ${note.loss} cp · ${t('hint_best', 'best')} ${note.best}`
        : `${t('loss', 'Loss')} ${note.loss} cp`;
      host.appendChild(loss);
    }
    return;
  }
  const line = document.createElement('div');
  line.className = 'coach-empty';
  if (st.over) {
    line.textContent = t('game_over_hint', 'The game is over. Start the review.');
  } else if (st.thinking) {
    line.textContent = t('thinking', 'Stockfish is thinking…');
  } else if (st.turn === st.my_color) {
    line.textContent = t('your_turn_move', 'Your turn. Pick a piece and a target.');
  } else {
    line.textContent = t('opponent_turn', 'The opponent is to move.');
  }
  host.appendChild(line);
}

function updateStatus(st) {
  const line = $('statusLine');
  const thinking = $('thinking');
  thinking.classList.toggle('hidden', !st.thinking || st.over || S.reviewActive);
  if (S.reviewActive) {
    line.textContent = `${t('review', 'Review')} · ${t('ply', 'ply')} ${S.reviewPly}`;
    return;
  }
  if (st.over) {
    const result = st.result === '1-0' ? `1–0 (${t('white', 'white')})`
      : st.result === '0-1' ? `0–1 (${t('black', 'black')})`
        : st.result === '1/2-1/2' ? '½–½' : (st.result || t('game_over', 'over'));
    let reason = '';
    if (st.flagged) reason = ` · ${t('time_out', 'time out')} (${t(st.flagged, st.flagged)})`;
    else if (st.resigned) reason = ` · ${t('resigned', 'resignation')}`;
    else if (st.result === '1/2-1/2') reason = ` · ${t('draw', 'draw')}`;
    else reason = ` · ${t('checkmate', 'checkmate')}`;
    line.textContent = `${t('end', 'End')}: ${result}${reason}`;
    return;
  }
  if (st.thinking) {
    line.textContent = t('thinking', 'Stockfish is thinking…');
  } else if (st.turn === st.my_color) {
    line.textContent = t('your_turn', 'Your turn.');
  } else {
    line.textContent = t('opponent_turn', 'The opponent is to move.');
  }
}

function updateButtons(st) {
  if (!st) return;
  if (S.lesson) {
    $('takebackBtn').disabled = true;
    $('resignBtn').disabled = true;
    $('reviewBtn').disabled = true;
    $('reviewBtn').textContent = t('analyse', 'Analyzovat partii');
    return;
  }
  const hasPlayerMove = (st.moves || []).some((m) => m.color === st.my_color);
  $('takebackBtn').disabled = Boolean(st.thinking || st.over || !hasPlayerMove);
  $('resignBtn').disabled = Boolean(st.over);
  $('reviewBtn').disabled = !st.over || st.review_status === 'running'
    || Boolean(S.reviewBusy);
  $('reviewBtn').textContent = S.reviewActive ? t('close_review', 'Close review')
    : (S.review ? t('show_review', 'Show review')
      : t('analyse', 'Analyse the game'));
}

function updateSideLabels(st) {
  if (!st) return;
  if (S.lesson) {
    // A lesson has no clock: the two clock rows show the lesson instead.
    $('nameTop').textContent = S.lesson.title || '';
    $('timeTop').textContent = '';
    $('nameBottom').textContent = `${t('lesson_position', 'Pozice')} `
      + `${S.lesson.task || 1}/${S.lesson.tasks || 1}`;
    $('timeBottom').textContent = S.lesson.done ? t('lesson_done', 'Lekce splněna') : '';
    $('clockTop').classList.remove('active');
    $('clockBottom').classList.remove('active');
    return;
  }
  const topColor = S.orientation === 'white' ? 'black' : 'white';
  const bottomColor = S.orientation;
  const name = (color) => (color === st.my_color
    ? st.player
    : (st.imported ? (st.opponent || t('opponent', 'opponent'))
      : `Stockfish (lvl ${st.level})`));
  $('nameTop').textContent = name(topColor);
  $('nameBottom').textContent = name(bottomColor);
  $('clockTop').classList.toggle('active', !st.over && st.turn === topColor);
  $('clockBottom').classList.toggle('active', !st.over && st.turn === bottomColor);
}

/* ── clocks / eval ─────────────────────────────────────────────────────── */

function tickClocks() {
  const st = S.st;
  if (!st) return;
  if (S.lesson) return; // lesson tasks have no time control
  const elapsed = (performance.now() - S.lastStateAt) / 1000;
  const topColor = S.orientation === 'white' ? 'black' : 'white';
  const bottomColor = S.orientation;
  const running = !st.over && !S.reviewActive;
  const values = {};
  for (const side of ['white', 'black']) {
    let value = S.clocks[side] ?? 0;
    if (running && st.turn === side) value = Math.max(0, value - elapsed);
    values[side] = value;
    if (!st.over && !S.reviewActive && value > 0 && value < 10 && !S.ten[side]) {
      S.ten[side] = true;
      playSound('tenseconds');
    }
  }
  $('timeTop').textContent = fmtClock(values[topColor]);
  $('timeBottom').textContent = fmtClock(values[bottomColor]);
  for (const [id, color] of [['clockTop', topColor], ['clockBottom', bottomColor]]) {
    const el = $(id);
    el.classList.toggle('active', !st.over && st.turn === color);
    el.classList.toggle('low', values[color] < 20);
  }
}

function renderEvalBar() {
  const liveMode = S.st ? S.st.mode : 'training';
  const show = S.reviewActive
    || (S.st && liveMode === 'analysis')
    || (S.st && liveMode !== 'sharp' && S.evalVisible);
  $('evalWrap').classList.toggle('hidden', !show);
  if (!show) return;
  const cp = currentEval();
  const percent = clamp(winPercent(cp), 3, 97);
  $('evalBar').style.setProperty('--eval-percent',
    `${MOTION.evalFillPercent(percent, S.orientation)}%`);
  $('evalLabel').textContent = fmtEval(cp);
}

/* ── sounds (WebAudio, decoded buffers, 100 ms throttle) ───────────────── */

let audioCtx = null;
const audioBuffers = new Map();
let lastSoundAt = -1000;

function audioContext() {
  if (!audioCtx) {
    const Ctx = window.AudioContext || window['webkitAudioContext'];
    if (!Ctx) return null;
    audioCtx = new Ctx();
  }
  if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
  return audioCtx;
}

function loadSound(event) {
  const url = `vendor/sounds/${S.soundTheme}-${event}.mp3`;
  if (!audioBuffers.has(url)) {
    audioBuffers.set(url, fetch(url)
      .then((response) => (response.ok ? response.arrayBuffer() : null))
      .then((data) => {
        if (!data) return null;
        const ctx = audioContext();
        return ctx ? ctx.decodeAudioData(data) : null;
      })
      .catch(() => null));
  }
  return audioBuffers.get(url);
}

function playSound(event, options = {}) {
  if (!S.soundOn) return;
  const ctx = audioContext();
  if (!ctx) return;
  const now = performance.now();
  if (!options.force && now - lastSoundAt < 100) return;
  lastSoundAt = now;
  loadSound(event).then((buffer) => {
    if (!buffer) {
      const fallback = MOTION.soundFallback(event);
      if (fallback !== event) playSound(fallback, { force: true });
      return;
    }
    if (!S.soundOn || !audioCtx) return;
    const source = audioCtx.createBufferSource();
    source.buffer = buffer;
    const gain = audioCtx.createGain();
    gain.gain.value = MOTION.sfxGain(Boolean(S.tts.playing));
    source.connect(gain).connect(audioCtx.destination);
    source.start(0);
  }).catch(() => {});
}

function playMoveEvent(event) {
  playSound(event);
}

function playResultSound(st) {
  if (!st || !st.over || S.reviewActive) return;
  if (st.result === '1/2-1/2') playSound('game-end');
  else playSound(st.result === (st.my_color === 'white' ? '1-0' : '0-1')
    ? 'victory' : 'defeat');
}

function playMoveSounds(prev, st) {
  if (S.reviewActive) return;
  const oldCount = prev ? prev.moves.length : 0;
  for (let i = oldCount; i < st.moves.length; i += 1) {
    const move = st.moves[i];
    const key = String(move.uci || '').slice(0, 4);
    if (S.playedUci.has(key)) continue;
    S.playedUci.add(key);
    playMoveEvent(MOTION.soundForMove(move, st.my_color));
    announce(`${move.color === st.my_color ? t('you', 'Ty') : t('stockfish', 'Stockfish')}: ${move.san}`);
  }
}

/** The coach note about my last move is what the voice speaks. */
/**
 * every_move: the verdict of every player move, plus the coach tip whose text
 * matches the note (manifest clips are matched by their own text, never faked).
 * Lessons speak their correct/wrong verdict and explanations themselves.
 */
function speakPlayerVerdict(st, prev) {
  if (!st || S.lesson || !MOTION.speechAllowed(S.settings.speechMode, S.section)) return;
  const moves = st.moves || [];
  const last = moves[moves.length - 1];
  const before = (prev && prev.gid === st.gid && Array.isArray(prev.moves)) ? prev.moves : [];
  const fresh = Boolean(last) && moves.length > before.length;
  if (!fresh || last.color !== st.my_color) return;

  const flags = last.flags || {};
  const note = (st.note && Number(st.note.ply) === Number(last.ply)) ? st.note : null;
  const verdict = (note && note.verdict) || last.verdict || null;
  if (MOTION.GOOD_VERDICTS.includes(verdict)) S.streak += 1;
  else if (MOTION.BAD_VERDICTS.includes(verdict)) S.streak = 0;

  const primary = MOTION.ttsIntent({
    verdict,
    capture: Boolean(flags.capture),
    castle: Boolean(flags.castle),
    promotion: Boolean(flags.promotion),
    check: Boolean(st.check),
    over: Boolean(st.over),
    result: st.result,
    myColor: st.my_color
  });
  const showed = primary ? speak(primary) : false;

  // The note's free text never matches a manifest clip, so the aside is derived
  // from facts: verdict + flags + eval swing + streak + clock, tips rotating.
  S.tipSeed += 1;
  const aside = MOTION.commentaryIntent({
    verdict,
    capture: Boolean(note ? note.capture : flags.capture),
    gain: note ? Number(note.eval_after) - Number(note.eval_before) : 0,
    hanging: Boolean(note && note.sacrifice),
    book: Boolean(note && note.book),
    streak: S.streak,
    seconds: Number((st.clocks || {})[st.my_color]),
    tipSeed: S.tipSeed * 7,
    over: Boolean(st.over),
    result: st.result,
    myColor: st.my_color
  });
  // Audio/bubble for the primary must have actually started (or queued); a
  // throttled or muted primary bubble is never overwritten by the aside.
  if (aside && aside !== primary && (primary === null || (showed && S.tts.playing))) {
    // Generic tips/praise (priority <= 1) only land every third player ply in
    // every_move; warnings and other priority-2 asides always speak.
    const everyMove = MOTION.speechMode(S.settings.speechMode) === 'every_move';
    const generic = MOTION.intentPriority(aside) <= 1;
    if (!everyMove || !generic || Number(last.ply) % 3 === 0) speak(aside);
  }
}

/* ── selection and moves ───────────────────────────────────────────────── */

function isLegal(from, to) {
  return Boolean(S.legal[from] && S.legal[from].includes(to));
}

function select(square) {
  S.selected = square;
  renderHighlights();
}

function clearSelection() {
  S.selected = null;
  renderHighlights();
}

function clearPremove() {
  if (!S.premove) return;
  S.premove = null;
  renderHighlights();
}

function canPremove() {
  return Boolean(S.st && !S.st.over && !S.reviewActive && !S.busy
    && S.st.turn !== S.st.my_color);
}

function onSquareDown(square, event) {
  if (S.pendingPromo) { closePromo(); return; }
  if (S.reviewActive || !S.st || S.st.over || S.busy) return;
  const occupant = S.boardMap.get(square);

  if (S.selected) {
    if (isLegal(S.selected, square)) { attemptMove(S.selected, square); return; }
    if (occupant && occupant[0] === myPieceColor()) {
      beginInteraction(square, event);
      return;
    }
    if (canPremove() && square !== S.selected) {
      queuePremove(S.selected, square);
      return;
    }
    clearSelection();
    return;
  }
  if (occupant && occupant[0] === myPieceColor()) beginInteraction(square, event);
}

/** Keyboard: Enter/Space on the cursor square selects, then confirms a move. */
function activateCursor() {
  if (S.pendingPromo) { closePromo(); return; }
  if (S.reviewActive || !S.st || S.st.over || S.busy) return;
  const square = S.cursor;
  const occupant = S.boardMap.get(square);
  if (!S.selected) {
    if (occupant && occupant[0] === myPieceColor()) {
      select(square);
      announce(squareAriaLabel(square));
    }
    return;
  }
  if (S.selected === square) { clearSelection(); return; } // second press deselects
  if (isLegal(S.selected, square)) { attemptMove(S.selected, square); return; }
  if (canPremove()) { queuePremove(S.selected, square); return; }
  if (occupant && occupant[0] === myPieceColor()) { select(square); return; }
  clearSelection();
}

function onBoardKey(event) {
  if (S.reviewActive) return; // review navigation owns the arrows then
  const key = event.key;
  // The promotion picker lives inside the board wrapper; its buttons must get
  // Enter/Space as real activations instead of a cursor move on the grid.
  if (event.target && event.target.closest && event.target.closest('#promo')) return;
  if (key === 'ArrowLeft' || key === 'ArrowRight'
    || key === 'ArrowUp' || key === 'ArrowDown') {
    event.preventDefault();
    const next = MOTION.cursorSquare(S.cursor, key, S.orientation);
    if (next) {
      S.cursor = next;
      // aria-activedescendant on the grid is what speaks the focused square;
      // announcing it here too would double-speak it in a screen reader.
      updateBoardAria();
    }
    return;
  }
  if (key === 'Enter' || key === ' ' || key === 'Spacebar') {
    event.preventDefault();
    activateCursor();
  }
}

function beginInteraction(square, event) {
  const wasSelected = S.selected === square;
  select(square);
  startDrag(square, wasSelected, event);
}

function squareCell(square) {
  return $('squares').querySelector(`.sq[data-square="${square}"]`);
}

/** Illegal drop / destination: the piece springs back with a short shake. */
function snapBack(el) {
  if (!el) return;
  el.classList.remove('shake');
  void el.offsetWidth; // restart the animation on a repeated illegal drop
  el.classList.add('shake');
  setTimeout(() => el.classList.remove('shake'), 360);
}

function startDrag(square, wasSelected, downEvent) {
  const entry = S.pieceEls.get(square);
  if (!entry) return;
  const drag = {
    el: entry.el, square, wasSelected, moved: false,
    startX: downEvent.clientX, startY: downEvent.clientY,
    target: null, ghost: null, cancel: null, timer: null,
    touch: downEvent.pointerType === 'touch'
  };
  S.drag = drag;

  function cleanup() {
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', onUp);
    window.removeEventListener('pointercancel', onCancel);
    clearTimeout(drag.timer);
    drag.timer = null;
    if (S.drag === drag) S.drag = null;
    drag.el.classList.remove('dragging');
    $('boardWrap').classList.remove('dragging');
    for (const cell of boardCells()) cell.classList.remove('hover', 'origin');
    if (drag.ghost) { drag.ghost.remove(); drag.ghost = null; }
  }

  function beginVisual(event) {
    if (drag.moved) return;
    drag.moved = true;
    clearTimeout(drag.timer);
    drag.timer = null;
    clearPremove(); // a new drag cancels a queued premove
    drag.el.classList.add('dragging');
    $('boardWrap').classList.add('dragging');
    const origin = squareCell(drag.square);
    if (origin) origin.classList.add('origin');
    drag.ghost = createPiece(drag.square, entry.code);
    drag.ghost.classList.add('ghost');
    updateVisual(event);
  }

  function updateVisual(event) {
    const rect = $('boardWrap').getBoundingClientRect();
    const pos = MOTION.dragCentre(event.clientX, event.clientY, rect);
    setXY(drag.el, pos.x, pos.y);
    const target = MOTION.squareFromPoint(event.clientX, event.clientY, rect, S.orientation);
    if (target !== drag.target) {
      drag.target = target;
      for (const cell of boardCells()) {
        cell.classList.toggle('hover', cell.dataset.square === target);
      }
    }
  }

  function resolveDrop(event) {
    if (!drag.moved) {
      placeEl(drag.el, drag.square);
      if (drag.wasSelected) clearSelection();
      return;
    }
    const rect = $('boardWrap').getBoundingClientRect();
    const target = MOTION.squareFromPoint(event.clientX, event.clientY, rect, S.orientation);
    if (target && target !== drag.square) {
      if (S.st && S.st.turn === S.st.my_color && isLegal(drag.square, target)) {
        attemptMove(drag.square, target);
        return;
      }
      if (canPremove()) {
        queuePremove(drag.square, target);
        placeEl(drag.el, drag.square);
        return;
      }
    }
    // Illegal or off-board drop: snap home immediately, then shake in place.
    placeEl(drag.el, drag.square);
    snapBack(drag.el);
  }

  function onMove(event) {
    if (S.drag !== drag) return;
    if (!drag.moved) {
      if (Math.hypot(event.clientX - drag.startX,
        event.clientY - drag.startY) < 3) return;
      beginVisual(event);
      return;
    }
    updateVisual(event);
  }

  function onUp(event) {
    if (S.drag !== drag) return;
    cleanup();
    resolveDrop(event);
  }

  function onCancel() {
    if (S.drag !== drag) return;
    cleanup();
    placeEl(drag.el, drag.square);
  }

  drag.cancel = onCancel;
  window.addEventListener('pointermove', onMove);
  window.addEventListener('pointerup', onUp);
  window.addEventListener('pointercancel', onCancel);
  if (drag.touch) {
    // Touch: a 120 ms hold starts the drag, so a quick tap stays a tap.
    drag.timer = setTimeout(() => {
      if (S.drag === drag && !drag.moved) {
        beginVisual({ clientX: drag.startX, clientY: drag.startY });
      }
    }, MOTION.LONG_PRESS_MS);
  }
}

function queuePremove(from, to) {
  const code = S.boardMap.get(from);
  if (!code || code[0] !== myPieceColor() || from === to) return;
  if (code[1] === 'p' && (to[1] === '1' || to[1] === '8')) {
    openPromo(from, to, code[0], { premove: true });
    return;
  }
  S.premove = { from, to, promo: '' };
  S.selected = null;
  renderHighlights();
}

function tryPremove(st) {
  const pre = S.premove;
  if (!pre || !st || st.over || S.reviewActive) return;
  if (st.turn !== st.my_color || st.thinking) return;
  const uci = MOTION.premoveUci(pre, st.legal || {}, S.boardMap);
  S.premove = null;
  renderHighlights();
  if (!uci) return;
  // Execute 1 ms after the opponent's move; the normal animation path takes over.
  setTimeout(() => {
    if (!S.st || S.st.turn !== S.st.my_color || S.busy) return;
    attemptMove(pre.from, pre.to, pre.promo);
  }, 1);
}

function attemptMove(from, to, promo) {
  if (!isLegal(from, to) || S.busy) return;
  const code = S.boardMap.get(from);
  if (!code) return;
  const lastRank = to[1] === '8' || to[1] === '1';
  if (code[1] === 'p' && lastRank) {
    if (promo && 'qrbn'.includes(promo)) { sendMove(from + to + promo); return; }
    openPromo(from, to, code[0]);
    return;
  }
  sendMove(from + to);
}

function openPromo(from, to, color, options = {}) {
  S.pendingPromo = { from, to, premove: Boolean(options.premove) };
  const host = $('promo');
  host.replaceChildren();
  const { fx, ry } = squareToGrid(to);
  const column = document.createElement('div');
  column.className = 'promo-col';
  column.style.left = `${fx * 12.5}%`;
  column.style.top = ry === 0 ? '0%' : '50%';
  for (const piece of ['q', 'r', 'b', 'n']) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.piece = piece;
    button.title = t(`promotion_${piece}`, { q: 'Queen', r: 'Rook', b: 'Bishop', n: 'Knight' }[piece]);
    const img = document.createElement('img');
    img.src = pieceSrc(color + piece);
    img.alt = piece;
    button.appendChild(img);
    column.appendChild(button);
  }
  host.appendChild(column);
  host.classList.remove('hidden');
  const first = column.querySelector('button');
  if (first) first.focus();
}

function closePromo() {
  S.pendingPromo = null;
  $('promo').classList.add('hidden');
  $('promo').replaceChildren();
}

function onPromoClick(event) {
  const button = event.target.closest('button[data-piece]');
  if (!button || !S.pendingPromo) return;
  const { from, to, premove } = S.pendingPromo;
  if (premove) {
    S.premove = { from, to, promo: button.dataset.piece };
    closePromo();
    S.selected = null;
    renderHighlights();
    return;
  }
  sendMove(from + to + button.dataset.piece);
}

function optimisticMove(uci) {
  if (!S.st) return;
  const from = uci.slice(0, 2);
  const to = uci.slice(2, 4);
  const promo = uci.slice(4, 5);
  const entry = S.pieceEls.get(from);
  if (!entry) return;
  measure();

  const target = S.pieceEls.get(to);
  const capturedSquare = target ? null
    : (entry.code[1] === 'p' && from[0] !== to[0] ? to[0] + from[1] : null);
  const captured = capturedSquare ? S.pieceEls.get(capturedSquare) : null;
  const code = entry.code;
  const newCode = promo ? code[0] + promo : code;
  const dur = animMs();
  const batch = { left: 1, els: [] };
  const fade = (el) => {
    if (!el) return;
    el.classList.add('fading');
    batch.els.push(el);
  };

  fade(target && target.el);
  fade(captured && captured.el);

  S.pieceEls.delete(from);
  S.pieceEls.delete(to);
  if (capturedSquare) S.pieceEls.delete(capturedSquare);
  updateEl(entry.el, to, newCode);
  S.pieceEls.set(to, { el: entry.el, code: newCode });

  const goal = gridPx(to);
  tweenTo(entry.el, goal.x, goal.y, dur, () => {
    batch.left -= 1;
    if (batch.left <= 0) for (const el of batch.els) el.remove();
  });

  S.boardMap.delete(from);
  S.boardMap.set(to, newCode);
  if (capturedSquare) S.boardMap.delete(capturedSquare);
  S.lastMove = { from, to };
  S.selected = null;
  S.legal = {};
  S.playedUci.add(uci.slice(0, 4));
  const castle = code[1] === 'k'
    && Math.abs(FILES.indexOf(from[0]) - FILES.indexOf(to[0])) === 2;
  playMoveEvent(promo ? 'promote'
    : castle ? 'castle' : (target || captured) ? 'capture' : 'move-self');
  renderHighlights();
}

async function sendMove(uci) {
  if (!S.gid || S.busy) return;
  S.busy = true;
  closePromo();
  clearSelection();
  S.premove = null;
  // Lessons are validated server-side: never guess the outcome on the board.
  if (!S.lesson) optimisticMove(uci);
  // The server stops the clock when the move arrives; mirror that at once so
  // the interpolated clock does not over-drain during the engine analysis.
  if (S.st) {
    S.st.turn = S.st.my_color === 'white' ? 'black' : 'white';
    S.lastStateAt = performance.now();
  }
  try {
    const st = await api('api/move', {
      method: 'POST', body: { gid: S.gid, uci }
    });
    applyState(st);
    if (st.lesson) showLessonVerdict(st.lesson);
  } catch (error) {
    const data = (error.data && error.data.lesson) || null;
    if (data) showLessonVerdict(data);
    else playSound('illegal');
    showToast((error.data && error.data.error) || error.message
      || t('toast_move_failed', 'The move failed.'));
    if (error.data && error.data.state) {
      S.forceRender = true;
      applyState(error.data.state);
    }
    poll();
  } finally {
    S.busy = false;
  }
}

/* ── polling ───────────────────────────────────────────────────────────── */

function startPolling() {
  if (S.pollTimer) return;
  S.pollTimer = setInterval(poll, 400);
  poll();
}

function stopPolling() {
  if (S.pollTimer) clearInterval(S.pollTimer);
  S.pollTimer = null;
}

async function poll() {
  if (!S.gid || S.polling || S.busy) return;
  S.polling = true;
  try {
    const st = await api(`api/state?gid=${encodeURIComponent(S.gid)}`);
    applyState(st);
  } catch (error) {
    if (error.status === 404) stopPolling();
  } finally {
    S.polling = false;
  }
}

/* ── imported games (the bot's journals and stored games) ─────────────── */

const EVAL_SOURCE = {
  journal: t('eval_journal', 'eval from the journal'),
  review: t('eval_stored', 'eval from the stored game'),
  engine: t('eval_engine', 'recomputed by Stockfish'),
};

function insightText(insight) {
  if (!insight || !insight.available) return '';
  const parts = [];
  if (insight.elo_estimate) {
    parts.push(`elo ≈ ${insight.elo_estimate}`
      + (insight.elo_variance ? ` ±${Math.round(insight.elo_variance)}` : ''));
  }
  if (insight.style) parts.push(`styl ${String(insight.style).replace(/_/g, ' ')}`);
  if (insight.weakness) {
    parts.push(`slabina ${String(insight.weakness).replace(/_/g, ' ')}`);
  }
  if (insight.games) {
    parts.push(`${insight.games} partií (${insight.wins || 0}–`
      + `${insight.losses || 0}–${insight.draws || 0})`);
  }
  return parts.join(' · ');
}

function renderInsight() {
  const host = $('rvInsight');
  const insight = S.st ? S.st.insight : null;
  const text = insightText(insight);
  host.replaceChildren();
  if (!text) {
    host.classList.add('hidden');
    return;
  }
  const head = document.createElement('div');
  head.className = 'rv-insight-head';
  head.textContent = t('model_thinks', 'The model thinks about the opponent…');
  const body = document.createElement('div');
  body.textContent = text;
  const foot = document.createElement('div');
  foot.className = 'muted small';
  foot.textContent = t('insight_foot', 'read-only data from the bot (.chess_opponent_model.json)');
  host.append(head, body, foot);
  host.classList.remove('hidden');
}

function renderLibrary(rows) {
  const host = $('libList');
  host.replaceChildren();
  $('libCount').textContent = String(rows.length);
  if (!rows.length) {
    const empty = document.createElement('p');
    empty.className = 'muted small';
    empty.textContent = t('no_imports', 'Nothing here yet.');
    host.appendChild(empty);
    return;
  }
  for (const row of rows) {
    const item = document.createElement('div');
    item.className = 'lib-row';
    item.dataset.gid = row.id;
    item.setAttribute('role', 'button');
    item.tabIndex = 0;
    if (S.gid === row.id) item.classList.add('active');
    const body = document.createElement('span');
    body.className = 'lib-body';
    const left = document.createElement('span');
    left.className = 'lib-main';
    const kind = row.kind === 'web'
      ? (row.over ? row.result || '*' : t('resume', 'Resume'))
      : (row.result || '*');
    left.textContent = `${kind} · ${row.moves || 0} ${t('moves_word', 'plies')}`;
    const who = document.createElement('span');
    who.className = 'lib-opp muted small';
    if (row.kind === 'web') {
      who.textContent = [`${t('stockfish', 'Stockfish')} L${row.level || 8}`,
        row.time_control].filter(Boolean).join(' · ');
    } else {
      who.textContent = [row.opponent || t('opponent', 'opponent'),
        row.time_control].filter(Boolean).join(' · ');
    }
    body.append(left, who);
    const right = document.createElement('span');
    right.className = 'lib-meta';
    const accuracy = row.accuracy === null || row.accuracy === undefined
      ? '—' : `${Number(row.accuracy).toFixed(1)} %`;
    right.textContent = [row.date, accuracy].filter(Boolean).join(' · ');
    item.append(body, right);
    if (row.kind === 'web') {
      const del = document.createElement('button');
      del.className = 'icon-btn small lib-del';
      del.title = t('delete', 'Delete');
      del.textContent = '×';
      del.addEventListener('click', (event) => {
        event.stopPropagation();
        deleteGame(row.id);
      });
      item.appendChild(del);
    }
    const open = () => {
      if (row.kind === 'web') openWebGame(row.id);
      else openImported(row.id);
    };
    item.addEventListener('click', open);
    item.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        open();
      }
    });
    host.appendChild(item);
  }
}

function libraryRows(data) {
  const web = Array.isArray(data.web) ? data.web.slice() : [];
  const imported = Array.isArray(data.games) ? data.games.slice() : [];
  return web.concat(imported);
}

async function loadGames() {
  try {
    const data = await api('api/games');
    renderLibrary(libraryRows(data));
  } catch (error) {
    renderLibrary([]);
    showToast((error.data && error.data.error)
      || t('toast_library_failed', 'The game list could not be loaded.'));
  }
}

async function deleteGame(gid) {
  if (!gid) return;
  if (!window.confirm(t('confirm_delete', 'Delete this game?'))) return;
  try {
    await api('api/delete', { method: 'POST', body: { gid } });
    if (S.gid === gid) {
      resetGameView();
      history.replaceState(null, '', location.pathname + location.search);
      showSetup();
    }
    await loadGames();
  } catch (error) {
    showToast((error.data && error.data.error)
      || t('toast_delete_failed', 'Delete failed.'));
  }
}

async function importGame() {
  const field = $('importPath');
  const path = field.value.trim();
  if (!path) {
    showToast(t('toast_import_missing', 'Enter a journal or game path.'));
    field.focus();
    return;
  }
  $('importBtn').disabled = true;
  try {
    const data = await api('api/import', { method: 'POST', body: { path } });
    field.value = '';
    showToast(`${t('toast_import_ok', 'Imported')}: ${data.game ? data.game.moves : 0}`);
    await loadGames();
    await openImported(data.gid);
  } catch (error) {
    showToast((error.data && error.data.error)
      || t('toast_import_failed', 'Import failed.'), 6000);
  } finally {
    $('importBtn').disabled = false;
  }
}

async function openWebGame(gid) {
  if (!gid) return;
  if (S.reviewActive) closeReview();
  stopPolling();
  S.review = null;
  S.reviewBusy = false;
  let st;
  try {
    st = await api(`api/state?gid=${encodeURIComponent(gid)}`);
  } catch (error) {
    if (error.status === 404) {
      history.replaceState(null, '', location.pathname + location.search);
    }
    showToast((error.data && error.data.error)
      || t('toast_game_failed', 'The game could not be opened.'));
    return;
  }
  S.playedUci = new Set((st.moves || []).map((move) => move.uci));
  S.st = null; // a different game: never tween from the current position
  S.lesson = null;
  $('lessonDetail').classList.add('hidden');
  S.orientation = st.my_color === 'black' ? 'black' : 'white';
  buildSquares();
  applyState(st);
  S.gid = st.gid;
  history.replaceState(null, '', `#g=${encodeURIComponent(st.gid)}`);
  hideSetup();
  hideAuth();
  startPolling();
  tickClocks();
  renderLibrarySnapshot();
}

async function openImported(gid) {
  if (!gid) return;
  if (S.reviewActive) closeReview();
  stopPolling();
  S.review = null;
  S.reviewBusy = false;
  let st;
  try {
    st = await api(`api/state?gid=${encodeURIComponent(gid)}`);
  } catch (error) {
    showToast((error.data && error.data.error)
      || t('toast_game_failed', 'The game could not be opened.'));
    return;
  }
  S.st = null; // a different game: never tween from the current position
  S.playedUci = new Set();
  applyState(st);
  renderLibrarySnapshot();
  openReview();
}

function renderLibrarySnapshot() {
  const active = $('libList').querySelector('.lib-row.active');
  if (active) active.classList.remove('active');
  if (!S.gid) return;
  for (const row of $('libList').querySelectorAll('.lib-row')) {
    row.classList.toggle('active', row.dataset.gid === S.gid);
  }
}

/* ── review ────────────────────────────────────────────────────────────── */

async function downloadPgn(event) {
  event.preventDefault();
  if (!S.gid) return;
  const headers = S.authToken ? { Authorization: `Bearer ${S.authToken}` } : {};
  try {
    const response = await fetch(`api/pgn?gid=${encodeURIComponent(S.gid)}`, { headers });
    if (!response.ok) throw new Error(String(response.status));
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `chess-coach-${S.gid}.pgn`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    showToast(t('toast_pgn_failed', 'The PGN could not be downloaded.'));
  }
}

async function openReview() {
  if (!S.gid || !S.st || S.reviewBusy) return;
  $('reviewPanel').classList.remove('hidden');
  if (S.review) {
    renderReview(S.review);
    enterReview(0);
    return;
  }
  S.reviewBusy = true;
  $('rvAcc').textContent = '—';
  $('rvSub').textContent = t('analysing', 'Analysing…');
  $('rvCounts').replaceChildren();
  $('rvWorst').replaceChildren();
  $('rvProgress').classList.remove('hidden');
  $('rvProgressBar').style.width = '0%';
  try {
    await api('api/review', { method: 'POST', body: { gid: S.gid } });
    setTimeout(pollReview, 250);
  } catch (error) {
    S.reviewBusy = false;
    showToast((error.data && error.data.error)
      || t('toast_review_failed', 'The review failed.'));
    $('rvProgress').classList.add('hidden');
    $('reviewPanel').classList.add('hidden');
  }
}

async function pollReview() {
  if (!S.gid || !S.reviewBusy) return;
  try {
    const data = await api(`api/review?gid=${encodeURIComponent(S.gid)}`);
    if (!S.reviewBusy) return; // the panel was closed while the request ran
    const pct = Math.round((data.progress || 0) * 100);
    $('rvProgressBar').style.width = `${pct}%`;
    $('rvProgressText').textContent = `Analyzuji… ${pct} %`;
    if (data.status === 'running') {
      setTimeout(pollReview, 450);
      return;
    }
    if (data.status === 'error') {
      S.reviewBusy = false;
      $('rvProgress').classList.add('hidden');
      showToast(data.error || t('toast_review_failed', 'The review failed.'));
      return;
    }
    if (data.report) {
      S.review = data.report;
      S.reviewBusy = false;
      renderReview(data.report);
      enterReview(0);
    }
  } catch (error) {
    S.reviewBusy = false;
    $('rvProgress').classList.add('hidden');
    showToast((error.data && error.data.error)
      || t('toast_review_failed', 'The review failed.'));
  }
}

function renderReview(report) {
  $('reviewPanel').classList.remove('hidden');
  $('rvProgress').classList.add('hidden');
  $('rvAcc').textContent = `${Number(report.accuracy || 0).toFixed(1)} %`;
  $('rvSub').textContent = `Přesnost · ${report.moves || 0} tvých tahů`
    + ` · průměrná ztráta ${report.avg_loss || 0} cp`;
  const source = EVAL_SOURCE[report.eval_source]
    || EVAL_SOURCE[(S.st && S.st.eval_source) || ''];
  if (source) {
    $('rvSub').textContent += ` · ${source}`;
    if (report.sampling === 'our_turn') {
      $('rvSub').textContent += ` (${t('eval_before', 'eval before your moves')})`;
    }
  }
  renderInsight();
  const hint = document.querySelector('.review-hint');
  const hasBest = (report.plies || []).some((ply) => ply.best_uci);
  if (hint) {
    hint.textContent = hasBest
      ? t('review_hint', 'green = best · red = played')
      : t('hint_no_alt', 'blue = played · the journal has no stored alternative');
  }

  const counts = report.counts || {};
  const host = $('rvCounts');
  host.replaceChildren();
  for (const name of CATEGORIES) {
    const count = counts[name] || 0;
    if (!count) continue;
    const pill = document.createElement('div');
    pill.className = 'count-pill';
    const label = document.createElement('span');
    label.textContent = labelOf(name);
    const value = document.createElement('b');
    value.className = `badge v-${name}`;
    value.textContent = String(count);
    pill.append(label, value);
    host.appendChild(pill);
  }

  const worst = $('rvWorst');
  worst.replaceChildren();
  if (!(report.worst || []).length) {
    const none = document.createElement('div');
    none.className = 'muted small';
    none.textContent = t('no_mistakes', 'No mistakes — a clean game.');
    worst.appendChild(none);
  } else {
    for (const item of report.worst) {
      const row = document.createElement('div');
      row.className = 'worst-row';
      row.dataset.ply = String(item.ply);
      const main = document.createElement('div');
      main.className = 'wmain';
      const badge = document.createElement('span');
      badge.className = `badge v-${item.verdict}`;
      badge.textContent = labelOf(item.verdict);
      const text = document.createElement('span');
      text.textContent = `${item.ply}. ${item.san} · −${item.loss} cp`;
      main.append(badge, text);
      const sub = document.createElement('div');
      sub.className = 'wsub';
      sub.textContent = item.best ? `Lepší: ${item.best}` : 'Bez alternativy';
      const practice = document.createElement('button');
      practice.type = 'button';
      practice.className = 'ghost small worst-practice';
      practice.dataset.ply = String(item.ply);
      practice.textContent = t('practice_blunder', 'Procvičit');
      row.append(main, sub, practice);
      worst.appendChild(row);
    }
  }

  $('pgnLink').href = `api/pgn?gid=${encodeURIComponent(S.gid)}`;
  drawGraph();
}

/**
 * Speak the review summary clip once per game per page load. `enterReview` is
 * the single opening path (existing report or poll completion), so re-renders,
 * language switches and closing the panel never repeat it. Accuracy comes from
 * the same field `#rvAcc` shows; `speak()` applies voice/language/cadence.
 */
function speakReviewSummary(report) {
  if (!S.reviewActive || !S.gid || !report) return;
  const key = String(S.gid);
  if (!(S.tts.reviewSpoken instanceof Set)) S.tts.reviewSpoken = new Set();
  if (S.tts.reviewSpoken.has(key)) return;
  const accuracy = report.accuracy === undefined ? report.my_accuracy : report.accuracy;
  const intent = MOTION.reviewIntent(accuracy);
  if (!intent) return;
  S.tts.reviewSpoken.add(key);
  speak(intent);
}

function enterReview(ply) {
  S.reviewActive = true;
  S.reviewBusy = false;
  updateButtons(S.st);
  S.selected = null;
  S.legal = {};
  S.premove = null;
  closePromo();
  $('reviewPanel').classList.remove('hidden');
  $('rvProgress').classList.add('hidden');
  $('takebackBtn').disabled = true;
  jumpToPly(ply || 0);
  speakReviewSummary(S.review);
}

function closeReview() {
  S.reviewActive = false;
  S.reviewBusy = false;
  $('reviewPanel').classList.add('hidden');
  $('rvProgress').classList.add('hidden');
  $('arrows').replaceChildren();
  S.selected = null;
  S.premove = null;
  markActiveMove(null);
  if (S.st) {
    S.boardMap = fenToMap(S.st.fen);
    renderPosition(S.st.fen, { instant: true });
    S.lastMove = S.st.last_move;
    S.legal = S.st.legal || {};
    renderHighlights();
    renderEvalBar();
    updateStatus(S.st);
    updateButtons(S.st);
  }
}

function jumpToPly(ply) {
  if (!S.review) return;
  const total = S.review.plies.length;
  const target = clamp(Number(ply) || 0, 0, total);
  S.reviewPly = target;
  const fen = target === 0 ? S.review.start_fen : S.review.plies[target - 1].fen_after;
  S.boardMap = fenToMap(fen);
  renderPosition(fen, { instant: true });
  S.selected = null;
  const last = target > 0 ? S.review.plies[target - 1] : null;
  S.lastMove = last ? { from: last.uci.slice(0, 2), to: last.uci.slice(2, 4) } : null;
  S.legal = {};
  renderHighlights();
  renderEvalBar();
  drawArrows(last);
  drawGraph();
  markActiveMove(target);
  $('rvPrev').disabled = target <= 0;
  $('rvNext').disabled = target >= total;

  let where = `${target} / ${total}`;
  if (!last) {
    where += ` · ${t('start_position', 'starting position')}`;
  } else {
    where += ` · ${last.san}`;
    if (last.verdict) where += ` · ${labelOf(last.verdict)}`;
    if (last.loss) where += ` · −${last.loss} cp`;
  }
  $('rvWhere').textContent = where;

  if (S.st) updateStatus(S.st);
}

function markActiveMove(ply) {
  for (const el of $('moveList').querySelectorAll('.move-san.active')) {
    el.classList.remove('active');
  }
  if (ply === null || ply === undefined) return;
  const el = $('moveList').querySelector(`.move-san[data-ply="${ply}"]`);
  if (el) {
    el.classList.add('active');
    el.scrollIntoView({ block: 'nearest' });
  }
}

/** Spoken ply label, e.g. "Tah 12 z 34, Sf3" / "Move 12 of 34, Nf3". */
function plyAnnouncement(ply) {
  const moves = (S.st && S.st.moves) || [];
  if (!ply) return ui('move_start', 'Začáteční pozice');
  const move = moves[ply - 1];
  const base = ui('move_number', `Tah ${ply} z ${moves.length}`)
    .replace('{n}', String(ply))
    .replace('{total}', String(moves.length));
  return move ? `${base}, ${move.san}` : base;
}

/**
 * Keyboard browsing of the move list. Scoped to #moveList / #reviewPanel so
 * the board keeps its own arrow-key cursor; when the review panel is open the
 * same keys drive it, otherwise the list only highlights and announces.
 */
function onMoveListKey(event) {
  const moves = (S.st && S.st.moves) || [];
  if (!moves.length) return;
  const current = S.reviewActive ? S.reviewPly : S.listPly;
  const target = MOTION.listPly(event.key, current, moves.length);
  if (target === null) return;
  event.preventDefault();
  event.stopPropagation();
  S.listPly = target;
  if (S.reviewActive) jumpToPly(target);
  else markActiveMove(target || null);
  announce(plyAnnouncement(target));
}

function ensureArrowDefs() {
  const host = $('arrows');
  if (host.querySelector('defs')) return;
  const ns = 'http://www.w3.org/2000/svg';
  const defs = document.createElementNS(ns, 'defs');
  for (const [id, color] of [['arrow-best', '#15781B'], ['arrow-played', '#882020']]) {
    const marker = document.createElementNS(ns, 'marker');
    marker.setAttribute('id', id);
    marker.setAttribute('markerWidth', '4');
    marker.setAttribute('markerHeight', '4');
    marker.setAttribute('markerUnits', 'strokeWidth');
    marker.setAttribute('viewBox', '0 0 4 4');
    marker.setAttribute('refX', '2.05');
    marker.setAttribute('refY', '2');
    marker.setAttribute('orient', 'auto');
    const path = document.createElementNS(ns, 'path');
    path.setAttribute('d', 'M0,0 V4 L3,2 Z');
    path.setAttribute('fill', color);
    path.setAttribute('fill-opacity', '.4');
    marker.appendChild(path);
    defs.appendChild(marker);
  }
  host.appendChild(defs);
}

function drawArrows(ply) {
  const host = $('arrows');
  host.replaceChildren();
  if (!ply || !ply.uci) return;
  ensureArrowDefs();
  const best = ply.best_uci && ply.best_uci !== ply.uci ? ply.best_uci : null;
  const shared = Boolean(best && best.slice(2, 4) === ply.uci.slice(2, 4));
  if (best) {
    drawArrow(best, '#15781B', shared ? MOTION.ARROW_DEST_SHIFT : 0);
  }
  if (ply.uci !== ply.best_uci) {
    // Without a recorded best move (an imported journal) there is nothing to
    // compare against, so the played move is not "wrong" — draw it neutral.
    drawArrow(ply.uci, best || ply.best_uci ? '#882020' : '#5b8bb0', 0);
  }
}

function drawArrow(uci, color, shorten) {
  const from = squareToGrid(uci.slice(0, 2));
  const to = squareToGrid(uci.slice(2, 4));
  const geo = MOTION.arrowGeometry(from, to, {
    shorten: shorten || 0, clearance: 0.12
  });
  if (!geo) return;
  const ns = 'http://www.w3.org/2000/svg';
  const line = document.createElementNS(ns, 'line');
  line.setAttribute('x1', String(geo.x1));
  line.setAttribute('y1', String(geo.y1));
  line.setAttribute('x2', String(geo.x2));
  line.setAttribute('y2', String(geo.y2));
  line.setAttribute('stroke', color);
  line.setAttribute('stroke-width', '0.156');
  line.setAttribute('stroke-linecap', 'round');
  line.setAttribute('stroke-opacity', '.4');
  line.setAttribute('marker-end',
    `url(#${color === '#15781B' ? 'arrow-best' : 'arrow-played'})`);
  $('arrows').appendChild(line);
}

function drawGraph() {
  const canvas = $('rvGraph');
  if (!S.review || !canvas) return;
  const width = canvas.clientWidth || 320;
  const height = 148;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);

  ctx.fillStyle = 'rgba(255,255,255,.055)';
  ctx.fillRect(0, 0, width, height / 2);
  ctx.fillStyle = 'rgba(0,0,0,.20)';
  ctx.fillRect(0, height / 2, width, height / 2);

  const evals = S.review.evals || [0];
  const n = Math.max(1, evals.length - 1);
  const xFor = (index) => 8 + index * (width - 16) / n;
  const yFor = (cp) => 8 + (1 - winPercent(cp) / 100) * (height - 16);

  ctx.beginPath();
  evals.forEach((cp, index) => {
    const x = xFor(index);
    const y = yFor(cp);
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = '#e9e6e2';
  ctx.lineWidth = 1.5;
  ctx.stroke();

  ctx.strokeStyle = 'rgba(255,255,255,.18)';
  ctx.lineWidth = 1;
  ctx.setLineDash([3, 3]);
  ctx.beginPath();
  ctx.moveTo(0, height / 2);
  ctx.lineTo(width, height / 2);
  ctx.stroke();
  ctx.setLineDash([]);

  const x = xFor(clamp(S.reviewPly, 0, n));
  const y = yFor(evals[clamp(S.reviewPly, 0, evals.length - 1)] || 0);
  ctx.strokeStyle = '#81b64c';
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(x, 0);
  ctx.lineTo(x, height);
  ctx.stroke();
  ctx.fillStyle = '#81b64c';
  ctx.beginPath();
  ctx.arc(x, y, 3.2, 0, Math.PI * 2);
  ctx.fill();
}

function onGraphClick(event) {
  if (!S.review) return;
  const rect = $('rvGraph').getBoundingClientRect();
  const relative = clamp(event.clientX - rect.left - 8, 0, rect.width - 16);
  const total = S.review.plies.length;
  const index = total === 0 ? 0 : Math.round(relative / (rect.width - 16) * total);
  jumpToPly(index);
}

/* ── game start / setup ────────────────────────────────────────────────── */

function resetGameView() {
  stopPolling();
  S.st = null;
  S.gid = null;
  S.selected = null;
  S.legal = {};
  S.lastMove = null;
  S.premove = null;
  S.drag = null;
  S.marks.arrows.clear();
  S.marks.squares.clear();
  S.markDrag = null;
  $('boardWrap').classList.remove('marking');
  $('markArrows').replaceChildren();
  S.playedUci.clear();
  cancelTweens();
  S.boardMap = new Map();
  S.pieceEls.clear();
  $('pieces').replaceChildren();
  $('arrows').replaceChildren();
  closePromo();
  $('moveList').replaceChildren();
  $('moveCount').textContent = '';
  S.moveSig = '';
  S.review = null;
  S.reviewActive = false;
  S.reviewPly = 0;
  S.reviewBusy = false;
  S.tts.reviewSpoken = new Set();
  $('reviewPanel').classList.add('hidden');
  $('rvProgress').classList.add('hidden');
  $('coachBody').replaceChildren();
  S.ten = { white: false, black: false };
  S.clocks = { white: S.setup.base, black: S.setup.base };
  S.lastStateAt = performance.now();
  $('statusLine').textContent = '';
  $('nameTop').textContent = 'Stockfish';
  $('nameBottom').textContent = S.setup.player || 'Ty';
}

async function startGame() {
  if (!S.gid) resetGameView();
  const base = Math.round(Number($('baseMin').value) * 60);
  const inc = Math.round(Number($('incSec').value));
  if (!Number.isFinite(base) || base < 10 || base > 10800) {
    showToast(t('toast_base_invalid', 'Base time must be 10 s – 180 min.'));
    return;
  }
  if (!Number.isFinite(inc) || inc < 0 || inc > 180) {
    showToast(t('toast_inc_invalid', 'Increment must be 0–180 s.'));
    return;
  }
  S.setup.base = base;
  S.setup.inc = inc;
  S.setup.level = clamp(Number($('levelRange').value) || 8, 4, 16);
  S.setup.player = ($('playerName').value || 'me').trim().slice(0, 40) || 'me';
  savePrefs();

  resetGameView();
  playSound('game-start');
  try {
    const st = await api('api/new', {
      method: 'POST',
      body: {
        color: S.setup.color,
        base,
        inc,
        level: S.setup.level,
        mode: S.setup.mode,
        player: S.setup.player,
        lang: S.lang
      }
    });
    S.orientation = st.my_color;
    S.gid = st.gid;
    buildSquares();
    applyState(st);
    hideSetup();
    history.replaceState(null, '', `#g=${encodeURIComponent(st.gid)}`);
    startPolling();
    tickClocks();
    speak('game.start');
  } catch (error) {
    showToast((error.data && error.data.error) || error.message
      || t('toast_start_failed', 'The game could not start.'));
  }
}

async function applyLanguage(lang) {
  try {
    const out = await api('api/settings', { method: 'POST', body: { lang } });
    applySettingsPayload({ lang: out.lang });
    S.labels = out.labels || {};
    S.ui = out.ui || {};
    $('langSelect').value = S.lang;
    applyI18n();
    S.moveSig = '';
    if (S.st) {
      renderMoves(S.st.moves);
      renderCoach(S.st);
      updateStatus(S.st);
    }
    if (S.review) renderReview(S.review);
    renderSettings();
    loadLessons();
  } catch (error) {
    showToast((error.data && error.data.error)
      || t('toast_lang_failed', 'The language could not be changed.'));
  }
}

function showSetup() {
  $('colorChips').querySelectorAll('.chip').forEach((chip) => {
    chip.classList.toggle('on', chip.dataset.color === S.setup.color);
  });
  markPreset(S.setup.base, S.setup.inc);
  $('baseMin').value = String(Math.round((S.setup.base / 60) * 10) / 10);
  $('incSec').value = String(S.setup.inc);
  $('levelRange').value = String(S.setup.level);
  $('levelOut').textContent = String(S.setup.level);
  $('modeChips').querySelectorAll('.chip').forEach((chip) => {
    chip.classList.toggle('on', chip.dataset.mode === S.setup.mode);
  });
  $('playerName').value = S.setup.player;
  $('setupCancel').classList.toggle('hidden', !S.gid);
  $('setupOverlay').classList.remove('hidden');
}

function hideSetup() {
  $('setupOverlay').classList.add('hidden');
}

function markPreset(base, inc) {
  let matched = false;
  $('timeChips').querySelectorAll('.chip').forEach((chip) => {
    const on = Number(chip.dataset.base) === base && Number(chip.dataset.inc) === inc;
    chip.classList.toggle('on', on);
    if (on) matched = true;
  });
  return matched;
}

function savePrefs() {
  try {
    localStorage.setItem('coach.prefs', JSON.stringify({
      boardTheme: S.boardTheme,
      pieceTheme: S.pieceTheme,
      soundTheme: S.soundTheme,
      soundOn: S.soundOn,
      animSpeed: S.animSpeed,
      evalVisible: S.evalVisible,
      section: S.section,
      setup: S.setup,
      authToken: S.authToken,
      speechBeforeMute: S.settings.speechBeforeMute
    }));
  } catch (error) { /* private mode */ }
}

function loadPrefs() {
  try {
    const prefs = JSON.parse(localStorage.getItem('coach.prefs') || '{}');
    if (prefs.boardTheme) S.boardTheme = prefs.boardTheme;
    if (prefs.pieceTheme) S.pieceTheme = prefs.pieceTheme;
    if (prefs.soundTheme) S.soundTheme = prefs.soundTheme;
    if (typeof prefs.soundOn === 'boolean') S.soundOn = prefs.soundOn;
    if (prefs.animSpeed
      && Object.prototype.hasOwnProperty.call(MOTION.ANIMATION_MS, prefs.animSpeed)) {
      S.animSpeed = prefs.animSpeed;
    }
    if (typeof prefs.evalVisible === 'boolean') S.evalVisible = prefs.evalVisible;
    if (typeof prefs.section === 'string'
      && Object.prototype.hasOwnProperty.call(SECTION_LABEL, prefs.section)) {
      S.section = prefs.section;
    }
    if (typeof prefs.authToken === 'string' && prefs.authToken) {
      S.authToken = prefs.authToken;
    }
    if (prefs.setup && typeof prefs.setup === 'object') {
      S.setup = { ...S.setup, ...prefs.setup };
    }
    if (typeof prefs.speechBeforeMute === 'string'
      && MOTION.SPEECH_MODES.includes(prefs.speechBeforeMute)
      && prefs.speechBeforeMute !== 'off') {
      S.settings.speechBeforeMute = prefs.speechBeforeMute;
    }
  } catch (error) { /* ignore */ }
}

/* ── themes ────────────────────────────────────────────────────────────── */

async function loadThemes() {
  let data;
  try {
    data = await api('api/themes');
  } catch (error) {
    data = { boards: ['brown'], pieces: ['classic'], sounds: ['default', 'beat'] };
  }
  const boards = data.boards || [];
  const pieces = data.pieces || [];
  const boardSelect = $('boardTheme');
  const pieceSelect = $('pieceTheme');
  boardSelect.replaceChildren();
  pieceSelect.replaceChildren();
  for (const name of boards) {
    const option = document.createElement('option');
    option.value = name;
    option.textContent = humanize(name);
    boardSelect.appendChild(option);
  }
  for (const name of pieces) {
    const option = document.createElement('option');
    option.value = name;
    option.textContent = humanize(name);
    pieceSelect.appendChild(option);
  }
  if (!boards.includes(S.boardTheme)) S.boardTheme = boards[0] || 'brown';
  if (!pieces.includes(S.pieceTheme)) S.pieceTheme = pieces.includes('classic') ? 'classic' : (pieces[0] || 'classic');
  boardSelect.value = S.boardTheme;
  pieceSelect.value = S.pieceTheme;
  applyBoardTheme();
}

function applyBoardTheme() {
  $('boardImg').style.backgroundImage = `url("vendor/chesscom/boards/${S.boardTheme}.png")`;
  $('boardWrap').style.setProperty('--board-tint', BOARD_TINT[S.boardTheme] || '#b58863');
}

function rerenderBoard() {
  if (S.reviewActive) {
    renderPosition(reviewFen(), { instant: true });
  } else if (S.st) {
    renderPosition(S.st.fen, { instant: true });
  } else {
    renderPosition(START_FEN, { instant: true });
  }
  S.boardMap = fenToMap(S.reviewActive ? reviewFen() : (S.st ? S.st.fen : START_FEN));
  renderHighlights();
}

/* ── wiring ────────────────────────────────────────────────────────────── */

function wire() {
  $('squares').addEventListener('pointerdown', (event) => {
    const cell = event.target.closest('.sq');
    if (event.button === 2) {
      if (cell) startMarkDrag(cell.dataset.square, event);
      return;
    }
    if (event.button === 0) clearUserMarks();
    if (cell) onSquareDown(cell.dataset.square, event);
  });
  $('boardWrap').addEventListener('contextmenu', (event) => event.preventDefault());
  $('boardWrap').addEventListener('keydown', onBoardKey);
  $('modeSwitch').addEventListener('click', (event) => {
    const button = event.target.closest('.mode-btn');
    if (!button) return;
    setSection(button.dataset.section);
  });
  $('eloChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    const value = chip.dataset.elo === 'off' ? null : Number(chip.dataset.elo);
    sendSettings({ elo: value });
  });
  $('adaptiveToggle').addEventListener('change', () => {
    sendSettings({ adaptive: $('adaptiveToggle').checked });
  });
  $('voiceToggle').addEventListener('change', () => {
    const on = $('voiceToggle').checked;
    if (!on) {
      // Mute is not a cadence change: the bubble/captions keep rendering, only
      // the audio stops, and the chosen speech mode is remembered for unmute.
      stopSpeech();
      S.settings.speechBeforeMute = S.settings.speechMode;
      savePrefs();
      sendSettings({ voice: false });
      return;
    }
    const patch = { voice: true };
    if (S.settings.speechMode === 'off') {
      const restore = MOTION.speechMode(S.settings.speechBeforeMute || 'every_move');
      patch.speech_mode = restore === 'off' ? 'every_move' : restore;
    }
    sendSettings(patch);
  });
  $('voiceVolume').addEventListener('input', () => {
    const volume = clamp(Number($('voiceVolume').value) || 0, 0, 1);
    S.settings.volume = volume;
    $('voiceVolumeOut').textContent = volume.toFixed(2);
    if (S.tts.audio) S.tts.audio.volume = volume;
  });
  $('voiceVolume').addEventListener('change', () => {
    sendSettings({ voice_volume: clamp(Number($('voiceVolume').value) || 0, 0, 1) });
  });
  $('lessonList').addEventListener('click', (event) => {
    const row = event.target.closest('.lesson-row');
    if (row) openLesson(row.dataset.lesson);
  });
  $('lessonHintBtn').addEventListener('click', showLessonHint);
  $('lessonNextBtn').addEventListener('click', advanceLesson);
  $('lessonTheoryBtn').addEventListener('click', () => {
    S.theoryOpen = !S.theoryOpen;
    $('lessonTheoryWrap').classList.toggle('hidden', !S.theoryOpen);
    $('lessonTheoryBtn').setAttribute('aria-expanded', String(S.theoryOpen));
  });
  $('lessonBackBtn').addEventListener('click', () => {
    $('lessonDetail').classList.add('hidden');
    leaveLesson();
  });
  $('speechChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    const mode = MOTION.speechMode(chip.dataset.speech);
    if (mode === 'off') stopSpeech();
    sendSettings({ speech_mode: mode });
  });
  $('avatarChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    sendSettings({ avatar: chip.dataset.avatar });
  });
  $('bubbleToggle').addEventListener('change', () => {
    const on = $('bubbleToggle').checked;
    if (!on) hideBubble(true);
    sendSettings({ bubble: on });
  });
  $('puzzleHintToggle').addEventListener('change', () => {
    sendSettings({ puzzle_hint: $('puzzleHintToggle').checked });
  });
  $('puzzleList').addEventListener('click', (event) => {
    const row = event.target.closest('.puzzle-row');
    if (row) openPuzzle(row.dataset.puzzle);
  });
  $('puzzleScanBtn').addEventListener('click', scanPuzzles);
  $('puzzleHintBtn').addEventListener('click', showPuzzleHint);
  $('puzzleRevealBtn').addEventListener('click', revealPuzzle);
  $('puzzleNextBtn').addEventListener('click', nextPuzzle);
  $('puzzleDeleteBtn').addEventListener('click', deletePuzzle);
  const bubble = $('coachBubble');
  bubble.addEventListener('mouseenter', () => setBubbleHold(true));
  bubble.addEventListener('mouseleave', () => setBubbleHold(false));
  bubble.addEventListener('focusin', () => setBubbleHold(true));
  bubble.addEventListener('focusout', () => setBubbleHold(false));
  $('promo').addEventListener('click', (event) => {
    if (event.target === $('promo')) { closePromo(); return; }
    onPromoClick(event);
  });

  $('startBtn').addEventListener('click', startGame);
  $('newBtn').addEventListener('click', showSetup);
  $('setupCancel').addEventListener('click', hideSetup);
  $('authBtn').addEventListener('click', submitAuth);
  $('authToken').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') submitAuth();
  });
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    S.installEvent = event;
    $('installBtn').classList.remove('hidden');
  });
  $('installBtn').addEventListener('click', async () => {
    if (!S.installEvent) return;
    S.installEvent.prompt();
    try { await S.installEvent.userChoice; } catch (error) { /* ignored */ }
    S.installEvent = null;
    $('installBtn').classList.add('hidden');
  });

  $('importBtn').addEventListener('click', importGame);
  $('libRefresh').addEventListener('click', loadGames);
  $('importPath').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') importGame();
  });

  $('colorChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    S.setup.color = chip.dataset.color;
    $('colorChips').querySelectorAll('.chip').forEach((c) => c.classList.toggle('on', c === chip));
    savePrefs();
  });

  $('timeChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    S.setup.base = Number(chip.dataset.base);
    S.setup.inc = Number(chip.dataset.inc);
    $('baseMin').value = String(S.setup.base / 60);
    $('incSec').value = String(S.setup.inc);
    markPreset(S.setup.base, S.setup.inc);
    savePrefs();
  });

  const customTime = () => {
    const minutes = Number($('baseMin').value);
    const inc = Number($('incSec').value);
    if (!Number.isFinite(minutes) || minutes <= 0) return;
    S.setup.base = Math.round(minutes * 60);
    S.setup.inc = Math.max(0, Math.round(inc) || 0);
    markPreset(S.setup.base, S.setup.inc);
    savePrefs();
  };
  $('baseMin').addEventListener('input', customTime);
  $('incSec').addEventListener('input', customTime);

  $('levelRange').addEventListener('input', () => {
    S.setup.level = Number($('levelRange').value);
    $('levelOut').textContent = String(S.setup.level);
    savePrefs();
  });

  $('modeChips').addEventListener('click', (event) => {
    const chip = event.target.closest('.chip');
    if (!chip) return;
    S.setup.mode = chip.dataset.mode;
    $('modeChips').querySelectorAll('.chip').forEach((c) => c.classList.toggle('on', c === chip));
    savePrefs();
  });

  $('playerName').addEventListener('input', () => {
    S.setup.player = $('playerName').value.slice(0, 40);
    savePrefs();
  });

  $('boardTheme').addEventListener('change', () => {
    S.boardTheme = $('boardTheme').value;
    applyBoardTheme();
    savePrefs();
  });
  $('pieceTheme').addEventListener('change', () => {
    S.pieceTheme = $('pieceTheme').value;
    rerenderBoard();
    savePrefs();
  });
  $('soundTheme').addEventListener('change', () => {
    S.soundTheme = $('soundTheme').value;
    savePrefs();
  });
  $('animSpeed').addEventListener('change', () => {
    S.animSpeed = $('animSpeed').value;
    savePrefs();
  });
  $('langSelect').addEventListener('change', () => {
    applyLanguage($('langSelect').value);
  });
  $('soundBtn').addEventListener('click', () => {
    S.soundOn = !S.soundOn;
    $('soundBtn').textContent = S.soundOn ? '🔊' : '🔇';
    if (!S.soundOn) {
      stopSpeech();
      setMouthTalking(false);
    }
    savePrefs();
  });
  $('evalBtn').addEventListener('click', () => {
    S.evalVisible = !S.evalVisible;
    renderEvalBar();
    savePrefs();
  });

  $('flipBtn').addEventListener('click', () => {
    S.orientation = S.orientation === 'white' ? 'black' : 'white';
    buildSquares();
    if (S.reviewActive) jumpToPly(S.reviewPly);
    else rerenderBoard();
    renderEvalBar();
    if (S.st) updateSideLabels(S.st);
  });

  $('takebackBtn').addEventListener('click', async () => {
    if (!S.gid || S.busy) return;
    S.busy = true;
    try {
      const st = await api('api/takeback', { method: 'POST', body: { gid: S.gid } });
      applyState(st);
    } catch (error) {
      showToast((error.data && error.data.error)
        || t('toast_takeback_failed', 'Takeback failed.'));
    } finally {
      S.busy = false;
      updateButtons(S.st);
    }
  });

  $('resignBtn').addEventListener('click', async () => {
    if (!S.gid || S.busy) return;
    if (!window.confirm(t('confirm_resign', 'Resign the game?'))) return;
    S.busy = true;
    try {
      const st = await api('api/resign', { method: 'POST', body: { gid: S.gid } });
      applyState(st);
    } catch (error) {
      showToast((error.data && error.data.error)
        || t('toast_resign_failed', 'Resignation failed.'));
    } finally {
      S.busy = false;
    }
  });

  $('reviewBtn').addEventListener('click', () => {
    if (S.reviewActive) closeReview();
    else openReview();
  });
  $('pgnLink').addEventListener('click', downloadPgn);
  $('rvClose').addEventListener('click', closeReview);
  $('rvPrev').addEventListener('click', () => jumpToPly(S.reviewPly - 1));
  $('rvNext').addEventListener('click', () => jumpToPly(S.reviewPly + 1));
  $('rvGraph').addEventListener('click', onGraphClick);
  $('rvWorst').addEventListener('click', (event) => {
    const practice = event.target.closest('.worst-practice');
    if (practice) {
      event.stopPropagation();
      practiceFromReview(Number(practice.dataset.ply));
      return;
    }
    const row = event.target.closest('.worst-row');
    if (row) jumpToPly(Number(row.dataset.ply));
  });
  $('moveList').addEventListener('click', (event) => {
    const span = event.target.closest('.move-san');
    if (!span) return;
    const ply = Number(span.dataset.ply);
    S.listPly = ply;
    if (S.reviewActive) jumpToPly(ply);
    else markActiveMove(ply);
  });
  $('moveList').addEventListener('keydown', onMoveListKey);
  $('reviewPanel').addEventListener('keydown', onMoveListKey);

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      if (S.pendingPromo) { closePromo(); return; }
      if (S.drag && S.drag.cancel) { S.drag.cancel(); return; }
      if (S.selected || S.premove) {
        clearSelection();
        clearPremove();
        announce(ui('selection_cleared', 'Výběr zrušen.'));
        return;
      }
    }
    // The move list owns its own arrows; never let them fight the board cursor.
    if (event.target && event.target.closest && event.target.closest('#moveList')) return;
    if (!S.reviewActive) return;
    if (event.key === 'ArrowLeft') {
      event.preventDefault();
      jumpToPly(S.reviewPly - 1);
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      jumpToPly(S.reviewPly + 1);
    } else if (event.key === 'Escape') {
      closeReview();
    }
  });

  window.addEventListener('resize', () => {
    layoutPieces();
    if (S.reviewActive) drawGraph();
  });
}

/* ── boot ──────────────────────────────────────────────────────────────── */

async function loadAvatars() {
  try {
    const list = await api('api/avatars');
    S.settings.avatars = Array.isArray(list) ? list : [];
  } catch (error) {
    S.settings.avatars = [];
  }
  renderSettings();
}

async function bootRoute() {
  const match = /(?:^|[#&])g=([A-Za-z0-9_-]+)/.exec(location.hash || '');
  if (match) {
    await openWebGame(match[1]);
    return;
  }
  const lesson = /(?:^|[#&])lesson=([A-Za-z0-9_-]+)/.exec(location.hash || '');
  if (lesson) {
    setSection('lessons');
    await openLesson(lesson[1]);
    return;
  }
  const puzzle = /(?:^|[#&])puzzle=([A-Za-z0-9_-]+)/.exec(location.hash || '');
  if (puzzle) {
    setSection('puzzles');
    await openPuzzle(puzzle[1]);
    return;
  }
  showSetup();
}

async function init() {
  loadPrefs();
  buildSquares();
  wire();
  renderPosition(START_FEN, { instant: true });
  S.boardMap = fenToMap(START_FEN);
  updateBoardAria();
  S.clocks = { white: S.setup.base, black: S.setup.base };
  $('soundBtn').textContent = S.soundOn ? '🔊' : '🔇';
  $('soundTheme').value = S.soundTheme;
  $('animSpeed').value = S.animSpeed;
  $('levelRange').value = String(S.setup.level);
  $('levelOut').textContent = String(S.setup.level);
  $('playerName').value = S.setup.player;
  $('nameBottom').textContent = S.setup.player;
  renderEvalBar();
  updateSideLabels({
    my_color: 'white', player: S.setup.player, level: S.setup.level,
    turn: 'white', over: true
  });
  tickClocks();
  try {
    const settings = await api('api/settings');
    S.labels = settings.labels || {};
    S.ui = settings.ui || {};
    S.authRequired = Boolean(settings.auth_required);
    applySettingsPayload({ ...settings, lang: settings.lang || S.lang });
    $('langSelect').value = S.lang;
    applyI18n();
    renderSettings();
  } catch (error) {
    /* an older server without /api/settings: stay Czech */
  }
  if (S.authRequired && !S.authToken) {
    showAuth();
  } else {
    await bootRoute();
  }
  await loadThemes();
  await loadTtsManifest();
  await loadAvatars();
  renderSettings();
  setSection(S.section);
  if (!S.authRequired || S.authToken) {
    loadProgress();
    loadGames();
  }
  try {
    const health = await api('api/health');
    if (!health.engine_present) {
      showToast(t('toast_stockfish_missing',
        'Stockfish was not found — set COACH_STOCKFISH.'), 8000);
    }
  } catch (error) { /* server still shows its own error */ }
  setInterval(tickClocks, 100);
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('sw.js').catch(() => { /* http on LAN */ });
  }
  window.addEventListener('hashchange', () => {
    if (!S.authRequired || S.authToken) {
      bootRoute();
    }
  });
}

document.addEventListener('DOMContentLoaded', init);
})();
