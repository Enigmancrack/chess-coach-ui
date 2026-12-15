"""The pre-rendered Czech coach voice: manifest v2, files, budget and wiring.

The app never synthesises speech at runtime, so these tests treat the committed
mp3s as build artefacts: every manifest entry carries the exact Czech text the
coach bubble renders, the file it plays exists, decodes, and the family stays
inside the clip, per-clip and total size budget.

Manifest v2 is a *flat list*: ``clips`` is an array of
``{"intent", "file", "text"}`` objects, not a dict of intent -> paths.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import types
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "chesscoach" / "static"
TTS_DIR = STATIC / "tts"
MANIFEST_PATH = TTS_DIR / "manifest.json"
GENERATOR = ROOT / "tools" / "gen_tts.py"

VOICE = "cs-CZ-AntoninNeural"
LANG = "cs"
MANIFEST_VERSION = 2

#: Budget from the 1.2.0 spec: smallest intelligible mp3, no thinning out.
MAX_CLIP_BYTES = 40_000
MAX_TOTAL_BYTES = 2_500_000
MIN_CLIPS = 150
MAX_CLIPS = 320
MIN_SECONDS = 0.4
MAX_SECONDS = 8.0
SAMPLE_RATES = {16_000, 22_050}

VERDICTS = (
    "move.brilliant",
    "move.great",
    "move.best",
    "move.good",
    "move.book",
    "move.inaccuracy",
    "move.mistake",
    "move.blunder",
    "move.miss",
)
EVENTS = (
    "game.start",
    "game.end.win",
    "game.end.loss",
    "game.end.draw",
    "check",
    "checkmate.win",
    "checkmate.loss",
    "castle",
    "promotion",
    "capture.big",
    "tenseconds",
)
PUZZLES = ("puzzle.intro", "puzzle.correct", "puzzle.wrong", "puzzle.reveal", "puzzle.streak")
ENCOURAGEMENT = ("praise.streak3", "praise.streak5", "warn.hanging", "warn.time")
REVIEW = ("review.good", "review.mixed", "review.bad")

EXPECTED_CLIPS = 223
EXPECTED_INTENTS = 134

#: Files the frontend is allowed to mention next to the manifest.
WIRED_FILES = ("app.js", "motion.js", "index.html")


def load_manifest() -> dict[str, Any]:
    assert MANIFEST_PATH.is_file(), f"missing manifest: {MANIFEST_PATH}"
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "manifest must be a JSON object"
    return data


def clips() -> list[dict[str, Any]]:
    data = load_manifest()["clips"]
    assert isinstance(data, list), "manifest v2 stores clips as a flat list"
    return data


def clip_files() -> list[str]:
    return [str(entry["file"]) for entry in clips()]


def intents_by_file() -> dict[str, str]:
    return {str(entry["file"]): str(entry["intent"]) for entry in clips()}


def load_generator() -> types.ModuleType:
    assert GENERATOR.is_file(), f"missing generator: {GENERATOR}"
    spec = importlib.util.spec_from_file_location("_gen_tts", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifest_has_the_v2_schema():
    manifest = load_manifest()
    assert set(manifest) == {"version", "voice", "lang", "generated", "clips"}
    assert manifest["version"] == MANIFEST_VERSION
    assert manifest["voice"] == VOICE
    assert manifest["lang"] == LANG
    assert isinstance(manifest["generated"], str)
    assert len(manifest["generated"]) == 10, "generated is an ISO date (YYYY-MM-DD)"
    assert manifest["generated"][4] == "-" and manifest["generated"][7] == "-"


def test_every_clip_carries_intent_file_and_non_empty_text():
    bad: list[str] = []
    for index, entry in enumerate(clips()):
        if not isinstance(entry, dict):
            bad.append(f"[{index}] is not an object")
            continue
        if set(entry) != {"intent", "file", "text"}:
            bad.append(f"[{index}] keys {sorted(entry)}")
            continue
        if not isinstance(entry["intent"], str) or not entry["intent"].strip():
            bad.append(f"[{index}] empty intent")
        if not isinstance(entry["file"], str) or not entry["file"].strip():
            bad.append(f"[{index}] empty file")
        text = entry["text"]
        if not isinstance(text, str) or not text.strip():
            bad.append(f"[{index}] empty text for {entry.get('intent')}")
        elif text != text.strip():
            bad.append(f"[{index}] text has stray whitespace: {text!r}")
    assert not bad, "manifest v2 entries are broken: " + "; ".join(bad[:10])


def test_clip_count_stays_inside_the_budget():
    total = len(clips())
    assert total >= MIN_CLIPS, f"{total} clips is below the {MIN_CLIPS} the coach needs"
    assert total <= MAX_CLIPS, f"{total} clips exceeds {MAX_CLIPS}"


def test_intent_families_are_complete():
    intents = {entry["intent"] for entry in clips()}
    for intent in (*VERDICTS, *EVENTS, *PUZZLES, *ENCOURAGEMENT, *REVIEW):
        assert intent in intents, f"missing intent family: {intent}"
    verdict_counts = {
        intent: sum(1 for entry in clips() if entry["intent"] == intent) for intent in VERDICTS
    }
    assert all(count == 5 for count in verdict_counts.values()), verdict_counts
    review_counts = {
        intent: sum(1 for entry in clips() if entry["intent"] == intent) for intent in REVIEW
    }
    assert all(count == 2 for count in review_counts.values()), review_counts
    for number in range(1, 25):
        assert f"tip.{number}" in intents, f"missing tip.{number}"
        assert sum(1 for entry in clips() if entry["intent"] == f"tip.{number}") == 2


def test_manifest_has_the_expected_clip_and_intent_totals():
    entries = clips()
    intents = {entry["intent"] for entry in entries}
    assert len(entries) == EXPECTED_CLIPS
    assert len(intents) == EXPECTED_INTENTS


def test_every_lesson_has_goal_hint_and_explanation_clips():
    generator = load_generator()
    from chesscoach import lessons

    intents = {entry["intent"] for entry in clips()}
    assert len(lessons.LESSONS) == 24
    missing: list[str] = []
    for lesson in lessons.LESSONS:
        for part in ("goal", "hint", "explain"):
            intent = f"lesson.{lesson.id}.{part}"
            if intent not in intents:
                missing.append(intent)
    assert not missing, f"lessons without spoken clips: {missing}"
    lesson_clips = [
        entry for entry in clips()
        if entry["intent"].startswith("lesson.") and entry["intent"].count(".") == 2
    ]
    assert len(lesson_clips) == 24 * 3 == len(generator.lesson_clips())


def test_lesson_texts_come_from_the_shipped_catalogs():
    """The audio must say exactly what the lesson screen shows."""
    from chesscoach import i18n, lessons

    spoken = {entry["intent"]: entry["text"] for entry in clips()}
    for lesson in lessons.LESSONS:
        for part, key in (
            ("goal", lesson.goal),
            ("hint", lesson.hint),
            ("explain", lesson.explanation),
        ):
            expected = i18n.t(key, LANG).strip()
            assert spoken[f"lesson.{lesson.id}.{part}"] == expected


def test_intent_file_pairs_and_paths_are_unique_and_static_relative():
    entries = clips()
    pairs = [(entry["intent"], entry["file"]) for entry in entries]
    assert len(pairs) == len(set(pairs)), "duplicate intent+file pair in the manifest"
    files = [entry["file"] for entry in entries]
    assert len(files) == len(set(files)), "two intents share one file"
    for path in files:
        assert isinstance(path, str) and path
        assert not path.startswith("/"), path
        assert path.startswith(f"tts/{LANG}/"), path
        assert path.endswith(".mp3"), path
        assert ".." not in Path(path).parts, path
    # Variants of one intent are different recordings, never the same file.
    per_intent: dict[str, list[str]] = {}
    for intent, file in pairs:
        per_intent.setdefault(intent, []).append(file)
    for intent, grouped in per_intent.items():
        assert len(grouped) == len(set(grouped)), f"{intent} repeats a file"
    # And they say different things.
    texts: dict[str, list[str]] = {}
    for entry in entries:
        texts.setdefault(entry["intent"], []).append(entry["text"])
    for intent, grouped in texts.items():
        assert len(grouped) == len(set(grouped)), f"{intent} repeats a phrase"


def test_every_referenced_file_exists_and_is_a_real_mp3():
    bad: list[str] = []
    for path in clip_files():
        file = STATIC / path
        if not file.is_file():
            bad.append(f"{path}: missing")
            continue
        data = file.read_bytes()
        if len(data) < 1_000:
            bad.append(f"{path}: only {len(data)} B")
        elif data[:3] != b"ID3" and data[0] != 0xFF:
            bad.append(f"{path}: not an mp3")
    assert not bad, "broken clips: " + ", ".join(bad[:10])


def test_size_budget_per_clip_and_in_total():
    sizes = {path: (STATIC / path).stat().st_size for path in clip_files()}
    too_big = {path: size for path, size in sizes.items() if size > MAX_CLIP_BYTES}
    assert not too_big, f"clips over {MAX_CLIP_BYTES} B: {too_big}"
    total = sum(sizes.values())
    assert total <= MAX_TOTAL_BYTES, f"{total} B exceeds {MAX_TOTAL_BYTES} B"


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe (ffmpeg) not installed")
def test_every_clip_probes_as_mono_low_rate_and_sane_duration():
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    bad: list[str] = []
    for path in clip_files():
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=channels,sample_rate:format=duration",
                "-of",
                "json",
                str(STATIC / path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            bad.append(f"{path}: ffprobe failed ({result.stderr.strip()})")
            continue
        try:
            payload = json.loads(result.stdout)
            stream = payload["streams"][0]
            duration = float(payload["format"]["duration"])
            channels = int(stream["channels"])
            sample_rate = int(stream["sample_rate"])
        except (KeyError, IndexError, TypeError, ValueError):
            bad.append(f"{path}: no usable stream info")
            continue
        if channels != 1:
            bad.append(f"{path}: {channels} channels")
        if sample_rate not in SAMPLE_RATES:
            bad.append(f"{path}: {sample_rate} Hz")
        if not MIN_SECONDS <= duration <= MAX_SECONDS:
            bad.append(f"{path}: {duration:.2f}s")
    assert not bad, "clips outside the encoding contract: " + ", ".join(bad[:10])


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe (ffmpeg) not installed")
def test_encoding_quality_floor_holds_for_the_rendered_set():
    """The regenerated set is 22050 Hz; rare long-clip fallbacks stay allowed."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    low_rate: list[str] = []
    bitrates: list[int] = []
    for path in clip_files():
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=sample_rate,bit_rate",
                "-of",
                "json",
                str(STATIC / path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"{path}: ffprobe failed ({result.stderr.strip()})"
        stream = json.loads(result.stdout)["streams"][0]
        sample_rate = int(stream["sample_rate"])
        if sample_rate < 22_050:
            low_rate.append(f"{path}: {sample_rate} Hz")
        bitrates.append(int(stream.get("bit_rate") or 0))
    assert not low_rate, "clips below 22050 Hz: " + ", ".join(low_rate[:10])
    hq = sum(1 for bitrate in bitrates if bitrate >= 24_000)
    assert hq * 10 >= len(bitrates) * 9, f"only {hq}/{len(bitrates)} clips at >= 24 kbps"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_every_clip_decodes_without_errors():
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    for path in clip_files():
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(STATIC / path), "-f", "null", "-"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"{path}: {result.stderr.strip()}"
        assert "error" not in result.stderr.lower(), f"{path}: {result.stderr.strip()}"


def test_generator_plan_matches_the_committed_manifest():
    generator = load_generator()
    assert generator.VOICE == VOICE
    assert generator.LANG == LANG
    assert generator.MANIFEST_VERSION == MANIFEST_VERSION
    planned = [
        {"intent": clip.intent, "file": clip.file.as_posix(), "text": clip.text}
        for clip in generator.planned_clips()
    ]
    assert planned == clips(), "tools/gen_tts.py and the manifest have drifted apart"


def test_generator_keeps_the_committed_phrases_inside_the_budget():
    generator = load_generator()
    assert generator.MAX_CLIP_BYTES == MAX_CLIP_BYTES
    assert generator.MAX_TOTAL_BYTES == MAX_TOTAL_BYTES
    assert generator.MAX_CLIPS == MAX_CLIPS
    assert generator.MIN_SECONDS == MIN_SECONDS
    assert generator.MAX_SECONDS == MAX_SECONDS
    assert generator.TIERS == (
        (22_050, "24k"),
        (22_050, "16k"),
        (16_000, "16k"),
    ), "encode from the highest-quality tier first, keep the budget fallbacks"
    assert all(sample_rate in SAMPLE_RATES for sample_rate, _ in generator.TIERS)
    for clip in generator.planned_clips():
        assert clip.text.strip(), f"empty phrase for {clip.intent}"
        assert clip.file.as_posix().startswith(f"tts/{LANG}/"), clip.file


def test_generator_marks_changed_text_as_stale():
    """A re-worded phrase must re-render, not silently keep old audio."""
    generator = load_generator()
    manifest = {
        "version": MANIFEST_VERSION,
        "voice": VOICE,
        "lang": LANG,
        "generated": "2026-12-13",
        "clips": [{"intent": "check", "file": "tts/cs/check-1.mp3", "text": "staré znění"}],
    }
    known = generator.existing_texts(manifest)
    assert known[("check", "tts/cs/check-1.mp3")] == "staré znění"
    assert generator.existing_texts({"version": 1, "clips": {}}) == {}


def test_frontend_references_only_manifest_paths():
    allowed = set(clip_files())
    offenders: list[str] = []
    for name in WIRED_FILES:
        file = STATIC / name
        if not file.is_file():
            continue
        for line_no, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
            for token in line.replace('"', " ").replace("'", " ").replace("`", " ").split():
                if (
                    token.startswith(f"tts/{LANG}/")
                    and token.endswith(".mp3")
                    and token not in allowed
                ):
                    offenders.append(f"{name}:{line_no}: {token}")
    assert not offenders, "hardcoded tts paths outside the manifest: " + ", ".join(offenders)


def test_app_js_hardcodes_no_tts_clip_path():
    app = STATIC / "app.js"
    assert app.is_file(), "the coach UI must ship app.js"
    source = app.read_text(encoding="utf-8")
    assert f"tts/{LANG}/" not in source, "clip paths must come from tts/manifest.json"
    assert "tts/manifest.json" in source, "app.js must load the manifest"


def test_manifest_is_served_from_the_static_root():
    assert TTS_DIR.is_dir()
    rel = MANIFEST_PATH.relative_to(STATIC).as_posix()
    assert rel == "tts/manifest.json"
