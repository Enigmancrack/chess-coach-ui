# KNIGHTMARE

<img src="docs/knightmare-icon.png" alt="KNIGHTMARE icon" width="140" align="right">

**English** · [Čeština](README.cs.md) · [Deutsch](README.de.md) · [Español](README.es.md)

Local chess board, live coach and post-game review in the style of chess.com,
backed by Stockfish. Everything runs on your machine: no account, no cloud and
no network request at runtime. Boards, pieces and sounds are vendored under
`chesscoach/static/vendor/` (chess.com artwork, personal local use only). The
same code also imports games recorded by the Python bot and reviews them from
the bot's own evaluations, without replaying them through an engine.

Version **1.8.1** — a talking coach avatar (Viktor) with a comic bubble that
shows exactly what he says, a configurable speech cadence, a step-by-step
lesson wizard, a puzzle deck built from your own games and unsolved lessons,
spaced repetition on a 1/3/7/21-day ladder for puzzles and lesson tasks, a
progress dashboard and practice straight from a blunder in the review, plus
three selectable avatars, real ELO presets with adaptive play, and keyboard and
screen-reader support throughout. 1.8.1 adds chess.com-style right-click board
annotations in a standalone module: arrows (live preview while dragging) and
square highlights, red by default with Shift green, Ctrl blue and Alt yellow,
cleared by a left-click or a played move.

## Features

| Feature | What it does |
|---|---|
| Lessons | 24 interactive lessons from zero (board, every piece, check, mate in one, castling, en passant, promotion, stalemate, forks, pins, discovered attacks, openings, a king-and-pawn endgame, typical mistakes) plus a five-task exam; each has a board task, hint, explanation and progress saved to `~/.chess_coach_games/lessons.json` — and each runs as a wizard: a `1 / N` stepper with dots, “Proč?” theory, a spoken hint, a spoken explanation after the correct move and “Další” |
| Coach avatar | the portrait (`viktor` by default, or `scholar` / `coach`) sits next to a comic bubble that renders the exact text of the clip being played, straight from the TTS manifest, so the bubble never says anything the voice does not; it stays readable when audio is muted or blocked, hides 6 s after the clip and holds while hovered or focused |
| Speech cadence | `every_move` (default — a verdict on every player move in Hrát, Trénink, Moje puzzle and Practice), `teaching` (lessons and puzzles only) or `off`; one visible “Hlas trenéra” toggle, a volume slider and a 900 ms minimum gap in `every_move` |
| Coach voice | 223 pre-rendered Czech clips (`cs-CZ-AntoninNeural`) across 134 intents — nine verdicts with five spoken variants each, game events, per-lesson goal/hint/explanation, puzzle feedback, 24 beginner tips, praise and warnings; nothing is synthesised or downloaded at runtime. The pack is Czech-only: the English UI suppresses voice and bubble until a localised English clip pack ships |
| Puzzle deck | `chesscoach/puzzles.py` turns every blunder, mistake or miss in your stored games, plus every unsolved or wrongly answered lesson task, into a puzzle card; the solution is the stored engine best move or a bounded re-analysis, the deck lives in `~/.chess_coach_games/puzzles.json` (deduped by id, 500 newest) and the **Moje puzzle** section plays it on the normal board |
| Spaced repetition | every puzzle card and lesson task is scheduled on `INTERVALS_DAYS = (1, 3, 7, 21)`: a correct answer advances `reps` (cap 4) and sets `due = now + interval`, a wrong answer resets `reps`, counts a lapse and makes the item due immediately; `GET /api/puzzles/next` serves the earliest due card (legacy `due=0` cards count as due) and `GET /api/progress` reports due/learning counts |
| Progress dashboard | the **Pokrok / Progress** mode shows `GET /api/progress`: lessons completed / total tasks and due count, puzzles solved / total, due and learning counts, and puzzle source counts (`game` / `lesson`) |
| Practice from a blunder | each worst-moment row in the review has a **Procvičit / Practice** button: `POST /api/puzzles/practice` with `{gid, ply}` rebuilds a single-ply card from the stored game with `puzzle_from_ply(record, ply, engine=ENGINE)`, merges it without losing existing progress and opens it in **Moje puzzle** |
| ELO presets | 800 / 1000 / 1200 / 1500 / 1800 / 2100 or off; `UCI_Elo` at 1320+, a Skill Level 0–4 fallback below that; adaptive mode nudges the rating after each game (win +60, draw +30, loss −40, clamp 800–2100) |
| Board and input | drag & drop and click–click, capture by clicking the enemy piece, selection switching, Q/R/B/N promotion picker, snap-back with shake on an illegal drop, click-again to deselect, drag ghost and origin ring, touch drag with a 120 ms long-press, `Esc` to cancel; illegal UCI is never sent |
| Right-click marks | chess.com-style annotations in `annotations.js`: right-click and drag for arrows with a live preview (red default, Shift green, Ctrl blue, Alt yellow; any L-shaped drag gesture snaps to a rounded L arrow (knight moves also draw the classic knight L); same arrow toggles off; release on start square highlights instead), right-click a square for highlights (red default, Shift green, Ctrl blue, Alt yellow; toggle off with same color), left-click anywhere on the board clears all marks, annotations clear on a played move, browser context menu suppressed, flip/resize aware, marks stay visible alongside review arrows |
| Keyboard and a11y | arrows move a board cursor, `Enter`/`Space` select and target so a whole game is playable without a mouse; `role="grid"` with a per-square `aria-label`, `aria-live` announcements, focus rings, skip link and `prefers-reduced-motion` |
| Board state | legal-move dots, capture rings, last move highlighted for both sides, red king in check, 200 ms move animation, no full repaint during a game |
| Themes | 9 boards, 8 piece sets, 2 sound themes (`default`, `beat`), sounds for move, capture, castle, check, promotion, start/end, ten seconds and illegal move |
| Modes | **Hrát** (free play), **Trénink** (lessons), **Moje puzzle** (deck from your own games and unsolved lessons), **Practice** (bot game with the voice), **Pokrok** (progress dashboard), plus `training`/`sharp`/`analysis` coach modes and read-only `import` |
| Clock | server-authoritative for both sides, increment, flag detection and result; the clock keeps running while Stockfish thinks |
| Live coach | instant badge (brilliant / great / best / good / book / inaccuracy / mistake / blunder / miss) and one sentence on what was better and by how many centipawns |
| Review | accuracy, category counts, average loss, worst moments with the best alternative, canvas eval graph, best/played arrows, keyboard navigation, PGN export |
| Resumable games | every web game is snapshotted atomically to `~/.chess_coach_games/web/<gid>.json`; reload, server restart or `#g=<gid>` resumes the same board and clocks |
| Game library | one list for live web games and imported bot games, with delete for web games |
| Bot game import | reads `~/.chess_bot_journals/*.jsonl` and `~/.chess_coach_games/*.json`; reuses stored evaluations instead of re-running Stockfish; mid-game journals are re-anchored on the recorded FEN |
| Mobile / PWA | responsive board and safe-area layout, web manifest, icons and a service worker that caches the app shell plus the TTS voice clips (`tts/` manifest and MP3s) for offline play, never `/api/*`; installable from a browser |
| LAN mode | `--host 0.0.0.0` automatically generates a bearer token (or set `COACH_TOKEN`); the UI asks for it once and stores it locally |
| Terminal coach | `chess-coach-cli play|review|import|games` |

## Install

Requires Python 3.11+ and a Stockfish binary (`stockfish` on `PATH`, or
`--stockfish /path/to/stockfish` / `COACH_STOCKFISH`).

### pipx (recommended for daily use)

```bash
pipx install git+https://github.com/Enigmancrack/knightmare.git
chess-bot coach                 # http://localhost:8770
chess-coach                     # same server, shorter name
```

### Clone + venv

```bash
git clone https://github.com/Enigmancrack/knightmare.git
cd chess-coach-ui
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/chess-bot coach --port 8770
# or, without installing:
.venv/bin/python -m chesscoach.server --port 8770
# or: ./run.sh 8770
```

Open `http://127.0.0.1:8770`, check `GET /api/health`:

```json
{"ok": true, "version": "1.8.1", "stockfish": "stockfish", "engine_present": true, "auth_required": false}
```

### Phone on the same Wi-Fi

```bash
chess-coach --host 0.0.0.0 --port 8770
# prints: open http://192.168.x.x:8770  token: <generated>
```

The token is required for game data and every mutation. It never leaves the
machine except to the browser you pair. PWA installation and the service worker
need HTTPS or `localhost`; over plain LAN HTTP the board still works, it just
cannot be installed as an app. See [`docs/HTTPS.md`](docs/HTTPS.md) for LAN HTTPS
options (Caddy, mkcert, nginx + certbot, tunnels). Use the same server from a
native wrapper (Capacitor/WebView) by pointing it at the LAN URL and passing the
token.

### Android APK (self-contained, arm64)

The `android/` directory builds an installable APK that contains Python 3.12,
`python-chess`, this package and the Stockfish 19 arm64 binary. The app runs the
same server on `127.0.0.1:8770` and shows it in a WebView — no PC, no Termux and
no network at runtime.

- Download: GitHub **Releases** (`knightmare-1.8.1-arm64.apk`), built by the
  `Android APK` workflow on every `v*` tag.
- Build locally: JDK 17/21, Android SDK 35 and Gradle 8.9, then
  `./android/build-apk.sh` → `dist/knightmare-<version>-arm64.apk`.
- Requirements: Android 7.0+ (minSdk 24), `arm64-v8a`. Details and limitations
  are in [`android/README.md`](android/README.md).

## Checks

```bash
python3 -m pytest                    # 381 tests, fake engine
node --check chesscoach/static/app.js
node --check chesscoach/static/motion.js
node --check chesscoach/static/sw.js
python3 tests/e2e_api.py             # real Stockfish, ~15 s
ruff check chesscoach tests tools    # style + bugbears (E,F,W,I,UP,B,SIM)
mypy chesscoach                      # type surface, no strict mode
python3 -m build                     # wheel + sdist
```

`pre-commit install` (after `pip install -e ".[dev]"`) runs ruff, ruff-format
and `node --check` on the three browser scripts before every commit. The CI
runs the unit suite on Python 3.11 and 3.13, a ruff/mypy `lint` job on 3.13, a
real-Stockfish E2E job and a wheel-install smoke test that asserts the static
assets are inside the wheel.

## Coach voice assets

The 223 Czech clips in `chesscoach/static/tts/cs/` (2,206,468 B in total,
largest 22,561 B) are build artefacts committed to the repo: the app only reads
`tts/manifest.json` and plays the listed files, so there is no network access,
no synthesis and no new runtime dependency. The manifest is v2 — a flat list in
which every clip carries its own `text`, and that text is exactly what the comic
bubble renders. Regenerate them on a build machine (needs `edge-tts`, `ffmpeg`
and `ffprobe` on `PATH`):

```bash
python3 -m pip install edge-tts
python3 tools/gen_tts.py                  # fill in missing clips
python3 tools/gen_tts.py --force          # re-render everything
python3 tools/gen_tts.py --only move.     # one intent family
python3 tools/gen_tts.py --dry-run        # print the plan, write nothing
```

The generator enforces the budget (150–320 clips, ≤ 40 kB each, ≤ 2.5 MB in
total, mono 22.05 kHz / 24 kbps MP3 with 22.05 kHz / 16 kbps and 16 kHz / 16 kbps
fallbacks for rare long clips), takes the lesson narration from `lessons.py` and
`i18n.py` instead of hand-copied strings, and rewrites `manifest.json` atomically.
The voice is `cs-CZ-AntoninNeural`, the male Czech voice of that family. Only the
Czech pack ships in 1.3.0: when the UI language is `en`, `app.js` suppresses the
Czech voice and bubble rather than speaking Czech over an English interface, and
switching language stops any playing clip immediately. Do not ship an English
pack without generating and licensing the clips first.

## Coach avatars

Three portraits ship in `chesscoach/static/avatars/`, each as a 256×256 PNG plus
a 96×96 thumbnail. `GET /api/avatars` returns `id`, `file`, `thumb`, `label` and
`license`; the UI never builds a path of its own and settings store only the id.

| id | Label (cs / en) | Source | Licence |
|---|---|---|---|
| `viktor` | Viktor / Viktor | derived from the repository owner's own photos | owned by the repository owner, published here under GPL-3.0-or-later |
| `scholar` | Učitel / Scholar | [Owl Instructor](https://openclipart.org/detail/302477/owl-instructor) by oksmith | CC0 1.0 public domain |
| `coach` | Trenér / Coach | [White Knight](https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco) by DG-RA | CC0 1.0 public domain |

`viktor` is the default; the raw source photos are **not** committed, and an
unknown avatar id is rejected with `avatar_invalid` (`POST /api/settings`),
while the UI falls back to `viktor` for an id it cannot render. Full
provenance, the pinned source hashes and the rebuild command (`python3 tools/make_avatar.py`) are in
[`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `COACH_STOCKFISH` | path to the Stockfish binary | first `stockfish` on `PATH`, then known install paths |
| `COACH_DEPTH` | analysis depth while playing | `10` |
| `COACH_REVIEW_DEPTH` | analysis depth for reviews | `12` |
| `COACH_DATA_DIR` | game store root | `~/.chess_coach_games` |
| `COACH_JOURNAL_DIR` | bot journal directory | `~/.chess_bot_journals` |
| `COACH_MODEL_FILE` | opponent model, read-only | `~/.chess_opponent_model.json` |
| `COACH_LANG` | UI language (`cs`, `en`) | `cs` |
| `COACH_TOKEN` | bearer token for LAN mode | generated on non-loopback bind |
| `COACH_HTTP_LOG` | `1` enables the HTTP log | off |

CLI flags: `--host`, `--port`, `--stockfish`, `--lang`, `--token`, `--version`.

## Settings

The coach’s own state lives in `/api/settings`, is changed in the settings card
and is restored on reload — no environment variable is needed for any of it.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `voice` | bool | `true` | master toggle for the coach voice |
| `voice_volume` | float 0–1 | `0.8` | playback volume |
| `speech_mode` | `every_move` / `teaching` / `off` | `every_move` | when the coach speaks: every player move anywhere, lessons and puzzles only, or silent |
| `avatar` | avatar id (`viktor`, `scholar`, `coach`) | `viktor` | who is shown next to the bubble; an unknown id is rejected with `avatar_invalid` |
| `bubble` | bool | `true` | show the comic bubble (the text channel works even with the sound off) |
| `puzzle_hint` | bool | `true` | offer the hint button in the puzzle deck |

The daily volume of commentary is a single visible control: **Hlas trenéra**
switches between `off` and the last non-off mode, so the voice can be silenced
without losing the chosen cadence.

## Architecture

| Path | Role |
|---|---|
| `chesscoach/server.py` | stdlib HTTP server, JSON API, static files, token/origin checks, game lifecycle, import allowlist, SIGTERM shutdown |
| `chesscoach/game.py` | one game: board, clock, bot, takeback, review worker, snapshot/restore, imported-game view |
| `chesscoach/rules.py` | legality, UCI normalisation, move flags, material, sacrifice detection |
| `chesscoach/clock.py` | server clock with injectable time |
| `chesscoach/engine.py` | Stockfish adapter (`analyse`, `play`, levels 4–16, ELO presets via `UCI_Elo`/Skill Level, PATH lookup) |
| `chesscoach/lessons.py` | data-only 24-lesson course: FEN, accepted UCI solutions, forced reply, hint/explanation keys, concept tags |
| `chesscoach/puzzles.py` | `Puzzle` record and `PuzzleDeck`: scan stored games and lesson progress, dedupe by `sha1(fen + played_uci)[:12]`, SRS scheduling (`reps`, `due`, `last`, `lapses`, `INTERVALS_DAYS` 1/3/7/21 days), `next`/`stats`, single-ply `puzzle_from_ply`, persist to `~/.chess_coach_games/puzzles.json` |
| `chesscoach/static/tts/` | pre-rendered Czech coach clips + `manifest.json` v2 (one flat list of `{intent, file, text}`, voice, budget) |
| `chesscoach/static/avatars/` | the three coach portraits and their thumbnails (`docs/avatars/LICENSE.md` records provenance) |
| `chesscoach/review.py` | classification, accuracy, whole-game analysis, PGN, player profile |
| `chesscoach/importer.py` | journal and saved-game parsing, mid-game anchoring, stored-eval reuse |
| `chesscoach/coach.py` | terminal client |
| `chesscoach/i18n.py` | Czech and English display strings, including the UI catalog |
| `chesscoach/storage.py` | atomic JSON stores for finished games, resumable web games and `LessonProgress` (`lessons.json`, per-task SRS `mark_task`/`due_tasks`); defines `INTERVALS_DAYS` |
| `chesscoach/static/` | `index.html`, `style.css`, `app.js`, `motion.js`, `sw.js`, manifest, icons, vendored assets |

API: `GET /api/health|themes|avatars|settings|state|review|pgn|games|lessons|lessons/<id>|puzzles|puzzles/next|progress`,
`POST /api/new|move|takeback|resign|review|import|settings|lesson|lesson/hint|delete|puzzles/attempt|puzzles/scan|puzzles/practice`,
`DELETE /api/puzzles/<id>`.
Errors are JSON with 400/401/403/404/409/413/415. `state` returns FEN, moves,
legal targets (only when the human is to move), clocks, result, eval, coach note
and review progress. `games` returns `web` (resumable) plus imported `games`.
`settings` carries `elo`, `elo_presets`, `elo_effective`, `adaptive`, `voice`,
`voice_volume`, `speech_mode`, `avatar`, `avatar_ids`, `bubble` and
`puzzle_hint`; `lessons` returns the course with per-lesson progress; `puzzles`
returns the deck with `stats` (including `learning` and `by_verdict`),
`puzzles/next` the earliest due card or `{"puzzle": null}`, `puzzles/attempt`
answers `{correct, best_san, played_san, text, puzzle}` with the rescheduled
card, `puzzles/practice` takes `{gid, ply}` and returns a started practice card
(`puzzle_id`), and `progress` returns `{lessons: {total, completed, due},
puzzles: <stats>}`.

## Production notes

- **Storage is atomic.** Every snapshot uses a temp file, `fsync` and
  `os.replace`; a crash cannot leave a half-written game.
- **The browser is untrusted.** No `innerHTML`, no `eval`; all text goes through
  `textContent`. Imported PGN/JSON paths are resolved and restricted to the two
  allowed roots.
- **CSRF and DNS rebinding.** POST requires `Content-Type: application/json` and
  a same-origin `Origin` (or no `Origin` for CLI clients). Auth uses a constant-
  time comparison.
- **Single Stockfish process.** A review and a bot move serialise behind one
  lock; a long review delays the next bot reply.
- **Visual QA on phones is manual.** The layout is responsive and has safe-area
  rules, but the build environment has no browser, so final visual polish is
  UNVERIFIED.

## Licence

The original code is **GPL-3.0-or-later** (`LICENSE`). `python-chess` and
Stockfish are GPL-3.0-or-later too. The vendored chess.com artwork and sounds are
**not** licensed for redistribution; they are present for personal local use
only. See `NOTICE-assets.md` — remove `chesscoach/static/vendor/` before
redistributing a build.

The coach avatars are licensed separately and are safe to redistribute:
`viktor` is derived from photos the repository owner provided and holds the
rights to (published here under GPL-3.0-or-later), while `scholar` and `coach`
come from Openclipart under CC0 1.0. Details and source links are in
[`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).
