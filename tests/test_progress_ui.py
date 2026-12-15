"""Static wiring checks for the 1.3.0 progress dashboard and practice UI (stdlib/pytest only)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "chesscoach" / "static"


def _read(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def test_index_has_progress_button_and_panel():
    html = _read("index.html")
    assert 'data-section="progress"' in html
    assert 'data-i18n="progress"' in html
    assert 'id="progressPanel"' in html
    assert 'id="progressBody"' in html
    assert 'id="progressLessons"' in html
    assert 'id="progressPuzzles"' in html
    assert 'id="progressDue"' in html
    assert 'id="progressPanel"' in html and 'class="card progress-card hidden"' in html


def test_app_progress_dashboard_wiring():
    app = _read("app.js")
    assert "api/progress" in app
    assert "function loadProgress" in app
    assert "function renderProgress" in app
    assert "loadProgress();" in app
    assert "S.progress" in app
    assert "progressPanel" in app
    assert "'progress'" in app
    assert "textContent" in app


def test_app_due_badges_and_empty_state():
    app = _read("app.js")
    assert "function isPuzzleDue" in app
    assert "card.due" in app
    assert "due_now" in app
    assert "due_later" in app
    assert "puzzle_none_due" in app
    assert "row.classList.toggle('due'" in app


def test_app_practice_from_blunder_wiring():
    app = _read("app.js")
    assert "api/puzzles/practice" in app
    assert "practiceFromReview" in app
    assert "worst-practice" in app
    assert "practice_blunder" in app
    assert "stopPropagation" in app
    assert "gid: S.gid, ply" in app


def test_style_has_progress_and_due_styles():
    css = _read("style.css")
    assert ".progress-body" in css
    assert ".progress-row" in css
    assert ".puzzle-row.due" in css
    assert ".worst-practice" in css


def test_sw_version_is_1_4_0():
    sw = _read("sw.js")
    assert "const VERSION = 'coach-1.7.0';" in sw
