"""Static wiring tests for 1.4.0 right-click board marks (no browser)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "chesscoach" / "static"


def _read(name):
    return (STATIC / name).read_text(encoding="utf-8")


def test_index_has_user_arrow_layer():
    html = _read("index.html")
    assert 'id="markArrows"' in html
    assert "user-arrows" in html
    assert 'class="arrows user-arrows"' in html


def test_style_has_mark_overlay_and_user_arrows():
    css = _read("style.css")
    assert ".sq.mark::after" in css
    assert "--mark-color" in css
    assert ".user-arrows" in css
    assert ".arrows {" in css
    assert css.index(".sq.check::before") < css.index(".sq.mark::after")


def test_motion_exports_mark_palette_and_tone_helper():
    src = _read("motion.js")
    assert "const MARK_COLORS = Object.freeze({" in src
    assert "function markTone(kind, mods = {})" in src
    assert "MARK_COLORS," in src
    assert "markTone," in src
    for tone, arrow in (
        ("yellow", "#d9a400"),
        ("red", "#a52a2a"),
        ("blue", "#1b4fc4"),
        ("green", "#15781B"),
    ):
        assert f"{tone}: Object.freeze({{ arrow: '{arrow}'" in src


def test_app_wires_right_click_marks():
    src = _read("app.js")
    for symbol in (
        "function clearUserMarks()",
        "function toggleMarkSquare(square, tone)",
        "function setMarkArrow(from, to, tone)",
        "function ensureMarkArrowDefs()",
        "function drawUserMarks()",
        "function startMarkDrag(square, event)",
        "function modsOf(event)",
    ):
        assert symbol in src, symbol
    assert "markTone('arrow'" in src
    assert "markTone('square'" in src
    assert "event.button === 2" in src
    assert "contextmenu" in src
    assert "preventDefault()" in src
    assert "--mark-color" in src
    assert "markArrows" in src
    assert "mark-${tone}" in src
    assert "innerHTML" not in src


def test_app_clears_marks_on_left_click_and_reset():
    src = _read("app.js")
    assert "if (event.button === 0) clearUserMarks();" in src
    reset = src.split("function resetGameView()", 1)[1].split("async function startGame()", 1)[0]
    assert "S.marks.arrows.clear();" in reset
    assert "S.marks.squares.clear();" in reset
    assert "S.markDrag = null;" in reset
    assert "$('markArrows').replaceChildren();" in reset


def test_app_marks_render_in_highlights():
    src = _read("app.js")
    highlights = src.split("function renderHighlights()", 1)[1].split(
        "/* ── state application", 1
    )[0]
    assert "S.marks.squares.get(square)" in highlights
    assert "classList.toggle('mark', Boolean(markColor))" in highlights
    assert "drawUserMarks();" in highlights
