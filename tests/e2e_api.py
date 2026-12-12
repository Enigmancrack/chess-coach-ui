"""End-to-end API exercise for chess-coach-ui. Prints evidence, exits non-zero on failure."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def call(base: str, path: str, body: dict | None = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        base + path,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            content_type = response.headers.get("content-type", "")
            if "json" in content_type:
                return response.status, json.loads(raw)
            return response.status, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return exc.code, json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode()


def fetch(base: str, path: str) -> tuple[int, str, bytes]:
    """Raw GET: status, content type and bytes (static assets, not JSON)."""
    try:
        with urllib.request.urlopen(base + path, timeout=30) as response:
            return response.status, response.headers.get("content-type", ""), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("content-type", ""), exc.read()


def wait_bot(base: str, gid: str, plies: int, timeout: float = 15.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status, state = call(base, f"/api/state?gid={gid}")
        assert status == 200, state
        if len(state["moves"]) >= plies and not state["thinking"]:
            return state
        time.sleep(0.15)
    raise AssertionError(f"bot did not reach {plies} plies")


def main() -> int:
    port = free_port()
    # Isolated data dir: lesson progress must start empty and never touch the
    # operator's real ~/.chess_coach_games.
    data_dir = tempfile.mkdtemp(prefix="chess-e2e-")
    process = subprocess.Popen(
        [sys.executable, "-m", "chesscoach.server", "--port", str(port)],
        cwd=ROOT,
        env={**os.environ, "COACH_DATA_DIR": data_dir},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                status, health = call(base, "/api/health")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise AssertionError("server did not start")
        print("HEALTH", health)
        status, themes = call(base, "/api/themes")
        print(
            "THEMES",
            status,
            "boards",
            len(themes["boards"]),
            "pieces",
            len(themes["pieces"]),
            "sounds",
            themes["sounds"],
        )
        assert len(themes["boards"]) >= 9 and len(themes["pieces"]) >= 8

        # ── white game, clock drain, move + bot reply, takeback ────────────
        status, state = call(
            base,
            "/api/new",
            {
                "color": "white",
                "base": 60,
                "inc": 1,
                "level": 4,
                "mode": "training",
                "player": "e2e",
            },
        )
        assert status == 200, state
        gid = state["gid"]
        print(
            "NEW WHITE",
            state["my_color"],
            state["time_control"],
            "legal origins",
            len(state["legal"]),
        )
        assert state["my_color"] == "white" and "e2" in state["legal"]
        before = state["clocks"]["white"]
        time.sleep(1.2)
        status, state = call(base, f"/api/state?gid={gid}")
        after = state["clocks"]["white"]
        print(f"CLOCK white {before} -> {after} (drained {before - after:.2f}s)")
        assert before - after > 0.8

        status, out = call(base, "/api/move", {"gid": gid, "uci": "e2e4"})
        assert status == 200, out
        print("PLAYER e4", "note", out["note"]["verdict"], "-", out["note"]["text"][:70])
        assert out["moves"][0]["san"] == "e4"
        state = wait_bot(base, gid, 2)
        print("BOT REPLY", state["moves"][-1]["san"], "plies", len(state["moves"]))
        status, state = call(base, "/api/takeback", {"gid": gid})
        assert status == 200, state
        print(
            "TAKEBACK plies",
            len(state["moves"]),
            "turn",
            state["turn"],
            "e2 legal",
            "e2" in state["legal"],
        )
        assert state["moves"] == [] and state["turn"] == "white"

        # ── illegal move never a false illegal from our side ───────────────
        status, out = call(base, "/api/move", {"gid": gid, "uci": "e2e5"})
        print("ILLEGAL", status, out["error"], "has legal", "e2" in out.get("legal", {}))
        assert status == 400 and "e2" in out["legal"]

        # ── black game, bot opens, player replies ─────────────────────────
        status, state = call(
            base,
            "/api/new",
            {
                "color": "black",
                "base": 180,
                "inc": 2,
                "level": 4,
                "mode": "training",
                "player": "e2e",
            },
        )
        gid_black = state["gid"]
        state = wait_bot(base, gid_black, 1)
        print(
            "NEW BLACK",
            state["my_color"],
            "bot opened",
            state["moves"][0]["san"],
            "legal",
            len(state["legal"]),
        )
        assert state["my_color"] == "black" and state["turn"] == "black"
        status, out = call(base, "/api/move", {"gid": gid_black, "uci": "a7a6"})
        assert status == 200, out
        state = wait_bot(base, gid_black, 3)
        print("BLACK PLAYED", state["moves"][-2]["san"], "bot", state["moves"][-1]["san"])

        # ── back-rank queen capture with a stray promotion letter ─────────
        fen = "3qk3/8/8/8/8/8/8/3QK3 w - - 0 1"
        status, state = call(
            base,
            "/api/new",
            {
                "color": "white",
                "base": 300,
                "inc": 0,
                "level": 4,
                "mode": "training",
                "player": "e2e",
                "fen": fen,
            },
        )
        gid_cap = state["gid"]
        print("CUSTOM FEN", state["fen"], "legal d1", state["legal"].get("d1"))
        status, out = call(base, "/api/move", {"gid": gid_cap, "uci": "d1d8q"})
        assert status == 200, out
        print(
            "BACK RANK",
            out["moves"][0]["uci"],
            out["moves"][0]["san"],
            "capture",
            out["moves"][0]["flags"]["capture"],
            "check",
            out["moves"][0]["flags"]["check"],
        )
        assert out["moves"][0]["uci"] == "d1d8"
        state = wait_bot(base, gid_cap, 2)
        print("BACK RANK BOT", state["moves"][-1]["san"])

        # ── review on the capture game ─────────────────────────────────────
        status, payload = call(base, "/api/review", {"gid": gid_cap})
        print("REVIEW START", status, payload["status"])
        for _ in range(120):
            status, payload = call(base, f"/api/review?gid={gid_cap}")
            if payload["status"] != "running":
                break
            time.sleep(0.2)
        assert payload["status"] == "ready", payload
        report = payload["report"]
        print(
            "REVIEW READY accuracy",
            report["accuracy"],
            "counts",
            report["counts"],
            "avg_loss",
            report["avg_loss"],
            "plies",
            len(report["plies"]),
            "evals",
            len(report["evals"]),
        )
        assert report["moves"] >= 1 and report["plies"]
        assert report["plies"][0]["best_uci"]

        status, pgn = call(base, f"/api/pgn?gid={gid_cap}")
        assert status == 200 and "1. Qxd8" in pgn
        moves = [line for line in pgn.splitlines() if line.strip() and not line.startswith("[")]
        print("PGN", " ".join(moves)[:220])

        # ── resign ends a game ────────────────────────────────────────────
        status, out = call(base, "/api/resign", {"gid": gid_black})
        print("RESIGN", out["over"], out["result"])
        assert out["over"] and out["result"] == "1-0"

        # ── 1.1.0 lessons: list, detail, wrong move, canonical solution ────
        status, listing = call(base, "/api/lessons")
        progress = listing["progress"]
        print(
            "LESSONS",
            status,
            "count",
            len(listing["lessons"]),
            "completed",
            progress["completed"],
            "total",
            progress["total"],
        )
        assert status == 200
        assert len(listing["lessons"]) == 24
        assert isinstance(progress["completed"], int) and not isinstance(
            progress["completed"], bool
        ), progress
        assert progress["total"] == 24 and progress["completed"] == 0
        first = listing["lessons"][0]
        assert first["id"] == "01-board" and first["order"] == 1 and first["done"] is False
        assert {"id", "order", "category", "goal", "teaches", "done"} <= set(first)

        status, detail = call(base, "/api/lessons/01-board")
        print(
            "LESSON DETAIL",
            status,
            detail["lesson"]["id"],
            "theory",
            len(detail["theory"]),
            "legal",
            len(detail["state"]["legal"]),
        )
        assert status == 200
        assert detail["lesson"]["id"] == "01-board" and detail["lesson"]["hint"]
        assert detail["state"]["fen"].startswith("6k1/8/8/8")
        assert isinstance(detail["theory"], str) and detail["theory"].strip()

        status, lesson = call(base, "/api/lesson", {"id": "01-board"})
        assert status == 200, lesson
        lgid = lesson["gid"]
        print(
            "LESSON START",
            status,
            lesson["lesson"]["id"],
            "order",
            lesson["lesson"]["order"],
            "hint",
            lesson["lesson"]["hint"][:40],
        )
        assert lesson["lesson"]["order"] == 1
        fen_before = lesson["fen"]
        status, out = call(base, "/api/move", {"gid": lgid, "uci": "a1a2"})
        assert "state" in out and "lesson" in out, out
        print(
            "LESSON WRONG",
            status,
            "correct",
            out["lesson"]["correct"],
            "expected",
            out["lesson"]["expected"],
            "hint",
            out["lesson"]["hint"],
            "moves",
            out["state"]["moves"],
        )
        assert status == 400 and out["lesson"]["correct"] is False
        assert out["lesson"]["expected"] is False and out["lesson"]["hint"] is True
        assert out["state"]["moves"] == [] and out["state"]["fen"] == fen_before

        status, out = call(base, "/api/move", {"gid": lgid, "uci": "a1a8"})
        print(
            "LESSON SOLVED",
            status,
            out["moves"][-1]["san"],
            "correct",
            out["lesson"]["correct"],
            "done",
            out["lesson"]["done"],
        )
        assert status == 200 and out["lesson"]["correct"] is True
        assert out["lesson"]["done"] is True
        status, listing = call(base, "/api/lessons")
        progress = listing["progress"]
        print(
            "LESSON PROGRESS",
            progress["completed"],
            "/",
            progress["total"],
            progress.get("completed_ids"),
        )
        assert progress["completed"] == 1 and progress["total"] == 24
        assert "01-board" in progress.get("completed_ids", [])

        # ── ELO presets and the ELO the engine actually plays at ───────────
        status, settings = call(base, "/api/settings")
        print(
            "SETTINGS",
            status,
            "presets",
            settings["elo_presets"],
            "elo",
            settings["elo"],
            "effective",
            settings["elo_effective"],
        )
        assert status == 200
        assert settings["elo_presets"] == [800, 1000, 1200, 1500, 1800, 2100]
        assert settings["elo_effective"] == settings["elo"]
        status, settings = call(base, "/api/settings", {"elo": 1500, "adaptive": False})
        print(
            "SETTINGS ELO",
            status,
            "elo",
            settings["elo"],
            "effective",
            settings["elo_effective"],
        )
        assert status == 200 and settings["elo"] == 1500
        assert settings["elo_effective"] == 1500

        # ── TTS assets are served by the local process, no network ─────────
        status, content_type, raw = fetch(base, "/tts/manifest.json")
        manifest = json.loads(raw)
        print(
            "TTS MANIFEST",
            status,
            content_type,
            "voice",
            manifest["voice"],
            "intents",
            len(manifest["clips"]),
        )
        assert status == 200 and "json" in content_type
        assert manifest["voice"] == "cs-CZ-AntoninNeural"
        clip = manifest["clips"]["move.best"][0]
        status, content_type, raw = fetch(base, "/" + clip)
        print("TTS CLIP", status, content_type, clip, len(raw), "bytes")
        assert status == 200 and content_type.startswith("audio/mpeg"), content_type
        assert len(raw) > 512

        print("E2E OK")
        return 0
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        print("SERVER LOG:", output.strip().splitlines()[:3])
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
