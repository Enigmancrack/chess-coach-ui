"""Unit tests for the puzzle deck: sources, dedupe, cap, persistence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import chess
import pytest
from chesscoach import lessons as lesson_data
from chesscoach import puzzles
from chesscoach.puzzles import Puzzle, PuzzleDeck, puzzle_id, scan, scan_game, scan_lessons
from chesscoach.storage import LessonProgress, WebGameStore

START = chess.STARTING_FEN


def game_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": "g1",
        "gid": "g1",
        "my_color": "white",
        "start_fen": START,
        "created": 1000.0,
        "moves": [{"ply": 1, "san": "e4", "uci": "e2e4", "color": "white", "flags": {}}],
        "records": {
            "1": {
                "ply": 1,
                "uci": "e2e4",
                "san": "e4",
                "verdict": "blunder",
                "best_uci": "d2d4",
                "best": "d4",
            }
        },
    }
    record.update(overrides)
    return record


def card(cid: str, created: float) -> Puzzle:
    return Puzzle(
        id=cid,
        source="game",
        fen=START,
        solution="e2e4",
        best_san="e4",
        played_uci="d2d4",
        played_san="d4",
        verdict="mistake",
        origin="g1",
        ply=1,
        created=created,
        attempts=0,
        solved=False,
    )


def test_puzzle_roundtrip() -> None:
    original = card("abc123", 10.0)
    assert Puzzle.from_dict(original.to_dict()) == original
    assert Puzzle.from_dict({"fen": "nonsense"}) is None
    assert Puzzle.from_dict("nope") is None


def test_scan_game_uses_stored_best_move() -> None:
    cards, skipped = scan_game(game_record())
    assert skipped == 0
    assert len(cards) == 1
    found = cards[0]
    assert found.id == puzzle_id(START, "e2e4")
    assert found.solution == "d2d4"
    assert found.best_san == "d4"
    assert found.played_uci == "e2e4"
    assert found.played_san == "e4"
    assert found.verdict == "blunder"
    assert found.source == "game"
    assert found.origin == "g1"
    assert found.ply == 1
    assert found.solved is False


def test_scan_game_ignores_opponent_and_good_moves() -> None:
    opponent = game_record(my_color="black")
    assert scan_game(opponent)[0] == []
    good = game_record(
        records={"1": {"ply": 1, "uci": "e2e4", "verdict": "best", "best_uci": "e2e4"}}
    )
    assert scan_game(good)[0] == []


def test_scan_game_reports_position_without_solution(fake_engine: Any) -> None:
    record = game_record(records={"1": {"ply": 1, "uci": "e2e4", "verdict": "blunder"}})
    cards, skipped = scan_game(record, engine=fake_engine)
    assert skipped == 0
    expected = chess.Board(START)
    best = fake_engine.analyse(expected, depth=12, multipv=1)[0].uci
    assert cards[0].solution == best
    assert fake_engine.calls >= 1


def test_scan_budget_limits_reanalysis(
    fake_engine: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COACH_DATA_DIR", str(tmp_path))
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    store = WebGameStore(tmp_path / "web")
    for index in range(3):
        record = game_record(
            id=f"g{index}",
            gid=f"g{index}",
            created=1000.0 + index,
            records={"1": {"ply": 1, "uci": "e2e4", "verdict": "blunder"}},
        )
        store.save(record)
    result = scan(deck, engine=fake_engine, web_store=store, budget=2)
    assert result["scanned"] == 3
    assert fake_engine.calls == 2
    assert result["skipped"] == 1


def test_scan_lessons_skips_solved_and_counts_tasks(tmp_path: Path) -> None:
    progress = LessonProgress(tmp_path / "lessons.json")
    cards = scan_lessons(progress)
    total_tasks = sum(len(lesson_data.tasks(lesson)) for lesson in lesson_data.LESSONS)
    assert len(cards) == total_tasks

    first = lesson_data.LESSONS[0]
    progress.mark_task(first.id, 0, correct=True)
    after_task = scan_lessons(progress)
    assert len(after_task) == total_tasks - 1
    assert all(not (c.origin == first.id and c.ply == 0) for c in after_task)

    progress.mark(first.id)
    after_lesson = scan_lessons(progress)
    assert all(c.origin != first.id for c in after_lesson)


def test_lesson_cards_have_legal_solution(tmp_path: Path) -> None:
    progress = LessonProgress(tmp_path / "lessons.json")
    for puzzle in scan_lessons(progress):
        board = chess.Board(puzzle.fen)
        move = chess.Move.from_uci(puzzle.solution)
        assert move in board.legal_moves
        assert puzzle.verdict == "lesson"
        assert puzzle.source == "lesson"
        assert puzzle.best_san


def test_merge_dedupes_and_keeps_progress(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    assert deck.merge([card("aaa", 1.0)]) == 1
    assert deck.merge([card("aaa", 1.0)]) == 0
    updated = deck.record("aaa", correct=True)
    assert updated is not None and updated.solved
    deck.merge([card("aaa", 1.0)])
    stored = deck.get("aaa")
    assert stored is not None and stored.solved


def test_cap_keeps_newest(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge(card(f"id{index:04d}", float(index)) for index in range(510))
    cards = deck.read()
    assert len(cards) == puzzles.MAX_PUZZLES
    assert cards[0].id == "id0509"
    assert "id0000" not in {c.id for c in cards}


def test_corrupt_deck_resets_with_one_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "puzzles.json"
    path.write_text("{not json", encoding="utf-8")
    deck = PuzzleDeck(path)
    assert deck.read() == []
    assert deck.read() == []
    err = capsys.readouterr().err
    assert err.count("puzzle deck starts empty") == 1


def test_attempt_reports_correct_and_wrong(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    king = Puzzle(
        id="k1",
        source="game",
        fen="8/8/8/8/8/8/4K3/7k w - - 0 1",
        solution="e2e3",
        best_san="Ke3",
        played_uci="e2e4",
        played_san="Ke4",
        verdict="mistake",
        origin="g1",
        ply=1,
        created=1.0,
        attempts=0,
        solved=False,
    )
    deck.merge([king])

    wrong = deck.attempt("k1", "e2f2")
    assert wrong is not None and wrong["correct"] is False
    assert wrong["played_san"] == "Kf2"
    after_wrong = deck.get("k1")
    assert after_wrong is not None and after_wrong.attempts == 1

    right = deck.attempt("k1", "e2e3")
    assert right is not None and right["correct"] is True
    stored = deck.get("k1")
    assert stored is not None and stored.solved and stored.attempts == 2

    assert deck.attempt("k1", "zzzz") == {"error": "invalid"}
    assert deck.attempt("missing", "e2e3") is None


def test_stats_and_next(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge([card("new", 20.0), card("old", 10.0)])
    deck.record("old", correct=True)
    assert deck.stats() == {
        "total": 2,
        "solved": 1,
        "due": 1,
        "learning": 0,
        "by_source": {"game": 2, "lesson": 0},
        "by_verdict": {"mistake": 2},
    }
    nxt = deck.next()
    assert nxt is not None and nxt.id == "new"
    deck.record("new", correct=True)
    assert deck.next() is None


def test_scan_merges_games_and_lessons(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("COACH_DATA_DIR", str(tmp_path))
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    store = WebGameStore(tmp_path / "web")
    store.save(game_record())
    result = scan(deck, engine=None, web_store=store, budget=0)
    assert result["added"] >= 1
    assert result["scanned"] == 1
    sources = {c.source for c in deck.read()}
    assert "game" in sources and "lesson" in sources
    assert json.loads((tmp_path / "puzzles.json").read_text(encoding="utf-8"))["version"] == 1
