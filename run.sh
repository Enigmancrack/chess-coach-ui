#!/usr/bin/env bash
# Start the coach in THIS terminal. Ctrl+C stops it; nothing is left behind.
# Works from a clone (python3 -m) and under `pipx install .` (chess-coach).
set -euo pipefail
cd "$(dirname "$0")"
port="${1:-8770}"
if curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$port/"; then
  echo "port $port is already taken — stop that first (Ctrl+C in its terminal)"
  exit 1
fi
echo "coach on http://127.0.0.1:$port  (Ctrl+C to stop)"
if command -v chess-coach >/dev/null 2>&1; then
  exec chess-coach --port "$port"
fi
exec python3 -m chesscoach.server --port "$port"
