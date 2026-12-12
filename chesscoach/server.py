"""Local HTTP API + static file server for the chess coach.

Standard library only.  The server owns the game (board, clocks, bot replies)
and the browser is a thin, forgiving client.  It binds to loopback by default.
When it is started on another interface a bearer token is required: either set
``COACH_TOKEN``/``--token`` or let the server print a fresh one at startup.
"""

from __future__ import annotations

import argparse
import contextlib
import ipaddress
import json
import os
import random
import secrets
import shutil
import signal
import socket
import sys
import threading
import time
import uuid
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import chess

from . import __version__, i18n, importer
from . import game as game_mod
from . import lessons as lesson_data
from .android_engine import AndroidEngine
from .engine import DEFAULT_STOCKFISH, StockfishEngine
from .storage import LessonProgress, WebGameStore

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
STOCKFISH: str = os.environ.get("COACH_STOCKFISH") or DEFAULT_STOCKFISH
MAX_BODY = 64 * 1024
MAX_GAMES = 40

ANDROID = os.environ.get("COACH_ANDROID_ENGINE") == "1"

if ANDROID:
    ENGINE: Any = AndroidEngine()
else:
    ENGINE = StockfishEngine(STOCKFISH)
GAMES: dict[str, Any] = {}
GAMES_LOCK = threading.Lock()
RESTORE_LOCK = threading.Lock()
WEB_STORE = WebGameStore()
LESSON_PROGRESS = LessonProgress()
# Server-wide default language; per-request `lang` (query/body) wins.
SETTINGS: dict[str, Any] = {
    "lang": i18n.resolve(),
    "elo": None,  # None = full strength (no ELO limiting)
    "elo_adaptive": None,  # what adaptive play has drifted to, clamped 800-2100
    "adaptive": False,
    "voice": False,
    "voice_volume": 0.8,
}
#: Presets the UI offers; anything in 800-2400 is accepted from the client.
ELO_PRESETS = (800, 1000, 1200, 1500, 1800, 2100)
ELO_ADAPT_MIN = 800
ELO_ADAPT_MAX = 2100
ELO_ADAPT_WIN = 60
ELO_ADAPT_DRAW = 30
ELO_ADAPT_LOSS = -40
# Empty means "no authentication" (loopback default).  Any non-empty value is
# a bearer token required by every mutating API call and every game payload.
TOKEN: str = ""


def current_lang() -> str:
    return str(SETTINGS["lang"])


def body_lang(body: dict[str, Any]) -> str:
    value = body.get("lang")
    if isinstance(value, str) and i18n.is_lang(value):
        return value
    return current_lang()


# ── persistence ────────────────────────────────────────────────────────────


def save_web_game(game: Any) -> None:
    """Change callback owned by Game: one atomic JSON file per live game."""
    WEB_STORE.save(game.to_record())


def engine_path(path: str | None = None) -> str:
    """Absolute Stockfish path; a bare command name is looked up on PATH."""
    candidate = path or STOCKFISH
    if Path(candidate).exists():
        return str(Path(candidate).resolve())
    found = shutil.which(candidate)
    return found or candidate


def engine_present(path: str | None = None) -> bool:
    resolved = engine_path(path)
    return Path(resolved).is_file() and os.access(resolved, os.X_OK)


def web_summary(record: dict[str, Any]) -> dict[str, Any]:
    review = record.get("review")
    report = review.get("report") if isinstance(review, dict) else None
    accuracy = report.get("accuracy") if isinstance(report, dict) else None
    status = review.get("status") if isinstance(review, dict) else None
    created = record.get("created")
    stamp = ""
    if isinstance(created, (int, float)):
        try:
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(created)))
        except (TypeError, ValueError, OSError):
            stamp = ""
    return {
        "id": record.get("id") or record.get("gid"),
        "gid": record.get("id") or record.get("gid"),
        "kind": "web",
        "player": record.get("player") or "me",
        "my_color": record.get("my_color") or "white",
        "opponent": "",
        "opponent_rating": None,
        "mode": record.get("mode") or "training",
        "level": record.get("level") or 8,
        "moves": len(record.get("moves") or []),
        "result": record.get("result") or "*",
        "result_label": record.get("result") or "*",
        "over": bool(record.get("over")),
        "review_status": status or "idle",
        "accuracy": accuracy,
        "eval_source": "engine",
        "date": stamp,
        "saved_at": record.get("saved_at"),
        "time_control": f"{record.get('base') or 600}+{record.get('inc') or 0}",
    }


def get_game(gid: str) -> Any | None:
    with GAMES_LOCK:
        cached = GAMES.get(gid)
    if cached is not None:
        return cached
    # Restoring spawns a bot thread; serialise so two requests cannot restore
    # the same snapshot into two live games.
    with RESTORE_LOCK:
        with GAMES_LOCK:
            cached = GAMES.get(gid)
        if cached is not None:
            return cached
        # A live web game survives restarts: restore it from its snapshot and
        # let the clock / bot continue from the position that was saved.
        record = WEB_STORE.get(gid)
        if record is not None:
            try:
                game = game_mod.Game.from_record(record, ENGINE, lang=None, on_change=save_web_game)
            except (ValueError, KeyError) as exc:
                print(f"chess-coach: cannot restore {gid}: {exc}", file=sys.stderr, flush=True)
            else:
                # A finished game comes back already settled: its adaptive step
                # was (or should have been) counted before the restart, so a
                # restore must never apply it a second time.
                if bool(record.get("over")):
                    game.elo_settled = True
                put_game(gid, game)
                return game
        # An imported game lives on disk: reopening it after a restart must
        # work from the listing alone, without importing it again.
        record = importer.get(gid)
        if record is None:
            return None
        imported = game_mod.ImportedGame(record, ENGINE, lang=current_lang())
        put_game(gid, imported)
        return imported


def put_game(gid: str, game: Any) -> None:
    with GAMES_LOCK:
        GAMES[gid] = game
        while len(GAMES) > MAX_GAMES:
            oldest = next((key for key in GAMES if key != gid), None)
            if oldest is None:
                break
            GAMES.pop(oldest, None)


def themes() -> dict[str, Any]:
    base = STATIC / "vendor" / "chesscom"
    boards = sorted(p.stem for p in (base / "boards").glob("*.png"))
    pieces_dir = base / "pieces"
    pieces = (
        sorted(d.name for d in pieces_dir.iterdir() if d.is_dir()) if pieces_dir.is_dir() else []
    )
    sound_dir = STATIC / "vendor" / "sounds"
    sounds = sorted({p.name.split("-", 1)[0] for p in sound_dir.glob("*.mp3")})
    return {"boards": boards, "pieces": pieces, "sounds": sounds}


def _int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


# ── ELO presets and adaptive mode ──────────────────────────────────────────
def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("1", "true", "on", "yes"):
            return True
        if text in ("0", "false", "off", "no", ""):
            return False
    return default


def voice_volume() -> float:
    try:
        value = float(SETTINGS.get("voice_volume", 0.8))
    except (TypeError, ValueError):
        return 0.8
    return max(0.0, min(1.0, value))


def effective_elo() -> int | None:
    """The ELO the bot actually plays at right now (None = unlimited).

    With adaptive mode off the manual preset wins; with it on, the drifted value
    is used so the next ``/api/new`` meets the learner where they are.
    """
    elo = SETTINGS.get("elo")
    if not isinstance(elo, int) or isinstance(elo, bool):
        return None
    if not _as_bool(SETTINGS.get("adaptive")):
        return elo
    adaptive = SETTINGS.get("elo_adaptive")
    if not isinstance(adaptive, int) or isinstance(adaptive, bool):
        adaptive = elo
    return max(ELO_ADAPT_MIN, min(ELO_ADAPT_MAX, adaptive))


def adapt_elo(result: str | None, my_color: str | None) -> None:
    """After a finished game: win/loss/draw nudges the adaptive rating."""
    if not _as_bool(SETTINGS.get("adaptive")) or not result or result == "*":
        return
    current = effective_elo()
    if current is None:
        return
    if result == "1/2-1/2":
        delta = ELO_ADAPT_DRAW
    elif (result == "1-0") == (my_color != "black"):
        delta = ELO_ADAPT_WIN
    else:
        delta = ELO_ADAPT_LOSS
    SETTINGS["elo_adaptive"] = max(ELO_ADAPT_MIN, min(ELO_ADAPT_MAX, current + delta))


def maybe_adapt(game: Any, state: dict[str, Any]) -> None:
    """Apply the adaptive step once per finished game (not on every poll)."""
    if getattr(game, "elo_settled", False):
        return
    if not state.get("over"):
        return
    game.elo_settled = True
    adapt_elo(state.get("result"), state.get("my_color"))


def settings_payload(lang: str | None = None) -> dict[str, Any]:
    text = lang or current_lang()
    return {
        "lang": text,
        "langs": list(i18n.LANGS),
        "labels": i18n.category_labels(text),
        "ui": i18n.ui_labels(text),
        "plurals": i18n.plural_forms(text),
        "version": __version__,
        "auth_required": bool(TOKEN),
        "elo": SETTINGS.get("elo"),
        "adaptive": _as_bool(SETTINGS.get("adaptive")),
        "voice": _as_bool(SETTINGS.get("voice")),
        "voice_volume": voice_volume(),
        "elo_presets": list(ELO_PRESETS),
        "elo_effective": effective_elo(),
    }


def update_settings(body: dict[str, Any], lang: str) -> dict[str, Any]:
    """Validate and apply a settings POST; ValueError carries the UI message.

    Everything is parsed before anything is written, so a rejected volume never
    leaves a half-applied ELO behind.
    """
    lang_value: str | None = None
    elo: int | None = None
    elo_changed = False
    if "lang" in body:
        value = body.get("lang")
        if not i18n.is_lang(value):
            raise ValueError(i18n.t("errors.unknown_language", lang, value=value))
        lang_value = value
    if "elo" in body:
        raw = body.get("elo")
        elo_changed = True
        if raw is None or raw == "":
            elo = None
        else:
            if isinstance(raw, bool):
                raise ValueError(i18n.t("errors.elo_invalid", lang))
            try:
                elo = int(raw)
            except (TypeError, ValueError):
                raise ValueError(i18n.t("errors.elo_invalid", lang)) from None
            if not 800 <= elo <= 2400:
                raise ValueError(i18n.t("errors.elo_invalid", lang))
    adaptive = _as_bool(body.get("adaptive")) if "adaptive" in body else None
    voice = _as_bool(body.get("voice")) if "voice" in body else None
    volume: float | None = None
    if "voice_volume" in body:
        raw_volume = body.get("voice_volume")
        try:
            volume = float(raw_volume)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            raise ValueError(i18n.t("errors.volume_invalid", lang)) from None
        if not 0.0 <= volume <= 1.0:
            raise ValueError(i18n.t("errors.volume_invalid", lang))

    if lang_value is not None:
        SETTINGS["lang"] = lang_value
        with GAMES_LOCK:
            for game in GAMES.values():
                if hasattr(game, "lang"):
                    game.lang = lang_value
    if elo_changed:
        SETTINGS["elo"] = elo
        SETTINGS["elo_adaptive"] = elo
    if adaptive is not None:
        SETTINGS["adaptive"] = adaptive
        if adaptive and SETTINGS.get("elo_adaptive") is None:
            seed = SETTINGS.get("elo")
            if isinstance(seed, int) and not isinstance(seed, bool):
                SETTINGS["elo_adaptive"] = seed
    if voice is not None:
        SETTINGS["voice"] = voice
    if volume is not None:
        SETTINGS["voice_volume"] = volume
    return settings_payload()


# ── lessons ────────────────────────────────────────────────────────────────
def lesson_summary(lesson: lesson_data.Lesson, done: set[str], lang: str) -> dict[str, Any]:
    return {
        "id": lesson.id,
        "order": lesson.order,
        "category": lesson.category,
        "title": i18n.t(f"lesson.{lesson.order:02d}.title", lang),
        "goal": i18n.t(lesson.goal, lang),
        "teaches": list(lesson.teaches),
        "done": lesson.id in done,
    }


def lessons_payload(lang: str) -> dict[str, Any]:
    done = LESSON_PROGRESS.completed()
    known = {lesson.id for lesson in lesson_data.LESSONS}
    completed_ids = sorted(done & known)
    return {
        "lessons": [lesson_summary(lesson, done, lang) for lesson in lesson_data.LESSONS],
        "progress": {
            # `completed` is the count the UI renders ("3 / 24"); the ids ride
            # along separately so the client never has to count strings.
            "completed": len(completed_ids),
            "completed_ids": completed_ids,
            "total": lesson_data.total(),
        },
    }


def lesson_detail(lesson: lesson_data.Lesson, lang: str) -> dict[str, Any]:
    return {
        "id": lesson.id,
        "order": lesson.order,
        "category": lesson.category,
        "title": i18n.t(f"lesson.{lesson.order:02d}.title", lang),
        "goal": i18n.t(lesson.goal, lang),
        "hint": i18n.t(lesson.hint, lang),
        "explanation": i18n.t(lesson.explanation, lang),
        "teaches": list(lesson.teaches),
        "tasks": len(lesson_data.tasks(lesson)),
        "done": lesson.id in LESSON_PROGRESS.completed(),
    }


def find_lesson_game(lesson_id: str) -> Any:
    """Reuse a live lesson board so a page refresh keeps the position."""
    with GAMES_LOCK:
        for candidate in GAMES.values():
            if isinstance(candidate, game_mod.LessonGame) and candidate.lesson_id == lesson_id:
                return candidate
    return None


def start_lesson(body: dict[str, Any]) -> dict[str, Any]:
    lang = body_lang(body)
    lesson_id = str(body.get("id") or "").strip()
    lesson = lesson_data.get(lesson_id)
    if lesson is None:
        raise LookupError(i18n.t("errors.unknown_lesson", lang, value=lesson_id))
    gid = uuid.uuid4().hex[:10]
    game = game_mod.LessonGame(gid, ENGINE, lesson, lang=lang)
    put_game(gid, game)
    game.start()
    out = game.state()
    out["lesson"] = lesson_detail(lesson, lang)
    return out


def new_game(body: dict[str, Any]) -> dict[str, Any]:
    lang = body_lang(body)
    color = str(body.get("color") or "white").lower()
    if color not in ("white", "black", "random"):
        color = "white"
    if color == "random":
        color = random.choice(("white", "black"))
    fen = body.get("fen")
    if fen is not None and not isinstance(fen, str):
        fen = None
    if isinstance(fen, str):
        try:
            board = chess.Board(fen)
            if not board.is_valid():
                raise ValueError("invalid fen")
        except ValueError as exc:
            raise ValueError(i18n.t("errors.invalid_fen", lang, error=exc)) from exc
    gid = uuid.uuid4().hex[:10]
    game = game_mod.Game(
        gid,
        ENGINE,
        level=_int(body.get("level"), 8, 4, 16),
        player=str(body.get("player") or "me")[:40],
        color=color,
        base=_int(body.get("base"), 600, 10, 10800),
        inc=_int(body.get("inc"), 0, 0, 180),
        mode=str(body.get("mode") or "training"),
        fen=fen if isinstance(fen, str) else None,
        lang=lang,
        elo=effective_elo(),
        on_change=save_web_game,
    )
    put_game(gid, game)
    game.start()
    save_web_game(game)
    return game.state()


def is_loopback_host(host: str) -> bool:
    if host in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        try:
            return ipaddress.ip_address(socket.gethostbyname(host)).is_loopback
        except (OSError, ValueError):
            return False


def lan_address(host: str) -> str:
    if host not in ("0.0.0.0", "::", ""):
        return host
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 9))  # no packet is sent
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class Handler(SimpleHTTPRequestHandler):
    server_version = f"ChessCoach/{__version__}"
    timeout = 30

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if os.environ.get("COACH_HTTP_LOG"):
            super().log_message(format, *args)

    # ── plumbing ───────────────────────────────────────────────────────────
    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; media-src 'self'; "
            "script-src 'self'; style-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        super().end_headers()

    def _json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(
        self,
        text: str,
        content_type: str = "text/plain; charset=utf-8",
        status: int = HTTPStatus.OK,
        extra: dict[str, str] | None = None,
    ) -> None:
        body = text.encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if length <= 0 or length > MAX_BODY:
            return {}
        try:
            raw = self.rfile.read(length)
            data = json.loads(raw or b"{}")
        except (ValueError, OSError):
            return {}
        return data if isinstance(data, dict) else {}

    def _query(self, name: str) -> str:
        values = parse_qs(urlparse(self.path).query).get(name)
        return values[0] if values else ""

    def _lang(self) -> str:
        value = self._query("lang")
        return value if i18n.is_lang(value) else current_lang()

    def _token_from_request(self) -> str:
        header = self.headers.get("Authorization") or ""
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        explicit = self.headers.get("X-Coach-Token")
        if explicit:
            return explicit.strip()
        return self._query("token").strip()

    def _authorized(self) -> bool:
        if not TOKEN:
            return True
        supplied = self._token_from_request()
        return bool(supplied) and secrets.compare_digest(supplied, TOKEN)

    def _require_auth(self) -> bool:
        """Return True when the request may continue, else answer 401."""
        if self._authorized():
            return True
        self._json(
            {"error": i18n.t("errors.unauthorized", self._lang()), "auth_required": True},
            HTTPStatus.UNAUTHORIZED,
        )
        return False

    def _origin_ok(self) -> bool:
        """CSRF guard: a browser cross-origin POST is refused.

        The request must come from the same host the browser used to reach us
        (the ``Host`` header), from loopback, or without an ``Origin`` header
        (curl, tests).  Binding ``0.0.0.0`` does not make every origin equal.
        """
        origin = self.headers.get("Origin")
        if not origin:
            return True
        try:
            origin_host = (urlparse(origin).hostname or "").lower()
        except ValueError:
            return False
        if origin_host in ("localhost", "127.0.0.1", "::1"):
            return True
        host_header = (self.headers.get("Host") or "").lower()
        request_host = ""
        if host_header.startswith("["):
            request_host = host_header.split("]")[0].lstrip("[")
        elif ":" in host_header:
            request_host = host_header.rsplit(":", 1)[0]
        else:
            request_host = host_header
        return bool(request_host) and origin_host == request_host

    # ── GET ────────────────────────────────────────────────────────────────
    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json(
                {
                    "ok": True,
                    "version": __version__,
                    "stockfish": Path(STOCKFISH).name,
                    "engine_present": engine_present(),
                    "auth_required": bool(TOKEN),
                }
            )
            return
        if path == "/api/themes":
            self._json(themes())
            return
        if path == "/api/settings":
            self._json(settings_payload())
            return
        # Everything below exposes game data; it needs the token in LAN mode.
        if not self._require_auth():
            return
        if path == "/api/lessons":
            self._json(lessons_payload(self._lang()))
            return
        if path.startswith("/api/lessons/"):
            lesson_id = path.split("/api/lessons/", 1)[1].strip("/")
            lesson = lesson_data.get(lesson_id)
            if lesson is None:
                self._json(
                    {"error": i18n.t("errors.unknown_lesson", self._lang(), value=lesson_id)},
                    HTTPStatus.NOT_FOUND,
                )
                return
            game = find_lesson_game(lesson.id)
            if game is None:
                game = game_mod.LessonGame(uuid.uuid4().hex[:10], ENGINE, lesson, lang=self._lang())
                put_game(game.gid, game)
                game.start()
            self._json(
                {
                    "lesson": lesson_detail(lesson, self._lang()),
                    "state": game.state(),
                    "theory": lesson_data.theory(lesson, self._lang()),
                }
            )
            return
        if path == "/api/games":
            web = [web_summary(record) for record in WEB_STORE.list()]
            web.sort(key=lambda row: row.get("saved_at") or 0, reverse=True)
            self._json(
                {
                    "games": importer.list_games(),
                    "web": web,
                    "imports": str(importer.imports_dir()),
                    "journals": str(importer.journal_dir()),
                    "games_dir": str(importer.games_dir()),
                }
            )
            return
        if path == "/api/state":
            game = get_game(self._query("gid"))
            if game is None:
                self._json(
                    {"error": i18n.t("errors.unknown_game", self._lang())}, HTTPStatus.NOT_FOUND
                )
                return
            state = game.state()
            # A bot-delivered mate (or a flag) only becomes visible on the next
            # poll: settle the adaptive rating here too, exactly once per game.
            if isinstance(game, game_mod.Game) and not isinstance(game, game_mod.LessonGame):
                maybe_adapt(game, state)
            self._json(state)
            return
        if path == "/api/review":
            game = get_game(self._query("gid"))
            if game is None:
                self._json(
                    {"error": i18n.t("errors.unknown_game", self._lang())}, HTTPStatus.NOT_FOUND
                )
                return
            self._json(game.review_payload())
            return
        if path == "/api/pgn":
            game = get_game(self._query("gid"))
            if game is None:
                self._json(
                    {"error": i18n.t("errors.unknown_game", self._lang())}, HTTPStatus.NOT_FOUND
                )
                return
            self._text(
                game.pgn(),
                "application/x-chess-pgn; charset=utf-8",
                extra={"Content-Disposition": f'attachment; filename="chess-coach-{game.gid}.pgn"'},
            )
            return
        if path.startswith("/api/"):
            self._json(
                {"error": i18n.t("errors.unknown_endpoint", self._lang())}, HTTPStatus.NOT_FOUND
            )
            return
        super().do_GET()

    # ── POST ───────────────────────────────────────────────────────────────
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if not self._origin_ok():
            self._json({"error": i18n.t("errors.forbidden", self._lang())}, HTTPStatus.FORBIDDEN)
            return
        content_type = (self.headers.get("Content-Type") or "").split(";")[0]
        if content_type.strip().lower() != "application/json":
            self._json(
                {"error": i18n.t("errors.unsupported_media", self._lang())},
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            )
            return
        if not self._require_auth():
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            self._json(
                {"error": i18n.t("errors.body_too_large", self._lang())},
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
            return
        body = self._body()
        if path == "/api/settings":
            try:
                self._json(update_settings(body, body_lang(body)))
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path == "/api/lesson/hint":
            lesson = lesson_data.get(str(body.get("id") or "").strip())
            if lesson is None:
                self._json(
                    {
                        "error": i18n.t(
                            "errors.unknown_lesson", body_lang(body), value=body.get("id")
                        )
                    },
                    HTTPStatus.NOT_FOUND,
                )
                return
            self._json({"hint": i18n.t(lesson.hint, body_lang(body))})
            return
        if path == "/api/lesson":
            try:
                self._json(start_lesson(body))
            except LookupError as exc:
                self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            return
        if path == "/api/new":
            try:
                self._json(new_game(body))
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path in ("/api/move", "/api/takeback", "/api/resign", "/api/review"):
            game = get_game(str(body.get("gid") or ""))
            if game is None:
                self._json(
                    {"error": i18n.t("errors.unknown_game", self._lang())}, HTTPStatus.NOT_FOUND
                )
                return
            if path == "/api/move":
                out = game.play(str(body.get("uci") or ""))
                if "error" in out and "state" not in out:
                    out["state"] = game.state()
                if isinstance(game, game_mod.LessonGame):
                    verdict = out.get("lesson") or {}
                    if "error" not in out and verdict.get("done"):
                        LESSON_PROGRESS.mark(game.lesson_id)
                else:
                    maybe_adapt(game, out.get("state") or out)
                self._json(out, HTTPStatus.BAD_REQUEST if "error" in out else HTTPStatus.OK)
                return
            if path == "/api/takeback":
                out = game.takeback()
                self._json(out, HTTPStatus.CONFLICT if "error" in out else HTTPStatus.OK)
                return
            if path == "/api/resign":
                out = game.resign()
                if not isinstance(game, game_mod.LessonGame):
                    maybe_adapt(game, out)
                self._json(out)
                return
            self._json(game.start_review())
            return
        if path == "/api/delete":
            gid = str(body.get("gid") or "")
            with GAMES_LOCK:
                GAMES.pop(gid, None)
            deleted = WEB_STORE.delete(gid)
            self._json(
                {"ok": deleted, "gid": gid}, HTTPStatus.OK if deleted else HTTPStatus.NOT_FOUND
            )
            return
        if path == "/api/import":
            raw = body.get("path")
            if not isinstance(raw, str) or not raw.strip():
                self._json(
                    {"error": i18n.t("errors.missing_game_path", body_lang(body))},
                    HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                record = importer.import_path(raw)
            except importer.ImportRejected as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
                return
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            imported = game_mod.ImportedGame(record, ENGINE, lang=body_lang(body))
            put_game(imported.gid, imported)
            self._json(
                {
                    "ok": True,
                    "gid": imported.gid,
                    "game": importer.summary(record),
                    "state": imported.state(),
                }
            )
            return
        self._json({"error": i18n.t("errors.unknown_endpoint", self._lang())}, HTTPStatus.NOT_FOUND)


ANNOUNCED_HOST = ""


def main(argv: list[str] | None = None) -> int:
    global ENGINE, STOCKFISH, TOKEN, ANNOUNCED_HOST
    parser = argparse.ArgumentParser(description=i18n.t("server.description"))
    parser.add_argument("--lang", choices=i18n.LANGS, default=None, help=i18n.t("cli.help_lang"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--stockfish", default=STOCKFISH)
    parser.add_argument(
        "--token",
        default=os.environ.get("COACH_TOKEN") or "",
        help="bearer token; required automatically on LAN",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    STOCKFISH = engine_path(args.stockfish)
    SETTINGS["lang"] = i18n.resolve(args.lang)
    ENGINE = AndroidEngine() if ANDROID else StockfishEngine(STOCKFISH)
    if not engine_present(STOCKFISH):
        print(
            i18n.t("errors.stockfish_missing", current_lang(), path=STOCKFISH)
            + "\n"
            + i18n.t("errors.env_hint", current_lang())
        )
        return 2

    ANNOUNCED_HOST = args.host
    TOKEN = args.token.strip()
    local_only = is_loopback_host(args.host)
    if not local_only and not TOKEN:
        TOKEN = secrets.token_urlsafe(18)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    host, port = server.server_address[:2]
    display_host = str(host) if not local_only else "127.0.0.1"
    print(
        i18n.t("server.start", current_lang(), host=display_host, port=port, engine=STOCKFISH),
        flush=True,
    )
    if local_only:
        print(
            i18n.t("server.open_browser", current_lang(), url=f"http://localhost:{port}"),
            flush=True,
        )
    if TOKEN:
        url_host = lan_address(args.host) if not local_only else display_host
        print(
            i18n.t("server.token", current_lang(), url=f"http://{url_host}:{port}", token=TOKEN),
            flush=True,
        )

    def _shutdown(signum: int, frame: Any) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        with contextlib.suppress(ValueError, OSError):  # not the main thread (tests)
            signal.signal(sig, _shutdown)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        ENGINE.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
