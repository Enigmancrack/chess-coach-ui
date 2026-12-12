"""The 24-lesson curriculum: legal positions, honest verdicts, real progress.

Every FEN, every solution move and the meaning of the result (mate, stalemate,
pin, fork, promotion...) is checked with python-chess here, so `lessons.py` can
stay pure data without a single unverified position.
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import chess
import chesscoach.lessons as lessons
import chesscoach.server as server
import pytest
from chesscoach import i18n
from chesscoach.storage import LessonProgress


def L(lesson_id: str) -> lessons.Lesson:
    found = lessons.get(lesson_id)
    assert found is not None, lesson_id
    return found


def call(base: str, path: str,
         body: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        base + path, data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


@pytest.fixture
def base(monkeypatch, fake_engine, tmp_path: Path):
    monkeypatch.setattr(server, "ENGINE", fake_engine)
    monkeypatch.setattr(server, "WEB_STORE", server.WebGameStore(tmp_path / "web"))
    monkeypatch.setattr(server, "LESSON_PROGRESS",
                        LessonProgress(tmp_path / "lessons.json"))
    monkeypatch.setattr(server, "SETTINGS", {
        "lang": "cs", "elo": None, "elo_adaptive": None, "adaptive": False,
        "voice": False, "voice_volume": 0.8,
    })
    with server.GAMES_LOCK:
        server.GAMES.clear()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


# ── the data must be sound before any UI touches it ────────────────────────
def test_curriculum_has_24_unique_lessons_in_order():
    assert lessons.total() == len(lessons.LESSONS) == 24
    assert [lesson.order for lesson in lessons.LESSONS] == list(range(1, 25))
    assert len({lesson.id for lesson in lessons.LESSONS}) == 24
    for lesson in lessons.LESSONS:
        assert lesson.category in lessons.CATEGORIES
        assert lesson.id.startswith(f"{lesson.order:02d}-")
        assert L(lesson.id) is lesson
        assert lesson.teaches, lesson.id
        assert lesson.goal == f"lesson.{lesson.order:02d}.goal"
        assert lesson.hint == f"lesson.{lesson.order:02d}.hint"
        assert lesson.explanation == f"lesson.{lesson.order:02d}.explanation"


def test_every_task_is_a_legal_white_to_move_position():
    for lesson in lessons.LESSONS:
        for index, task in enumerate(lessons.tasks(lesson), start=1):
            board = chess.Board(task.fen)
            assert board.is_valid(), (lesson.id, index, task.fen)
            assert board.turn == chess.WHITE, (lesson.id, index)
            assert not board.is_game_over(claim_draw=True), (lesson.id, index)
            assert task.solutions, (lesson.id, index)
            for uci in task.solutions:
                move = chess.Move.from_uci(uci)
                assert move in board.legal_moves, (lesson.id, index, uci)
            if task.reply is not None:
                for uci in task.solutions:
                    after = board.copy()
                    after.push(chess.Move.from_uci(uci))
                    assert not after.is_game_over(claim_draw=True), (lesson.id, uci)
                    assert chess.Move.from_uci(task.reply) in after.legal_moves, (
                        lesson.id, uci, task.reply)


def _after(lesson_id: str, uci: str, index: int = 0) -> tuple[chess.Board, chess.Board]:
    task = lessons.tasks(L(lesson_id))[index]
    board = chess.Board(task.fen)
    move = chess.Move.from_uci(uci)
    assert move in board.legal_moves
    after = board.copy()
    after.push(move)
    return board, after


def test_lesson_meanings_are_real():
    _, mate = _after("10-mate-one", "e1e8")
    assert mate.is_checkmate()

    _, stale = _after("14-stalemate", "g1g6")
    assert stale.is_stalemate() and not stale.is_check()

    _, promo = _after("13-promotion", "e7e8q")
    piece = promo.piece_at(chess.E8)
    assert piece is not None and piece.piece_type == chess.QUEEN
    _, under = _after("13-promotion", "e7e8n")
    knight = under.piece_at(chess.E8)
    assert knight is not None and knight.piece_type == chess.KNIGHT

    before, _ = _after("12-en-passant", "e5d6")
    assert before.has_legal_en_passant()
    _, ep = _after("12-en-passant", "e5d6")
    assert ep.piece_at(chess.D6) == chess.Piece(chess.PAWN, chess.WHITE)
    assert ep.piece_at(chess.D5) is None

    _, castle = _after("11-castling", "e1g1")
    assert castle.piece_at(chess.G1) == chess.Piece(chess.KING, chess.WHITE)
    assert castle.piece_at(chess.F1) == chess.Piece(chess.ROOK, chess.WHITE)

    _, pinned = _after("16-pin", "f1b5")
    assert pinned.is_pinned(chess.BLACK, chess.C6)

    king_board, fork = _after("15-queen-fork", "h1d5")
    assert fork.is_check()
    forked = king_board.piece_at(chess.A5)
    assert forked is not None and forked.piece_type == chess.KNIGHT
    assert chess.A5 in fork.attacks(chess.D5)

    _, knight_fork = _after("18-knight-fork", "b5c7")
    assert knight_fork.is_check()
    assert chess.A8 in knight_fork.attacks(chess.C7)

    _, double = _after("20-mate-pattern", "h5h7")
    assert double.is_checkmate()

    for lesson_id in ("07-king-check", "09-escape-check"):
        start = chess.Board(L(lesson_id).fen)
        assert start.is_check()
        for uci in L(lesson_id).solutions:
            _, after = _after(lesson_id, uci)
            assert not after.is_check(), (lesson_id, uci)


def test_discovered_attacks_really_discover_something():
    task = lessons.tasks(L("17-discovered-attack"))[0]
    for uci in task.solutions:
        _, after = _after("17-discovered-attack", uci)
        assert chess.D8 in after.attacks(chess.D1), uci

    task = lessons.tasks(L("22-discovered-check"))[0]
    for uci in task.solutions:
        _, after = _after("22-discovered-check", uci)
        assert after.is_check(), uci


def test_mistakes_lesson_accepts_only_safe_moves():
    lesson = L("23-mistakes")
    board = chess.Board(lesson.fen)
    assert board.is_attacked_by(chess.BLACK, chess.C3)
    for uci in lesson.solutions:
        _, after = _after("23-mistakes", uci)
        target = chess.Move.from_uci(uci).to_square
        assert not after.is_attacked_by(chess.BLACK, target), uci


def _push(board: chess.Board, uci: str) -> chess.Board:
    after = board.copy()
    after.push(chess.Move.from_uci(uci))
    return after


def test_lesson_14_is_an_unambiguous_stalemate_task():
    """Lesson 14 must accept exactly one outcome class: draw by stalemate."""
    task = lessons.tasks(L("14-stalemate"))[0]
    board = chess.Board(task.fen)
    assert not board.is_check(), "the task starts with a check, not a stalemate"
    legal = sorted(move.uci() for move in board.legal_moves)
    stalemates = []
    mates = []
    for uci in legal:
        after = _push(board, uci)
        if after.is_stalemate() and not after.is_check():
            stalemates.append(uci)
        if after.is_checkmate():
            mates.append(uci)

    assert set(task.solutions) <= set(legal), "a solution is not even legal"
    assert set(task.solutions) == set(stalemates), (
        "solutions must be exactly the stalemating moves",
        task.solutions, stalemates)
    assert not mates, f"a mating move hides inside the stalemate task: {mates}"
    for uci in task.solutions:
        after = _push(board, uci)
        assert after.is_stalemate() and not after.is_check(), uci
        assert after.result() == "1/2-1/2", uci


def test_exam_chains_five_positions():
    lesson = L("24-exam")
    assert lesson.category == "exam"
    tasks = lessons.tasks(lesson)
    assert len(tasks) == 5
    assert tasks[0].fen == lesson.fen
    for task in tasks[1:]:
        assert chess.Board(task.fen).is_valid()


def test_every_lesson_string_exists_in_both_languages():
    for lesson in lessons.LESSONS:
        for key in (f"lesson.{lesson.order:02d}.title", lesson.goal,
                    lesson.hint, lesson.explanation):
            cs = i18n.t(key, "cs")
            en = i18n.t(key, "en")
            assert cs and en, key
            assert cs != en, key
        for tag in lesson.teaches:
            for key in (f"concept.{tag}.name", f"concept.{tag}.text"):
                assert i18n.t(key, "cs") and i18n.t(key, "en"), key
    assert lesson_tags_known() == set()


def lesson_tags_known() -> set[str]:
    tags = {tag for lesson in lessons.LESSONS for tag in lesson.teaches}
    known = {key.split(".")[0] for key in i18n.STRINGS["cs"]["concept"]}
    return tags - known


def test_theory_renders_from_concepts():
    lesson = L("16-pin")
    text = lessons.theory(lesson, "cs")
    assert "Vazba" in text
    assert lessons.theory(lesson, "en").startswith("Pin")


# ── HTTP surface ───────────────────────────────────────────────────────────
def test_lesson_list_and_progress_endpoint(base):
    status, out = call(base, "/api/lessons")
    assert status == 200
    assert len(out["lessons"]) == 24
    assert out["progress"] == {"completed": 0, "completed_ids": [], "total": 24}
    row = out["lessons"][0]
    assert row["id"] == "01-board"
    assert row["order"] == 1
    assert row["category"] == "basics"
    assert row["goal"] == "Přesuň věž z a1 na a8."
    assert row["teaches"] == ["coords"]
    assert row["done"] is False


def test_lesson_detail_carries_state_theory_and_hint(base):
    status, out = call(base, "/api/lessons/11-castling")
    assert status == 200
    assert out["lesson"]["id"] == "11-castling"
    assert out["lesson"]["hint"]
    assert out["theory"]
    assert out["state"]["gid"]
    assert out["state"]["turn"] == "white"
    assert "e1" in out["state"]["legal"]

    status, out = call(base, "/api/lessons/nope")
    assert status == 404 and "nope" in out["error"]

    status, out = call(base, "/api/lesson/hint", {"id": "10-mate-one"})
    assert status == 200
    assert out["hint"] == i18n.t(L("10-mate-one").hint, "cs")

    status, out = call(base, "/api/lesson/hint", {"id": "nope"})
    assert status == 404


def test_wrong_lesson_move_leaves_the_board_alone(base):
    status, state = call(base, "/api/lesson", {"id": "01-board"})
    assert status == 200 and state["lesson"]["id"] == "01-board"
    assert state["lesson"]["goal"] and state["lesson"]["hint"]
    before = state["fen"]

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "a1a2"})
    assert status == 400
    assert out["error"] == "tento tah lekci neřeší"
    assert out["lesson"]["correct"] is False
    assert out["lesson"]["expected"] is False
    assert out["lesson"]["hint"] is True
    assert out["state"]["fen"] == before
    assert out["state"]["moves"] == []

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "e2e5"})  # not even legal
    assert status == 400 and out["lesson"]["correct"] is False

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "a1a8"})
    assert status == 200
    assert out["lesson"]["correct"] is True
    assert out["lesson"]["expected"] is True
    assert out["lesson"]["done"] is True
    assert out["lesson"]["reply_uci"] is None
    assert out["moves"][-1]["san"] == "Ra8+"

    status, out = call(base, "/api/lessons")
    assert out["progress"]["completed"] == 1
    assert out["progress"]["completed_ids"] == ["01-board"]
    # ...and the file the progress lives in is real JSON.
    stored = json.loads((Path(server.LESSON_PROGRESS.path)).read_text())
    assert stored["completed"] == ["01-board"]


def test_lesson_with_forced_reply_shows_the_answer(base):
    status, state = call(base, "/api/lesson", {"id": "02-pawn"})
    assert status == 200
    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "e2e4"})
    assert status == 200
    assert out["lesson"]["correct"] is True
    assert out["lesson"]["reply_uci"] == "h8g8"
    assert [move["san"] for move in out["moves"]] == ["e4", "Kg8"]
    assert out["lesson"]["done"] is True


def test_exam_advances_task_by_task_and_cannot_be_taken_back(base):
    status, state = call(base, "/api/lesson", {"id": "24-exam"})
    assert status == 200
    assert state["lesson"]["tasks"] == 5

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "e1e8"})
    assert status == 200
    assert out["lesson"]["done"] is False
    assert out["lesson"]["task"] == 2
    assert out["start_fen"] == lessons.tasks(L("24-exam"))[1].fen
    assert out["moves"] == []

    status, out = call(base, "/api/takeback", {"gid": state["gid"]})
    assert status == 409 and out["error"]

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": "d1d5"})
    assert status == 200 and out["lesson"]["task"] == 3

    status, out = call(base, "/api/lessons")
    assert out["progress"]["completed"] == 0
    assert out["progress"]["completed_ids"] == []


# ── the progress file ──────────────────────────────────────────────────────
def test_progress_store_is_atomic_and_survives_corruption(tmp_path: Path):
    path = tmp_path / "lessons.json"
    store = LessonProgress(path)
    assert store.completed() == set()
    store.mark("01-board")
    store.mark("01-board")
    store.mark("10-mate-one")
    assert store.completed() == {"01-board", "10-mate-one"}
    assert not list(tmp_path.glob("*.tmp"))

    path.write_text("{ this is not json", encoding="utf-8")
    assert store.completed() == set()          # corrupt file = start over
    store.mark("05-rook")
    assert store.completed() == {"05-rook"}


def test_progress_store_ignores_junk_payloads(tmp_path: Path):
    path = tmp_path / "lessons.json"
    path.write_text(json.dumps({"completed": "nope"}), encoding="utf-8")
    store = LessonProgress(path)
    assert store.completed() == set()
    path.write_text(json.dumps({"completed": [1, "02-pawn", None]}),
                    encoding="utf-8")
    assert store.completed() == {"02-pawn"}
