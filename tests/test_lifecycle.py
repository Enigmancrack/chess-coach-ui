"""PC server lifecycle: friendly port conflict, clean Ctrl+C shutdown."""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chesscoach.server as server
from chesscoach.engine import StockfishEngine


class _DummyEngine:
    closed = False

    def close(self) -> None:
        self.closed = True


def _patch_engine(monkeypatch):
    created: list[_DummyEngine] = []

    def fake_factory(path=None):
        eng = _DummyEngine()
        created.append(eng)
        return eng

    monkeypatch.setattr(server, "engine_present", lambda path=None: True)
    monkeypatch.setattr(server, "StockfishEngine", fake_factory)
    return created


def test_port_busy_prints_friendly_message_without_traceback(monkeypatch, capsys):
    created = _patch_engine(monkeypatch)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    port = sock.getsockname()[1]
    try:
        code = server.main(["--port", str(port), "--lang", "cs"])
    finally:
        sock.close()
    out, err = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in out + err
    assert str(port) in err
    assert "Port" in err and "obsazený" in err
    assert created and created[-1].closed


def test_existing_coach_is_detected_and_reported(monkeypatch, capsys):
    created = _patch_engine(monkeypatch)

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path == "/api/health":
                body = json.dumps({"ok": True, "version": "9.9.9"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):  # noqa: A002
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), HealthHandler)
    port = httpd.server_address[1]
    import threading

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        code = server.main(["--port", str(port), "--lang", "cs"])
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)
    out, err = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in out + err
    assert "9.9.9" in err
    assert f"http://localhost:{port}" in err
    assert "běží" in err
    assert created and created[-1].closed


def test_engine_close_survives_quit_error_and_clears_process():
    eng = StockfishEngine("/nonexistent")

    class Boom:
        closed = False

        def quit(self):
            raise RuntimeError("engine already dead")

        def close(self):
            self.closed = True

    fake = Boom()
    eng._engine = fake  # type: ignore[assignment]
    eng.close()
    assert eng._engine is None
    assert fake.closed is True


def test_sigint_stops_server_cleanly_and_frees_port(tmp_path: Path):
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    fake_sf = tmp_path / "stockfish"
    fake_sf.write_text("#!/bin/sh\nsleep 30\n", encoding="utf-8")
    fake_sf.chmod(0o755)
    repo = Path(__file__).resolve().parent.parent
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo)
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "chesscoach",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--lang",
            "en",
            "--stockfish",
            str(fake_sf),
        ],
        cwd=str(repo),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.time() + 8
        ready = False
        while time.time() < deadline and proc.poll() is None:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    ready = True
                    break
            except OSError:
                time.sleep(0.05)
        assert ready, "server did not start listening"
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=8)
        assert proc.returncode == 0, err
        assert "Traceback" not in out + err
        assert "KNIGHTMARE on" in out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
    # port must be free again
    check = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    check.bind(("127.0.0.1", port))
    check.close()
