"""Stockfish adapter for Android: Java starts the bundled binary, Python parses.

The UI and the game logic keep using the same ``EngineLike`` interface as on
desktop, so no rule, clock or review code changes on the phone.
"""

from __future__ import annotations

import contextlib
import json
import os
from typing import Any

import chess

from .engine import Line


class AndroidEngine:
    def __init__(self) -> None:
        from java import jclass  # type: ignore[import-not-found, unused-ignore]

        binary = os.environ.get("COACH_STOCKFISH", "")
        self._bridge = jclass("com.enigmancrack.chesscoach.EngineBridge").get(binary)

    def analyse(self, board: chess.Board, depth: int = 10, multipv: int = 2) -> list[Line]:
        raw = str(self._bridge.analyse(board.fen(), int(depth), int(multipv)))
        items: list[dict[str, Any]] = json.loads(raw)
        lines: list[Line] = []
        for item in items:
            uci = str(item.get("uci") or "")
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                continue
            if move not in board.legal_moves:
                continue
            lines.append(
                Line(
                    uci=uci,
                    san=board.san(move),
                    cp=int(item.get("cp") or 0),
                    mate=bool(item.get("mate")),
                    pv=[str(step) for step in item.get("pv") or []],
                )
            )
        return lines

    def play(self, board: chess.Board, level: int = 8) -> chess.Move | None:
        raw = str(self._bridge.play(board.fen(), int(level)))
        if not raw:
            return None
        try:
            move = chess.Move.from_uci(raw)
        except ValueError:
            return None
        return move if move in board.legal_moves else None

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._bridge.close()
