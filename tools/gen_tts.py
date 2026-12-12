#!/usr/bin/env python3
"""Build-time generator for the Czech coach voice clips (dev-only).

The app never synthesises anything at runtime: every clip is pre-rendered here,
committed under ``chesscoach/static/tts/`` and listed in ``manifest.json``.
This script is the *only* place that talks to the network (via ``edge-tts``).

Usage:
    python3 tools/gen_tts.py            # generate what is missing
    python3 tools/gen_tts.py --force    # re-render every clip
    python3 tools/gen_tts.py --dry-run  # print the plan, write nothing

Requires the ``edge-tts``, ``ffmpeg`` and ``ffprobe`` binaries on PATH (build
machine only, none of them is a runtime dependency of the package).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "chesscoach" / "static"
TTS_ROOT = STATIC / "tts"
MANIFEST_PATH = TTS_ROOT / "manifest.json"
CLIP_SUBDIR = "cs"

VOICE = "cs-CZ-AntoninNeural"
LANG = "cs"

#: Hard budget from the 1.1.0 spec.
MAX_CLIP_BYTES = 60_000
MAX_TOTAL_BYTES = 1_500_000
MAX_CLIPS = 40

#: Low bitrate mono keeps 34 clips far below the budget.
SAMPLE_RATE = "22050"
BITRATES = ("24k", "16k")

MIN_SECONDS = 0.4
MAX_SECONDS = 6.0

#: (intent, spoken Czech). Two variants per intent, both short enough to be
#: dropped into a game without stepping on the next move.
PHRASES: tuple[tuple[str, str], ...] = (
    ("game.start", "Hrajeme. Ty začínáš bílými."),
    ("game.start", "Tak jdeme na to. Dobrou hru."),
    ("move.best", "Přesně tak, nejlepší tah."),
    ("move.best", "Výborně, to je nejsilnější pokračování."),
    ("move.good", "Dobrý tah."),
    ("move.good", "To je solidní tah, jen tak dál."),
    ("move.inaccuracy", "Nepřesnost."),
    ("move.inaccuracy", "Tohle není nejlepší, ale jde to."),
    ("move.mistake", "Chyba."),
    ("move.mistake", "Tenhle tah ti ubere výhodu."),
    ("move.blunder", "Hrubá chyba!"),
    ("move.blunder", "Ach, to je velká chyba."),
    ("capture.good", "Dobré braní."),
    ("capture.good", "Materiál navíc, dobře zahrané."),
    ("check", "Šach! Kryj krále."),
    ("check", "Pozor, šach."),
    ("checkmate.win", "Mat! Vyhrál jsi."),
    ("checkmate.win", "Šach mat. Gratuluju k výhře."),
    ("checkmate.loss", "Mat. Prohrál jsi."),
    ("checkmate.loss", "Šach mat, tentokrát to nevyšlo."),
    ("draw", "Remíza."),
    ("draw", "Partie skončila nerozhodně."),
    ("castle", "Rošáda, král je v bezpečí."),
    ("castle", "Dobře, rošáda."),
    ("promotion", "Proměna! Nová dáma."),
    ("promotion", "Pěšec se mění, výborně."),
    ("lesson.correct", "Správně!"),
    ("lesson.correct", "Přesně tak, pokračuj dál."),
    ("lesson.wrong", "Zkus to jinak."),
    ("lesson.wrong", "To není ono, zkus jiný tah."),
    ("elo.up", "Zvyšuji úroveň."),
    ("elo.up", "Jdeš nahoru, nová úroveň."),
    ("elo.down", "Snižuji úroveň."),
    ("elo.down", "Trochu zvolním, nová úroveň."),
)

INTENTS: tuple[str, ...] = (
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


def slug(intent: str) -> str:
    """``move.best`` -> ``move-best`` (dots are not file friendly)."""
    return intent.replace(".", "-").replace("/", "-")


def planned_clips() -> list[tuple[str, str, Path]]:
    """Return ``(intent, text, static-relative path)`` in a stable order."""
    counters: dict[str, int] = {}
    plan: list[tuple[str, str, Path]] = []
    for intent, text in PHRASES:
        index = counters.get(intent, 0) + 1
        counters[intent] = index
        rel = Path("tts") / CLIP_SUBDIR / f"{slug(intent)}-{index}.mp3"
        plan.append((intent, text, rel))
    return plan


def _binary(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin" / name
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    raise SystemExit(f"required build tool not found on PATH: {name}")


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        output = (result.stderr or result.stdout or "").strip()
        raise SystemExit(f"command failed ({result.returncode}): {' '.join(cmd)}\n{output}")
    return result


def probe_duration(path: Path) -> float:
    result = _run(
        [
            _binary("ffprobe"),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ]
    )
    raw = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
    try:
        return float(raw)
    except ValueError as exc:  # pragma: no cover - only on a broken ffprobe
        raise SystemExit(f"{path}: ffprobe returned no duration ({raw!r})") from exc


def synthesise(text: str, dest: Path) -> int:
    """Render ``text`` into ``dest``; return the final size in bytes."""
    edge_tts = _binary("edge-tts")
    ffmpeg = _binary("ffmpeg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gen-tts-") as tmp:
        raw = Path(tmp) / "raw.mp3"
        _run([edge_tts, "--voice", VOICE, "--text", text, "--write-media", str(raw)])
        if not raw.is_file() or raw.stat().st_size == 0:
            raise SystemExit(f"edge-tts produced no audio for {dest.name}")

        encoded = Path(tmp) / "out.mp3"
        last_size = 0
        for bitrate in BITRATES:
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(raw),
                    "-map_metadata",
                    "-1",
                    "-ac",
                    "1",
                    "-ar",
                    SAMPLE_RATE,
                    "-codec:a",
                    "libmp3lame",
                    "-b:a",
                    bitrate,
                    str(encoded),
                ]
            )
            last_size = encoded.stat().st_size
            if last_size <= MAX_CLIP_BYTES:
                break
        else:
            raise SystemExit(
                f"{dest.name}: still {last_size} B at {BITRATES[-1]}, budget is {MAX_CLIP_BYTES} B",
            )

        duration = probe_duration(encoded)
        if not MIN_SECONDS <= duration <= MAX_SECONDS:
            raise SystemExit(
                f"{dest.name}: duration {duration:.2f}s outside "
                f"{MIN_SECONDS}-{MAX_SECONDS}s for {text!r}",
            )
        staging = dest.with_name(dest.name + ".tmp")
        shutil.copyfile(encoded, staging)
        os.replace(staging, dest)
    return dest.stat().st_size


def build_manifest(paths: dict[str, list[str]], generated: str) -> dict[str, object]:
    return {
        "voice": VOICE,
        "lang": LANG,
        "generated": generated,
        "clips": {intent: paths[intent] for intent in INTENTS if intent in paths},
    }


def read_manifest() -> dict[str, object] | None:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the Czech coach voice clips into chesscoach/static/tts/.",
    )
    parser.add_argument("--force", action="store_true", help="re-render clips that already exist")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    args = parser.parse_args(argv)

    plan = planned_clips()
    if len(plan) > MAX_CLIPS:
        raise SystemExit(f"plan has {len(plan)} clips, budget is {MAX_CLIPS}")
    unknown = sorted({intent for intent, _ in PHRASES} - set(INTENTS))
    if unknown:  # pragma: no cover - guards a typo in PHRASES
        raise SystemExit(f"phrases use intents missing from INTENTS: {unknown}")

    grouped: dict[str, list[str]] = {intent: [] for intent in INTENTS}
    written = skipped = total = 0
    for intent, text, rel in plan:
        dest = STATIC / rel
        grouped[intent].append(rel.as_posix())
        if dest.is_file() and dest.stat().st_size > 0 and not args.force:
            size = dest.stat().st_size
            skipped += 1
            total += size
            print(f"skip  {rel.as_posix():<30} {size:>6} B")
            continue
        if args.dry_run:
            written += 1
            print(f"plan  {rel.as_posix():<30} {text!r}")
            continue
        size = synthesise(text, dest)
        written += 1
        total += size
        print(f"write {rel.as_posix():<30} {size:>6} B  {text!r}")

    if args.dry_run:
        print(f"\ndry run: {written} to render, {skipped} present, plan={len(plan)}")
        return 0

    existing = read_manifest()
    generated = dt.date.today().isoformat()
    if (
        existing is not None
        and existing.get("voice") == VOICE
        and existing.get("lang") == LANG
        and isinstance(existing.get("clips"), dict)
        and existing["clips"] == grouped
        and isinstance(existing.get("generated"), str)
    ):
        generated = str(existing["generated"])
        print("manifest: unchanged")
    else:
        MANIFEST_PATH.write_text(
            json.dumps(build_manifest(grouped, generated), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"manifest: written {MANIFEST_PATH.relative_to(ROOT)}")

    files = [STATIC / Path(p) for paths in grouped.values() for p in paths]
    largest = max(files, key=lambda item: item.stat().st_size)
    print(
        f"\nsummary: {len(plan)} clips in {len(grouped)} intents "
        f"({written} written, {skipped} skipped), "
        f"total {total} B / {MAX_TOTAL_BYTES} B, "
        f"largest {largest.name} {largest.stat().st_size} B, voice {VOICE}",
    )
    if total > MAX_TOTAL_BYTES:
        raise SystemExit(f"total {total} B exceeds budget {MAX_TOTAL_BYTES} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
