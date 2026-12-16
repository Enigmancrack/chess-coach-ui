"""Stockfish adapter.

The UI and the terminal coach talk to this small interface instead of driving
UCI themselves.  One process, one lock: the app is single-user and a second
engine process would only fight for CPU.
"""

from __future__ import annotations

import contextlib
import inspect
import os
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

import chess
import chess.engine


def _find_stockfish() -> str:
    """Portable default: PATH first, then the usual package locations, then
    the author's build (so the repo still works on this machine)."""
    import shutil

    found = shutil.which("stockfish")
    if found:
        return found
    for candidate in (
        "/usr/games/stockfish",
        "/usr/local/bin/stockfish",
        "/opt/homebrew/bin/stockfish",
        "/home/enigma/projekty/_externi/Stockfish/src/stockfish",
    ):
        if os.path.exists(candidate):
            return candidate
    return "stockfish"


DEFAULT_STOCKFISH = _find_stockfish()
MATE_CP = 10000


@dataclass(slots=True)
class Line:
    uci: str | None
    san: str | None
    cp: int  # from the point of view of the side to move
    mate: bool
    pv: list[str]


class EngineLike(Protocol):
    def analyse(self, board: chess.Board, depth: int = 10, multipv: int = 2) -> list[Line]: ...

    def play(self, board: chess.Board, level: int = 8) -> chess.Move | None: ...


def level_limits(level: int) -> tuple[int, chess.engine.Limit]:
    """Level 4-16 -> a weak-but-sane opponent, never bullet-fast."""
    lvl = max(4, min(16, int(level)))
    skill = round((lvl - 4) * 20 / 12)
    depth = max(3, min(12, 2 + lvl // 2))
    return skill, chess.engine.Limit(depth=depth, time=0.35)


#: The UI offers 800-2400 ELO; below 1320 Stockfish's UCI_Elo setting does not
#: exist, so the lower half is emulated with Skill Level tiers + a depth cap.
ELO_MIN = 800
ELO_MAX = 2400
ELO_UCI_MIN = 1320
ELO_UCI_MAX = 3190
ELO_ADAPTIVE_MIN = 800
ELO_ADAPTIVE_MAX = 2100
SKILL_STEP = 130
SKILL_MAX = 4


def clamp_elo(elo: int, low: int = ELO_MIN, high: int = ELO_MAX) -> int:
    return max(low, min(high, int(elo)))


@dataclass(frozen=True, slots=True)
class EloSetup:
    """What ``/api/settings`` promises for one ELO value, made explicit."""

    elo: int
    skill: int | None
    options: dict[str, Any] = field(default_factory=dict)
    limit: chess.engine.Limit = field(default_factory=lambda: chess.engine.Limit(depth=4, time=0.3))


def elo_limits(elo: int) -> EloSetup:
    """Map a target ELO to engine options and a search limit.

    Stockfish can only *limit* strength from 1320 up, so anything lower is a
    Skill Level tier (0-4) with a shallow depth — weak, but not random, and
    never so slow that the browser waits.
    """
    value = clamp_elo(elo)
    if value >= ELO_UCI_MIN:
        options: dict[str, Any] = {
            "UCI_LimitStrength": True,
            "UCI_Elo": max(ELO_UCI_MIN, min(ELO_UCI_MAX, value)),
        }
        return EloSetup(
            elo=value, skill=None, options=options, limit=chess.engine.Limit(depth=14, time=0.6)
        )
    skill = max(0, min(SKILL_MAX, round((value - ELO_MIN) / SKILL_STEP)))
    return EloSetup(
        elo=value,
        skill=skill,
        options={"UCI_LimitStrength": False, "Skill Level": skill},
        limit=chess.engine.Limit(depth=4, time=0.3),
    )


def supports_elo(engine: EngineLike) -> bool:
    """True when the backend's ``play`` accepts an ``elo`` keyword."""
    try:
        params = inspect.signature(engine.play).parameters
    except (TypeError, ValueError):
        return False
    return "elo" in params


def play_move(
    engine: EngineLike, board: chess.Board, level: int = 8, elo: int | None = None
) -> chess.Move | None:
    """Ask the engine for a move, using the ELO preset when it can honour it.

    The Android bridge and the test fakes only implement ``play(board, level)``;
    they keep working, just without ELO limiting.
    """
    if elo is not None and supports_elo(engine):
        return engine.play(board, level, elo=elo)  # type: ignore[call-arg]
    return engine.play(board, level)


class StockfishEngine:
    def __init__(self, path: str | None = None, threads: int = 2, hash_mb: int = 256) -> None:
        self.path = path or os.environ.get("COACH_STOCKFISH") or DEFAULT_STOCKFISH
        self.threads = threads
        self.hash_mb = hash_mb
        self._engine: chess.engine.SimpleEngine | None = None
        self._lock = threading.RLock()

    def _get(self) -> chess.engine.SimpleEngine:
        if self._engine is None:
            if not os.path.exists(self.path):
                raise FileNotFoundError(f"Stockfish nenalezen: {self.path}")
            self._engine = chess.engine.SimpleEngine.popen_uci(self.path)
            self._engine.configure({"Threads": self.threads, "Hash": self.hash_mb})
        return self._engine

    def analyse(self, board: chess.Board, depth: int = 10, multipv: int = 2) -> list[Line]:
        with self._lock:
            engine = self._get()
            try:
                infos = engine.analysis(
                    board,
                    chess.engine.Limit(depth=max(1, int(depth))),
                    multipv=max(1, int(multipv)),
                )
            except chess.engine.EngineTerminatedError:
                self._engine = None
                raise
            lines: list[Line] = []
            for info in infos:
                score = info.get("score")
                if score is None:
                    continue
                pov = score.pov(board.turn)
                cp = int(pov.score(mate_score=MATE_CP) or 0)
                pv = [move.uci() for move in (info.get("pv") or [])]
                san: str | None = None
                if pv:
                    try:
                        san = board.san(chess.Move.from_uci(pv[0]))
                    except ValueError:
                        san = None
                lines.append(
                    Line(uci=pv[0] if pv else None, san=san, cp=cp, mate=pov.is_mate(), pv=pv)
                )
            return lines

    def play(self, board: chess.Board, level: int = 8, elo: int | None = None) -> chess.Move | None:
        if elo is None:
            skill, limit = level_limits(level)
            options: dict[str, Any] = {"Skill Level": skill, "UCI_LimitStrength": False}
        else:
            setup = elo_limits(elo)
            options, limit = setup.options, setup.limit
        with self._lock:
            engine = self._get()
            engine.configure(options)
            try:
                result = engine.play(board, limit, info=chess.engine.INFO_NONE)
            except chess.engine.EngineTerminatedError:
                self._engine = None
                raise
            return result.move

    def close(self) -> None:
        """Shut the engine down cleanly; never raise or hang on Ctrl+C.

        If a request thread holds the lock (analysis in flight), close the
        transport directly so the child process dies with the server.
        """
        if not self._lock.acquire(timeout=1.0):
            engine, self._engine = self._engine, None
            if engine is not None:
                with contextlib.suppress(Exception):
                    engine.close()
            return
        try:
            engine, self._engine = self._engine, None
            if engine is not None:
                with contextlib.suppress(Exception):
                    engine.quit()
                with contextlib.suppress(Exception):
                    engine.close()
        finally:
            self._lock.release()
