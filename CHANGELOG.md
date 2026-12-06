# Changelog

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
