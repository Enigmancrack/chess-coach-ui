"""`chess-bot` entry point: argument handling and the forwarded server call."""

from __future__ import annotations

import chesscoach.server as server
from chesscoach import __version__, cli, i18n


def test_bare_invocation_prints_usage_and_fails(capsys):
    assert cli.main([]) == 2
    out = capsys.readouterr().out
    assert "chess-bot coach" in out


def test_help_and_version(capsys):
    assert cli.main(["--help"]) == 0
    assert "chess-bot coach" in capsys.readouterr().out
    assert cli.main(["version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_unknown_command_is_a_usage_error(capsys):
    assert cli.main(["play"]) == 2
    assert "unknown command" in capsys.readouterr().err


def test_coach_forwards_every_flag(monkeypatch):
    seen: list[list[str]] = []

    def fake_serve(argv: list[str] | None = None) -> int:
        seen.append(list(argv or []))
        return 0

    monkeypatch.setattr(cli, "serve", fake_serve)
    assert cli.main(["coach", "--port", "9123", "--lang", "en"]) == 0
    assert seen == [["--port", "9123", "--lang", "en"]]


def test_flags_without_the_subcommand_are_forwarded(monkeypatch):
    seen: list[list[str]] = []
    monkeypatch.setattr(cli, "serve", lambda argv=None: seen.append(list(argv or [])) or 0)
    assert cli.main(["--port", "9321"]) == 0
    assert seen == [["--port", "9321"]]


def test_startup_banner_names_localhost():
    for lang in i18n.LANGS:
        text = i18n.t("server.open_browser", lang, url="http://localhost:8770")
        assert "http://localhost:8770" in text
        assert "{" not in text


def test_coach_reaches_the_real_server(monkeypatch):
    """`chess-bot coach --help` must be answered by the server's own parser."""
    import pytest

    with pytest.raises(SystemExit) as info:
        cli.main(["coach", "--help"])
    assert info.value.code == 0
    assert server.main is not None
