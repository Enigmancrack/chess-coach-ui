"""Puzzle deck: the positions the player actually got wrong.

Two sources feed one deck persisted at ``~/.chess_coach_games/puzzles.json``:

* **games** — stored web games and imported games whose review marked the
  player's move as ``blunder``/``mistake``/``miss`` while the player was to move
  and the position was still running.  The solution is the stored engine best
  move; when the record has no best move (journal imports) the position is
  re-analysed, bounded to :data:`SCAN_BUDGET` positions per scan.
* **lessons** — every lesson task that is not solved yet, and every task the
  learner answered wrong, becomes a ``lesson`` card.

The module is deliberately free of HTTP and engine-ownership: the server passes
an engine in, the tests pass a fake one.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import chess

from . import i18n, importer, review, rules
from . import lessons as lesson_data
from .storage import INTERVALS_DAYS, atomic_write_json

#: Version tag stored next to the deck so a future format change is detectable.
DECK_VERSION = 1
DECK_FILE = "puzzles.json"
MAX_PUZZLES = 500
SECONDS_PER_DAY = 86400
#: Positions re-analysed during one scan (the stored best move is always free).
SCAN_BUDGET = 40
COACH_REVIEW_DEPTH = int(os.environ.get("COACH_REVIEW_DEPTH", "12"))
GAME_VERDICTS = ("blunder", "mistake", "miss")
SOURCE_GAME = "game"
SOURCE_LESSON = "lesson"


def puzzle_id(fen: str, played_uci: str | None) -> str:
    """Stable card id — the same position played the same way is one card."""
    return hashlib.sha1(f"{fen}|{played_uci or ''}".encode()).hexdigest()[:12]


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def is_due(card: Puzzle, now: float | None = None) -> bool:
    """True when the card's due timestamp is at or before ``now`` (legacy 0 = due)."""
    stamp = now if now is not None else time.time()
    return card.due <= stamp


@dataclass(frozen=True, slots=True)
class Puzzle:
    id: str
    source: str  # "game" | "lesson"
    fen: str
    solution: str  # best move, UCI
    best_san: str
    played_uci: str | None
    played_san: str | None
    verdict: str  # blunder | mistake | miss | lesson
    origin: str  # gid or lesson id
    ply: int | None
    created: float
    attempts: int
    solved: bool
    reps: int = 0
    due: float = 0.0
    last: float = 0.0
    lapses: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "fen": self.fen,
            "solution": self.solution,
            "best_san": self.best_san,
            "played_uci": self.played_uci,
            "played_san": self.played_san,
            "verdict": self.verdict,
            "origin": self.origin,
            "ply": self.ply,
            "created": self.created,
            "attempts": self.attempts,
            "solved": self.solved,
            "reps": self.reps,
            "due": self.due,
            "last": self.last,
            "lapses": self.lapses,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Puzzle | None:
        """Tolerant loader: a junk row is dropped, never raised."""
        if not isinstance(data, dict):
            return None
        try:
            source = str(data.get("source") or SOURCE_GAME)
            if source not in (SOURCE_GAME, SOURCE_LESSON):
                source = SOURCE_GAME
            fen = str(data["fen"])
            if not chess.Board(fen).is_valid():
                return None
            solution = str(data["solution"])
            if rules.normalise_uci(chess.Board(fen), solution) is None:
                return None
            ply_raw = data.get("ply")
            ply = int(ply_raw) if isinstance(ply_raw, (int, float)) else None
            played = data.get("played_uci")
            played_san = data.get("played_san")
            return cls(
                id=str(data.get("id") or puzzle_id(fen, str(played) if played else None)),
                source=source,
                fen=fen,
                solution=solution,
                best_san=str(data.get("best_san") or solution),
                played_uci=str(played) if played else None,
                played_san=str(played_san) if played_san else None,
                verdict=str(data.get("verdict") or "mistake"),
                origin=str(data.get("origin") or ""),
                ply=ply,
                created=float(data.get("created") or 0.0),
                attempts=max(0, _as_int(data.get("attempts"), 0)),
                solved=bool(data.get("solved")),
                reps=max(0, _as_int(data.get("reps"), 0)),
                due=_as_float(data.get("due"), 0.0),
                last=_as_float(data.get("last"), 0.0),
                lapses=max(0, _as_int(data.get("lapses"), 0)),
            )
        except (KeyError, TypeError, ValueError):
            return None


def _newest_first(cards: Iterable[Puzzle]) -> list[Puzzle]:
    """Dedupe by id (first wins) and order newest first — the cap drops old ones."""
    seen: set[str] = set()
    unique: list[Puzzle] = []
    for card in cards:
        if card.id in seen:
            continue
        seen.add(card.id)
        unique.append(card)
    unique.sort(key=lambda card: (card.created, card.id), reverse=True)
    return unique


class PuzzleDeck:
    """The persisted deck.  One JSON file, atomic writes, corrupt = empty + warning."""

    def __init__(self, path: str | Path | None = None) -> None:
        env = os.environ.get("COACH_DATA_DIR")
        base = Path(env) if env else (Path.home() / ".chess_coach_games")
        self.path = Path(path) if path else base / DECK_FILE
        self._lock = threading.Lock()
        self._warned = False

    # ── persistence ────────────────────────────────────────────────────────
    def _warn(self, reason: object) -> None:
        if self._warned:
            return
        self._warned = True
        print(
            f"chess-coach: {self.path} unreadable ({reason}); puzzle deck starts empty",
            file=sys.stderr,
        )

    def read(self) -> list[Puzzle]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            self._warn(exc)
            return []
        rows = raw.get("puzzles") if isinstance(raw, dict) else raw
        if not isinstance(rows, list):
            self._warn("missing puzzles list")
            return []
        return _newest_first(
            card for card in (Puzzle.from_dict(row) for row in rows) if card is not None
        )

    def write(self, cards: Iterable[Puzzle]) -> None:
        rows = [card.to_dict() for card in _newest_first(cards)[:MAX_PUZZLES]]
        atomic_write_json(
            self.path,
            {"version": DECK_VERSION, "updated": time.time(), "puzzles": rows},
        )

    def merge(self, cards: Iterable[Puzzle]) -> int:
        """Add new cards, keep the progress of the ones already stored."""
        with self._lock:
            existing = self.read()
            known = {card.id: card for card in existing}
            added = 0
            for card in cards:
                if card.id in known:
                    continue
                known[card.id] = card
                added += 1
            if added:
                self.write(known.values())
            return added

    def delete(self, pid: str) -> bool:
        with self._lock:
            cards = self.read()
            kept = [card for card in cards if card.id != pid]
            if len(kept) == len(cards):
                return False
            self.write(kept)
            return True

    # ── queries ────────────────────────────────────────────────────────────
    def get(self, pid: str) -> Puzzle | None:
        for card in self.read():
            if card.id == pid:
                return card
        return None

    def next(self, now: float | None = None) -> Puzzle | None:
        """The first due card, earliest due first (legacy due 0 counts as due)."""
        stamp = now if now is not None else time.time()
        due = [card for card in self.read() if card.due <= stamp]
        if not due:
            return None
        due.sort(key=lambda card: (card.due, card.created, card.id))
        return due[0]

    def stats(self, now: float | None = None) -> dict[str, Any]:
        stamp = now if now is not None else time.time()
        cards = self.read()
        by_source = {SOURCE_GAME: 0, SOURCE_LESSON: 0}
        by_verdict: dict[str, int] = {}
        for card in cards:
            by_source[card.source] = by_source.get(card.source, 0) + 1
            by_verdict[card.verdict] = by_verdict.get(card.verdict, 0) + 1
        solved = sum(1 for card in cards if card.solved)
        return {
            "total": len(cards),
            "solved": solved,
            "due": sum(1 for card in cards if card.due <= stamp),
            "learning": sum(1 for card in cards if card.attempts > 0 and not card.solved),
            "by_source": by_source,
            "by_verdict": by_verdict,
        }

    # ── mutations ──────────────────────────────────────────────────────────
    def record(self, pid: str, correct: bool = False, now: float | None = None) -> Puzzle | None:
        """Book one attempt and schedule the card (used by the board pipeline and by the API)."""
        stamp = now if now is not None else time.time()
        with self._lock:
            cards = self.read()
            for index, card in enumerate(cards):
                if card.id != pid:
                    continue
                updated = _schedule(card, bool(correct), stamp)
                cards[index] = updated
                self.write(cards)
                return updated
            return None

    def attempt(
        self, pid: str, uci: str, now: float | None = None
    ) -> dict[str, Any] | None:
        """Compare ``uci`` with the stored solution; returns None for unknown id."""
        stamp = now if now is not None else time.time()
        with self._lock:
            cards = self.read()
            for index, card in enumerate(cards):
                if card.id != pid:
                    continue
                board = chess.Board(card.fen)
                move = rules.normalise_uci(board, uci)
                if move is None:
                    return {"error": "invalid"}
                played_san = board.san(move)
                correct = move.uci() == card.solution
                updated = _schedule(card, correct, stamp)
                cards[index] = updated
                self.write(cards)
                return {"correct": correct, "played_san": played_san, "puzzle": updated}
            return None


def _schedule(card: Puzzle, correct: bool, now: float) -> Puzzle:
    """Spaced-repetition transition for one answer at ``now`` (epoch seconds)."""
    if correct:
        reps = min(max(0, card.reps) + 1, len(INTERVALS_DAYS))
        return replace(
            card,
            attempts=card.attempts + 1,
            solved=True,
            reps=reps,
            due=now + INTERVALS_DAYS[reps - 1] * SECONDS_PER_DAY,
            last=now,
        )
    return replace(
        card,
        attempts=card.attempts + 1,
        solved=False,
        reps=0,
        lapses=card.lapses + 1,
        due=now,
        last=now,
    )


# ── game source ────────────────────────────────────────────────────────────
def _game_moves(record: dict[str, Any]) -> list[tuple[int, str, str]]:
    """``(ply, uci, san)`` for a web game or an imported game record."""
    moves = record.get("moves")
    if isinstance(moves, list) and moves and isinstance(moves[0], dict):
        out: list[tuple[int, str, str]] = []
        for index, move in enumerate(moves):
            uci = str(move.get("uci") or "")
            if not uci:
                continue
            out.append((index + 1, uci, str(move.get("san") or "")))
        return out
    ucis = record.get("ucis")
    if isinstance(ucis, list):
        raw_sans = record.get("sans")
        sans: list[Any] = raw_sans if isinstance(raw_sans, list) else []
        out = []
        for index, raw in enumerate(ucis):
            uci = str(raw or "")
            if not uci:
                continue
            san = str(sans[index]) if index < len(sans) else ""
            out.append((index + 1, uci, san))
        return out
    return []


def _verdict_map(record: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """Per-ply review records, whichever shape the stored game uses."""
    out: dict[int, dict[str, Any]] = {}
    report = record.get("report")
    if not isinstance(report, dict):
        block = record.get("review")
        report = block.get("report") if isinstance(block, dict) else None
    plies = report.get("plies") if isinstance(report, dict) else None
    if isinstance(plies, list):
        for item in plies:
            if not isinstance(item, dict):
                continue
            ply = item.get("ply")
            if isinstance(ply, int):
                out[ply] = item
    records = record.get("records")
    if isinstance(records, dict):
        for key, item in records.items():
            if not isinstance(item, dict):
                continue
            try:
                ply = int(item.get("ply") or key)
            except (TypeError, ValueError):
                continue
            # the full review report wins; per-move cache (no fen_before) fills gaps
            out.setdefault(ply, item)
    return out


def _stamp(record: dict[str, Any], now: float) -> float:
    for key in ("created", "saved_at"):
        value = record.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return now


def _card_for_move(
    board: chess.Board,
    move: chess.Move,
    *,
    ply: int,
    raw_uci: str,
    san: str,
    rec: dict[str, Any] | None,
    my_color: str,
    created: float,
    origin: str,
    engine: Any,
    depth: int,
    box: list[int],
) -> tuple[Puzzle | None, bool]:
    """Card for one qualifying blunder/mistake/miss ply, or ``(None, skipped)``."""
    if rec is None:
        return None, False
    verdict = str(rec.get("verdict") or "")
    player_turn = ("white" if board.turn == chess.WHITE else "black") == my_color
    if not (
        player_turn
        and verdict in GAME_VERDICTS
        and not board.is_game_over(claim_draw=True)
        and str(rec.get("uci") or raw_uci) == raw_uci
    ):
        return None, False
    fen_before = board.fen()
    solution = None
    best_uci = rec.get("best_uci")
    if isinstance(best_uci, str) and best_uci:
        candidate = rules.normalise_uci(board, best_uci)
        if candidate is not None:
            solution = candidate.uci()
    if solution is None and engine is not None and box[0] > 0:
        box[0] -= 1
        lines = review._safe_analyse(board.copy(), engine, depth, 1)
        if lines and lines[0].uci:
            solution = lines[0].uci
    if solution is None:
        return None, True
    if solution == move.uci():
        return None, False
    return (
        Puzzle(
            id=puzzle_id(fen_before, raw_uci),
            source=SOURCE_GAME,
            fen=fen_before,
            solution=solution,
            best_san=board.san(chess.Move.from_uci(solution)),
            played_uci=raw_uci,
            played_san=san or board.san(move),
            verdict=verdict,
            origin=origin,
            ply=ply,
            created=created + ply * 0.001,
            attempts=0,
            solved=False,
        ),
        False,
    )


def scan_game(
    record: dict[str, Any],
    *,
    engine: Any = None,
    depth: int = COACH_REVIEW_DEPTH,
    budget: list[int] | None = None,
    now: float | None = None,
) -> tuple[list[Puzzle], int]:
    """Cards from one stored game plus the number of positions left unsolved.

    ``budget`` is a one-item list so the caller can cap the total number of
    engine re-analyses across the whole scan.
    """
    stamp = now if now is not None else time.time()
    moves = _game_moves(record)
    if not moves:
        return [], 0
    start_fen = str(record.get("start_fen") or chess.STARTING_FEN)
    try:
        board = chess.Board(start_fen)
    except ValueError:
        return [], 0
    if not board.is_valid():
        return [], 0
    my_color = str(record.get("my_color") or "white").lower()
    origin = str(record.get("gid") or record.get("id") or record.get("game_id") or "")
    created = _stamp(record, stamp)
    verdicts = _verdict_map(record)
    box: list[int] = budget if budget is not None else [SCAN_BUDGET]
    cards: list[Puzzle] = []
    skipped = 0

    for ply, raw_uci, san in moves:
        try:
            move = chess.Move.from_uci(raw_uci)
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        card, missed = _card_for_move(
            board,
            move,
            ply=ply,
            raw_uci=raw_uci,
            san=san,
            rec=verdicts.get(ply),
            my_color=my_color,
            created=created,
            origin=origin,
            engine=engine,
            depth=depth,
            box=box,
        )
        if card is not None:
            cards.append(card)
        if missed:
            skipped += 1
        board.push(move)
    return cards, skipped


def puzzle_from_ply(
    record: dict[str, Any],
    ply: int,
    *,
    engine: Any = None,
    depth: int = COACH_REVIEW_DEPTH,
    now: float | None = None,
) -> Puzzle | None:
    """Build the puzzle card for one specific ply of a stored game (practice-from-blunder)."""
    stamp = now if now is not None else time.time()
    if isinstance(ply, bool) or not isinstance(ply, (int, float)):
        return None
    target = int(ply)
    if target < 1:
        return None
    if not isinstance(record, dict):
        return None
    moves = _game_moves(record)
    if not moves:
        return None
    start_fen = str(record.get("start_fen") or chess.STARTING_FEN)
    try:
        board = chess.Board(start_fen)
    except ValueError:
        return None
    if not board.is_valid():
        return None
    my_color = str(record.get("my_color") or "white").lower()
    origin = str(record.get("gid") or record.get("id") or record.get("game_id") or "")
    created = _stamp(record, stamp)
    verdicts = _verdict_map(record)
    box = [1]
    for current_ply, raw_uci, san in moves:
        try:
            move = chess.Move.from_uci(raw_uci)
        except ValueError:
            return None
        if move not in board.legal_moves:
            return None
        if current_ply == target:
            card, _ = _card_for_move(
                board,
                move,
                ply=current_ply,
                raw_uci=raw_uci,
                san=san,
                rec=verdicts.get(current_ply),
                my_color=my_color,
                created=created,
                origin=origin,
                engine=engine,
                depth=depth,
                box=box,
            )
            return card
        board.push(move)
    return None


# ── lesson source ──────────────────────────────────────────────────────────
def scan_lessons(
    progress: Any = None,
    *,
    now: float | None = None,
) -> list[Puzzle]:
    """Every unsolved (or wrongly answered) lesson task becomes one card."""
    stamp = now if now is not None else time.time()
    completed: set[str] = set()
    solved_tasks: set[str] = set()
    if progress is not None:
        completed = progress.completed()
        solved_tasks = progress.solved_tasks()
    cards: list[Puzzle] = []
    for lesson in lesson_data.LESSONS:
        if lesson.id in completed:
            continue
        for index, task in enumerate(lesson_data.tasks(lesson)):
            if f"{lesson.id}:{index}" in solved_tasks:
                continue
            try:
                board = chess.Board(task.fen)
            except ValueError:
                continue
            move = rules.normalise_uci(board, task.solutions[0])
            if move is None:
                continue
            cards.append(
                Puzzle(
                    id=puzzle_id(task.fen, None),
                    source=SOURCE_LESSON,
                    fen=task.fen,
                    solution=move.uci(),
                    best_san=board.san(move),
                    played_uci=None,
                    played_san=None,
                    verdict="lesson",
                    origin=lesson.id,
                    ply=index,
                    created=stamp,
                    attempts=0,
                    solved=False,
                )
            )
    return cards


# ── one scan over every source ─────────────────────────────────────────────
def scan(
    deck: PuzzleDeck,
    *,
    engine: Any = None,
    web_store: Any = None,
    progress: Any = None,
    depth: int = COACH_REVIEW_DEPTH,
    budget: int = SCAN_BUDGET,
    now: float | None = None,
) -> dict[str, Any]:
    """Scan stored games + lessons, persist new cards, report the numbers."""
    stamp = now if now is not None else time.time()
    store = web_store
    if store is None:
        from .storage import WebGameStore

        store = WebGameStore()
    records: list[dict[str, Any]] = []
    records.extend(store.list())
    for row in importer.list_games():
        gid = str(row.get("id") or "")
        if not gid:
            continue
        record = importer.get(gid)
        if record is not None:
            records.append(record)

    budget_box = [max(0, budget)]
    cards: list[Puzzle] = []
    scanned = 0
    skipped = 0
    for record in records:
        if not record:
            continue
        scanned += 1
        found, missed = scan_game(
            record,
            engine=engine,
            depth=depth,
            budget=budget_box,
            now=stamp,
        )
        cards.extend(found)
        skipped += missed

    cards.extend(scan_lessons(progress, now=stamp))
    added = deck.merge(cards)
    return {"added": added, "scanned": scanned, "skipped": skipped}


def deck_payload(deck: PuzzleDeck, lang: str | None = None) -> dict[str, Any]:
    """``GET /api/puzzles`` body: the cards plus the counters the UI shows."""
    text = lang or i18n.default_lang()
    cards = [puzzle_card(card, text) for card in deck.read()]
    return {"puzzles": cards, "stats": deck.stats()}


def puzzle_card(card: Puzzle, lang: str | None = None) -> dict[str, Any]:
    """One card as JSON: raw fields + labels resolved through i18n."""
    data = card.to_dict()
    data["source_label"] = i18n.t(f"ui.puzzle_source_{card.source}", lang)
    data["verdict_label"] = (
        i18n.category_label(card.verdict, lang)
        if card.verdict in review.CATEGORIES
        else i18n.t("ui.puzzle_source_lesson", lang)
    )
    return data
