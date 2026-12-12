"""Production seams: resumable web games, token auth, PWA assets."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import chesscoach
import pytest
from chesscoach import i18n, server
from chesscoach.storage import JsonStore, WebGameStore

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def live_server(tmp_path, monkeypatch, fake_engine):
    store = WebGameStore(tmp_path)
    engine = fake_engine
    monkeypatch.setattr(server, "WEB_STORE", store)
    monkeypatch.setattr(server, "ENGINE", engine)
    monkeypatch.setattr(server, "TOKEN", "")
    server.GAMES.clear()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        yield base, server, store
    finally:
        httpd.shutdown()
        httpd.server_close()
        server.GAMES.clear()


def call(base, path, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data=data, headers=headers or {})
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def test_web_game_survives_restart(live_server):
    base, srv, store = live_server
    status, game = call(
        base,
        "/api/new",
        {
            "color": "white",
            "base": 300,
            "inc": 0,
            "level": 4,
            "mode": "training",
            "player": "tester",
        },
    )
    assert status == 200
    gid = game["gid"]
    assert (store.directory / f"{gid}.json").is_file()

    srv.GAMES.clear()  # simulate a process restart
    status, restored = call(base, f"/api/state?gid={gid}")
    assert status == 200
    assert restored["gid"] == gid
    assert restored["player"] == "tester"
    assert restored["fen"] == game["fen"]
    assert restored["moves"] == game["moves"]

    status, out = call(base, "/api/delete", {"gid": gid})
    assert status == 200 and out["ok"] is True
    assert not (store.directory / f"{gid}.json").exists()


def test_settings_expose_ui_catalog(live_server):
    base, _, _ = live_server
    status, data = call(base, "/api/settings")
    assert status == 200
    assert data["version"] == chesscoach.__version__
    assert set(data["ui"]) == set(i18n.ui_labels("cs"))
    assert data["ui"]["play"] == "Hrát"
    assert data["plurals"]


def test_token_required_and_origin_checked(live_server, monkeypatch):
    base, srv, _ = live_server
    monkeypatch.setattr(srv, "TOKEN", "s3cret")
    status, _ = call(base, "/api/state?gid=missing")
    assert status == 401
    status, _ = call(base, "/api/health")
    assert status == 200

    auth = {"Authorization": "Bearer s3cret"}
    status, _ = call(base, "/api/state?gid=missing", headers=auth)
    assert status == 404

    evil = dict(auth, Origin="http://evil.example")
    status, _ = call(base, "/api/new", {"color": "white"}, headers=evil)
    assert status == 403


def test_library_lists_saved_web_games(live_server):
    base, srv, _ = live_server
    _, game = call(base, "/api/new", {"color": "black", "player": "lib"})
    status, data = call(base, "/api/games")
    assert status == 200
    ids = [row["id"] for row in data["web"]]
    assert game["gid"] in ids
    row = next(row for row in data["web"] if row["id"] == game["gid"])
    assert row["kind"] == "web"
    assert row["player"] == "lib"


def test_web_store_rejects_path_traversal(tmp_path):
    store = WebGameStore(tmp_path)
    with pytest.raises(ValueError):
        store.save({"id": "../escape"})
    assert store.get("../../etc/passwd") is None


def test_json_store_writes_atomically(tmp_path):
    store = JsonStore(tmp_path)
    path = store.save({"hello": "world"})
    assert path.is_file()
    assert store.load(path)["hello"] == "world"
    assert not list(tmp_path.glob(".*.tmp"))


def test_pwa_shell_is_served_from_package():
    static = ROOT / "chesscoach" / "static"
    manifest = json.loads((static / "manifest.webmanifest").read_text())
    assert manifest["display"] == "standalone"
    assert (static / "sw.js").is_file()
    assert (static / "icons" / "icon-192.png").is_file()
    assert (static / "icons" / "icon-512.png").is_file()
