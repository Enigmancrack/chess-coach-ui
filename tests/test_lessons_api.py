"""HTTP contract of the lesson curriculum: progress is a count, 14 is a draw.

``GET /api/lessons`` is what the lesson panel renders ("3 / 24" plus one ✓ per
row), so ``progress.completed`` must be the integer count and the ids ride along
in ``progress.completed_ids``.  Lesson 14 is checked end-to-end here: the API
must refuse a move that does not stalemate and accept the one that does.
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
from chesscoach.storage import LessonProgress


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


def test_progress_is_a_count_plus_ids(base):
    status, out = call(base, "/api/lessons")
    assert status == 200
    progress = out["progress"]
    assert progress == {"completed": 0, "completed_ids": [], "total": 24}
    assert isinstance(progress["completed"], int)
    assert not isinstance(progress["completed"], bool)
    assert progress["total"] == lessons.total() == 24
    assert len(out["lessons"]) == 24
    assert all(row["done"] is False for row in out["lessons"])


def test_completing_lessons_bumps_the_count_and_the_ids(base):
    status, state = call(base, "/api/lesson", {"id": "01-board"})
    assert status == 200
    status, out = call(base, "/api/move", {"gid": state["gid"], "uci": "a1a8"})
    assert status == 200 and out["lesson"]["done"] is True

    status, state = call(base, "/api/lesson", {"id": "05-rook"})
    assert status == 200
    status, out = call(base, "/api/move", {"gid": state["gid"], "uci": "d4h4"})
    assert status == 200 and out["lesson"]["done"] is True

    status, listing = call(base, "/api/lessons")
    progress = listing["progress"]
    assert progress["completed"] == 2
    assert progress["completed_ids"] == ["01-board", "05-rook"]
    assert progress["total"] == 24
    done = {row["id"] for row in listing["lessons"] if row["done"]}
    assert done == {"01-board", "05-rook"}


def test_lesson_14_stalemate_end_to_end(base):
    lesson = lessons.get("14-stalemate")
    assert lesson is not None
    board = chess.Board(lesson.fen)
    # a legal move that is *not* the taught one, to prove the API rejects it
    wrong = next(move.uci() for move in board.legal_moves
                 if move.uci() not in lesson.solutions)

    status, state = call(base, "/api/lesson", {"id": "14-stalemate"})
    assert status == 200
    assert state["lesson"]["id"] == "14-stalemate"
    before = state["fen"]

    status, out = call(base, "/api/move", {"gid": state["gid"], "uci": wrong})
    assert status == 400
    lesson_out = out["lesson"]
    assert lesson_out["correct"] is False
    assert lesson_out["expected"] is False
    assert lesson_out["hint"] is True
    assert lesson_out["done"] is False
    assert out["state"]["fen"] == before
    assert out["state"]["moves"] == []

    status, out = call(base, "/api/move",
                       {"gid": state["gid"], "uci": lesson.solutions[0]})
    assert status == 200
    assert out["lesson"]["correct"] is True and out["lesson"]["done"] is True
    assert out["over"] is True
    assert out["result"] == "1/2-1/2"
    after = chess.Board(out["fen"])
    assert after.is_stalemate() and not after.is_check()

    status, listing = call(base, "/api/lessons")
    assert listing["progress"]["completed"] == 1
    assert listing["progress"]["completed_ids"] == ["14-stalemate"]
    stored = json.loads(Path(server.LESSON_PROGRESS.path).read_text())
    assert stored["completed"] == ["14-stalemate"]
