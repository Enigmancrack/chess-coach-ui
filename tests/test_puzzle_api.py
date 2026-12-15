"""HTTP tests for the puzzle deck, the avatar metadata and the new settings."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import chess
import pytest
from chesscoach import server
from chesscoach.puzzles import PuzzleDeck
from chesscoach.storage import LessonProgress, WebGameStore

START = chess.STARTING_FEN


def call(
    base: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    method: str | None = None,
    token: str | None = None,
    origin: str | None = None,
) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-Coach-Token"] = token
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


def game_record(gid: str = "g1") -> dict[str, Any]:
    return {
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


@pytest.fixture
def deck(tmp_path: Path) -> PuzzleDeck:
    return PuzzleDeck(tmp_path / "puzzles.json")


@pytest.fixture
def base(
    monkeypatch: pytest.MonkeyPatch, fake_engine: Any, tmp_path: Path, deck: PuzzleDeck
) -> Iterator[str]:
    monkeypatch.setenv("COACH_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(server, "ENGINE", fake_engine)
    monkeypatch.setattr(server, "WEB_STORE", WebGameStore(tmp_path / "web"))
    monkeypatch.setattr(server, "LESSON_PROGRESS", LessonProgress(tmp_path / "lessons.json"))
    monkeypatch.setattr(server, "PUZZLES", deck)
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


def seed_scan(base: str) -> dict[str, Any]:
    server.WEB_STORE.save(game_record())
    status, payload = call(base, "/api/puzzles/scan", {"lang": "cs"})
    assert status == 200
    return payload


def test_avatars_metadata(base: str) -> None:
    status, payload = call(base, "/api/avatars")
    assert status == 200
    assert isinstance(payload, list)
    ids = [row["id"] for row in payload]
    assert ids == ["viktor", "scholar", "coach"]
    for row in payload:
        assert row["file"].startswith("avatars/")
        assert row["thumb"].startswith("avatars/")
        assert row["label"]
        assert row["license"]


def test_scan_builds_deck_and_next(base: str) -> None:
    result = seed_scan(base)
    assert result["added"] >= 1
    assert result["scanned"] == 1

    status, payload = call(base, "/api/puzzles")
    assert status == 200
    assert payload["stats"]["total"] >= 1
    assert payload["stats"]["due"] >= 1
    assert payload["stats"]["by_source"]["game"] == 1
    card = next(row for row in payload["puzzles"] if row["source"] == "game")
    assert card["solution"] == "d2d4"
    assert card["source_label"]

    status, nxt = call(base, "/api/puzzles/next")
    assert status == 200
    assert nxt["puzzle"]["id"] == card["id"]
    state = nxt["state"]
    assert state["gid"]
    assert "d4" in state["legal"]["d2"]


def test_attempt_correct_and_wrong(base: str) -> None:
    seed_scan(base)
    _, deck_payload = call(base, "/api/puzzles")
    card = next(row for row in deck_payload["puzzles"] if row["source"] == "game")

    status, wrong = call(
        base, "/api/puzzles/attempt", {"id": card["id"], "uci": "a2a3", "lang": "cs"}
    )
    assert status == 200
    assert wrong["correct"] is False
    assert wrong["played_san"] == "a3"
    assert wrong["best_san"] == "d4"
    assert "d4" in wrong["text"]
    assert wrong["puzzle"]["attempts"] == 1

    status, right = call(
        base, "/api/puzzles/attempt", {"id": card["id"], "uci": "d2d4", "lang": "cs"}
    )
    assert status == 200
    assert right["correct"] is True
    assert right["puzzle"]["solved"] is True
    assert right["puzzle"]["attempts"] == 2

    _, after = call(base, "/api/puzzles")
    assert after["stats"]["solved"] == 1
    status, missing = call(base, "/api/puzzles/attempt", {"id": "nope", "uci": "d2d4"})
    assert status == 404
    status, invalid = call(base, "/api/puzzles/attempt", {"id": card["id"], "uci": "zzzz"})
    assert status == 400


def test_puzzle_board_uses_the_move_pipeline(base: str) -> None:
    seed_scan(base)
    _, nxt = call(base, "/api/puzzles/next")
    gid = nxt["state"]["gid"]
    assert nxt["state"]["mode"] == "puzzle"
    assert nxt["state"]["can_move"] is True

    status, out = call(base, "/api/move", {"gid": gid, "uci": "d2d4", "lang": "cs"})
    assert status == 200
    assert out["puzzle"]["correct"] is True
    assert out["puzzle"]["solved"] is True
    assert out["puzzle"]["best_san"] == "d4"

    _, deck_payload = call(base, "/api/puzzles")
    assert deck_payload["stats"]["solved"] == 1
    game_card = next(row for row in deck_payload["puzzles"] if row["source"] == "game")
    assert game_card["attempts"] == 1


def test_delete_removes_card(base: str) -> None:
    seed_scan(base)
    _, deck_payload = call(base, "/api/puzzles")
    pid = deck_payload["puzzles"][0]["id"]
    status, payload = call(base, f"/api/puzzles/{pid}", method="DELETE")
    assert status == 200 and payload["ok"] is True
    status, _ = call(base, f"/api/puzzles/{pid}", method="DELETE")
    assert status == 404


def test_puzzle_endpoints_need_the_token(base: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "TOKEN", "s3cret")
    status, _ = call(base, "/api/puzzles")
    assert status == 401
    status, _ = call(base, "/api/puzzles", token="s3cret")
    assert status == 200
    status, _ = call(base, "/api/puzzles/scan", {"lang": "cs"})
    assert status == 401


def test_puzzle_post_rejects_foreign_origin(base: str) -> None:
    status, payload = call(
        base, "/api/puzzles/scan", {"lang": "cs"}, origin="http://evil.example"
    )
    assert status == 403
    assert payload["error"]


def test_settings_expose_speech_avatar_and_bubble(base: str) -> None:
    status, settings = call(base, "/api/settings")
    assert status == 200
    assert settings["voice"] is True  # default even with a minimal SETTINGS dict
    assert settings["speech_mode"] == "every_move"
    assert settings["avatar"] == "viktor"
    assert settings["bubble"] is True
    assert settings["puzzle_hint"] is True
    assert settings["avatar_ids"] == ["viktor", "scholar", "coach"]

    status, updated = call(
        base,
        "/api/settings",
        {"speech_mode": "teaching", "avatar": "viktor", "bubble": False, "puzzle_hint": False},
    )
    assert status == 200
    assert updated["speech_mode"] == "teaching"
    assert updated["avatar"] == "viktor"
    assert updated["bubble"] is False
    assert updated["puzzle_hint"] is False

    status, rejected = call(base, "/api/settings", {"speech_mode": "shout"})
    assert status == 400 and rejected["error"] == server.i18n.t("errors.speech_mode_invalid", "cs")
    status, rejected = call(base, "/api/settings", {"avatar": "../etc/passwd"})
    assert status == 400 and rejected["error"] == server.i18n.t("errors.avatar_invalid", "cs")
    status, rejected = call(base, "/api/settings", {"avatar": "zzz"})
    assert status == 400 and rejected["error"] == server.i18n.t("errors.avatar_invalid", "cs")
    _, after = call(base, "/api/settings")
    assert after["avatar"] == "viktor"


def test_known_avatar_ids_are_accepted(base: str) -> None:
    for avatar in server.AVATAR_IDS:
        status, updated = call(base, "/api/settings", {"avatar": avatar})
        assert status == 200
        assert updated["avatar"] == avatar


def test_speech_mode_stored_junk_normalises_to_every_move(monkeypatch: pytest.MonkeyPatch) -> None:
    """A junk value that predates validation must not leak `teaching` to clients."""
    for junk in ("shout", "", "  ", "42", None, "Teaching  "):
        monkeypatch.setitem(server.SETTINGS, "speech_mode", junk)
        expected = "teaching" if junk == "Teaching  " else "every_move"
        assert server.speech_mode() == expected
        assert server.settings_payload("cs")["speech_mode"] == expected
    for good in ("teaching", "off", "every_move"):
        monkeypatch.setitem(server.SETTINGS, "speech_mode", good)
        assert server.speech_mode() == good
        assert server.settings_payload("cs")["speech_mode"] == good


def test_default_settings_match_the_1_2_0_contract() -> None:
    """The spec defaults survive an untouched module (no fixture patching)."""
    assert server.SETTINGS["voice"] is True
    assert server.SETTINGS["avatar"] == "viktor"
    assert server.SETTINGS["speech_mode"] == "every_move"
    assert server.SETTINGS["bubble"] is True
    assert server.SETTINGS["puzzle_hint"] is True
    # junk values in a hand-edited settings file fall back to the spec defaults
    assert server.avatar_id() == "viktor"
    assert server.speech_mode() == "every_move"
    assert server.SETTINGS["avatar"] in server.AVATAR_IDS


def test_empty_deck_reports_nothing(base: str) -> None:
    status, payload = call(base, "/api/puzzles")
    assert status == 200
    assert payload["stats"] == {
        "total": 0,
        "solved": 0,
        "due": 0,
        "learning": 0,
        "by_source": {"game": 0, "lesson": 0},
        "by_verdict": {},
    }
    assert payload["puzzles"] == []
    status, nxt = call(base, "/api/puzzles/next")
    assert status == 200 and nxt["puzzle"] is None
    status, _ = call(base, "/api/puzzles/deadbeef")
    assert status == 404


def test_lesson_wrong_answer_becomes_a_puzzle(base: str) -> None:
    status, started = call(base, "/api/lesson", {"id": "01-board", "lang": "cs"})
    assert status == 200
    gid = started["gid"]
    status, out = call(base, "/api/move", {"gid": gid, "uci": "zzzz", "lang": "cs"})
    assert status == 400
    state = server.LESSON_PROGRESS.task_state("01-board", 0)
    assert state["wrong"] == 1
    assert state["solved"] is False

    status, scanned = call(base, "/api/puzzles/scan", {"lang": "cs"})
    assert status == 200
    _, deck_payload = call(base, "/api/puzzles")
    lesson_cards = [
        card for card in deck_payload["puzzles"] if card["source"] == "lesson"
    ]
    assert lesson_cards
    assert any(card["origin"] == "01-board" for card in lesson_cards)
    assert chess.Board(lesson_cards[0]["fen"]).is_valid()
