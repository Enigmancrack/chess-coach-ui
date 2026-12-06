# Release 1.0.0 — production-ready local coach

First release intended to be installed and used by someone who did not write
it. The 0.1.0 tree ran from a clone; 1.0.0 is a package with persistence, a
mobile shell and a documented security model.

## Install

```bash
pipx install git+https://github.com/Enigmancrack/chess-coach-ui.git
chess-coach
```

or `pip install -e ".[dev]"` in a venv and run `python -m chesscoach.server`.
Both entry points are declared in `pyproject.toml`: `chess-coach` (server) and
`chess-coach-cli` (terminal coach).

## What changed

### Packaging
- Flat modules moved to the `chesscoach` package; relative imports throughout.
- `pyproject.toml` with setuptools, `chesscoach.__version__ = "1.0.0"`,
  Python 3.11+, GPL-3.0-or-later, `chess>=1.11,<2`, dev extra `pytest>=8`.
- Static assets ship inside the wheel (verified by the CI wheel job).
- `run.sh` starts the installed command when available, otherwise
  `python3 -m chesscoach.server`.

### Persistence
- `chesscoach/storage.py`: `atomic_write_json` (same-dir temp file, fsync,
  `os.replace`), `JsonStore` for finished games and `WebGameStore` for live
  games (`~/.chess_coach_games/web/<gid>.json`).
- `Game.to_record()` / `Game.from_record()` snapshot moves, records, clocks,
  eval, resignation, flag, review report and language; replaying legal UCI
  moves rebuilds the board. Restored clocks resume from "now", not from the
  downtime.
- `on_change` callback saves after every mutation (start, player move, bot
  move, takeback, resign, review ready/error).
- `GET /api/games` returns `web` + imported games; `POST /api/delete` removes a
  web snapshot and evicts it from memory.
- The UI resumes by `#g=<gid>`, from the library, or after a reload/restart.

### Security
- Loopback by default. A non-loopback bind requires a token: `--token`,
  `COACH_TOKEN`, or a generated one printed once at startup.
- `Authorization: Bearer`, `X-Coach-Token` or `?token=` (for the PGN link),
  compared with `secrets.compare_digest`.
- POST requires `Content-Type: application/json`, caps the body at 64 KiB and
  rejects a cross-origin `Origin` (the `Host` header must match).
- `GET /api/health` and `/api/settings` stay public; game data and mutations do
  not.
- Response headers: `X-Content-Type-Options`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, `Permissions-Policy`.
- Import paths remain restricted to the two allowed roots after `resolve()`.
- SIGTERM/SIGINT shut the server down and close Stockfish.

### Mobile / PWA
- `manifest.webmanifest`, `sw.js`, 192/512 px icons generated from the vendored
  board and knight; shell is cache-first, `/api/*` always network.
- Install button when the browser fires `beforeinstallprompt`.
- Safe-area padding, `100dvh` overlays, wrapping topbar and full-width actions
  below 560 px.
- LAN mode token dialog in the UI; the token is stored in `localStorage`.

### i18n
- 126 UI keys in `UiText`, both `cs` and `en` catalogs, shape-checked at import.
- Static chrome uses `data-i18n`, `data-i18n-title`, `data-i18n-placeholder`;
  the server sends the whole catalog via `/api/settings`.
- Dynamic strings in `app.js` go through `t()`; category ids are still never
  translated.

### Tests and CI
- 103 tests: existing 96 plus resumable-game, token/origin, library, atomic
  store, path traversal and PWA asset checks.
- CI matrix Python 3.11/3.13, byte-compile, `node --check` for all three
  scripts, a real-Stockfish E2E job, and a wheel build + clean-venv smoke test.

## Known limits

- One Stockfish process behind a lock; reviews serialise with bot moves.
- PWA install/service worker need HTTPS or `localhost`; plain LAN HTTP still
  plays.
- Browser-level visual QA on phones is manual (no browser in the build
  environment).
- The vendored chess.com assets are for personal local use and must be removed
  before redistributing a build (`NOTICE-assets.md`).
