# AI handoff — chess-coach-ui

## What this is

A local, single-user chess coach in the chess.com idiom: the browser is a thin
client over a stdlib Python HTTP server that owns the game (board, clocks, bot
replies, review worker), Stockfish answers through one adapter, and every move
the player makes is graded into one of nine categories with an explainable
centipawn-loss number; after the game the full evaluation curve, accuracy,
worst moments, arrows and PGN are available, and the same engine can replay
games recorded by the companion bot. No account, no network, no framework on
either side — `chesscoach/static/app.js` is hand-written DOM code and the server imports
nothing outside the standard library plus `python-chess`.

Since 1.1.0 it is also a teaching app: `chesscoach/lessons.py` is a data-only
24-lesson course served through `/api/lessons`, a pre-rendered Czech coach voice
lives in `chesscoach/static/tts/`, and the bot can be pinned to a real ELO
(800–2100) or left in adaptive mode.

Since 1.2.0 the coach is a character: `chesscoach/static/avatars/` ships three
portraits, `#coachBubble` renders the manifest `text` of the clip that is
playing (the voice and the subtitle never diverge), `speech_mode` decides
whether the coach comments on every move, only on lessons and puzzles, or never,
lessons run as a wizard, and `chesscoach/puzzles.py` builds a puzzle deck from
the player's own blunders and from unsolved or wrongly answered lesson tasks
(`~/.chess_coach_games/puzzles.json`, served under `/api/puzzles*`).

Since 1.2.2 the voice layer is stricter and works offline: `motion.js` keeps
distinct brilliant/great/miss intents, never repeats a variant back-to-back,
ranks intents for preemption and computes SFX ducking; `app.js` suppresses the
Czech-only voice pack in the English UI, fixes the verdict bubble against
secondary asides and only warns `warn.hanging` on bad verdicts; and `sw.js`
caches `/tts/` clips in a separate runtime cache for the PWA.

Since 1.3.0 the deck and the lesson tasks are scheduled: `Puzzle` and
`LessonProgress` rows carry `reps`/`due`/`last` (plus `lapses` on a puzzle) on
the shared `INTERVALS_DAYS = (1, 3, 7, 21)` ladder, `GET /api/progress` feeds
the **Pokrok** panel, and `POST /api/puzzles/practice` turns any ply of a
stored game into a practice card from the review's worst-moment rows. The voice
pack ships 223 clips / 134 intents with five variants per verdict and the
`review.good`/`review.mixed`/`review.bad` summary spoken once per game.



## Invariants (break these and the app is wrong, not just ugly)

1. **The server owns the clock.** The browser only interpolates between
   polls; every state refresh re-syncs from `server_ms`. Stop the player's
   clock at the moment the move is *received*, settle before flag checks, and
   add the increment only for the side that just moved.
2. **Legal moves are computed and exposed only for the player's turn.** The
   client never generates moves. `/api/state` returns `legal: {}` while the
   engine thinks, when the game is over, or when it is not the player's turn.
   Never send an illegal UCI — normalise promotions in `rules.normalise_uci`.
3. **Animation uses `transform`, never `left/top`.** `chesscoach/static/motion.js` is the
   pure motion layer (tweens, arrow geometry, sound choice); the layout is a
   grid and pieces move by `translate(...)` so a frame never reflows. CSS
   contracts are pinned by `tests/test_motion.py`.
4. **Arrows are SVG.** The `<svg class="arrows">` layer draws review arrows in
   board coordinates; green = best, red = played, blue-grey = played with no
   recorded alternative. Do not replace it with absolutely positioned divs or
   canvas — it must scale with the board and stay crisp.
5. **i18n keys are not machine values.** Verdict ids (`best`, `blunder`, …),
   UCI/SAN, result codes (`1-0`, `1/2-1/2`), JSON keys and `lang` codes are
   never translated. Display text lives only in `i18n.py`; the UI receives the
   whole catalog through `/api/settings` (including the 126-key `ui` section)
   and per-move `label`/`text` fields. Static chrome is bound with `data-i18n`.
6. **No Selenium, Playwright, Puppeteer or any online driver.** Verification
   is pytest + `node --check` + `tests/e2e_api.py` (real HTTP, real
   Stockfish). The UI is not driven by a browser automation tool and must not
   become dependent on one.
7. **Nothing is synthesised at runtime; TTS files are cached, not generated.**
   The coach voice is a set of committed MP3s described by
   `chesscoach/static/tts/manifest.json`; `app.js` plays only paths listed
   there, and `tools/gen_tts.py` (the only build-time network user) is never
   imported by the package. `sw.js` precaches `./tts/manifest.json` and caches
   same-origin `/tts/` responses in the separate `coach-tts-v1` cache
   (cache-first with network fallback), so installed PWAs keep the voice
   offline; `/api/*` is never intercepted or cached.
8. **Speech text and bubble text are one string.** The bubble renders the
   `text` field of the very clip that plays, resolved from the manifest in
   `app.js` — never a second copy of the sentence in JS, and never a translation
   of the clip at render time. A test asserts the parity; if you edit a line,
   edit the manifest (via `tools/gen_tts.py`), not the UI.
9. **Puzzles are derived data, not authored content.** `chesscoach/puzzles.py`
   reads stored games and `LessonProgress` and writes only
   `~/.chess_coach_games/puzzles.json`; an id is
   `sha1(fen|played_uci)[:12]`, so a re-scan merges instead of duplicating, and
   a corrupt deck resets with one warning instead of taking the server down.
   SRS progress (`reps`, `due`, `last`, `lapses`) belongs to the stored card:
   `merge` and `read` must preserve it when an id already exists, and legacy
   rows without those fields load with defaults (`due=0` means due now).
10. **Lessons are data, not code.** `chesscoach/lessons.py` holds FEN plus
    accepted UCI moves; validation, replies and progress belong to
    `LessonGame`/`server.py`. A lesson move must be legal per python-chess — the
    test suite parses every solution and reply.
11. **The static gate is part of the definition of done.** `ruff check chesscoach
    tests tools` and `mypy chesscoach` must be clean; `pre-commit` runs ruff,
    ruff-format and `node --check` on the three browser scripts.
12. **Voice language must match the UI language.** 1.7.0 ships only the Czech
    clip pack. `MOTION.manifestMatchesLang(manifestLang, uiLang)` returns
    false when both are non-empty and differ; `app.js` then blocks the voice
    and bubble in `voiceReady()`/`speak()`, and a `lang` change in
    `applySettingsPayload` calls `stopSpeech()` and hides the bubble
    immediately. Never play the Czech pack in the English UI; do not invent an
    English pack without real generated clips and a matching manifest `lang`.
13. **Spaced repetition is server-owned and epoch-second.** `INTERVALS_DAYS =
    (1, 3, 7, 21)` lives in `chesscoach/storage.py` and is shared by puzzles
    and lesson tasks. `PuzzleDeck.record`/`attempt` and
    `LessonProgress.mark_task` take an injectable `now` (default
    `time.time()`); a correct answer advances `reps` (cap 4) and sets `due =
    now + interval * 86400`, a wrong answer resets `reps = 0`, records a lapse
    and sets `due = now`. `PuzzleDeck.next(now)` returns the earliest due card
    sorted by `(due, created, id)` (legacy `due=0` counts as due, future-due
    solved cards are skipped), and `due_tasks(now)` returns unsolved or due
    task keys. `GET /api/progress` is read-only; `POST /api/puzzles/practice`
    is origin-checked and token-gated like every mutation, reads stored games
    only and merges the card without overwriting existing progress.

## File map and ownership

| Path | Owns | Must not |
|---|---|---|
| `chesscoach/server.py` | HTTP transport, JSON envelope, game registry (max 40), settings, static files, token/origin checks, CLI flags, `/api/progress`, `/api/puzzles/practice`, `progress_payload()` | contain chess rules, grading text or clock maths |
| `chesscoach/game.py` | one `Game`/`ImportedGame`: board, clock, bot thread, takeback, review worker, snapshot/restore, state payload | do HTTP, print, or own translations |
| `chesscoach/rules.py` | legality, UCI normalisation, move flags, material, sacrifice detection | know about HTTP or text |
| `chesscoach/clock.py` | authoritative per-side time with injectable `now` | talk to the engine |
| `chesscoach/engine.py` | the single Stockfish process, `analyse`/`play`, `level_limits` and ELO presets (`UCI_Elo` at 1320+, Skill Level 0–4 below) | grade moves or format output |
| `chesscoach/lessons.py` | data-only course: 24 `Lesson` records (FEN, solutions, reply, i18n keys, teaches) and lookups | import the server, know about HTTP or progress |
| `chesscoach/puzzles.py` | `Puzzle`/`PuzzleDeck`: scan stored games and lesson progress, dedupe by `sha1(fen|played_uci)[:12]`, SRS fields/scheduling (`reps`, `due`, `last`, `lapses`, `is_due`, `next`, `stats`), single-ply `puzzle_from_ply`, atomic `puzzles.json` (cap 500) | speak, run the engine at import time, or write outside `COACH_DATA_DIR` |
| `chesscoach/static/tts/` | pre-rendered coach clips + `manifest.json` v2 (flat `{intent, file, text}` list, `lang`, voice, budget; 223 clips / 134 intents); 1.3.0 ships Czech only | be generated at runtime or shipped as another language without matching `lang` and clips |
| `chesscoach/static/avatars/` | three portraits + 96 px thumbnails, served via `/api/avatars` | be hard-coded in JS or replaced with a photo of a real person |
| `chesscoach/review.py` | classification, accuracy, whole-game analysis, eval curve, PGN headers, optional profile/model glue | do HTTP or hold game state |
| `chesscoach/i18n.py` | every user-facing string in cs/en + plurals; raises on a missing key | translate ids, SAN or JSON keys |
| `chesscoach/coach.py` | terminal client (`play`, `review`, `import`, `games`), `--lang` | duplicate grading logic |
| `chesscoach/importer.py` | read-only bot journals/stored games → record; writes only under `COACH_DATA_DIR/imports` | write into the bot's directories |
| `chesscoach/storage.py` | atomic JSON stores: finished games (`JsonStore`), resumable web games (`WebGameStore`, `web/<gid>.json`) and `LessonProgress` (`lessons.json`, `mark_task`/`task_state`/`due_tasks`); owns `INTERVALS_DAYS` | assume a schema beyond `save/get/list/delete` |
| `chesscoach/static/index.html`, `style.css` | markup, `data-i18n` bindings, PWA manifest, visual contract; `#markArrows` user mark layer and `.sq.mark::after` / `--mark-color` highlight overlay | compute positions |
| `chesscoach/static/app.js` | polling, rendering, input, review UI, language selector, hash resume, token dialog; right-click board marks (`clearUserMarks`, `toggleMarkSquare`, `setMarkArrow`, `drawUserMarks`, `startMarkDrag`, left-click clears all, `contextmenu` suppressed); voice runtime (priority preemption/queue, variant avoid via `lastClip`, manifest-lang guard, bubble text from clip `text`, SFX ducking via `sfxGain`, `speakReviewSummary` once per game); progress panel (`loadProgress`/`renderProgress`), due badges, `practiceFromReview`; language-change handler stops speech and hides the bubble | decide legality or clock truth |
| `chesscoach/static/motion.js` | pure animation/geometry/sound helpers (Node-testable): `MARK_COLORS`/`markTone` board-mark palette, verdict→intent map, `reviewIntent` (good/mixed/bad bands), `pickVariant` (no immediate repeat), `intentPriority`, `sfxGain`, `manifestMatchesLang`, speech cadence | touch the DOM beyond the passed elements |
| `chesscoach/static/annotations.js` | standalone right-click board annotations: COLORS config, square/arrow state, pointer handlers, live preview SVG layer; never touches game/engine state |
| `chesscoach/static/sw.js` | network-first app-shell cache with offline fallback plus `coach-tts-v1` cache-first runtime cache for `/tts/` (manifest + clips); version `coach-1.7.0`; never intercepts or caches `/api/*` | cache game data |
| `tests/` | pytest suite, motion suite, `e2e_api.py`, shared fake engine/clock | reach the network |
| `tools/gen_tts.py` | build-time TTS generator (`edge-tts` + ffmpeg), budget checks, atomic manifest | ship at runtime or import from the package |
| `docs/` | tutorial (cs/en), this handoff, LAN HTTPS options (`HTTPS.md`) | drift from the actual UI labels |

## Tests and what each gate proves

```bash
python3 -m pytest                    # 381 tests, stdlib + fake engine, no Stockfish needed
ruff check chesscoach tests tools    # E,F,W,I,UP,B,SIM at line length 100
mypy chesscoach                      # py311, ignore_missing_imports, no strict mode
pre-commit run --all-files           # ruff + ruff-format + node --check
lsp-diag --no-daemon <file.py>       # pyright diagnostics on every touched module
node --check chesscoach/static/app.js   # plus motion.js and sw.js
python3 tests/e2e_api.py             # real server + real Stockfish, both colours (~15 s)
```

- `pytest` covers storage round-trips, token/origin checks, move normalisation (including `d1d8q` onto a queen), legal
  destination exposure only on the player's turn, clock drain/increment/flag,
  takeback for both colours, classification/accuracy/PGN, import shapes and
  path guard, motion constants, catalog completeness, Czech plurals and the
  `lang=en` round trip. Since 1.1.0 it also covers the 24 lessons (every
  solution and reply legal, wrong move rejected), the ELO mapping and adaptive
  step, and the TTS manifest (files exist, non-empty, under budget, no
  hardcoded paths in `app.js`). Since 1.2.0 it adds the puzzle deck and the
  puzzle API (generated from a stored game, deduped by id, solved over HTTP), the
  manifest v2 budget (150–320 clips, ≤ 40 kB each, ≤ 2.5 MB total, every clip has
  `text`), the three avatar files and the frontend motion contracts for the
  bubble and cadence. Since 1.2.2 it also covers the voice correctness layer
  (distinct brilliant/great/miss intents, hanging-warning gating, variant
  non-repeat, intent priority and SFX ducking, `manifestMatchesLang`, the
  language guard and `stopSpeech` wiring in `app.js`) and the offline release
  (version `1.2.2`, `coach-tts-v1` `/tts/` cache-first branch, `./tts/manifest.json`
  precache, `/api/*` bypass). Since 1.3.0 `tests/test_srs.py` covers
  `INTERVALS_DAYS`, legacy `from_dict` defaults, `record`/`attempt` scheduling
  and the 4-rep cap, lapses, `next` due filtering/sorting, `stats`, merge
  preserving progress, `puzzle_from_ply` (stored best move and engine fallback),
  `LessonProgress.mark_task`/`due_tasks`, the new i18n keys in both catalogs
  and the `/api/progress` + `/api/puzzles/practice` HTTP paths (including 400
  and 403 cases); `tests/test_progress_ui.py` pins the progress button/panel,
  `loadProgress`/`renderProgress`, due badges, `practiceFromReview`,
  `.worst-practice`/`.progress-row` styles and the `coach-1.3.0` SW version;
  `tests/test_voice_release.py` pins the 1.7.1 release and TTS asset tests pin
  the 22.05 kHz / 24 kbps contract (90 % of clips at ≥ 24 kbps). Since 1.7.0
  `tests/test_board_marks.py` pins the standalone `annotations.js` wiring
  (`ChessAnnotations.mount`, single `COLORS` config, toggle/live preview/clear,
  `#markArrows` pointer-events:none layer, square-coordinate flip math,
  left-click/move clear, `contextmenu` suppression) and `tests/annotations.test.js`
  covers the pure state/geometry helpers; since 1.7.1
  `tests/annotations.dom.test.js` drives `mount()` against a minimal fake DOM
  (square/arrow toggles, dashed live preview, L/knight bent paths, flipped
  orientation mirroring, left-click clear, lost-pointerup cancel, contextmenu
  prevention) and is executed by `tests/test_board_marks.py`; `motion.js` no
  longer owns marks.
- `ruff` + `mypy` prove style, import order and the Python type surface; they are
  a CI job of their own, so a type error cannot ride along with a green test run.
- `lsp-diag` proves the Python type surface still matches (TypedDict catalogs,
  engine protocol, payload shapes). A new diagnostic in a touched file is
  blocking.
- `node --check` proves the single JS bundle parses; the motion suite inside
  pytest proves the numeric animation contract.
- `e2e_api.py` proves the whole loop over HTTP: clock drains, move accepted,
  bot replies, takeback, illegal move refused with a legal map, black game
  opens with a bot move, review reaches `ready`, PGN, resign.

## Three expensive bugs already fixed

1. **Orientation-rotated FEN map in black games.** The square→element map was
   built in visual order, so a flipped board looked up FEN squares in a
   mirrored map: pieces rendered on the wrong squares and drops resolved to
   the wrong target. *Lesson:* keep the position model in FEN coordinates and
   apply orientation only in `squareToGrid`/layout; orientation is a view
   transform, never a model transform.
2. **`x.index` vs `x.ply`.** One code path addressed moves by 0-based array
   index while the review, move list and takeback addressed them by 1-based
   ply, so jumps landed one move off (and got worse after a takeback).
   *Lesson:* exactly one identifier for a move in payloads — `ply`; array
   indices stay local to a loop.
3. **Review deadlock inside `start_review`.** The review was started while a
   lock was still held and the worker immediately tried to take the same lock:
   the request hung and the worker never ran. *Lesson:* mutate flags under the
   lock, release it, then start the thread; the worker takes `self.lock` only
   to attach result metadata. `start_review` in `game.py` shows the pattern.

## Open work and the seams left for it

- **Practice beyond the 1/3/7/21 ladder** — puzzles and lesson tasks are now
  scheduled and due-first; there is still no free-form drill builder, no
  per-verdict interval tuning and no deck export/import. The seams are
  `INTERVALS_DAYS`, `PuzzleDeck.stats` and `puzzle_from_ply`.
- **Native wrapper** — the PWA works, but a Capacitor/WebView build that points
  at a LAN server still needs packaging work (icon, splash, token storage).
- **HTTPS** — plain HTTP is fine on loopback and playable on LAN; service
  worker installation needs HTTPS. `docs/HTTPS.md` documents the LAN options
  (Caddy internal CA, mkcert, nginx + certbot with public DNS, tunnels); the
  proxy itself is still a manual setup step.
- **One engine lock** — a long review serialises with the next bot move. A
  second engine process per game is possible but costs RAM.
- **Visual QA** — still manual; no browser automation is allowed, so check the
  board, overlays and install prompt by hand on a phone before tagging.

## Do not

- Do not add an online driver (Selenium/Playwright/Puppeteer) or any headless
  browser dependency; e2e goes through `tests/e2e_api.py`.
- Do not call `edge-tts`, any TTS API or the network from runtime code paths —
  the voice is pre-rendered; only `tools/gen_tts.py` may generate clips.
- Do not write a coach sentence twice. The bubble reads the clip's `text` from
  the manifest; a literal in `app.js` would drift from the voice within one edit.
- Do not build an avatar path in JS or add one to `static/` without a row in
  `docs/avatars/LICENSE.md` and a licence in `/api/avatars`; unknown ids must
  keep falling back to `viktor`.
- Do not add runtime dependencies for linting or typing; ruff and mypy are dev
  extras and a separate CI job.
- Do not localize enum values, verdict ids, UCI/SAN, result strings or JSON
  keys — only display text, and only through `i18n.py`.
- Do not re-download, re-encode or replace `chesscoach/static/vendor/` assets;
  they are vendored deliberately (chess.com artwork, personal local use).
- Do not move clock authority or legal-move generation into the browser.
- Do not animate with `left`/`top` or `setTimeout` frame loops; use the
  transform tweens in `motion.js`.
- Do not silently fall back to another language when a key is missing — a
  `KeyError` is the intended failure.
- Do not add unauthenticated access beyond loopback. LAN mode is token-gated;
  keep it that way and keep the import allowlist closed.

## Snapshot format

`Game.to_record()` is the persistence contract: `id`, `kind=web`, player,
colours, mode, level, `elo`, base/inc, `start_fen`, depths, `moves` (list of dicts with
`uci`), `records` (string ply keys), clocks, flagged/resigned/over/result, eval,
engine error, language and the review block. `Game.from_record()` replays legal
`uci` values, restores clocks from "now" (downtime is not charged), restarts the
bot if it is its turn, and re-attaches the review report when present. Lesson
progress is a separate store (`lessons.json`, via `atomic_write_json`), not part
of the game record; a task row holds `solved`, `wrong`, `updated`, `reps`,
`due` and `last`. The puzzle deck is another (`puzzles.json`, same writer, one
`Puzzle` per id, holding `attempts`, `solved`, `reps`, `due`, `last` and
`lapses`). The coach settings (`voice`, `voice_volume`, `speech_mode`,
`avatar`, `bubble`, `puzzle_hint`) live in the server's `SETTINGS` dict and are
not part of a game record either. Keep `tests/test_production.py` green when
touching that shape.
