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
7. **Nothing is synthesised or fetched at runtime.** The coach voice is a set of
   committed MP3s described by `chesscoach/static/tts/manifest.json`; `app.js`
   plays only paths listed there, and `tools/gen_tts.py` (the only build-time
   network user) is never imported by the package.
8. **Lessons are data, not code.** `chesscoach/lessons.py` holds FEN plus
   accepted UCI moves; validation, replies and progress belong to
   `LessonGame`/`server.py`. A lesson move must be legal per python-chess — the
   test suite parses every solution and reply.
9. **The static gate is part of the definition of done.** `ruff check chesscoach
   tests tools` and `mypy chesscoach` must be clean; `pre-commit` runs ruff,
   ruff-format and `node --check` on the three browser scripts.

## File map and ownership

| Path | Owns | Must not |
|---|---|---|
| `chesscoach/server.py` | HTTP transport, JSON envelope, game registry (max 40), settings, static files, token/origin checks, CLI flags | contain chess rules, grading text or clock maths |
| `chesscoach/game.py` | one `Game`/`ImportedGame`: board, clock, bot thread, takeback, review worker, snapshot/restore, state payload | do HTTP, print, or own translations |
| `chesscoach/rules.py` | legality, UCI normalisation, move flags, material, sacrifice detection | know about HTTP or text |
| `chesscoach/clock.py` | authoritative per-side time with injectable `now` | talk to the engine |
| `chesscoach/engine.py` | the single Stockfish process, `analyse`/`play`, `level_limits` and ELO presets (`UCI_Elo` at 1320+, Skill Level 0–4 below) | grade moves or format output |
| `chesscoach/lessons.py` | data-only course: 24 `Lesson` records (FEN, solutions, reply, i18n keys, teaches) and lookups | import the server, know about HTTP or progress |
| `chesscoach/static/tts/` | pre-rendered coach clips + `manifest.json` (intents, voice, budget) | be generated at runtime |
| `chesscoach/review.py` | classification, accuracy, whole-game analysis, eval curve, PGN headers, optional profile/model glue | do HTTP or hold game state |
| `chesscoach/i18n.py` | every user-facing string in cs/en + plurals; raises on a missing key | translate ids, SAN or JSON keys |
| `chesscoach/coach.py` | terminal client (`play`, `review`, `import`, `games`), `--lang` | duplicate grading logic |
| `chesscoach/importer.py` | read-only bot journals/stored games → record; writes only under `COACH_DATA_DIR/imports` | write into the bot's directories |
| `chesscoach/storage.py` | atomic JSON stores: finished games (`JsonStore`) and resumable web games (`WebGameStore`, `web/<gid>.json`) | assume a schema beyond `save/get/list/delete` |
| `chesscoach/static/index.html`, `style.css` | markup, `data-i18n` bindings, PWA manifest, visual contract | compute positions |
| `chesscoach/static/app.js` | polling, rendering, input, review UI, language selector, hash resume, token dialog | decide legality or clock truth |
| `chesscoach/static/motion.js` | pure animation/geometry/sound helpers (Node-testable) | touch the DOM beyond the passed elements |
| `chesscoach/static/sw.js` | app-shell cache; never caches `/api/*` | cache game data |
| `tests/` | pytest suite, motion suite, `e2e_api.py`, shared fake engine/clock | reach the network |
| `tools/gen_tts.py` | build-time TTS generator (`edge-tts` + ffmpeg), budget checks, atomic manifest | ship at runtime or import from the package |
| `docs/` | tutorial (cs/en), this handoff | drift from the actual UI labels |

## Tests and what each gate proves

```bash
python3 -m pytest                    # 191 tests, stdlib + fake engine, no Stockfish needed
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
  hardcoded paths in `app.js`).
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

- **Lessons beyond the exam** — the 24-lesson course is fixed data. Drills
  generated from the player's own blunders, or spaced repetition over completed
  lessons, would build on `LessonProgress` and the review categories but are not
  implemented.
- **Native wrapper** — the PWA works, but a Capacitor/WebView build that points
  at a LAN server still needs packaging work (icon, splash, token storage).
- **HTTPS** — plain HTTP is fine on loopback and playable on LAN; service
  worker installation needs HTTPS. A reverse proxy is the intended path.
- **One engine lock** — a long review serialises with the next bot move. A
  second engine process per game is possible but costs RAM.
- **Visual QA** — still manual; no browser automation is allowed, so check the
  board, overlays and install prompt by hand on a phone before tagging.

## Do not

- Do not add an online driver (Selenium/Playwright/Puppeteer) or any headless
  browser dependency; e2e goes through `tests/e2e_api.py`.
- Do not call `edge-tts`, any TTS API or the network from runtime code paths —
  the voice is pre-rendered; only `tools/gen_tts.py` may generate clips.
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
of the game record. Keep `tests/test_production.py` green when touching that
shape.
