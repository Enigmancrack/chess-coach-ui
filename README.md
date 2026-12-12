# chess-coach-ui

**English** · [Čeština](README.cs.md) · [Deutsch](README.de.md) · [Español](README.es.md)

Local chess board, live coach and post-game review in the style of chess.com,
backed by Stockfish. Everything runs on your machine: no account, no cloud and
no network request at runtime. Boards, pieces and sounds are vendored under
`chesscoach/static/vendor/` (chess.com artwork, personal local use only). The
same code also imports games recorded by the Python bot and reviews them from
the bot's own evaluations, without replaying them through an engine.

Version **1.1.1** — an interactive 24-lesson course for beginners, a Czech
coach voice, real ELO presets with adaptive play, keyboard and screen-reader
support, and a ruff/mypy gate in CI.

## Features

| Feature | What it does |
|---|---|
| Lessons | 24 interactive lessons from zero (board, every piece, check, mate in one, castling, en passant, promotion, stalemate, forks, pins, discovered attacks, openings, a king-and-pawn endgame, typical mistakes) plus a five-task exam; each has a board task, hint, explanation and progress saved to `~/.chess_coach_games/lessons.json` |
| Coach voice | 34 pre-rendered Czech clips (`cs-CZ-AntoninNeural`) for 17 intents, spoken after a move in the practice game and while a lesson is open, with a toggle and a volume slider; nothing is synthesised or downloaded at runtime |
| ELO presets | 800 / 1000 / 1200 / 1500 / 1800 / 2100 or off; `UCI_Elo` at 1320+, a Skill Level 0–4 fallback below that; adaptive mode nudges the rating after each game (win +60, draw +30, loss −40, clamp 800–2100) |
| Board and input | drag & drop and click–click, capture by clicking the enemy piece, selection switching, Q/R/B/N promotion picker, snap-back with shake on an illegal drop, click-again to deselect, drag ghost and origin ring, touch drag with a 120 ms long-press, `Esc` to cancel; illegal UCI is never sent |
| Keyboard and a11y | arrows move a board cursor, `Enter`/`Space` select and target so a whole game is playable without a mouse; `role="grid"` with a per-square `aria-label`, `aria-live` announcements, focus rings, skip link and `prefers-reduced-motion` |
| Board state | legal-move dots, capture rings, last move highlighted for both sides, red king in check, 200 ms move animation, no full repaint during a game |
| Themes | 9 boards, 8 piece sets, 2 sound themes (`default`, `beat`), sounds for move, capture, castle, check, promotion, start/end, ten seconds and illegal move |
| Modes | **Hrát** (free play), **Trénink** (lessons), **Practice** (bot game with the voice), plus `training`/`sharp`/`analysis` coach modes and read-only `import` |
| Clock | server-authoritative for both sides, increment, flag detection and result; the clock keeps running while Stockfish thinks |
| Live coach | instant badge (brilliant / great / best / good / book / inaccuracy / mistake / blunder / miss) and one sentence on what was better and by how many centipawns |
| Review | accuracy, category counts, average loss, worst moments with the best alternative, canvas eval graph, best/played arrows, keyboard navigation, PGN export |
| Resumable games | every web game is snapshotted atomically to `~/.chess_coach_games/web/<gid>.json`; reload, server restart or `#g=<gid>` resumes the same board and clocks |
| Game library | one list for live web games and imported bot games, with delete for web games |
| Bot game import | reads `~/.chess_bot_journals/*.jsonl` and `~/.chess_coach_games/*.json`; reuses stored evaluations instead of re-running Stockfish; mid-game journals are re-anchored on the recorded FEN |
| Mobile / PWA | responsive board and safe-area layout, web manifest, icons and a service worker that caches only the app shell; installable from a browser |
| LAN mode | `--host 0.0.0.0` automatically generates a bearer token (or set `COACH_TOKEN`); the UI asks for it once and stores it locally |
| Terminal coach | `chess-coach-cli play|review|import|games` |

## Install

Requires Python 3.11+ and a Stockfish binary (`stockfish` on `PATH`, or
`--stockfish /path/to/stockfish` / `COACH_STOCKFISH`).

### pipx (recommended for daily use)

```bash
pipx install git+https://github.com/Enigmancrack/chess-coach-ui.git
chess-bot coach                 # http://localhost:8770
chess-coach                     # same server, shorter name
```

### Clone + venv

```bash
git clone https://github.com/Enigmancrack/chess-coach-ui.git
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
{"ok": true, "version": "1.1.1", "stockfish": "stockfish", "engine_present": true, "auth_required": false}
```

### Phone on the same Wi-Fi

```bash
chess-coach --host 0.0.0.0 --port 8770
# prints: open http://192.168.x.x:8770  token: <generated>
```

The token is required for game data and every mutation. It never leaves the
machine except to the browser you pair. PWA installation and the service worker
need HTTPS or `localhost`; over plain LAN HTTP the board still works, it just
cannot be installed as an app. Use the same server from a native wrapper
(Capacitor/WebView) by pointing it at the LAN URL and passing the token.

### Android APK (self-contained, arm64)

The `android/` directory builds an installable APK that contains Python 3.12,
`python-chess`, this package and the Stockfish 19 arm64 binary. The app runs the
same server on `127.0.0.1:8770` and shows it in a WebView — no PC, no Termux and
no network at runtime.

- Download: GitHub **Releases** (`chess-coach-1.1.1-arm64.apk`), built by the
  `Android APK` workflow on every `v*` tag.
- Build locally: JDK 17/21, Android SDK 35 and Gradle 8.9, then
  `./android/build-apk.sh` → `dist/chess-coach-<version>-arm64.apk`.
- Requirements: Android 7.0+ (minSdk 24), `arm64-v8a`. Details and limitations
  are in [`android/README.md`](android/README.md).

## Checks

```bash
python3 -m pytest                    # 191 tests, fake engine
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

The 34 Czech clips in `chesscoach/static/tts/cs/` are build artefacts committed
to the repo: the app only reads `tts/manifest.json` and plays the listed files,
so there is no network access, no synthesis and no new runtime dependency.
Regenerate them on a build machine (needs `edge-tts`, `ffmpeg` and `ffprobe` on
`PATH`):

```bash
python3 -m pip install edge-tts
python3 tools/gen_tts.py             # fill in missing clips
python3 tools/gen_tts.py --force     # re-render everything
python3 tools/gen_tts.py --dry-run   # print the plan, write nothing
```

The generator enforces the budget from the spec (17 intents, ≤ 40 clips,
≤ 60 kB each, ≤ 1.5 MB total, mono 22.05 kHz MP3) and rewrites `manifest.json`
atomically. The voice is `cs-CZ-AntoninNeural`, the male Czech voice of that
family.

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

## Architecture

| Path | Role |
|---|---|
| `chesscoach/server.py` | stdlib HTTP server, JSON API, static files, token/origin checks, game lifecycle, import allowlist, SIGTERM shutdown |
| `chesscoach/game.py` | one game: board, clock, bot, takeback, review worker, snapshot/restore, imported-game view |
| `chesscoach/rules.py` | legality, UCI normalisation, move flags, material, sacrifice detection |
| `chesscoach/clock.py` | server clock with injectable time |
| `chesscoach/engine.py` | Stockfish adapter (`analyse`, `play`, levels 4–16, ELO presets via `UCI_Elo`/Skill Level, PATH lookup) |
| `chesscoach/lessons.py` | data-only 24-lesson course: FEN, accepted UCI solutions, forced reply, hint/explanation keys, concept tags |
| `chesscoach/static/tts/` | pre-rendered Czech coach clips + `manifest.json` (intent → file list, voice, budget) |
| `chesscoach/review.py` | classification, accuracy, whole-game analysis, PGN, player profile |
| `chesscoach/importer.py` | journal and saved-game parsing, mid-game anchoring, stored-eval reuse |
| `chesscoach/coach.py` | terminal client |
| `chesscoach/i18n.py` | Czech and English display strings, including the UI catalog |
| `chesscoach/storage.py` | atomic JSON store for finished games and resumable web games |
| `chesscoach/static/` | `index.html`, `style.css`, `app.js`, `motion.js`, `sw.js`, manifest, icons, vendored assets |

API: `GET /api/health|themes|settings|state|review|pgn|games|lessons|lessons/<id>`,
`POST /api/new|move|takeback|resign|review|import|settings|lesson|lesson/hint|delete`.
Errors are JSON with 400/401/403/404/409/413/415. `state` returns FEN, moves,
legal targets (only when the human is to move), clocks, result, eval, coach note
and review progress. `games` returns `web` (resumable) plus imported `games`.
`settings` carries `elo`, `elo_presets`, `elo_effective`, `adaptive`, `voice`
and `voice_volume`; `lessons` returns the course with per-lesson progress.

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
