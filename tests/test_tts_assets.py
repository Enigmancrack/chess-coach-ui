"""The pre-rendered Czech coach voice: manifest, files, budget and wiring.

The app must never synthesise speech at runtime, so these tests treat the
committed mp3s as build artefacts: they exist, they decode, they fit the size
budget, and the frontend may only reference the paths listed in the manifest.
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

INTENTS = (
    "game.start",
    "move.best",
    "move.good",
    "move.inaccuracy",
    "move.mistake",
    "move.blunder",
    "capture.good",
    "check",
    "checkmate.win",
    "checkmate.loss",
    "draw",
    "castle",
    "promotion",
    "lesson.correct",
    "lesson.wrong",
    "elo.up",
    "elo.down",
)

MAX_CLIP_BYTES = 60_000
MAX_TOTAL_BYTES = 1_500_000
MAX_CLIPS = 40
MIN_SECONDS = 0.4
MAX_SECONDS = 6.0

#: Files the frontend is allowed to mention next to the manifest.
WIRED_FILES = ("app.js", "motion.js", "index.html")


def load_manifest() -> dict[str, Any]:
    assert MANIFEST_PATH.is_file(), f"missing manifest: {MANIFEST_PATH}"
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "manifest must be a JSON object"
    return data


def clip_paths() -> list[str]:
    clips = load_manifest()["clips"]
    return [path for paths in clips.values() for path in paths]


def load_generator() -> types.ModuleType:
    assert GENERATOR.is_file(), f"missing generator: {GENERATOR}"
    spec = importlib.util.spec_from_file_location("_gen_tts", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifest_has_the_expected_schema():
    manifest = load_manifest()
    assert set(manifest) == {"voice", "lang", "generated", "clips"}
    assert manifest["voice"] == VOICE
    assert manifest["lang"] == LANG
    assert isinstance(manifest["generated"], str)
    assert len(manifest["generated"]) == 10, "generated is an ISO date (YYYY-MM-DD)"
    assert manifest["generated"][4] == "-" and manifest["generated"][7] == "-"
    assert isinstance(manifest["clips"], dict)


def test_all_seventeen_intents_are_present():
    clips = load_manifest()["clips"]
    assert set(clips) == set(INTENTS)
    assert len(clips) == 17


def test_every_intent_has_two_variants_without_exceeding_the_clip_budget():
    clips = load_manifest()["clips"]
    for intent in INTENTS:
        variants = clips[intent]
        assert len(variants) == 2, f"{intent} needs 2 variants, got {variants}"
    total = sum(len(variants) for variants in clips.values())
    assert total <= MAX_CLIPS, f"{total} clips exceeds {MAX_CLIPS}"


def test_referenced_paths_are_unique_static_relative_mp3s():
    paths = clip_paths()
    assert len(paths) == len(set(paths)), "duplicate path in the manifest"
    for path in paths:
        assert not path.startswith("/"), path
        assert path.startswith(f"tts/{LANG}/"), path
        assert path.endswith(".mp3"), path
        assert ".." not in Path(path).parts, path


def test_every_referenced_file_exists_and_is_a_real_mp3():
    for path in clip_paths():
        file = STATIC / path
        assert file.is_file(), f"missing clip: {path}"
        data = file.read_bytes()
        assert len(data) > 2_000, f"{path} is suspiciously small ({len(data)} B)"
        assert data[:3] == b"ID3" or data[0] == 0xFF, f"{path} is not an mp3"


def test_size_budget_per_clip_and_in_total():
    sizes = {path: (STATIC / path).stat().st_size for path in clip_paths()}
    too_big = {path: size for path, size in sizes.items() if size > MAX_CLIP_BYTES}
    assert not too_big, f"clips over {MAX_CLIP_BYTES} B: {too_big}"
    total = sum(sizes.values())
    assert total <= MAX_TOTAL_BYTES, f"{total} B exceeds {MAX_TOTAL_BYTES} B"


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe (ffmpeg) not installed")
def test_every_clip_decodes_and_lasts_between_0_4_and_6_seconds():
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    bad: dict[str, str] = {}
    for path in clip_paths():
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(STATIC / path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        raw = result.stdout.strip()
        assert result.returncode == 0, f"{path}: ffprobe failed: {result.stderr.strip()}"
        try:
            duration = float(raw)
        except ValueError:
            bad[path] = f"no duration ({raw!r})"
            continue
        if not MIN_SECONDS <= duration <= MAX_SECONDS:
            bad[path] = f"{duration:.2f}s"
    assert not bad, f"clips outside {MIN_SECONDS}-{MAX_SECONDS}s: {bad}"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_every_clip_decodes_without_errors():
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    for path in clip_paths():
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
    planned: dict[str, list[str]] = {intent: [] for intent in INTENTS}
    for intent, text, rel in generator.planned_clips():
        assert text.strip(), f"empty phrase for {intent}"
        planned[intent].append(rel.as_posix())
    assert planned == load_manifest()["clips"]


def test_generator_keeps_the_committed_phrases_inside_the_budget():
    generator = load_generator()
    assert len(generator.PHRASES) <= MAX_CLIPS
    for intent, text in generator.PHRASES:
        assert intent in INTENTS, intent
        assert len(text) <= 80, f"{intent}: phrase too long ({len(text)} chars)"
    assert generator.MAX_CLIP_BYTES == MAX_CLIP_BYTES
    assert generator.MAX_TOTAL_BYTES == MAX_TOTAL_BYTES


def test_frontend_references_only_manifest_paths():
    allowed = set(clip_paths())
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


def test_manifest_is_served_from_the_static_root():
    assert TTS_DIR.is_dir()
    rel = MANIFEST_PATH.relative_to(STATIC).as_posix()
    assert rel == "tts/manifest.json"
