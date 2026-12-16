# Changelog

## 1.8.1 — 2026-12-16

PC release / lifecycle polish:

- **Friendly port-in-use error.** `chess-bot coach` no longer crashes with an
  `OSError: [Errno 98] Address already in use` traceback. If the port is held
  by an existing KNIGHTMARE instance, it probes `/api/health` and prints the
  running URL + version (`server.already_running`); otherwise it prints a
  localized `server.port_busy` hint with `--port`. Exit code 1, no traceback in
  both `cs` and `en`.
- **Clean Ctrl+C / SIGTERM shutdown.** The server catches `KeyboardInterrupt`
  during startup and serve loop, closes the HTTP server, and `StockfishEngine.close()`
  never raises or hangs: a failed `quit()` falls back to closing the engine
  transport, releases the `_engine` reference, and a busy request thread cannot
  block shutdown (1 s lock timeout). Background threads are daemonized, so the
  process exits immediately and the port is freed.
- New `tests/test_lifecycle.py` (port busy message, existing-coach detection,
  engine close fallback, real subprocess SIGINT exit 0 + port release).
- **Icon v2** designed with the NVIDIA Nemotron 3.5 Super VL 120B vision model:
  clean full knight silhouette (no cropped head/streaks), obsidian-metal duotone
  with neon crimson rim light and a subtle cyan accent, full-bleed dark
  crimson-glow background, no competing frame; adaptive foreground fits the
  66 % safe zone. Regenerated PWA icons, Android mipmaps, adaptive foreground
  and `docs/knightmare-icon.png`.
- Version bump 1.8.1.

## 1.8.0 — 2026-12-16

- **Rebrand: KNIGHTMARE.** App title, PWA manifest (`name`/`short_name`),
  Android launcher label, in-app brand logo, README and GitHub repository
  renamed to **knightmare** (the Python package/CLI install names stay
  `chesscoach`/`chess-coach-ui` for compatibility).
- **New app icon** generated from the CC BY-SA 2.5 black-knight photo
  “Chess piece - Black knight.JPG” by MichaelMaggs (Wikimedia Commons):
  cut-out duotone knight over a blood-moon disc with embers and a gold frame.
  Outputs: PWA `icon-192.png` / `icon-512.png`, `docs/knightmare-icon.png`,
  Android legacy mipmaps (mdpi→xxxhdpi), 512px fallback drawable and adaptive
  icon foreground (`mipmap-anydpi-v26/ic_launcher.xml` + background color).
  Attribution and CC BY-SA 2.5 notice in `NOTICE-assets.md`; favicon/brand
  logo in the web UI now use the new icon.
- Android `versionName 1.8.0`, `versionCode 6`; APK output renamed to
  `dist/knightmare-1.8.0-arm64.apk`; CI workflow artifact updated.
- Version bump 1.8.0 (`chesscoach.__version__`, SW `coach-1.8.0`), docs and
  test pins updated.

## 1.7.1 — 2026-12-15

- **Annotation drag can no longer get stuck.** Pointer capture plus a
  `buttons === 0` check, a `blur` cancel and drag cancellation inside `clear()`
  drop the ghost dashed preview when `pointerup` is lost (release outside the
  window or OS gesture); invalid stored arrow corners fall back to straight or
  knight geometry instead of rendering nothing.
- **Annotations clear on every position change.** `applyState` clears whenever
  the game or FEN changes (moves, takeback, lesson/puzzle task swaps, another
  tab), and `sendMove`/`optimisticMove` clear immediately on the player's own
  move (lessons included) instead of waiting for the server round-trip.
- **Service-worker cache bumped to `coach-1.7.1`** so the fixed shell replaces
  the stale 1.7.0 cache on the next activate.
- **Fake-DOM integration tests** (`tests/annotations.dom.test.js`, run from
  `pytest` via `tests/test_board_marks.py`) drive `mount()` with 64 fake squares
  and cover square/arrow toggles, dashed live preview, L and knight bent paths,
  flipped orientation mirroring, left-click clear, `contextmenu` suppression
  and lost-pointerup cancellation, without any browser. Version bump to 1.7.1.

## 1.7.0 — 2026-12-15

- **Any freehand L gesture snaps to an L arrow**, not only knight moves.
  Right-drag arrow drawing now records the pointer path in canonical board
  coordinates; `detectElbow` finds the elbow of any 90°-ish bend (long or short
  legs, any rotation, threshold `minLeg=0.25`, `minDetour=0.35` grid units) and
  `bentArrowPath` renders a rounded L through that corner for arbitrary
  start/end squares. Straight drags stay straight; knight destinations without
  an L gesture keep the classic knight L. Live preview shows the snapped L
  while dragging over any elbow gesture.
- Stored arrows keep an optional canonical `corner`; it mirrors on a flipped
  board via `canonicalPoint` and scales with the viewBox like all other
  annotations. Toggling the same from→to arrow still removes it.
- Pure node tests extended for explicit-corner bent paths, elbow detection in
  both L rotations, straight/reject paths, and canonical point mirroring
  (`annotations.test.js` 14/14). Version bump to 1.7.0.

## 1.6.0 — 2026-12-15

- **Knight arrows are L-shaped.** Right-click drags that land on any of the
  eight knight squares from the origin render a rounded-elbow L arrow (long leg
  first, then the short leg into the target) instead of a straight diagonal.
  Orientation mirrors correctly on a flipped board; other arrows stay straight.
- **Live preview snaps to the knight L** while the pointer is over a valid
  knight destination square; the preview remains dashed and updates on every
  pointer move.
- Pure helpers `isKnightMove` / `bentArrowPath` exported from `annotations.js`;
  node tests cover all eight directions and flipped orientation (11/11).
  Version bump to 1.6.0.

## 1.5.0 — 2026-12-15

- **Board annotations extracted into a standalone module** (`static/annotations.js`,
  cached by the service worker and loaded before `app.js`). Game state in
  `S` no longer carries any annotation fields; `app.js` only mounts the
  controller and clears it when a move is played. State is a pair of Maps
  keyed by square names (`annotations.js` own `createState()`), independent of
  move logic and the engine.
- **Colors:** one frozen `COLORS` config object with arrow stroke + square fill
  for red / green / blue / yellow. Modifiers: no modifier **red**, Shift
  **green**, Ctrl **blue**, Alt **yellow** (both squares and arrows).
- **Squares:** right-click toggles a semi-transparent highlight (same color
  again removes it; another color replaces it).
- **Arrows:** right-click drag draws center-to-center arrow with arrowhead and
  a **live dashed preview** while dragging (coordinates normalised on an 8x8
  viewBox, never pixels); repeating the same from→to arrow toggles it off;
  releasing on the start square creates a square highlight instead.
- **Clearing:** left-click anywhere on the board clears all annotations; a
  played move also clears them; `resetGameView` clears on new game.
- **Rendering:** flip-aware `squareCentre`/`squareAtPoint` (orientation passed
  by callback), viewBox scaling for resize, own SVG layer with
  `pointer-events: none`, `contextmenu` preventDefault on the board; piece
  dragging/moving unaffected.
- New pure node tests `tests/annotations.test.js` (9) and rewritten static
  wiring tests `tests/test_board_marks.py`; `motion.js` no longer owns mark
  colors/helpers. Version bump to 1.5.0.

## 1.4.1 — 2026-12-15

- **Service-worker shell is network-first.** The app shell (`index.html`,
  `app.js`, `motion.js`, `style.css`, manifest, icons) is fetched from the
  network first and only falls back to the `coach-1.4.1` cache offline, so a
  new release appears on the first reload instead of being masked by the
  previous cache-first copy. TTS clips keep their own cache-first `coach-tts-v1`
  cache and `/api/*` still bypasses the worker.
- Version bump to 1.4.1 (`chesscoach.__version__`, `sw.js` `VERSION`), new
  regression test for the network-first shell order.

## 1.4.0 — 2026-12-15

Chess.com-style right-click board marks.

- **Right-click arrows.** Right-click and drag on the board to draw an arrow
  from the pressed square to the release square; the tip lands on the release
  square. Default is yellow, Ctrl+right is red, Alt+right is blue and
  Shift+right is green. Both directions can coexist and marks stack.
- **Right-click square highlights.** Right-click a single square (no drag) to
  toggle a translucent highlight: red by default, Ctrl+right yellow, Alt+right
  blue, Shift+right green. The mark tints the square while legal-move dots and
  check rings stay visible; clicking the same tone again removes it.
- **Left-click clears all marks.** A primary-button click anywhere on the board
  clears every user arrow and square highlight (chess.com behaviour). The
  browser context menu is suppressed over the board; right-click never selects
  or premoves a piece.
- **Separate SVG layer.** `#markArrows` (`.user-arrows`, z-index 5) draws user
  arrows above the untouched `#arrows` review layer, so marks remain visible
  during review navigation and never interfere with best/played arrows.
- **Pure palette helper.** `MOTION.MARK_COLORS` (yellow/red/blue/green arrow
  and square colours) and `MOTION.markTone(kind, mods)` encode the chess.com
  defaults and modifier priority (Ctrl, then Alt, then Shift). No `innerHTML`;
  marks use DOM/SVG nodes and transform-only animation.
- **Tests and version.** New `tests/test_board_marks.py` static wiring checks
  and `tests/motion.test.js` colour/tone assertions; version `1.4.0`,
  service-worker cache `coach-1.4.0`; 379 pytest tests.

## 1.3.0 — 2026-12-15

Voice polish (P2) plus spaced repetition, a progress dashboard and
practice-from-blunder (P3).

- **Five spoken variants for every verdict.** `tools/gen_tts.py` now renders
  five lines for each of the nine verdict intents (`move.brilliant` through
  `move.blunder`, 45 clips); `MOTION.pickVariant` chooses one and avoids
  repeating the same clip twice in a row for the same intent.
- **Spoken end-of-game summary, once per game.** `review.good` (accuracy
  ≥ 85 %), `review.mixed` (≥ 65 %) and `review.bad` (below), two variants each,
  are spoken by `MOTION.reviewIntent` / `speakReviewSummary()` the first time
  the review opens for a game id; re-renders, language changes and re-opening
  the panel do not repeat it.
- **Voice pack regenerated at 22.05 kHz / 24 kbps.** The manifest ships 223
  Czech clips across 134 intents; the generator tries the 22.05 kHz / 24 kbps
  tier first and falls back to 22.05 kHz / 16 kbps and then 16 kHz / 16 kbps
  for rare long clips. Total 2,206,468 B, largest clip 22,561 B.
- **Spaced repetition for puzzles and lesson tasks.** `INTERVALS_DAYS =
  (1, 3, 7, 21)` (epoch-second timestamps) lives in `chesscoach/storage.py` and
  is shared by both stores. `Puzzle` gains backward-compatible `reps`, `due`,
  `last` and `lapses` fields (`from_dict`/`to_dict` default them); a correct
  answer raises `reps` (capped at 4) and schedules `due = now + interval * 86400`,
  a wrong answer sets `solved=False`, resets `reps=0`, increments `lapses` and
  makes the card due immediately. `PuzzleDeck.next(now)` returns the earliest
  due card sorted by `(due, created, id)`, counts legacy `due=0` cards as due
  and never returns future-due solved cards; `stats(now)` keeps `total`,
  `solved`, `due`, `by_source` and adds `learning` and `by_verdict`; `merge` and
  reads preserve SRS progress when an id already exists.
  `LessonProgress.mark_task(lesson_id, index, correct, now)` stores `reps`,
  `due` and `last` next to `solved`/`wrong`/`updated` with the same ladder, and
  `due_tasks(now)` lists task keys that are unsolved or reached their due time.
  New `puzzle_from_ply(record, ply, ...)` builds a single-ply practice card from
  a stored game.
- **Progress dashboard.** New `GET /api/progress` returns
  `{lessons: {total, completed, due}, puzzles: <stats>}` (lesson total is the
  sum of tasks across the course; `due` is `len(due_tasks())`). The UI gains a
  **Pokrok / Progress** mode (`#progressPanel`) showing lesson completion and
  due count, puzzle solved/total, due and learning counts, and source counts
  (`game` / `lesson`).
- **Practice from a blunder.** `POST /api/puzzles/practice` (origin-checked,
  token-gated) takes `{gid, ply}`, loads the stored web or imported record,
  rebuilds that ply with `puzzle_from_ply(record, ply, engine=ENGINE)`, merges
  the card without losing existing progress and opens it; unknown game is 404
  and a missing or unusable ply is 400 (`errors.practice_unavailable`). Every
  worst-moment row in the review gets a **Procvičit / Practice** button that
  calls this endpoint.
- **Due-first puzzles and badges.** `GET /api/puzzles/next` uses
  `PuzzleDeck.next(now)`; with nothing due it returns `{"puzzle": null}` and the
  UI shows `puzzle_none_due`. Puzzle list rows and detail meta carry due badges
  (`due_now` / `due_later`), and `POST /api/puzzles/attempt` returns the
  rescheduled card with `due` and `reps`.
- **New i18n keys in both catalogs:** `progress`, `progress_lessons`,
  `progress_puzzles`, `progress_due`, `progress_completed`, `progress_total`,
  `progress_learning`, `due_now`, `due_later`, `practice_blunder`,
  `puzzle_none_due` and `errors.practice_unavailable`.
- **Version bump to 1.3.0.** `chesscoach.__version__` and the service-worker
  cache key (`coach-1.3.0`); tests 340 → 373, adding `tests/test_srs.py`,
  `tests/test_progress_ui.py` and the adapted `tests/test_voice_release.py` /
  TTS asset contracts.

## 1.2.2 — 2026-12-15

- **Distinct verdict clips actually spoken.** `brilliant`, `great` and `miss`
  now map to their own manifest intents (`move.brilliant`, `move.great`,
  `move.miss`) instead of collapsing into `best` / `best` / `mistake`;
  `TTS_INTENTS` grows from 17 to 20, so the six previously dead clips play.
- **No more "visí ti figura" after a brilliant sacrifice.** `warn.hanging`
  fires only for bad verdicts (inaccuracy, mistake, miss, blunder) or when no
  verdict is supplied, never after brilliant/great/best/good/book.
- **No immediate variant repeat.** `MOTION.pickVariant` avoids replaying the
  same clip twice in a row when an intent has multiple variants.
- **Speech priority queue and bubble fix.** Important intents (check, mate,
  game, lesson, puzzle events) preempt lower-priority speech; generic asides
  are dropped while a priority-2 clip speaks and throttled to every third
  player move; a queued aside only replaces an empty or lower-priority pending
  item; the verdict bubble is no longer overwritten by a secondary aside.
- **SFX ducking under speech.** Board sounds play at gain 0.25 while a voice
  clip is speaking (0.7 otherwise) instead of a fixed 0.7.
- **Language guard for the Czech-only voice.** In the English UI the Czech
  voice pack is suppressed (no audio, no bubble) until a localised English
  clip pack exists; switching `lang` stops any playing clip and hides the
  bubble immediately.
- **Offline PWA voice clips.** The service worker precaches
  `./tts/manifest.json` and caches `/tts/` responses (manifest and MP3s) in a
  separate `coach-tts-v1` cache with cache-first lookup, while `/api/*` is
  still never intercepted or cached; cache version is `coach-1.2.2`.
- **Version bump to 1.2.2.**

## 1.2.1 — 2026-12-13

- **Fix: the coach-voice selector could silently pick the wrong mode.**
  `MOTION.speechMode()` fell back to `teaching` for a missing or unknown
  `speech_mode`, while the server normalises the same input to `every_move`.
  The settings panel then highlighted "Lekce a puzzle" and the coach stayed
  silent in the play section. The client fallback now matches the server.
- Tests pinning the old fallback were updated (`speechGap('junk') === 900`,
  bogus-mode flag `1`).

## 1.2.0 — 2026-12-13

Teaching release (“Učitel”): the coach becomes a talking avatar with a comic
bubble that shows exactly what is spoken, the speech cadence is configurable,
lessons run as a step-by-step wizard, and puzzles are generated from the
player's own games and broken lessons.

- **Talking avatar and comic bubble** — the header carries a coach portrait
  (`#coachAvatar`, decorative, `aria-hidden`) and `#coachBubble`, a
  `role="status" aria-live="polite"` bubble. Both the spoken clip and the bubble
  text come from one source, `chesscoach/static/tts/manifest.json`: `app.js`
  maps the intent to a clip and renders that clip's `text`, so the bubble says
  precisely what the voice says. The bubble is the primary channel — it appears
  even when audio is muted or `play()` is blocked, queues while a clip plays,
  auto-hides 6 s after the clip ends, stays visible while hovered or focused,
  and skips the bob/talk animation under `prefers-reduced-motion`.
- **Configurable speech cadence** — `speech_mode` (`every_move`, `teaching`,
  `off`) joins the existing `voice` master toggle and `voice_volume` slider.
  `every_move` is the default in every section (Hrát, Trénink, Moje puzzle,
  Practice) and comments on every player move; `teaching` keeps the voice for
  lessons and puzzles only; `off` is silent. The single visible “Hlas trenéra”
  control switches between `off` and the previous non-off mode. Queueing rules
  are unchanged (newest wins, never cut mid-word) and the minimum gap drops to
  900 ms in `every_move`.
- **Coach voice v2** — the manifest is now a flat list where every clip carries
  its own `text` (v2: `{version, voice, lang, generated, clips:[{intent, file,
  text}]}`); the UI still accepts the v1 intent→files shape. 199 clips across
  131 intents: nine verdicts, eleven game events, per-lesson goal/hint/explain,
  puzzles, 24 beginner tips with variants, praise and warnings. Total
  1,345,040 B, largest clip 15,128 B — inside the 2.5 MB / 40 kB budget at mono
  16 kHz.
- **Step-by-step lesson wizard** — a stepper (`1 / N` plus progress dots),
  “Proč?” for the theory card, “Nápověda” for the hint (also spoken), an
  automatic spoken explanation after the correct move and “Další” to advance.
  The board keeps its keyboard cursor, so all 24 lessons stay playable without
  a mouse.
- **Puzzle deck from your own games** — `chesscoach/puzzles.py` scans stored web
  games and imports for moves graded `blunder`, `mistake` or `miss` (solution
  from the stored engine best move, otherwise a bounded re-analysis with
  `COACH_REVIEW_DEPTH`) and also turns every unsolved or wrongly answered
  lesson task into a card. A puzzle id is `sha1(fen|played_uci)[:12]`; the deck
  is persisted to `~/.chess_coach_games/puzzles.json` through the atomic writer,
  deduped by id, capped at 500 newest, and a corrupt file resets with one
  warning instead of crashing. New API: `GET /api/puzzles`,
  `GET /api/puzzles/next`, `POST /api/puzzles/attempt`, `POST /api/puzzles/scan`
  and `DELETE /api/puzzles/<id>`, all behind the existing token and same-origin
  rules. The new **Moje puzzle** section reuses the board and move pipeline via
  `PuzzleGame` (`mode="puzzle"`), shows “Tvůj tah vs. nejlepší” after an
  attempt, offers `Ukázat řešení`, `Další` and delete, and its empty state
  explains where puzzles come from and offers “Prohledat moje partie”.
- **Avatar set** — three coach portraits ship in
  `chesscoach/static/avatars/` (`viktor`, `scholar`, `coach`), each a 256×256
  PNG plus a 96×96 thumbnail; `GET /api/avatars` returns `id`, `file`, `thumb`,
  `label` and `license`, and settings store only the id. `viktor` is the default;
  an unknown id is rejected with `avatar_invalid` and the UI falls back to
  `viktor` for anything it cannot render. Provenance and licences (owner photos for
  `viktor`, CC0 clipart for the other two) are in `docs/avatars/LICENSE.md` and
  are summarised in the READMEs.
- **Settings** — `voice`, `voice_volume`, `speech_mode`, `avatar`, `bubble` and
  `puzzle_hint` round-trip through `POST /api/settings` and are restored on
  reload; an unknown speech mode or avatar id is rejected with the usual JSON
  error.
- **`chess-bot coach`** — one entry point for the local coach
  (`chesscoach/cli.py`, `chess-bot = chesscoach.cli:main`). It forwards every
  server flag (`--port`, `--host`, `--lang`, `--stockfish`, `--token`), and
  `chess-bot --port 9000` works without the subcommand. The startup banner now
  also prints `Otevři v prohlížeči: http://localhost:<port>` so the URL to open
  is visible without reading the log line.
- Tests 205 → 340; the suite adds the puzzle deck and puzzle API, the TTS
  manifest v2 budget, the avatar files and the frontend motion contracts, and
  `tests/e2e_api.py` still drives the whole HTTP loop against real Stockfish.
  The APK is versionCode 4 / versionName 1.2.0
  (`chess-coach-1.2.0-arm64.apk`) and the service-worker cache key is
  `coach-1.2.0`.

## 1.1.1 — 2026-12-12

Stability fix for the snapshot writer.

- **Race in game persistence** — `Game._notify()` handed the snapshot to the
  owner outside any lock while `to_record()` already took the game lock, so two
  threads (a move, the clock, the bot) could capture the position in one order
  and write the files in the other. An older snapshot could therefore land on
  top of a newer one, and after a restart a finished game came back as an
  unfinished one — which also stopped the adaptive ELO from settling. Capture
  and write now happen under one per-game lock (`chesscoach/game.py`).
- Reproduction: `tests/test_elo.py::test_a_restored_finished_game_is_not_settled_again`
  failed in 5 of 20 full-module runs on Python 3.11 and in CI; 15 consecutive
  runs are green after the fix.
- No behaviour change otherwise: 205 tests pass on Python 3.11 and 3.14.

## 1.1.0 — 2026-12-12

Learning release: an interactive 24-lesson course, a Czech coach voice,
real ELO presets with adaptive play, better move mechanics and a full
accessibility pass — plus static analysis in CI.

- **Lessons** — `chesscoach/lessons.py` holds 24 beginner lessons (board and
  coordinates, every piece, check and escaping it, captures and piece values,
  mate in one, castling, en passant, promotion, stalemate, queen/knight forks,
  pins, discovered attacks, opening basics, double attack on mate, king and
  pawn endgame, discovered check, typical beginner mistakes, and a five-task
  exam). Each lesson has a legal FEN, verified UCI solutions, a forced reply, a
  hint and an explanation. New API: `GET /api/lessons`,
  `GET /api/lessons/<id>`, `POST /api/lesson`, `POST /api/lesson/hint`;
  `POST /api/move` adds a `lesson` block and rejects a wrong move without
  advancing the board. Progress is persisted to
  `~/.chess_coach_games/lessons.json` and survives a corrupt file.
- **Coach voice (Czech TTS)** — 17 intents (`game.start`, `move.best` …
  `checkmate.win`, `lesson.correct`, `elo.up`) pre-rendered as 34 MP3 clips
  (`cs-CZ-AntoninNeural`) under `chesscoach/static/tts/`, described by
  `manifest.json`. Nothing is synthesised at runtime and nothing is fetched
  from the network. The voice speaks in the practice game and with a lesson
  open, with a toggle and a
  volume slider in settings; clips are throttled and never overlap.
- **ELO presets and adaptive mode** — chips for 800/1000/1200/1500/1800/2100
  (plus “off”) drive Stockfish through `UCI_LimitStrength`/`UCI_Elo` at 1320+,
  and through `Skill Level` (0–4, depth cap 4) below that. Adaptive play moves
  the rating after each finished game (win +60, draw +30, loss −40, clamped to
  800–2100); it is off by default and never overrides a manual preset.
- **Move mechanics** — snap-back with shake on an illegal drop or a drop
  outside the board, click the same square to deselect, drag ghost and origin
  ring, pointer-event touch drag with a 120 ms long-press, `Esc` to cancel a
  selection or premove, and a full keyboard game (arrows move the cursor,
  `Enter`/`Space` select and target).
- **Accessibility** — `role="grid"` board with a per-square `aria-label`,
  `aria-live="polite"` announcements for moves, verdicts and lesson feedback,
  `focus-visible` rings, a skip link to the board, `data-i18n-aria-label` on
  icon buttons and `prefers-reduced-motion` honoured by both CSS and
  `motion.js`.
- **UI** — header mode switch **Hrát / Trénink / Practice**, lesson list grouped
  by category with ✓/○ progress, theory card, hint button and “Další lekce”;
  settings card for ELO, adaptive, voice and volume, all persisted through
  `/api/settings`.
- **Quality gate** — `[tool.ruff]` (line length 100, py311, `E,F,W,I,UP,B,SIM`)
  and `[tool.mypy]` in `pyproject.toml`, dev extras `ruff>=0.6`/`mypy>=1.11`,
  `.pre-commit-config.yaml` with ruff, ruff-format and `node --check`,
  `.editorconfig`, and a `lint` CI job on Python 3.13.
- **Assets** — `tools/gen_tts.py` regenerates the voice (`--force`,
  `--dry-run`); it is the only build-time network user and never ships at
  runtime.
- Tests 103 → 191; the unit suite covers lesson legality, the ELO mapping and
  the TTS manifest, and `tests/e2e_api.py` still runs the full HTTP loop
  against real Stockfish.

## 1.0.0 — 2026-12-06

Production release: installable package, resumable games, PWA/mobile shell,
LAN token and a CI gate that builds and installs the wheel.

- Package `chesscoach` + `pyproject.toml`; entry points `chess-coach` and
  `chess-coach-cli`; version 1.0.0; static assets inside the wheel.
- Atomic JSON storage; web games survive reload, restart and `#g=<gid>`;
  library lists web + imported games; delete for web games.
- Loopback by default; generated or supplied bearer token for LAN; Origin
  check, 64 KiB body cap, security headers, SIGTERM shutdown.
- PWA manifest, service worker, icons, install button, safe-area/mobile CSS.
- Full Czech/English UI catalog (126 keys) served from `/api/settings`.
- Tests 96 → 103; CI matrix 3.11/3.13 + real-Stockfish E2E + wheel smoke test.

## 0.1.0

Initial local board, coach, review, bot-game import and terminal coach.
