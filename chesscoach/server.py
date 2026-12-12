"""Local HTTP API + static file server for the chess coach.

Standard library only.  The server owns the game (board, clocks, bot replies)
and the browser is a thin, forgiving client.  It binds to loopback by default.
When it is started on another interface a bearer token is required: either set
``COACH_TOKEN``/``--token`` or let the server print a fresh one at startup.
"""
from __future__ import annotations

import argparse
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

from . import __version__
from . import game as game_mod
from . import i18n
from . import importer
from .android_engine import AndroidEngine
from .engine import DEFAULT_STOCKFISH, StockfishEngine
from .storage import WebGameStore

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
# Server-wide default language; per-request `lang` (query/body) wins.
SETTINGS: dict[str, Any] = {"lang": i18n.resolve()}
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
                game = game_mod.Game.from_record(
                    record, ENGINE, lang=None, on_change=save_web_game)
            except (ValueError, KeyError) as exc:
                print(f"chess-coach: cannot restore {gid}: {exc}",
                      file=sys.stderr, flush=True)
            else:
                put_game(gid, game)
                return game
        # An imported game lives on disk: reopening it after a restart must
        # work from the listing alone, without importing it again.
        record = importer.get(gid)
        if record is None:
            return None
        game = game_mod.ImportedGame(record, ENGINE, lang=current_lang())
        put_game(gid, game)
        return game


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
    pieces = sorted(d.name for d in pieces_dir.iterdir()
                    if d.is_dir()) if pieces_dir.is_dir() else []
    sound_dir = STATIC / "vendor" / "sounds"
    sounds = sorted({p.name.split("-", 1)[0] for p in sound_dir.glob("*.mp3")})
    return {"boards": boards, "pieces": pieces, "sounds": sounds}


def _int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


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
            raise ValueError(i18n.t("errors.invalid_fen", lang,
                                    error=exc)) from exc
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
        self.send_header("Permissions-Policy",
                         "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; media-src 'self'; "
            "script-src 'self'; style-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        super().end_headers()

    def _json(self, payload: dict[str, Any],
              status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(self, text: str, content_type: str = "text/plain; charset=utf-8",
              status: int = HTTPStatus.OK,
              extra: dict[str, str] | None = None) -> None:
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
        self._json({"error": i18n.t("errors.unauthorized", self._lang()),
                    "auth_required": True}, HTTPStatus.UNAUTHORIZED)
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
            self._json({
                "ok": True,
                "version": __version__,
                "stockfish": Path(STOCKFISH).name,
                "engine_present": engine_present(),
                "auth_required": bool(TOKEN),
            })
            return
        if path == "/api/themes":
            self._json(themes())
            return
        if path == "/api/settings":
            lang = current_lang()
            self._json({"lang": lang, "langs": list(i18n.LANGS),
                        "labels": i18n.category_labels(lang),
                        "ui": i18n.ui_labels(lang),
                        "plurals": i18n.plural_forms(lang),
                        "version": __version__,
                        "auth_required": bool(TOKEN)})
            return
        # Everything below exposes game data; it needs the token in LAN mode.
        if not self._require_auth():
            return
        if path == "/api/games":
            web = [web_summary(record) for record in WEB_STORE.list()]
            web.sort(key=lambda row: row.get("saved_at") or 0, reverse=True)
            self._json({
                "games": importer.list_games(),
                "web": web,
                "imports": str(importer.imports_dir()),
                "journals": str(importer.journal_dir()),
                "games_dir": str(importer.games_dir()),
            })
            return
        if path == "/api/state":
            game = get_game(self._query("gid"))
            if game is None:
                self._json({"error": i18n.t("errors.unknown_game", self._lang())},
                           HTTPStatus.NOT_FOUND)
                return
            self._json(game.state())
            return
        if path == "/api/review":
            game = get_game(self._query("gid"))
            if game is None:
                self._json({"error": i18n.t("errors.unknown_game", self._lang())},
                           HTTPStatus.NOT_FOUND)
                return
            self._json(game.review_payload())
            return
        if path == "/api/pgn":
            game = get_game(self._query("gid"))
            if game is None:
                self._json({"error": i18n.t("errors.unknown_game", self._lang())},
                           HTTPStatus.NOT_FOUND)
                return
            self._text(game.pgn(), "application/x-chess-pgn; charset=utf-8",
                       extra={"Content-Disposition":
                              f'attachment; filename="chess-coach-{game.gid}.pgn"'})
            return
        if path.startswith("/api/"):
            self._json({"error": i18n.t("errors.unknown_endpoint", self._lang())},
                       HTTPStatus.NOT_FOUND)
            return
        super().do_GET()

    # ── POST ───────────────────────────────────────────────────────────────
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if not self._origin_ok():
            self._json({"error": i18n.t("errors.forbidden", self._lang())},
                       HTTPStatus.FORBIDDEN)
            return
        content_type = (self.headers.get("Content-Type") or "").split(";")[0]
        if content_type.strip().lower() != "application/json":
            self._json({"error": i18n.t("errors.unsupported_media", self._lang())},
                       HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        if not self._require_auth():
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            self._json({"error": i18n.t("errors.body_too_large", self._lang())},
                       HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        body = self._body()
        if path == "/api/settings":
            value = body.get("lang")
            if not i18n.is_lang(value):
                self._json({"error": i18n.t("errors.unknown_language",
                                            body_lang(body), value=value)},
                           HTTPStatus.BAD_REQUEST)
                return
            SETTINGS["lang"] = value
            with GAMES_LOCK:
                for game in GAMES.values():
                    if hasattr(game, "lang"):
                        game.lang = value
            self._json({"lang": value, "langs": list(i18n.LANGS),
                        "labels": i18n.category_labels(value),
                        "ui": i18n.ui_labels(value)})
            return
        if path == "/api/new":
            try:
                self._json(new_game(body))
            except ValueError as exc:
                self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        if path in ("/api/move", "/api/takeback", "/api/resign",
                    "/api/review"):
            game = get_game(str(body.get("gid") or ""))
            if game is None:
                self._json({"error": i18n.t("errors.unknown_game", self._lang())},
                           HTTPStatus.NOT_FOUND)
                return
            if path == "/api/move":
                out = game.play(str(body.get("uci") or ""))
                if "error" in out and "state" not in out:
                    out["state"] = game.state()
                self._json(out, HTTPStatus.BAD_REQUEST if "error" in out
                           else HTTPStatus.OK)
                return
            if path == "/api/takeback":
                out = game.takeback()
                self._json(out, HTTPStatus.CONFLICT if "error" in out
                           else HTTPStatus.OK)
                return
            if path == "/api/resign":
                self._json(game.resign())
                return
            self._json(game.start_review())
            return
        if path == "/api/delete":
            gid = str(body.get("gid") or "")
            with GAMES_LOCK:
                GAMES.pop(gid, None)
            deleted = WEB_STORE.delete(gid)
            self._json({"ok": deleted, "gid": gid},
                       HTTPStatus.OK if deleted else HTTPStatus.NOT_FOUND)
            return
        if path == "/api/import":
            raw = body.get("path")
            if not isinstance(raw, str) or not raw.strip():
                self._json({"error": i18n.t("errors.missing_game_path",
                                               body_lang(body))},
                           HTTPStatus.BAD_REQUEST)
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
            imported = game_mod.ImportedGame(record, ENGINE,
                                             lang=body_lang(body))
            put_game(imported.gid, imported)
            self._json({
                "ok": True,
                "gid": imported.gid,
                "game": importer.summary(record),
                "state": imported.state(),
            })
            return
        self._json({"error": i18n.t("errors.unknown_endpoint", self._lang())},
                   HTTPStatus.NOT_FOUND)


ANNOUNCED_HOST = ""


def main(argv: list[str] | None = None) -> int:
    global ENGINE, STOCKFISH, TOKEN, ANNOUNCED_HOST
    parser = argparse.ArgumentParser(description=i18n.t("server.description"))
    parser.add_argument("--lang", choices=i18n.LANGS, default=None,
                        help=i18n.t("cli.help_lang"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--stockfish", default=STOCKFISH)
    parser.add_argument("--token", default=os.environ.get("COACH_TOKEN") or "",
                        help="bearer token; required automatically on LAN")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    STOCKFISH = engine_path(args.stockfish)
    SETTINGS["lang"] = i18n.resolve(args.lang)
    if ANDROID:
        ENGINE = AndroidEngine()
    else:
        ENGINE = StockfishEngine(STOCKFISH)
    if not engine_present(STOCKFISH):
        print(i18n.t("errors.stockfish_missing", current_lang(), path=STOCKFISH)
              + "\n" + i18n.t("errors.env_hint", current_lang()))
        return 2

    ANNOUNCED_HOST = args.host
    TOKEN = args.token.strip()
    local_only = is_loopback_host(args.host)
    if not local_only and not TOKEN:
        TOKEN = secrets.token_urlsafe(18)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    host, port = server.server_address[:2]
    display_host = host if not local_only else "127.0.0.1"
    print(i18n.t("server.start", current_lang(), host=display_host, port=port,
                 engine=STOCKFISH), flush=True)
    if TOKEN:
        url_host = lan_address(args.host) if not local_only else display_host
        print(i18n.t("server.token", current_lang(),
                     url=f"http://{url_host}:{port}", token=TOKEN), flush=True)

    def _shutdown(signum: int, frame: Any) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _shutdown)
        except (ValueError, OSError):  # not the main thread (tests)
            pass
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        ENGINE.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
