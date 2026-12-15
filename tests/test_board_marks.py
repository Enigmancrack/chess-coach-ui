"""Board annotations (1.5.0): modular chess.com-style right-click marks.

Static wiring checks plus the pure node unit tests in tests/annotations.test.js
and the fake-DOM integration tests in tests/annotations.dom.test.js (no
browser). Game logic stays in app.js; annotation state lives only in
annotations.js.
"""

import shutil
import subprocess
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "chesscoach" / "static"
REPO = Path(__file__).resolve().parent.parent


def _read(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def test_annotations_module_is_standalone_and_loaded_before_app():
    annotations = _read("annotations.js")
    index = _read("index.html")
    app = _read("app.js")
    assert "ChessAnnotations" in annotations
    assert "createState" in annotations
    assert "mount" in annotations
    assert "isKnightMove" in annotations
    assert "bentArrowPath" in annotations
    assert "isKnightMove(arrow.from, arrow.to)" in annotations
    assert "detectElbow" in annotations
    assert "canonicalPoint" in annotations
    assert '<script src="annotations.js"></script>' in index
    assert index.index('src="annotations.js"') < index.index('src="app.js"')
    # app.js only consumes the controller; annotation state does not live in S.
    assert "ChessAnnotations.mount(" in app
    assert "annotations.render()" in app
    assert "S.marks" not in app
    assert "MARK_COLORS" not in app


def test_annotations_colors_are_one_config_object_with_required_mapping():
    source = _read("annotations.js")
    for name in ("red", "green", "blue", "yellow"):
        assert f"{name}: Object.freeze" in source
    # No modifier red; Shift green; Ctrl blue; Alt yellow.
    assert "return DEFAULT_COLOR;" in source
    assert "if (mods.ctrl) return 'blue';" in source
    assert "if (mods.alt) return 'yellow';" in source
    assert "if (mods.shift) return 'green';" in source
    assert "DEFAULT_COLOR = 'red'" in source


def test_annotations_toggle_square_arrow_live_preview_and_clear():
    source = _read("annotations.js")
    assert "toggleSquare(square, color)" in source
    assert "toggleArrow(from, to, color, corner = null)" in source
    assert "if (arrows.has(key)) { arrows.delete(key); return false; }" in source
    assert "state.setPreview(" in source
    assert "state.preview.point," in source
    assert "Boolean(state.preview.bent)" in source
    assert "stroke-dasharray" in source
    assert "if (event.button === 0) clear();" in source
    assert "if (event.button === 2)" in source
    assert "preventDefault()" in source
    assert "contextmenu" in source
    assert "to === current.from" in source


def test_annotations_use_square_coordinates_and_pointer_events_none():
    source = _read("annotations.js")
    assert "squareCentre(arrow.from, orientation)" in source
    assert "squareCentre(arrow.to, orientation)" in source
    assert "squareAtPoint(" in source
    assert "pointFromClient(" in source
    css = _read("style.css")
    assert ".arrows {" in css and "pointer-events: none" in css
    assert "width: 100%; height: 100%" in css
    assert ".sq.mark::after { background: var(--mark-color); }" in css
    index = _read("index.html")
    assert 'id="markArrows"' in index
    assert 'class="arrows user-arrows"' in index


def test_moves_clear_annotations_but_do_not_touch_game_state():
    app = _read("app.js")
    assert "const fenChanged = !sameGame || !prev || prev.fen !== st.fen;" in app
    assert "if (fenChanged && annotations) annotations.clear();" in app
    send_move = app.split("async function sendMove(uci) {", 1)[1].split("\n}", 1)[0]
    assert "if (annotations) annotations.clear();" in send_move
    optimistic = app.split("function optimisticMove(uci) {", 1)[1].split("\n}", 1)[0]
    assert "if (annotations) annotations.clear();" in optimistic
    # annotations stay out of the game/engine state machine
    state_block = app.split("const S = {", 1)[1].split("};", 1)[0]
    assert "marks" not in state_block


def test_service_worker_shell_precaches_annotations_module():
    sw = _read("sw.js")
    assert "'./annotations.js'" in sw
    assert "'./app.js'" in sw


def test_annotations_pure_node_tests_pass():
    node = shutil.which("node")
    if not node:
        return
    proc = subprocess.run(
        [node, "tests/annotations.test.js"],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "annotations:" in proc.stdout


def test_annotations_dom_node_tests_pass():
    node = shutil.which("node")
    if not node:
        return
    proc = subprocess.run(
        [node, "tests/annotations.dom.test.js"],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "annotations-dom:" in proc.stdout
