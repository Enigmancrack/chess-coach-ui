"""ELO presets: engine limits, adaptive drift and the settings contract."""
from __future__ import annotations

import inspect
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import chess
import chesscoach.server as server
import pytest
from chesscoach import engine as engine_mod
from chesscoach.storage import LessonProgress


class RecordingEngine:
    """Fake that *does* accept the elo keyword so we can see it arrive."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int | None]] = []

    def analyse(self, board: chess.Board, depth: int = 10,
                multipv: int = 2) -> list[Any]:
        return []

    def play(self, board: chess.Board, level: int = 8,
             elo: int | None = None) -> chess.Move | None:
        self.calls.append((level, elo))
        return next(iter(board.legal_moves), None)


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


# ── engine side ────────────────────────────────────────────────────────────
def test_legacy_level_limits_are_untouched():
    skill, limit = engine_mod.level_limits(4)
    assert skill == 0 and limit.depth == 4
    skill, limit = engine_mod.level_limits(16)
    assert skill == 20 and limit.depth == 10
    assert engine_mod.level_limits(2) == engine_mod.level_limits(4)


def test_uci_limit_strength_from_1320_up():
    for elo in (1320, 1500, 1800, 2100, 2400):
        setup = engine_mod.elo_limits(elo)
        assert setup.options["UCI_LimitStrength"] is True
        assert setup.options["UCI_Elo"] == elo
        assert setup.skill is None
        assert setup.limit.depth is not None and setup.limit.depth > 4


def test_skill_tiers_below_the_uci_floor():
    assert engine_mod.elo_limits(800).skill == 0
    assert engine_mod.elo_limits(1000).skill == 2
    assert engine_mod.elo_limits(1060).skill == 2
    assert engine_mod.elo_limits(1200).skill == 3
    assert engine_mod.elo_limits(1319).skill == 4
    for elo in (800, 1000, 1200, 1319):
        setup = engine_mod.elo_limits(elo)
        assert setup.options["UCI_LimitStrength"] is False
        assert setup.options["Skill Level"] == setup.skill
        assert setup.limit.depth == 4          # depth cap keeps 800 blunder-prone


def test_elo_is_clamped_to_the_supported_range():
    assert engine_mod.elo_limits(400).elo == engine_mod.ELO_MIN
    assert engine_mod.elo_limits(400).skill == 0
    assert engine_mod.elo_limits(9000).elo == engine_mod.ELO_MAX
    assert 0 <= engine_mod.elo_limits(9000).options["UCI_Elo"] <= engine_mod.ELO_UCI_MAX


def test_play_move_passes_elo_only_when_supported(fake_engine):
    board = chess.Board()
    move = engine_mod.play_move(fake_engine, board, 8, 1800)
    assert move is not None and move in board.legal_moves  # fake has no elo kwarg
    recording = RecordingEngine()
    engine_mod.play_move(recording, board, 8, 1800)
    engine_mod.play_move(recording, board, 8, None)
    assert recording.calls == [(8, 1800), (8, None)]


def test_stockfish_play_accepts_an_elo_keyword():
    params = inspect.signature(engine_mod.StockfishEngine.play).parameters
    assert "elo" in params


# ── settings contract ──────────────────────────────────────────────────────
def test_settings_payload_exposes_the_elo_block(base):
    status, out = call(base, "/api/settings")
    assert status == 200
    assert out["elo"] is None
    assert out["elo_effective"] is None
    assert out["elo_presets"] == [800, 1000, 1200, 1500, 1800, 2100]
    assert out["adaptive"] is False
    assert out["voice"] is False
    assert out["voice_volume"] == 0.8


def test_posting_elo_and_adaptive_persists_in_settings(base):
    status, out = call(base, "/api/settings",
                       {"elo": 1500, "adaptive": True, "voice": True,
                        "voice_volume": 0.35})
    assert status == 200
    assert out["elo"] == 1500
    assert out["elo_effective"] == 1500
    assert out["adaptive"] is True
    assert out["voice"] is True
    assert out["voice_volume"] == 0.35

    status, out = call(base, "/api/settings")
    assert out["elo"] == 1500 and out["adaptive"] is True
    assert out["voice"] is True

    status, out = call(base, "/api/settings", {"elo": None})
    assert status == 200 and out["elo"] is None and out["elo_effective"] is None


def test_bad_settings_are_rejected_without_side_effects(base):
    call(base, "/api/settings", {"elo": 1200})
    status, out = call(base, "/api/settings", {"elo": 5000})
    assert status == 400 and "800" in out["error"]
    status, out = call(base, "/api/settings", {"voice_volume": 3})
    assert status == 400
    status, out = call(base, "/api/settings", {"lang": "de"})
    assert status == 400
    status, out = call(base, "/api/settings")
    assert out["elo"] == 1200
    assert out["voice_volume"] == 0.8


def test_elo_accepts_a_numeric_string(base):
    status, out = call(base, "/api/settings", {"elo": "1800"})
    assert status == 200 and out["elo"] == 1800


def test_new_game_carries_the_effective_elo(base):
    call(base, "/api/settings", {"elo": 1500})
    status, state = call(base, "/api/new",
                         {"color": "white", "base": 60, "inc": 0})
    assert status == 200
    assert state["elo"] == 1500

    call(base, "/api/settings", {"elo": None})
    status, state = call(base, "/api/new",
                         {"color": "white", "base": 60, "inc": 0})
    assert status == 200 and state["elo"] is None


# ── adaptive mode ──────────────────────────────────────────────────────────
def test_adaptive_steps_and_clamping(monkeypatch):
    monkeypatch.setattr(server, "SETTINGS", {
        "lang": "cs", "elo": 1200, "elo_adaptive": 1200, "adaptive": True,
        "voice": False, "voice_volume": 0.8,
    })
    assert server.effective_elo() == 1200
    server.adapt_elo("1-0", "white")
    assert server.settings_payload()["elo_effective"] == 1260
    server.adapt_elo("1/2-1/2", "white")
    assert server.settings_payload()["elo_effective"] == 1290
    server.adapt_elo("0-1", "white")
    assert server.settings_payload()["elo_effective"] == 1250

    server.SETTINGS["elo_adaptive"] = 2100
    server.adapt_elo("1-0", "white")
    assert server.settings_payload()["elo_effective"] == 2100    # clamped up
    server.SETTINGS["elo_adaptive"] = 800
    server.adapt_elo("0-1", "white")
    assert server.settings_payload()["elo_effective"] == 800     # clamped down

    server.SETTINGS["elo_adaptive"] = 1000
    server.adapt_elo("0-1", "black")                             # black won
    assert server.settings_payload()["elo_effective"] == 1060


def test_manual_preset_wins_when_adaptive_is_off(monkeypatch):
    monkeypatch.setattr(server, "SETTINGS", {
        "lang": "cs", "elo": 1500, "elo_adaptive": 900, "adaptive": False,
        "voice": False, "voice_volume": 0.8,
    })
    assert server.effective_elo() == 1500
    assert server.settings_payload()["elo_effective"] == 1500


def test_no_adaptive_without_a_preset(monkeypatch):
    monkeypatch.setattr(server, "SETTINGS", {
        "lang": "cs", "elo": None, "elo_adaptive": None, "adaptive": True,
        "voice": False, "voice_volume": 0.8,
    })
    assert server.effective_elo() is None
    server.adapt_elo("1-0", "white")
    assert server.SETTINGS["elo_adaptive"] is None


def test_adaptive_floor_and_ceiling():
    assert server.ELO_ADAPT_MIN == 800
    assert server.ELO_ADAPT_MAX == 2100


def test_adaptive_step_happens_once_per_game():
    class Dummy:
        elo_settled = False

    server.SETTINGS.update({"elo": 1200, "elo_adaptive": 1200,
                            "adaptive": True})
    game = Dummy()
    state = {"over": True, "result": "1-0", "my_color": "white"}
    server.maybe_adapt(game, state)
    server.maybe_adapt(game, state)
    assert server.settings_payload()["elo_effective"] == 1260
    server.SETTINGS.update({"elo": None, "elo_adaptive": None,
                            "adaptive": False})


def test_resigning_a_game_adapts_the_rating(base):
    call(base, "/api/settings", {"elo": 1200, "adaptive": True})
    status, state = call(base, "/api/new",
                         {"color": "white", "base": 60, "inc": 0})
    assert status == 200 and state["elo"] == 1200
    status, out = call(base, "/api/resign", {"gid": state["gid"]})
    assert status == 200 and out["over"] is True
    status, settings = call(base, "/api/settings")
    assert settings["elo_effective"] == 1160          # loss costs 40
    assert settings["elo"] == 1200                   # the preset itself stays


def test_lessons_never_touch_the_adaptive_rating(base):
    call(base, "/api/settings", {"elo": 1200, "adaptive": True})
    status, state = call(base, "/api/lesson", {"id": "01-board"})
    assert status == 200 and state["lesson"]["id"] == "01-board"
    call(base, "/api/move", {"gid": state["gid"], "uci": "a1a8"})
    status, settings = call(base, "/api/settings")
    assert settings["elo_effective"] == 1200


# ── adaptive settlement for a bot-delivered result ─────────────────────────
#: White (the player) to move; after any pawn move black plays Qe1# on the back
#: rank.  The game therefore ends inside the bot thread, i.e. it only becomes
#: visible through a later GET /api/state — exactly the path that used to leave
#: the adaptive rating untouched.
BOT_MATE_FEN = "4q1k1/8/8/8/8/8/P5PP/7K w - - 0 1"
BOT_MATE_UCI = "e8e1"


class BotMateEngine:
    """Deterministic bot: the back-rank mate when it exists, else any legal move."""

    def __init__(self, mate: str = BOT_MATE_UCI) -> None:
        self.mate = chess.Move.from_uci(mate)
        self.calls: list[tuple[int, int | None]] = []

    def analyse(self, board: chess.Board, depth: int = 10,
                multipv: int = 2) -> list[Any]:
        return []

    def play(self, board: chess.Board, level: int = 8,
             elo: int | None = None) -> chess.Move | None:
        self.calls.append((level, elo))
        if self.mate in board.legal_moves:
            return self.mate
        return next(iter(board.legal_moves), None)


def game_lost_to_a_bot_mate(base: str, monkeypatch) -> str:
    """Start a fresh game, lose it to the bot's mate, return the gid."""
    mate_engine = BotMateEngine()
    monkeypatch.setattr(server, "ENGINE", mate_engine)
    status, state = call(base, "/api/new",
                         {"color": "white", "fen": BOT_MATE_FEN, "base": 60, "inc": 0})
    assert status == 200, state
    gid = state["gid"]
    status, out = call(base, "/api/move", {"gid": gid, "uci": "a2a3"})
    assert status == 200 and out["over"] is False, out
    game = server.GAMES[gid]
    assert game.wait_bot(10), "bot thread did not finish"
    assert mate_engine.calls, "the bot never moved"
    return gid


def test_bot_mate_settles_the_adaptive_rating(base, monkeypatch):
    status, out = call(base, "/api/settings", {"elo": 1200, "adaptive": True})
    assert status == 200 and out["elo_effective"] == 1200
    gid = game_lost_to_a_bot_mate(base, monkeypatch)

    status, state = call(base, f"/api/state?gid={gid}")
    assert status == 200
    assert state["over"] is True and state["result"] == "0-1", state["result"]
    assert state["moves"][-1]["san"] == "Qe1#"

    status, settings = call(base, "/api/settings")
    assert settings["elo"] == 1200                   # the preset itself stays
    assert settings["elo_effective"] == 1160         # a loss costs 40


def test_state_poll_settles_exactly_once(base, monkeypatch):
    call(base, "/api/settings", {"elo": 1500, "adaptive": True})
    settled: list[tuple[str | None, str | None]] = []
    real = server.adapt_elo

    def spy(result: str | None, my_color: str | None) -> None:
        settled.append((result, my_color))
        real(result, my_color)

    monkeypatch.setattr(server, "adapt_elo", spy)
    gid = game_lost_to_a_bot_mate(base, monkeypatch)

    status, first = call(base, f"/api/state?gid={gid}")
    assert status == 200 and first["over"] is True
    status, second = call(base, f"/api/state?gid={gid}")
    assert status == 200 and second["over"] is True

    assert settled == [("0-1", "white")], settled   # one poll, one step
    assert server.GAMES[gid].elo_settled is True
    status, settings = call(base, "/api/settings")
    assert settings["elo_effective"] == 1460         # 1500 - 40, not 1420


def test_a_restored_finished_game_is_not_settled_again(base, monkeypatch):
    call(base, "/api/settings", {"elo": 1800, "adaptive": True})
    gid = game_lost_to_a_bot_mate(base, monkeypatch)
    status, _ = call(base, f"/api/state?gid={gid}")
    assert status == 200
    status, settings = call(base, "/api/settings")
    assert settings["elo_effective"] == 1760

    # Simulate a server restart: the live object is gone, only the snapshot is
    # left.  Reopening the finished game must not drift the rating again.
    with server.GAMES_LOCK:
        server.GAMES.pop(gid, None)
    status, state = call(base, f"/api/state?gid={gid}")
    assert status == 200 and state["over"] is True
    status, settings = call(base, "/api/settings")
    assert settings["elo_effective"] == 1760
