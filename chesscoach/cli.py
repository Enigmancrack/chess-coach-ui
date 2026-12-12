"""`chess-bot` – one command that starts the local coach.

`chess-bot coach` is sugar for `python3 -m chesscoach`; every flag of the
server (`--port`, `--host`, `--lang`, `--stockfish`, `--token`) is forwarded
untouched, and the startup banner prints the localhost URL to open.
"""

from __future__ import annotations

import sys

from . import __version__
from .server import main as serve

USAGE = (
    "chess-bot coach [--port 8770] [--host 127.0.0.1] [--lang cs|en] "
    "[--stockfish PATH]\n"
    "  starts the local coach and prints the URL to open in your browser"
)

_COMMANDS = {"coach"}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        print(USAGE)
        return 2

    command = args[0]
    if command in {"-h", "--help", "help"}:
        print(USAGE)
        return 0
    if command in {"-V", "--version", "version"}:
        print(f"chess-bot {__version__}")
        return 0
    # `chess-bot --port 9000` behaves like `chess-bot coach --port 9000`.
    if command.startswith("-"):
        return serve(args)
    if command not in _COMMANDS:
        print(f"chess-bot: unknown command {command!r}\n{USAGE}", file=sys.stderr)
        return 2
    return serve(args[1:])


if __name__ == "__main__":  # pragma: no cover - module entry point
    raise SystemExit(main())
