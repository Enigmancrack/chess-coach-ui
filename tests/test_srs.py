"""Spaced repetition (1/3/7/21 days), progress API and practice-from-blunder."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import chess
import pytest
from chesscoach import i18n, lessons as lesson_data, puzzles, server
from chesscoach.puzzles import Puzzle, PuzzleDeck, is_due, puzzle_from_ply, puzzle_id
from chesscoach.storage import INTERVALS_DAYS, LessonProgress, WebGameStore

START = chess.STARTING_FEN
DAY = 86400


def card(
    cid: str,
    created: float,
    *,
    due: float = 0.0,
    source: str = "game",
    verdict: str = "mistake",
) -> Puzzle:
    return Puzzle(
        id=cid,
        source=source,
        fen=START,
        solution="e2e4",
        best_san="e4",
        played_uci="d2d4",
        played_san="d4",
        verdict=verdict,
        origin="g1",
        ply=1,
        created=created,
        attempts=0,
        solved=False,
        due=due,
    )


def game_record(gid: str = "g1", **overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": gid,
        "gid": gid,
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


# ── Puzzle SRS model ───────────────────────────────────────────────────────
def test_intervals_constant() -> None:
    assert INTERVALS_DAYS == (1, 3, 7, 21)
    assert puzzles.INTERVALS_DAYS == INTERVALS_DAYS


def test_legacy_from_dict_defaults() -> None:
    data = card("legacy", 5.0).to_dict()
    for key in ("reps", "due", "last", "lapses"):
        data.pop(key)
    loaded = Puzzle.from_dict(data)
    assert loaded is not None
    assert (loaded.reps, loaded.due, loaded.last, loaded.lapses) == (0, 0.0, 0.0, 0)
    assert is_due(loaded, now=1.0) is True

    junk = card("junk", 5.0).to_dict()
    junk.update({"reps": "x", "due": "y", "last": None, "lapses": "z"})
    tolerant = Puzzle.from_dict(junk)
    assert tolerant is not None
    assert (tolerant.reps, tolerant.due, tolerant.last, tolerant.lapses) == (0, 0.0, 0.0, 0)


def test_record_correct_schedule_caps_and_lapses(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge([card("c", 1.0)])
    now = 1_000_000.0
    for expected_reps, days in enumerate((1, 3, 7, 21), start=1):
        updated = deck.record("c", True, now=now)
        assert updated is not None
        assert updated.solved is True
        assert updated.reps == expected_reps
        assert updated.attempts == expected_reps
        assert updated.due == now + days * DAY
        assert updated.last == now
        assert updated.lapses == 0
        now = updated.due

    capped = deck.record("c", True, now=now)
    assert capped is not None
    assert capped.reps == 4
    assert capped.due == now + 21 * DAY

    lapsed = deck.record("c", False, now=now)
    assert lapsed is not None
    assert lapsed.solved is False
    assert lapsed.reps == 0
    assert lapsed.lapses == 1
    assert lapsed.due == now
    assert lapsed.last == now
    assert lapsed.attempts == 6

    assert deck.record("missing", True, now=now) is None


def test_attempt_schedules_srs(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge([card("c", 1.0)])
    result = deck.attempt("c", "e2e4", now=500.0)
    assert result is not None and result["correct"] is True
    stored = deck.get("c")
    assert stored is not None
    assert stored.reps == 1
    assert stored.due == 500.0 + DAY
    assert stored.last == 500.0
    assert stored.solved is True


def test_next_due_filtering_and_sorting(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge(
        [
            card("b", 5.0, due=100.0),
            card("c", 1.0, due=100.0),
            card("d", 0.0, due=500.0),
        ]
    )
    assert deck.next(now=50.0) is None
    picked = deck.next(now=200.0)
    assert picked is not None and picked.id == "c"

    tie = PuzzleDeck(tmp_path / "tie.json")
    tie.merge([card("z", 1.0, due=100.0), card("a", 1.0, due=100.0)])
    tied = tie.next(now=100.0)
    assert tied is not None and tied.id == "a"

    future_solved = PuzzleDeck(tmp_path / "solved.json")
    future = card("f", 1.0, due=1000.0)
    future = Puzzle.from_dict({**future.to_dict(), "solved": True, "attempts": 1})
    assert future is not None
    future_solved.merge([future])
    assert future_solved.next(now=200.0) is None

    legacy = PuzzleDeck(tmp_path / "legacy.json")
    legacy.merge([card("old", 50.0)])
    old = legacy.next(now=1.0)
    assert old is not None and old.id == "old"


def test_stats_counts_due_learning_sources_verdicts(tmp_path: Path) -> None:
    deck = PuzzleDeck(tmp_path / "puzzles.json")
    deck.merge(
        [
            card("legacy", 1.0),
            card("wrong", 2.0),
            card("ok", 3.0, verdict="blunder"),
            card("lesson", 4.0, source="lesson"),
        ]
    )
    t = 5000.0
    deck.record("wrong", False, now=t)
    deck.record("ok", True, now=t)
    assert deck.stats(now=t) == {
        "total": 4,
        "solved": 1,
        "due": 3,  # legacy due 0, wrong due t, lesson due 0
        "learning": 1,
        "by_source": {"game": 3, "lesson": 1},
        "by_verdict": {"mistake": 3, "blunder": 1},
    }


def test_merge_and_read_preserve_srs_fields(tmp_path: Path) -> None:
    path = tmp_path / "puzzles.json"
    deck = PuzzleDeck(path)
    deck.merge([card("c", 1.0)])
    updated = deck.record("c", True, now=1000.0)
    assert updated is not None and updated.reps == 1

    assert deck.merge([card("c", 999.0)]) == 0
    stored = deck.get("c")
    assert stored is not None
    assert stored.reps == 1
    assert stored.due == 1000.0 + DAY
    assert stored.last == 1000.0
    assert stored.attempts == 1
    assert stored.solved is True

    raw = json.loads(path.read_text(encoding="utf-8"))
    row = raw["puzzles"][0]
    assert row["reps"] == 1 and row["due"] == 1000.0 + DAY and row["last"] == 1000.0


# ── puzzle_from_ply ────────────────────────────────────────────────────────
def test_puzzle_from_ply_extracts_single_ply() -> None:
    record = game_record()
    created = puzzle_from_ply(record, 1, now=2000.0)
    assert created is not None
    assert created.id == puzzle_id(START, "e2e4")
    assert created.solution == "d2d4"
    assert created.best_san == "d4"
    assert created.played_uci == "e2e4"
    assert created.verdict == "blunder"
    assert created.origin == "g1"
    assert created.ply == 1
    assert created.created == 1000.0 + 0.001
    assert created.solved is False and created.attempts == 0

    assert puzzle_from_ply(record, 2) is None
    assert puzzle_from_ply(record, 0) is None
    assert puzzle_from_ply(record, True) is None  # type: ignore[arg-type]
    assert puzzle_from_ply(game_record(my_color="black"), 1) is None
    good = game_record(
        records={"1": {"ply": 1, "uci": "e2e4", "verdict": "best", "best_uci": "d2d4"}}
    )
    assert puzzle_from_ply(good, 1) is None
    same = game_record(
        records={"1": {"ply": 1, "uci": "e2e4", "verdict": "blunder", "best_uci": "e2e4"}}
    )
    assert puzzle_from_ply(same, 1) is None


def test_puzzle_from_ply_uses_engine_fallback(fake_engine: Any) -> None:
    record = game_record(records={"1": {"ply": 1, "uci": "e2e4", "verdict": "blunder"}})
    created = puzzle_from_ply(record, 1, engine=fake_engine)
    assert created is not None
    assert fake_engine.calls == 1
    expected = chess.Board(START)
    best = sorted(expected.legal_moves, key=lambda move: move.uci())[0].uci()
    assert created.solution == best


# ── LessonProgress SRS ─────────────────────────────────────────────────────
def test_lesson_mark_task_schedule_and_due_tasks(tmp_path: Path) -> None:
    progress = LessonProgress(tmp_path / "lessons.json")
    assert progress.due_tasks(now=1.0) == []

    now = 1_000_000.0
    progress.mark_task("01-board", 0, True, now=now)
    state = progress.task_state("01-board", 0)
    assert state == {
        "solved": True,
        "wrong": 0,
        "reps": 1,
        "due": now + 1 * DAY,
        "last": now,
    }
    assert progress.due_tasks(now=now) == []
    assert progress.due_tasks(now=now + DAY) == ["01-board:0"]

    for expected_reps, days in ((2, 3), (3, 7), (4, 21), (4, 21)):
        now += 1000.0
        progress.mark_task("01-board", 0, correct=True, now=now)
        state = progress.task_state("01-board", 0)
        assert state["reps"] == expected_reps
        assert state["due"] == now + days * DAY
        assert state["last"] == now
        assert state["solved"] is True

    progress.mark_task("01-board", 1, False, now=now)
    state = progress.task_state("01-board", 1)
    assert state == {
        "solved": False,
        "wrong": 1,
        "reps": 0,
        "due": now,
        "last": now,
    }
    assert progress.due_tasks(now=now) == ["01-board:1"]

    progress.mark_task("01-board", 0, False, now=now + 50.0)
    state = progress.task_state("01-board", 0)
    assert state["solved"] is False
    assert state["wrong"] == 1
    assert state["reps"] == 0
    assert state["due"] == now + 50.0
    assert progress.due_tasks(now=now + 50.0) == ["01-board:0", "01-board:1"]

    missing = progress.task_state("nope", 9)
    assert missing == {"solved": False, "wrong": 0, "reps": 0, "due": 0.0, "last": 0.0}


# ── i18n keys ──────────────────────────────────────────────────────────────
def test_srs_i18n_keys_in_both_catalogs() -> None:
    i18n.check_catalogs()
    keys = (
        "progress",
        "progress_lessons",
        "progress_puzzles",
        "progress_due",
        "progress_completed",
        "progress_total",
        "progress_learning",
        "due_now",
        "due_later",
        "practice_blunder",
        "puzzle_none_due",
    )
    for key in keys:
        assert i18n.t(f"ui.{key}", "cs")
        assert i18n.t(f"ui.{key}", "en")
    assert i18n.t("ui.progress", "cs") == "Pokrok"
    assert i18n.t("ui.progress", "en") == "Progress"
    assert i18n.t("errors.practice_unavailable", "cs")
    assert i18n.t("errors.practice_unavailable", "en")


# ── HTTP: /api/progress and /api/puzzles/practice ──────────────────────────
def call(
    base: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    method: str | None = None,
    origin: str | None = None,
) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if origin:
        headers["Origin"] = origin
    request = urllib.request.Request(
        base + path,
        data=data,
        headers=headers,
        method=method or ("POST" if body is not None else "GET"),
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, raw


@pytest.fixture
def base(
    monkeypatch: pytest.MonkeyPatch, fake_engine: Any, tmp_path: Path
) -> Iterator[str]:
    monkeypatch.setenv("COACH_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(server, "ENGINE", fake_engine)
    monkeypatch.setattr(server, "WEB_STORE", WebGameStore(tmp_path / "web"))
    monkeypatch.setattr(
        server, "LESSON_PROGRESS", LessonProgress(tmp_path / "lessons.json")
    )
    monkeypatch.setattr(server, "PUZZLES", PuzzleDeck(tmp_path / "puzzles.json"))
    monkeypatch.setattr(server, "SETTINGS", {"lang": "cs", "elo": None, "adaptive": False})
    monkeypatch.setattr(server, "TOKEN", "")
    with server.GAMES_LOCK:
        server.GAMES.clear()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        with server.GAMES_LOCK:
            server.GAMES.clear()


def test_progress_endpoint(base: str) -> None:
    total_tasks = sum(len(lesson_data.tasks(lesson)) for lesson in lesson_data.LESSONS)
    status, empty = call(base, "/api/progress")
    assert status == 200
    assert empty["lessons"] == {"total": total_tasks, "completed": 0, "due": 0}
    assert empty["puzzles"]["total"] == 0
    assert empty["puzzles"]["due"] == 0

    future_now = time.time() + 3600.0
    server.LESSON_PROGRESS.mark_task("01-board", 0, True, now=future_now)
    server.LESSON_PROGRESS.mark_task("01-board", 1, False, now=future_now)
    server.PUZZLES.merge([card("legacy", 1.0)])
    ok = card("ok", 2.0)
    server.PUZZLES.merge([ok])
    server.PUZZLES.record("ok", True, now=future_now)

    status, out = call(base, "/api/progress")
    assert status == 200
    assert out["lessons"] == {"total": total_tasks, "completed": 0, "due": 1}
    assert out["puzzles"]["total"] == 2
    assert out["puzzles"]["solved"] == 1
    assert out["puzzles"]["due"] == 1
    assert out["puzzles"]["learning"] == 0
    assert out["puzzles"]["by_source"] == {"game": 2, "lesson": 0}


def test_practice_endpoint_creates_and_opens_puzzle(base: str) -> None:
    server.WEB_STORE.save(game_record())
    status, out = call(
        base, "/api/puzzles/practice", {"gid": "g1", "ply": 1, "lang": "cs"}
    )
    assert status == 200
    expected_id = puzzle_id(START, "e2e4")
    assert out["puzzle_id"] == expected_id
    assert out["puzzle"]["id"] == expected_id
    assert out["puzzle"]["solution"] == "d2d4"
    assert out["puzzle"]["due"] == 0.0
    assert out["puzzle"]["reps"] == 0
    assert out["state"]["mode"] == "puzzle"
    assert "d4" in out["state"]["legal"]["d2"]

    stored = server.PUZZLES.get(expected_id)
    assert stored is not None and stored.origin == "g1"
    status, deck_payload = call(base, "/api/puzzles")
    assert deck_payload["stats"]["total"] == 1


def test_practice_preserves_existing_progress(base: str) -> None:
    server.WEB_STORE.save(game_record())
    pid = puzzle_id(START, "e2e4")
    server.PUZZLES.merge([card(pid, 1.0)])
    server.PUZZLES.record(pid, True, now=time.time() + 1000.0)

    status, out = call(base, "/api/puzzles/practice", {"gid": "g1", "ply": 1})
    assert status == 200
    assert out["puzzle"]["solved"] is True
    assert out["puzzle"]["reps"] == 1
    assert out["puzzle"]["attempts"] == 1


def test_practice_errors(base: str) -> None:
    status, missing = call(base, "/api/puzzles/practice", {"gid": "nope", "ply": 1})
    assert status == 404 and missing["error"]

    server.WEB_STORE.save(game_record())
    status, bad_ply = call(base, "/api/puzzles/practice", {"gid": "g1", "ply": 7})
    assert status == 400 and bad_ply["error"]
    status, no_ply = call(base, "/api/puzzles/practice", {"gid": "g1"})
    assert status == 400 and no_ply["error"]

    status, forbidden = call(
        base,
        "/api/puzzles/practice",
        {"gid": "g1", "ply": 1},
        origin="http://evil.example",
    )
    assert status == 403
