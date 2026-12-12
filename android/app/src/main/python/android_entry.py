"""Android entry point called from MainActivity through Chaquopy."""

from __future__ import annotations

import os
import sys

_started = False


def start(files_dir: str, native_lib_dir: str) -> None:
    """Point the existing server at app-private storage and the bundled engine."""
    global _started
    if _started:
        return
    _started = True
    os.environ["HOME"] = files_dir
    os.environ["COACH_DATA_DIR"] = os.path.join(files_dir, "games")
    os.environ["COACH_ANDROID_ENGINE"] = "1"
    os.environ["COACH_STOCKFISH"] = os.path.join(native_lib_dir, "libstockfish.so")
    os.environ.setdefault("COACH_LANG", "cs")
    os.makedirs(os.environ["COACH_DATA_DIR"], exist_ok=True)

    sys.argv = ["chess-coach", "--host", "127.0.0.1", "--port", "8770"]
    from chesscoach.server import main

    main()
