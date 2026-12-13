"""One game: board, server-side clock, bot replies and the review worker.

All mutations go through `Game.lock`; engine calls happen while the lock is
held for the player's own move (so the clock stops at the exact moment of the
move), and in the background for the bot and the review.  The HTTP layer only
reads `state()`.
"""

from __future__ import annotations

import contextlib
import os
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

import chess

from . import i18n, review, rules
from . import lessons as lesson_data
from . import puzzles as puzzle_data
from .clock import Clock
from .engine import EngineLike, Line, play_move

MODES = ("training", "sharp", "analysis")
MATE_CP = rules.MATE_CP


class Game:
    def __init__(
        self,
        gid: str,
        engine: EngineLike,
        *,
        level: int = 8,
        player: str = "me",
        color: str = "white",
        base: int = 600,
        inc: int = 0,
        mode: str = "training",
        fen: str | None = None,
        lang: str | None = None,
        elo: int | None = None,
        now: Callable[[], float] = time.monotonic,
        play_depth: int | None = None,
        review_depth: int | None = None,
        on_change: Callable[[Game], None] | None = None,
    ) -> None:
        self.gid = gid
        self.lang = i18n.resolve(lang)
        self.engine = engine
        self.elo = elo
        # adaptive rating may settle at most once per finished game
        self.elo_settled = False
        self.player = (player or "me").strip()[:40] or "me"
        self.player_color = chess.BLACK if str(color).lower().startswith("b") else chess.WHITE
        self.my_color = "black" if self.player_color == chess.BLACK else "white"
        self.bot_color = "white" if self.my_color == "black" else "black"
        self.mode = mode if mode in MODES else "training"
        self.level = max(4, min(16, int(level)))
        self.base = max(10, int(base))
        self.inc = max(0, int(inc))
        self.play_depth = play_depth or int(os.environ.get("COACH_DEPTH", "10"))
        self.review_depth = review_depth or int(os.environ.get("COACH_REVIEW_DEPTH", "12"))

        self.board = chess.Board(fen or chess.STARTING_FEN)
        if not self.board.is_valid():
            raise ValueError(i18n.t("errors.invalid_fen_bare", self.lang))
        self.start_fen = self.board.fen()
        self.clock = Clock(self.base, self.inc, now=now)
        self.moves: list[dict[str, Any]] = []
        self.records: dict[int, dict[str, Any]] = {}
        self.last_note: dict[str, Any] | None = None
        self.eval_cp = 0
        self.thinking = False
        self.resigned_by: str | None = None
        self.engine_error: str | None = None
        self.created = time.time()
        self.lock = threading.RLock()
        self._bot_thread: threading.Thread | None = None

        self.review_status = "idle"
        self.review_progress = 0
        self.review_total = max(1, len(self.moves))
        self.report: dict[str, Any] | None = None
        self.review_error: str | None = None
        self._review_lock = threading.Lock()
        self._persist_lock = threading.Lock()
        self._on_change = on_change

    # ── persistence ────────────────────────────────────────────────────────
    def _notify(self) -> None:
        """Tell the owner (the server) that the game changed on disk."""
        if self._on_change is None:
            return
        # Capture + write under one lock: two threads (move, clock, bot) may
        # notify out of order, and an older snapshot landing after a newer one
        # would resurrect a finished game as unfinished.
        with self._persist_lock:
            try:
                self._on_change(self)
            except Exception as exc:  # never let a failed save kill a game
                print(
                    f"chess-coach: saving {self.gid} failed: {exc}",
                    file=sys.stderr, flush=True,
                )

    def to_record(self) -> dict[str, Any]:
        """Serializable snapshot; replaying ``moves`` rebuilds the board."""
        with self.lock:
            clocks = self.clock.snapshot()
            return {
                "id": self.gid,
                "kind": "web",
                "player": self.player,
                "my_color": self.my_color,
                "bot_color": self.bot_color,
                "mode": self.mode,
                "level": self.level,
                "elo": self.elo,
                "base": self.base,
                "inc": self.inc,
                "start_fen": self.start_fen,
                "lang": self.lang,
                "play_depth": self.play_depth,
                "review_depth": self.review_depth,
                "created": self.created,
                "moves": [dict(move) for move in self.moves],
                "records": {str(ply): rec for ply, rec in self.records.items()},
                "last_note": self.last_note,
                "eval_cp": int(self.eval_cp),
                "engine_error": self.engine_error,
                "resigned_by": self.resigned_by,
                "clocks": clocks,
                "flagged": self.clock.flagged,
                "over": self._is_over_locked(),
                "result": self._result_locked(),
                "review": {
                    "status": self.review_status,
                    "progress": self.review_progress,
                    "report": self.report,
                    "error": self.review_error,
                },
            }

    @classmethod
    def from_record(
        cls,
        record: dict[str, Any],
        engine: EngineLike,
        *,
        lang: str | None = None,
        now: Callable[[], float] = time.monotonic,
        on_change: Callable[[Game], None] | None = None,
    ) -> Game:
        """Rebuild a live game from ``to_record`` output and resume play."""
        gid = str(record.get("id") or "")
        if not gid:
            raise ValueError("record without id")
        game = cls(
            gid,
            engine,
            level=int(record.get("level") or 8),
            player=str(record.get("player") or "me"),
            color=str(record.get("my_color") or "white"),
            base=int(record.get("base") or 600),
            inc=int(record.get("inc") or 0),
            mode=str(record.get("mode") or "training"),
            fen=record.get("start_fen") if isinstance(record.get("start_fen"), str) else None,
            lang=lang or record.get("lang"),
            elo=record.get("elo") if isinstance(record.get("elo"), int) else None,
            now=now,
            play_depth=record.get("play_depth"),
            review_depth=record.get("review_depth"),
            on_change=on_change,
        )
        moves = record.get("moves")
        for entry in moves if isinstance(moves, list) else []:
            if not isinstance(entry, dict):
                break
            try:
                move = chess.Move.from_uci(str(entry.get("uci") or ""))
            except ValueError:
                break
            if move not in game.board.legal_moves:
                break
            game.board.push(move)
            game.moves.append(dict(entry))
        game.created = float(record.get("created") or time.time())

        clocks = record.get("clocks")
        if isinstance(clocks, dict):
            for side in ("white", "black"):
                with contextlib.suppress(KeyError, TypeError, ValueError):
                    game.clock.remaining[side] = max(0.0, float(clocks[side]))
        flagged = record.get("flagged")
        game.clock.flagged = flagged if flagged in ("white", "black") else None
        game.clock.running = None
        game.clock.since = now()
        resigned = record.get("resigned_by")
        game.resigned_by = resigned if resigned in ("white", "black") else None
        game.engine_error = (
            record.get("engine_error") if isinstance(record.get("engine_error"), str) else None
        )

        records = record.get("records")
        if isinstance(records, dict):
            for key, value in records.items():
                if str(key).isdigit() and isinstance(value, dict):
                    game.records[int(key)] = value
        game.last_note = (
            record.get("last_note") if isinstance(record.get("last_note"), dict) else None
        )
        try:
            game.eval_cp = int(record.get("eval_cp") or 0)
        except (TypeError, ValueError):
            game.eval_cp = 0

        review = record.get("review")
        if isinstance(review, dict):
            report = review.get("report")
            game.report = report if isinstance(report, dict) else None
            game.review_error = (
                review.get("error") if isinstance(review.get("error"), str) else None
            )
            game.review_status = "ready" if game.report is not None else "idle"
            game.review_progress = len(game.moves) if game.report else 0
            game.review_total = max(1, len(game.moves))

        if not game._is_over_locked():
            with game.lock:
                game.clock.start(game._side(game.board.turn))
                if game.board.turn != game.player_color:
                    game._start_bot_locked()
        return game

    def summary(self) -> dict[str, Any]:
        """Listing row for the game library, without move data."""
        with self.lock:
            report = self.report if isinstance(self.report, dict) else {}
            return {
                "id": self.gid,
                "gid": self.gid,
                "kind": "web",
                "player": self.player,
                "my_color": self.my_color,
                "opponent": "",
                "opponent_rating": None,
                "mode": self.mode,
                "level": self.level,
                "moves": len(self.moves),
                "result": self._result_locked() or "*",
                "result_label": self._result_locked() or "*",
                "over": self._is_over_locked(),
                "review_status": self.review_status,
                "accuracy": report.get("accuracy"),
                "eval_source": "engine",
                "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(self.created)),
                "time_control": f"{self.base}+{self.inc}",
            }

    # ── helpers ────────────────────────────────────────────────────────────
    def _side(self, color: chess.Color) -> str:
        return "white" if color == chess.WHITE else "black"

    def _is_player_turn_locked(self) -> bool:
        return self.board.turn == self.player_color

    def _is_over_locked(self) -> bool:
        if self.resigned_by is not None or self.clock.flagged is not None:
            return True
        return self.board.is_game_over(claim_draw=True)

    def _result_locked(self) -> str | None:
        if self.resigned_by is not None:
            return "0-1" if self.resigned_by == "white" else "1-0"
        if self.clock.flagged is not None:
            return "0-1" if self.clock.flagged == "white" else "1-0"
        if self.board.is_game_over(claim_draw=True):
            return self.board.result(claim_draw=True)
        return None

    def _analyse(self, board: chess.Board, depth: int, multipv: int) -> list[Line]:
        if board.is_game_over(claim_draw=True):
            return []
        try:
            return self.engine.analyse(board, depth=depth, multipv=multipv)
        except Exception as exc:  # engine crash must not kill the game
            self.engine_error = str(exc)
            return []

    def _legal_locked(self) -> dict[str, list[str]]:
        if self._is_over_locked() or self.thinking or not self._is_player_turn_locked():
            return {}
        return rules.legal_destinations(self.board, self.player_color)

    def _refresh_eval(self) -> None:
        fen = self.board.fen()
        turn = self.board.turn
        lines = self._analyse(self.board.copy(), max(4, min(10, self.play_depth)), 1)
        with self.lock:
            if self.board.fen() != fen:
                return
            cp = lines[0].cp if lines else (-MATE_CP if self.board.is_checkmate() else 0)
            self.eval_cp = rules.white_cp(cp, turn)

    # ── lifecycle ──────────────────────────────────────────────────────────
    def start(self) -> None:
        # Warm the engine before the clock starts so a cold Stockfish does not
        # eat the first player's time.
        self._refresh_eval()
        with self.lock:
            if self._is_over_locked():
                return
            self.clock.start("white" if self.board.turn == chess.WHITE else "black")
            if self.board.turn != self.player_color:
                self._start_bot_locked()
        self._notify()

    def _start_bot_locked(self) -> None:
        if self.thinking or self._is_over_locked():
            return
        self.thinking = True
        self._bot_thread = threading.Thread(
            target=self._bot_turn, daemon=True, name=f"bot-{self.gid}"
        )
        self._bot_thread.start()

    def _bot_turn(self) -> None:
        try:
            move = play_move(self.engine, self.board.copy(), self.level, self.elo)
        except Exception as exc:
            self.engine_error = str(exc)
            move = None
        with self.lock:
            self.clock.settle()
            if self.clock.flagged is not None or self._is_over_locked():
                self.thinking = False
                self.clock.stop()
                self._notify()
                return
            if self._side(self.board.turn) != self.bot_color:
                # Another thread already restored/advanced this game.
                self.thinking = False
                self._notify()
                return
            if move is None or move not in self.board.legal_moves:
                move = next(iter(self.board.legal_moves), None)
            if move is None:
                self.thinking = False
                self._notify()
                return
            flags = rules.move_flags(self.board, move)
            san = self.board.san(move)
            self.clock.add_increment(self.bot_color)
            self.board.push(move)
            self.moves.append(
                {
                    "ply": len(self.board.move_stack),
                    "san": san,
                    "uci": move.uci(),
                    "color": self.bot_color,
                    "flags": flags,
                }
            )
            self.thinking = False
            if self._is_over_locked():
                self.clock.stop()
            else:
                self.clock.start(self.my_color)
        self._refresh_eval()
        self._notify()

    def wait_bot(self, timeout: float = 10.0) -> bool:
        thread = self._bot_thread
        if thread is not None:
            thread.join(timeout)
            return not thread.is_alive()
        return True

    # ── player actions ─────────────────────────────────────────────────────
    def play(self, uci: str) -> dict[str, Any]:
        with self.lock:
            if self._is_over_locked():
                return {"error": i18n.t("errors.game_over", self.lang)}
            if self.thinking:
                return {"error": i18n.t("errors.engine_thinking", self.lang)}
            if not self._is_player_turn_locked():
                return {
                    "error": i18n.t("errors.not_your_turn", self.lang),
                    "turn": self._side(self.board.turn),
                }
            move = rules.normalise_uci(self.board, uci)
            if move is None:
                return {
                    "error": i18n.t("errors.illegal_move", self.lang),
                    "legal": self._legal_locked(),
                }

            # Stop the player's clock at the moment the move was received.
            self.clock.settle()
            if self.clock.flagged is not None:
                self.clock.stop()
                return {"error": i18n.t("errors.out_of_time", self.lang), "state": self.state()}

            before_board = self.board.copy()
            before_lines = self._analyse(self.board, self.play_depth, 2)
            flags = rules.move_flags(self.board, move)
            san = self.board.san(move)
            self.clock.add_increment(self.my_color)
            self.board.push(move)
            after_lines = self._analyse(self.board, self.play_depth, 1)
            rec = review.evaluate_move(
                before_board, move, before_lines, after_lines, len(self.board.move_stack), self.lang
            )
            self.moves.append(
                {
                    "ply": len(self.board.move_stack),
                    "san": san,
                    "uci": move.uci(),
                    "color": self.my_color,
                    "flags": flags,
                }
            )
            self.records[len(self.board.move_stack)] = rec
            self.last_note = rec
            cp = (
                after_lines[0].cp if after_lines else (-MATE_CP if self.board.is_checkmate() else 0)
            )
            self.eval_cp = rules.white_cp(cp, self.board.turn)
            if self._is_over_locked():
                self.clock.stop()
            else:
                self.clock.start(self.bot_color)
                self._start_bot_locked()
            result = self.state()
        self._notify()
        return result

    def takeback(self) -> dict[str, Any]:
        with self.lock:
            if self.thinking:
                return {"error": i18n.t("errors.wait_engine", self.lang)}
            if self._is_over_locked():
                return {"error": i18n.t("errors.game_over", self.lang)}
            if not any(m["color"] == self.my_color for m in self.moves):
                return {"error": i18n.t("errors.nothing_to_take_back", self.lang)}

            removed_player = False
            while self.board.move_stack:
                entry = self.moves.pop()
                self.board.pop()
                self.records.pop(entry["ply"], None)
                if entry["color"] == self.my_color:
                    removed_player = True
                if removed_player and self.board.turn == self.player_color:
                    break

            remaining = [self.records[ply] for ply in sorted(self.records)]
            self.last_note = remaining[-1] if remaining else None
            self.resigned_by = None
            self.thinking = False
            self.clock.stop()
            self.clock.start(self.my_color)
        self._refresh_eval()
        self._notify()
        return self.state()

    def resign(self) -> dict[str, Any]:
        with self.lock:
            if not self._is_over_locked():
                self.resigned_by = self.my_color
                self.clock.stop()
                self.thinking = False
            result = self.state()
        self._notify()
        return result

    # ── read model ─────────────────────────────────────────────────────────
    def state(self) -> dict[str, Any]:
        with self.lock:
            self.clock.settle()
            over = self._is_over_locked()
            if over:
                self.clock.stop()
            reveal = self.mode != "sharp" or over
            moves: list[dict[str, Any]] = []
            for entry in self.moves:
                item = dict(entry)
                rec = self.records.get(entry["ply"])
                if rec is not None and reveal:
                    item["verdict"] = rec.get("verdict")
                    item["loss"] = rec.get("loss")
                    item["best"] = rec.get("best")
                moves.append(item)

            last_uci = self.moves[-1]["uci"] if self.moves else None
            check = self.board.is_check()
            check_square = None
            if check:
                square = rules.king_square(self.board, self.board.turn)
                if square is not None:
                    check_square = chess.square_name(square)

            return {
                "gid": self.gid,
                "player": self.player,
                "my_color": self.my_color,
                "mode": self.mode,
                "lang": self.lang,
                "level": self.level,
                "elo": self.elo,
                "base": self.base,
                "inc": self.inc,
                "time_control": f"{self.base}+{self.inc}",
                "fen": self.board.fen(),
                "start_fen": self.start_fen,
                "turn": self._side(self.board.turn),
                "moves": moves,
                "last_uci": last_uci,
                "last_move": ({"from": last_uci[:2], "to": last_uci[2:4]} if last_uci else None),
                "legal": self._legal_locked(),
                "can_move": bool(self._legal_locked()),
                "thinking": self.thinking,
                "clocks": self.clock.snapshot(),
                "flagged": self.clock.flagged,
                "over": over,
                "result": self._result_locked(),
                "resigned": self.resigned_by,
                "check": check,
                "check_square": check_square,
                "eval_cp": int(self.eval_cp),
                "note": (dict(self.last_note) if reveal and self.last_note is not None else None),
                "engine_error": self.engine_error,
                "review_status": self.review_status,
                "review_progress": self.review_progress,
                "review_total": self.review_total,
                "server_ms": int(time.time() * 1000),
            }

    # ── review / PGN ───────────────────────────────────────────────────────
    def _review_progress(self, done: int, total: int) -> None:
        with self._review_lock:
            self.review_progress = done
            self.review_total = max(1, total)

    def start_review(self) -> dict[str, Any]:
        fen = self.start_fen
        ucis = [m["uci"] for m in self.moves]
        color = self.player_color
        depth = self.review_depth
        start = False
        with self._review_lock:
            if self.review_status != "running":
                self.review_status = "running"
                self.review_progress = 0
                self.review_total = max(1, len(self.moves))
                self.report = None
                self.review_error = None
                start = True
        if start:
            threading.Thread(
                target=self._review_worker,
                args=(fen, ucis, color, depth),
                daemon=True,
                name=f"review-{self.gid}",
            ).start()
        return self.review_payload()

    def _review_worker(self, fen: str, ucis: list[str], color: chess.Color, depth: int) -> None:
        try:
            report = review.analyse_game(
                chess.Board(fen),
                ucis,
                color,
                self.engine,
                depth=depth,
                progress=self._review_progress,
                lang=self.lang,
            )
            with self.lock:
                report["player"] = self.player
                report["level"] = self.level
                report["mode"] = self.mode
                report["result"] = self._result_locked() or "*"
                report["time_control"] = f"{self.base}+{self.inc}"
            with self._review_lock:
                self.report = report
                self.review_status = "ready"
                self.review_progress = max(1, len(ucis))
            self._notify()
        except Exception as exc:  # pragma: no cover - defensive
            with self._review_lock:
                self.review_status = "error"
                self.review_error = str(exc)
            self._notify()

    def review_payload(self) -> dict[str, Any]:
        with self._review_lock:
            total = max(1, self.review_total)
            return {
                "status": self.review_status,
                "progress": round(min(1.0, self.review_progress / total), 3),
                "report": self.report,
                "error": self.review_error,
            }

    def pgn(self) -> str:
        with self.lock:
            result = self._result_locked() or "*"
            bot = i18n.t("pgn.bot_name", self.lang, level=self.level)
            white = self.player if self.my_color == "white" else bot
            black = self.player if self.my_color == "black" else bot
            return review.build_pgn(
                self.start_fen,
                [m["uci"] for m in self.moves],
                result=result,
                white=white,
                black=black,
                time_control=f"{self.base}+{self.inc}",
                mode=self.mode,
            )


class ImportedGame:
    """A game the bot recorded, replayed read-only in the normal board.

    It answers the same methods the HTTP layer calls (`state`, `review_payload`,
    `start_review`, `pgn`), so an import needs no separate UI path: the board,
    the move list and the review panel all work as they do for a live game.
    There is nothing to play — moves, takeback and resign are refused — and the
    bot's stored evaluations are used as they are; Stockfish is started only
    when the journal carried no evaluations at all.
    """

    def __init__(
        self, record: dict[str, Any], engine: EngineLike | None = None, lang: str | None = None
    ) -> None:
        self.record = record
        self.lang = i18n.resolve(lang)
        self.gid = str(record.get("id") or "")
        self.player = str(record.get("player") or "bot")[:40] or "bot"
        self.my_color = "black" if record.get("my_color") == "black" else "white"
        self.player_color = chess.BLACK if self.my_color == "black" else chess.WHITE
        self.opponent = str(record.get("opponent") or "")
        self.mode = "import"
        self.level = 0
        self.start_fen = str(record.get("start_fen") or chess.STARTING_FEN)
        self.result = str(record.get("result") or "*")
        self.time_control = str(record.get("time_control") or "-")
        self.eval_source = str(record.get("eval_source") or "none")
        self.insight = record.get("insight") if isinstance(record.get("insight"), dict) else {}
        self.moves: list[dict[str, Any]] = [
            dict(entry)
            for entry in (record.get("moves") or [])
            if isinstance(entry, dict) and entry.get("uci")
        ]
        self.ucis: list[str] = [entry["uci"] for entry in self.moves]
        self.base, self.inc = self._timebase()
        self.engine = engine
        self.review_depth = int(os.environ.get("COACH_REVIEW_DEPTH", "12"))
        self.report: dict[str, Any] | None = (
            record.get("report") if isinstance(record.get("report"), dict) else None
        )
        self.review_status = "ready" if self.report is not None else "idle"
        self.review_progress = len(self.ucis) if self.report is not None else 0
        self.review_total = max(1, len(self.ucis))
        self.review_error: str | None = None
        self._review_lock = threading.Lock()
        self.engine_error: str | None = None
        self._board = self._replay()

    # ── helpers ────────────────────────────────────────────────────────────
    def _timebase(self) -> tuple[int, int]:
        text = self.time_control.replace("|", "+")
        head, _, tail = text.partition("+")
        try:
            return max(10, int(float(head) * 60)), max(0, int(float(tail)))
        except ValueError:
            return 600, 0

    def _replay(self) -> chess.Board:
        board = chess.Board(self.start_fen)
        for entry in self.moves:
            try:
                move = chess.Move.from_uci(entry["uci"])
            except ValueError:
                break
            if move not in board.legal_moves:
                break
            board.push(move)
        return board

    def _clocks(self) -> dict[str, float]:
        stored = self.record.get("clocks")
        clocks = {"white": float(self.base), "black": float(self.base)}
        if isinstance(stored, dict):
            for side in ("white", "black"):
                value = stored.get(side)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    clocks[side] = float(value)
        return clocks

    # ── read model ─────────────────────────────────────────────────────────
    def state(self) -> dict[str, Any]:
        board = self._board
        verdicts: dict[int, dict[str, Any]] = {}
        if isinstance(self.report, dict):
            for ply in self.report.get("plies") or []:
                if isinstance(ply, dict) and ply.get("verdict"):
                    verdicts[int(ply.get("ply") or 0)] = ply
        moves: list[dict[str, Any]] = []
        for entry in self.moves:
            item = dict(entry)
            ply = verdicts.get(int(item.get("ply") or 0))
            if ply is not None:
                item["verdict"] = ply.get("verdict")
                item["loss"] = ply.get("loss")
                item["best"] = ply.get("best")
            moves.append(item)
        last_uci = self.ucis[-1] if self.ucis else None
        check_square = None
        if board.is_check():
            square = rules.king_square(board, board.turn)
            if square is not None:
                check_square = chess.square_name(square)
        note = None
        if isinstance(self.report, dict) and self.report.get("plies"):
            for ply in reversed(self.report["plies"]):
                if isinstance(ply, dict) and ply.get("verdict"):
                    note = {
                        "san": ply.get("san"),
                        "uci": ply.get("uci"),
                        "loss": ply.get("loss"),
                        "best": ply.get("best"),
                        "text": ply.get("text"),
                        "verdict": ply.get("verdict"),
                        "eval_before": ply.get("eval_before"),
                        "eval_after": ply.get("eval_after"),
                    }
                    break
        eval_cp = 0
        if isinstance(self.report, dict):
            curve = self.report.get("evals") or []
            if curve:
                eval_cp = int(curve[-1])
        with self._review_lock:
            status = self.review_status
            progress = self.review_progress
            total = self.review_total
        return {
            "gid": self.gid,
            "player": self.player,
            "my_color": self.my_color,
            "opponent": self.opponent,
            "lang": self.lang,
            "mode": self.mode,
            "imported": True,
            "level": self.level,
            "base": self.base,
            "inc": self.inc,
            "time_control": self.time_control,
            "fen": board.fen(),
            "start_fen": self.start_fen,
            "turn": "white" if board.turn == chess.WHITE else "black",
            "moves": moves,
            "last_uci": last_uci,
            "last_move": ({"from": last_uci[:2], "to": last_uci[2:4]} if last_uci else None),
            "legal": {},
            "can_move": False,
            "thinking": False,
            "clocks": self._clocks(),
            "flagged": None,
            "over": True,
            "result": self.result,
            "result_label": self.record.get("result_label") or "*",
            "resigned": None,
            "check": board.is_check(),
            "check_square": check_square,
            "eval_cp": eval_cp,
            "eval_source": self.eval_source,
            "note": note,
            "insight": self.insight,
            "engine_error": self.engine_error,
            "review_status": status,
            "review_progress": progress,
            "review_total": total,
            "server_ms": int(time.time() * 1000),
        }

    # ── read-only refusals ─────────────────────────────────────────────────
    def play(self, uci: str) -> dict[str, Any]:
        return {"error": i18n.t("errors.read_only", self.lang)}

    def takeback(self) -> dict[str, Any]:
        return {"error": i18n.t("errors.read_only", self.lang)}

    def resign(self) -> dict[str, Any]:
        return {"error": i18n.t("errors.read_only", self.lang)}

    # ── review / PGN ───────────────────────────────────────────────────────
    def start_review(self) -> dict[str, Any]:
        start = False
        with self._review_lock:
            if self.report is None and self.review_status != "running":
                if self.engine is None:
                    self.review_status = "error"
                    self.review_error = i18n.t("errors.review_engine_missing", self.lang)
                else:
                    self.review_status = "running"
                    self.review_progress = 0
                    self.review_total = max(1, len(self.ucis))
                    self.review_error = None
                    start = True
        if start:
            threading.Thread(
                target=self._review_worker, daemon=True, name=f"review-{self.gid}"
            ).start()
        return self.review_payload()

    def _review_progress(self, done: int, total: int) -> None:
        with self._review_lock:
            self.review_progress = done
            self.review_total = max(1, total)

    def _review_worker(self) -> None:
        try:
            engine = self.engine
            if engine is None:
                raise RuntimeError(i18n.t("errors.review_engine_missing", self.lang))
            report = review.analyse_game(
                chess.Board(self.start_fen),
                self.ucis,
                self.player_color,
                engine,
                depth=self.review_depth,
                progress=self._review_progress,
                lang=self.lang,
            )
            report["player"] = self.player
            report["mode"] = "import"
            report["result"] = self.result
            report["time_control"] = self.time_control
            report["opponent"] = self.opponent
            report["eval_source"] = "engine"
            with self._review_lock:
                self.report = report
                self.review_status = "ready"
                self.review_progress = max(1, len(self.ucis))
        except Exception as exc:  # pragma: no cover - engine failure
            with self._review_lock:
                self.review_status = "error"
                self.review_error = str(exc)

    def review_payload(self) -> dict[str, Any]:
        with self._review_lock:
            total = max(1, self.review_total)
            return {
                "status": self.review_status,
                "progress": round(min(1.0, self.review_progress / total), 3),
                "report": self.report,
                "error": self.review_error,
            }

    def pgn(self) -> str:
        other = self.opponent or i18n.t("common.opponent", self.lang)
        white = self.player if self.my_color == "white" else other
        black = self.player if self.my_color == "black" else other
        return review.build_pgn(
            self.start_fen,
            self.ucis,
            result=self.result,
            white=white,
            black=black,
            time_control=self.time_control,
            mode="import",
        )


class LessonGame(Game):
    """One lesson task chain from ``lessons.py`` instead of a game against a bot.

    There is no engine opponent and no clock pressure: the learner must play one
    of the accepted moves, anything else is refused exactly like an illegal move
    (board untouched) so the position can never drift into an unsolvable state.
    The final exam chains five tasks; solving one loads the next position.
    """

    def __init__(
        self,
        gid: str,
        engine: EngineLike,
        lesson: lesson_data.Lesson,
        *,
        lang: str | None = None,
        now: Callable[[], float] = time.monotonic,
        on_change: Callable[[Game], None] | None = None,
    ) -> None:
        self.lesson = lesson
        self.tasks: tuple[lesson_data.Task, ...] = lesson_data.tasks(lesson)
        self.task_index = 0
        self.lesson_done = False
        super().__init__(
            gid,
            engine,
            player="lesson",
            color="white",
            base=3600,
            inc=0,
            mode="training",
            fen=self.tasks[0].fen,
            lang=lang,
            now=now,
            on_change=on_change,
        )

    # ── lesson model ───────────────────────────────────────────────────────
    @property
    def lesson_id(self) -> str:
        return self.lesson.id

    def _task(self) -> lesson_data.Task:
        return self.tasks[min(self.task_index, len(self.tasks) - 1)]

    def lesson_info(self) -> dict[str, Any]:
        """Everything the UI may know before the move is played (no solutions)."""
        with self.lock:
            lesson = self.lesson
            return {
                "id": lesson.id,
                "order": lesson.order,
                "category": lesson.category,
                "title": i18n.t(f"lesson.{lesson.order:02d}.title", self.lang),
                "goal": i18n.t(lesson.goal, self.lang),
                "hint": i18n.t(lesson.hint, self.lang),
                "explanation": i18n.t(lesson.explanation, self.lang),
                "teaches": list(lesson.teaches),
                "task": self.task_index + 1,
                "tasks": len(self.tasks),
                "done": self.lesson_done,
            }

    def lesson_result(
        self, *, correct: bool, expected: bool, hint: bool, reply_uci: str | None = None
    ) -> dict[str, Any]:
        """The verdict block `POST /api/move` returns for a lesson move."""
        return {
            "id": self.lesson.id,
            "order": self.lesson.order,
            "correct": correct,
            "expected": expected,
            "hint": hint,
            "explanation": i18n.t(self.lesson.explanation, self.lang),
            "done": self.lesson_done,
            "reply_uci": reply_uci,
            "task": self.task_index + 1,
            "tasks": len(self.tasks),
        }

    # ── lifecycle (no bot, no clock) ───────────────────────────────────────
    def start(self) -> None:
        with self.lock:
            self.clock.stop()
        self._refresh_eval()
        self._notify()

    def _start_bot_locked(self) -> None:
        """Lessons have no bot: the reply comes from the lesson data."""
        return

    def _refresh_eval(self) -> None:
        with self.lock:
            self.eval_cp = self._terminal_eval_locked()

    def _terminal_eval_locked(self) -> int:
        if self.board.is_checkmate():
            return MATE_CP if self.board.turn == chess.BLACK else -MATE_CP
        return 0

    # ── play ───────────────────────────────────────────────────────────────
    def play(self, uci: str) -> dict[str, Any]:
        with self.lock:
            if self.lesson_done or self.board.is_game_over(claim_draw=True):
                return {
                    "error": i18n.t("errors.game_over", self.lang),
                    "lesson": self.lesson_result(correct=False, expected=False, hint=True),
                    "state": self.state(),
                }
            if not self._is_player_turn_locked():
                return {
                    "error": i18n.t("errors.not_your_turn", self.lang),
                    "turn": self._side(self.board.turn),
                }
            task = self._task()
            move = rules.normalise_uci(self.board, uci)
            if move is None or move.uci() not in task.solutions:
                return {
                    "error": i18n.t("errors.lesson_wrong", self.lang),
                    "legal": self._legal_locked(),
                    "lesson": self.lesson_result(correct=False, expected=False, hint=True),
                    "state": self.state(),
                }

            flags = rules.move_flags(self.board, move)
            san = self.board.san(move)
            self.board.push(move)
            self.moves.append(
                {
                    "ply": len(self.board.move_stack),
                    "san": san,
                    "uci": move.uci(),
                    "color": self.my_color,
                    "flags": flags,
                }
            )
            reply_uci = self._apply_reply_locked(task)
            self.last_note = None
            if self.task_index + 1 < len(self.tasks):
                self._next_task_locked()
                done = False
            else:
                self.lesson_done = True
                done = True
            self.eval_cp = self._terminal_eval_locked()
            out = self.state()
            out["lesson"] = self.lesson_result(
                correct=True, expected=True, hint=False, reply_uci=reply_uci
            )
            out["lesson"]["done"] = done
        self._notify()
        return out

    def _apply_reply_locked(self, task: lesson_data.Task) -> str | None:
        """Play the lesson's forced answer so the learner sees the consequence."""
        if not task.reply or self.board.is_game_over(claim_draw=True):
            return None
        reply = rules.normalise_uci(self.board, task.reply)
        if reply is None:
            return None
        san = self.board.san(reply)
        flags = rules.move_flags(self.board, reply)
        self.board.push(reply)
        self.moves.append(
            {
                "ply": len(self.board.move_stack),
                "san": san,
                "uci": reply.uci(),
                "color": self.bot_color,
                "flags": flags,
            }
        )
        return reply.uci()

    def _next_task_locked(self) -> None:
        self.task_index += 1
        task = self.tasks[self.task_index]
        self.board = chess.Board(task.fen)
        self.start_fen = self.board.fen()
        self.moves = []
        self.records = {}
        self.last_note = None
        self.resigned_by = None
        self.thinking = False
        self.clock.stop()

    def takeback(self) -> dict[str, Any]:
        return {"error": i18n.t("errors.lesson_takeback", self.lang), "state": self.state()}

    def resign(self) -> dict[str, Any]:
        # Abandoning a lesson is just "no change"; the UI restarts it instead.
        return self.state()

    # ── read model ─────────────────────────────────────────────────────────
    def state(self) -> dict[str, Any]:
        out = super().state()
        out["lesson"] = self.lesson_info()
        return out


class PuzzleGame(Game):
    """A stored puzzle position played through the normal move pipeline.

    The board is a normal :class:`Game` board (so ``legal``, drag/click and the
    keyboard cursor work unchanged); the only difference is that a move is an
    *attempt*: it is accepted, compared with the stored solution and the board
    never hands the turn to a bot.  ``takeback`` resets the attempt.
    """

    def __init__(
        self,
        gid: str,
        engine: EngineLike,
        puzzle: puzzle_data.Puzzle,
        *,
        lang: str | None = None,
        now: Callable[[], float] = time.monotonic,
        on_change: Callable[[Game], None] | None = None,
    ) -> None:
        self.puzzle = puzzle
        self.solved = bool(puzzle.solved)
        self.attempts = 0
        self.played_san: str | None = None
        self.last_correct: bool | None = None
        board = chess.Board(puzzle.fen)
        color = "white" if board.turn == chess.WHITE else "black"
        super().__init__(
            gid,
            engine,
            player="puzzle",
            color=color,
            base=3600,
            inc=0,
            mode="training",
            fen=puzzle.fen,
            lang=lang,
            now=now,
            on_change=on_change,
        )
        # `MODES` only lists bot games; a puzzle keeps its own read-only mode tag.
        self.mode = "puzzle"

    def puzzle_info(self) -> dict[str, Any]:
        """The puzzle block of ``state()`` — the solution stays hidden until solved."""
        with self.lock:
            info: dict[str, Any] = {
                "id": self.puzzle.id,
                "source": self.puzzle.source,
                "fen": self.puzzle.fen,
                "verdict": self.puzzle.verdict,
                "origin": self.puzzle.origin,
                "solved": self.solved,
                "attempts": self.puzzle.attempts + self.attempts,
                "correct": self.last_correct,
                "played_san": self.played_san,
            }
            if self.solved:
                info["solution"] = self.puzzle.solution
                info["best_san"] = self.puzzle.best_san
            return info

    # ── lifecycle (no bot, no clock) ───────────────────────────────────────
    def start(self) -> None:
        with self.lock:
            self.clock.stop()
        self._refresh_eval()
        self._notify()

    def _start_bot_locked(self) -> None:
        """A puzzle has no opponent."""
        return

    def _refresh_eval(self) -> None:
        with self.lock:
            self.eval_cp = self._terminal_eval_locked()

    def _terminal_eval_locked(self) -> int:
        if self.board.is_checkmate():
            return MATE_CP if self.board.turn == chess.BLACK else -MATE_CP
        return 0

    # ── play ───────────────────────────────────────────────────────────────
    def play(self, uci: str) -> dict[str, Any]:
        with self.lock:
            if self.solved or self.board.is_game_over(claim_draw=True):
                return {"error": i18n.t("errors.game_over", self.lang), "state": self.state()}
            if not self._is_player_turn_locked():
                return {
                    "error": i18n.t("errors.not_your_turn", self.lang),
                    "turn": self._side(self.board.turn),
                }
            move = rules.normalise_uci(self.board, uci)
            if move is None:
                return {
                    "error": i18n.t("errors.illegal_move", self.lang),
                    "legal": self._legal_locked(),
                    "state": self.state(),
                }
            san = self.board.san(move)
            flags = rules.move_flags(self.board, move)
            self.board.push(move)
            self.moves.append(
                {
                    "ply": len(self.board.move_stack),
                    "san": san,
                    "uci": move.uci(),
                    "color": self.my_color,
                    "flags": flags,
                }
            )
            correct = move.uci() == self.puzzle.solution
            self.attempts += 1
            self.played_san = san
            self.last_correct = correct
            self.solved = self.solved or correct
            self.eval_cp = self._terminal_eval_locked()
            out = self.state()
            out["puzzle"] = self.puzzle_info()
            out["puzzle"].update(
                {
                    "correct": correct,
                    "played_san": san,
                    "best_san": self.puzzle.best_san,
                    "text": i18n.t(
                        "coach.puzzle_correct" if correct else "coach.puzzle_wrong",
                        self.lang,
                        san=san,
                        best=self.puzzle.best_san,
                    ),
                }
            )
        self._notify()
        return out

    def takeback(self) -> dict[str, Any]:
        with self.lock:
            if not self.board.move_stack:
                return {
                    "error": i18n.t("errors.nothing_to_take_back", self.lang),
                    "state": self.state(),
                }
            self.board.pop()
            if self.moves:
                self.moves.pop()
            self.solved = bool(self.puzzle.solved)
            self.last_correct = None
            self.played_san = None
            out = self.state()
        self._notify()
        return out

    def resign(self) -> dict[str, Any]:
        # There is no opponent to resign to; leaving the puzzle keeps the deck.
        return self.state()

    # ── read model ─────────────────────────────────────────────────────────
    def state(self) -> dict[str, Any]:
        out = super().state()
        out["puzzle"] = self.puzzle_info()
        return out
