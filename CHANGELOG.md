# Changelog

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
