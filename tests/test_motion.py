"""Motion layer tests.

The board feel lives in `static/motion.js` (pure helpers) and in the CSS
contract.  Node runs the unit suite; these tests keep it wired into pytest and
pin the researched numbers so a refactor cannot silently change them.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "chesscoach" / "static"


def run_node(*args: str) -> subprocess.CompletedProcess:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return subprocess.run(
        [node, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_motion_unit_suite_is_green():
    proc = run_node("tests/motion.test.js")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "FAIL" not in proc.stdout
    assert "motion:" in proc.stdout and "ok" in proc.stdout


def test_animation_preference_values_reach_the_browser():
    proc = run_node(
        "-e",
        "process.stdout.write(String(require('./chesscoach/static/motion.js').animationMs('normal')))",
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "250"


CSS_CONTRACT = [
    ("eval width 20px", "width: 20px"),
    ("eval width 30px on wide screens", "width: 30px"),
    ("eval property", "@property --eval-percent"),
    ("eval transition", "transition: --eval-percent 1s ease"),
    ("eval dark stop", "#444 var(--eval-percent)"),
    ("eval light stop", "#c0c0c0 var(--eval-percent)"),
    ("eval inset shadow", "inset 0 0 5px rgb(0 0 0 / .5)"),
    ("eval zero tick", "width: 7px"),
    ("eval wide media query", "@media (min-width: 60em)"),
    ("selected square", "rgb(20 85 30 / .5)"),
    ("last move", "rgb(155 199 0 / .41)"),
    ("legal dot", "radial-gradient(rgb(20 85 30 / .5) 19%, transparent 20%)"),
    ("capture ring", "radial-gradient(transparent 79%, rgb(20 85 0 / .3) 80%)"),
    ("hover", "rgba(20, 85, 30, .3)"),
    ("premove dot", "radial-gradient(rgb(20 30 85 / .5) 19%, transparent 20%)"),
    ("premove ring", "radial-gradient(transparent 79%, rgb(20 30 85 / .2) 80%)"),
    ("premove square", "rgb(20 30 85 / .5)"),
    ("check gradient", "rgb(169 0 0 / 0) 89%"),
    ("piece box", "width: 12.5%"),
    ("piece cover", "background-size: cover"),
    ("piece will-change", "will-change: transform"),
    ("sliding z-index", ".piece.sliding { z-index: 8; }"),
    ("dragging z-index", ".piece.dragging { z-index: 11; cursor: move; }"),
    ("fading", ".piece.fading { z-index: 1; opacity: .5; }"),
    ("ghost", ".piece.ghost { z-index: 1; opacity: .3; }"),
    ("promo circle", "border-radius: 50%"),
    ("promo inset", "inset 0 0 25px 3px #808080"),
    ("promo hover", "inset 0 0 48px 8px"),
    ("promo transition", "transition: box-shadow 150ms ease"),
    ("promo scale", "transform: scale(.8)"),
    ("arrow opacity", "opacity: .6"),
]


@pytest.mark.parametrize("label,needle", CSS_CONTRACT, ids=[c[0] for c in CSS_CONTRACT])
def test_style_contract(label, needle):
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    assert needle in css, f"{label}: {needle!r} missing from style.css"


APP_CONTRACT = [
    ("rAF driven", "requestAnimationFrame"),
    ("transform tween", "translate(${x}px, ${y}px)"),
    ("drag threshold 3px", "drag.startY) < 3"),
    ("sound throttle", "now - lastSoundAt < 100"),
    ("decoded buffers", "decodeAudioData"),
    ("victory delay", "playResultSound(st), 600"),
    ("premove 1ms", "}, 1);"),
    ("arrow stroke", "'0.156'"),
    ("arrow head path", "M0,0 V4 L3,2 Z"),
    ("arrow refX", "'2.05'"),
    ("arrow shorten", "ARROW_DEST_SHIFT"),
    ("eval percent property", "--eval-percent"),
    ("animation preference persisted", "animSpeed: S.animSpeed"),
]


@pytest.mark.parametrize("label,needle", APP_CONTRACT, ids=[c[0] for c in APP_CONTRACT])
def test_app_contract(label, needle):
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert needle in app, f"{label}: {needle!r} missing from app.js"


def test_html_settings_and_scripts():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="animSpeed"' in html
    for value in ("default", "none", "fast", "normal", "slow"):
        assert f'value="{value}"' in html
    assert 'src="motion.js"' in html
    assert html.index('src="motion.js"') < html.index('src="app.js"')


# ── 1.1.0: learning UI, coach voice, keyboard play, accessibility ─────────

CSS_ACCESSIBILITY = [
    ("skip link", ".skip-link"),
    ("screen-reader only", ".sr-only"),
    ("focus ring", ":focus-visible"),
    ("keyboard cursor ring", ".sq.cursor"),
    ("drag origin highlight", ".sq.origin"),
    ("snap-back shake", "piece-shake 320ms"),
    ("lesson row active", ".lesson-row.on"),
    ("lesson marks", ".lesson-mark"),
    ("settings toggles", ".settings-card .toggle"),
    ("mode switch button", ".mode-btn.on"),
    ("board touch action", "touch-action: none"),
    ("reduced motion media", "@media (prefers-reduced-motion: reduce)"),
]


@pytest.mark.parametrize("label,needle", CSS_ACCESSIBILITY, ids=[c[0] for c in CSS_ACCESSIBILITY])
def test_style_accessibility_contract(label, needle):
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    assert needle in css, f"{label}: {needle!r} missing from style.css"


APP_LEARNING = [
    ("section switch", "setSection(button.dataset.section)"),
    ("lesson list api", "api/lessons"),
    ("start lesson", "'api/lesson'"),
    ("lesson hint api", "api/lesson/hint"),
    ("lesson verdict", "showLessonVerdict(st.lesson)"),
    ("lesson progress ids", "progress.completed_ids"),
    ("wrong move sound", "playSound('illegal')"),
    ("next lesson", "nextLesson"),
    ("tts manifest", "tts/manifest.json"),
    ("tts throttle", "MOTION.shouldSpeak"),
    ("tts clip pick", "MOTION.pickClip"),
    ("tts intent", "MOTION.ttsIntent"),
    ("voice gate", "function voiceReady()"),
    ("elo chips", "dataset.elo"),
    ("adaptive toggle", "adaptiveToggle"),
    ("voice toggle", "voiceToggle"),
    ("voice volume", "voice_volume"),
    ("settings persist", "api('api/settings'"),
    ("live region", "$('liveRegion')"),
    ("gridcell role", "setAttribute('role', 'gridcell')"),
    ("square labels", "MOTION.squareLabel"),
    ("keyboard cursor", "MOTION.cursorSquare"),
    ("keyboard confirm", "function activateCursor()"),
    ("long press", "MOTION.LONG_PRESS_MS"),
    ("promo keyboard", "event.target.closest('#promo')"),
    ("snap back", "function snapBack("),
    ("escape cancels", "clearPremove();"),
    ("reduced motion", "MOTION.reducedMotion()"),
]


@pytest.mark.parametrize("label,needle", APP_LEARNING, ids=[c[0] for c in APP_LEARNING])
def test_app_learning_contract(label, needle):
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert needle in app, f"{label}: {needle!r} missing from app.js"


def test_app_has_no_hardcoded_tts_path():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "tts/cs/" not in app, "clip paths must come from manifest.json"
    assert ".mp3" not in app.split("vendor/sounds")[0].split("tts/manifest.json")[1]


# ── 1.1.0 r2: valid ARIA grid structure (board accessible name / cursor) ──

def _collapsed(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_board_wrapper_no_longer_traps_browse_mode():
    html = _collapsed(STATIC / "index.html")
    assert 'role="application"' not in html
    # the grid is the widget: it takes focus, so aria-activedescendant applies
    assert 'id="squares" role="grid" tabindex="0"' in html
    assert 'aria-activedescendant="sq-e2"' in html
    assert 'aria-rowcount="8"' in html
    assert 'aria-colcount="8"' in html
    assert 'aria-describedby="boardKeysHint"' in html
    # skip link must land on the focusable grid, not the bare wrapper
    assert 'href="#squares"' in html


def test_app_js_owns_rows_instead_of_orphan_gridcells():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "setAttribute('role', 'row')" in app
    assert "'aria-rowindex'" in app
    assert "'aria-colindex'" in app
    assert 'querySelectorAll(\'[role="row"]\')' in app
    # 1-based DOM ids per square, orientation-independent
    assert "return `sq-${square}`;" in app
    # the cursor is an active descendant now, not aria-current
    assert "'aria-activedescendant'" in app
    assert "aria-current" not in app


def test_app_js_dom_row_loop_is_eight_by_eight():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    body = app[app.index("function buildSquares()"):app.index("function buildSquares()") + 1400]
    assert body.count("setAttribute('role', 'row')") == 1
    assert "for (let ry = 0; ry < 8; ry += 1)" in body
    assert "for (let fx = 0; fx < 8; fx += 1)" in body
    assert "row.appendChild(cell)" in body
    assert "row.style.display = 'contents'" in body  # layout and CSS untouched
    assert "$('squares').children" not in app, "cells now live one level deeper"


def test_aria_live_announcements_survive_the_restructure():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    html = _collapsed(STATIC / "index.html")
    assert 'id="liveRegion"' in html and 'aria-live="polite"' in html
    # move, verdict/blunder and lesson feedback paths all still announce
    assert "announce(`${move.color === st.my_color" in app
    assert "announce(st.note.text)" in app
    assert "announce(host.textContent)" in app
    assert "function announce(" in app


def test_board_labels_stay_bilingual():
    html = _collapsed(STATIC / "index.html")
    assert 'data-i18n-aria-label="board"' in html
    proc = run_node(
        "-e",
        "const M=require('./chesscoach/static/motion.js');"
        "process.stdout.write([M.squareLabel('e4','wp','cs'),M.squareLabel('e4','wp','en')].join('|'))",
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "e4, bílý pěšec|e4, white pawn"


def test_voice_throttle_values_match_the_spec():
    proc = run_node(
        "-e",
        "const M=require('./chesscoach/static/motion.js');"
        "process.stdout.write([M.TTS_MIN_GAP_MS, M.TTS_REPEAT_MS].join(','))",
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "2000,4000"


def test_tts_intents_match_the_manifest():
    import json

    manifest = json.loads((STATIC / "tts" / "manifest.json").read_text(encoding="utf-8"))
    proc = run_node(
        "-e",
        "process.stdout.write(require('./chesscoach/static/motion.js').TTS_INTENTS.join(','))",
    )
    assert proc.returncode == 0, proc.stderr
    frontend = proc.stdout.split(",")
    assert sorted(frontend) == sorted(manifest["clips"].keys())
    assert len(frontend) == 17


def test_html_learning_ui():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for needle in (
        'class="skip-link"',
        'id="modeSwitch"',
        'data-section="play"',
        'data-section="lessons"',
        'data-section="practice"',
        'id="lessonPanel"',
        'id="lessonList"',
        'id="lessonDetail"',
        'id="lessonTheory"',
        'id="lessonGoal"',
        'id="lessonHintBtn"',
        'id="lessonNextBtn"',
        'id="lessonFeedback"',
        'id="eloChips"',
        'id="adaptiveToggle"',
        'id="voiceToggle"',
        'id="voiceVolume"',
        'role="grid"',
        'id="liveRegion"',
        'aria-live="polite"',
        'tabindex="0"',
    ):
        assert needle in html, f"{needle!r} missing from index.html"


def test_every_icon_button_has_an_aria_label_key():
    import re

    html = (STATIC / "index.html").read_text(encoding="utf-8")
    buttons = re.findall(r"<button[^>]*class=\"[^\"]*icon-btn[^\"]*\"[^>]*>", html)
    assert buttons, "no icon buttons found"
    for button in buttons:
        assert "data-i18n-aria-label" in button, button
        assert "aria-label=" in button, button
