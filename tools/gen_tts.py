#!/usr/bin/env python3
"""Build-time generator for the Czech coach voice clips (dev-only).

The app never synthesises anything at runtime: every clip is pre-rendered here,
committed under ``chesscoach/static/tts/`` and listed in ``manifest.json``.
This script is the *only* place that talks to the network (via ``edge-tts``).

Manifest v2 is a flat list: every clip carries its ``intent``, its ``file``
(static-relative path) and the exact ``text`` that is spoken.  The frontend
renders that same ``text`` in the coach bubble and plays ``file``, so the audio
and the bubble can never drift apart.

Usage:
    python3 tools/gen_tts.py                  # render what is missing/stale
    python3 tools/gen_tts.py --force          # re-render every clip
    python3 tools/gen_tts.py --only lesson.   # only intents with this prefix
    python3 tools/gen_tts.py --dry-run        # print the plan, write nothing

Lesson clips are built from ``chesscoach/lessons.py`` + ``chesscoach/i18n.py``
at plan time, so a lesson text edit can never leave an outdated recording
behind: a changed text invalidates the clip and it is rendered again.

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
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # `python3 tools/gen_tts.py` from anywhere
    sys.path.insert(0, str(ROOT))

from chesscoach import i18n, lessons  # noqa: E402  (needs the sys.path fix above)

STATIC = ROOT / "chesscoach" / "static"
TTS_ROOT = STATIC / "tts"
MANIFEST_PATH = TTS_ROOT / "manifest.json"
CLIP_SUBDIR = "cs"

VOICE = "cs-CZ-AntoninNeural"
LANG = "cs"
MANIFEST_VERSION = 2

#: Hard budget from the 1.2.0 spec (smallest intelligible mp3, total <= 2.5 MB).
MAX_CLIP_BYTES = 40_000
MAX_TOTAL_BYTES = 2_500_000
MAX_CLIPS = 320

#: Encoding ladder: start at 22.05 kHz / 24 kbps mono (the best intelligible
#: quality) and fall back *per clip* only when the result exceeds the per-clip
#: budget or stops being usable (decode errors or a broken duration).  Speech at
#: 16 kHz / 16 kbps stays intelligible, so it is the last-resort fallback that
#: keeps the whole set inside the 2.5 MB budget.  mp3 only - Opus/WebM was not
#: measurably smaller at equal intelligibility for these short clips and would
#: split the manifest extensions.
TIERS: tuple[tuple[int, str], ...] = ((22_050, "24k"), (22_050, "16k"), (16_000, "16k"))

MIN_SECONDS = 0.4
MAX_SECONDS = 8.0

#: Long lesson texts exceed ``MAX_SECONDS`` at the natural pace; a mild speed-up
#: keeps the clip inside the budget without touching a single spoken word.
RATES = ("+0%", "+10%", "+20%")

#: Game verdicts: five spoken variants each, so the coach does not repeat
#: itself on every move of a long game.
VERDICTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("move.brilliant", (
        "Brilantní tah!",
        "To je nádhera, brilantní.",
        "Brilantní, tohle je mistrovské.",
        "Perfektní nápad, brilantní tah.",
        "Brilantní! Tohle je paráda.",
    )),
    ("move.great", (
        "Skvělý tah.",
        "Velmi silné pokračování.",
        "Skvělé, takhle dál.",
        "Skvělý tah, tohle má hlavu a patu.",
        "Výborně, tohle je silné.",
    )),
    ("move.best", (
        "Přesně tak, nejlepší tah.",
        "Výborně, to je nejsilnější pokračování.",
        "Nejlepší tah, bravo.",
        "Správně, to je nejlepší tah.",
        "Tohle je přesně ono, nejlepší volba.",
    )),
    ("move.good", (
        "Dobrý tah.",
        "To je solidní tah, jen tak dál.",
        "Dobré, rozumný tah.",
        "Slušný tah, pokračuj.",
        "Dobrá volba, tak dál.",
    )),
    ("move.book", (
        "Teorie, knižní tah.",
        "Takhle se to hraje, teorie.",
        "Známý tah z učebnice.",
        "Otevírka, známý postup.",
        "To je teorie, klasika.",
    )),
    ("move.inaccuracy", (
        "Nepřesnost.",
        "Tohle není nejlepší, ale jde to.",
        "Malá nepřesnost, dá se to.",
        "Trochu nepřesné, ale nic tragického.",
        "Nepřesný tah, soupeř to může využít.",
    )),
    ("move.mistake", (
        "Chyba.",
        "Tenhle tah ti ubere výhodu.",
        "To je chyba, soupeř tě potrestá.",
        "Chyba, přišel jsi o výhodu.",
        "Tohle je chyba, dávej pozor.",
    )),
    ("move.blunder", (
        "Hrubá chyba!",
        "Ach, to je velká chyba.",
        "Hrubka, tohle bolí.",
        "To je hrubka, pozor na figury.",
        "Velká chyba, tahle bolí.",
    )),
    ("move.miss", (
        "Minul jsi silnější tah.",
        "Neviděl jsi lepší možnost.",
        "Škoda, nejlepší tah ti unikl.",
        "Unikl ti lepší tah.",
        "Škoda, mohl jsi zahrát silněji.",
    )),
)

#: Board and game events: two variants each.
EVENTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("game.start", (
        "Hrajeme. Ty začínáš bílými.",
        "Tak jdeme na to. Dobrou hru.",
    )),
    ("game.end.win", (
        "Konec partie. Vyhrál jsi!",
        "Výborně, tahle partie je tvoje.",
    )),
    ("game.end.loss", (
        "Konec partie. Tentokrát prohra.",
        "Prohrál jsi, ale každá partie něco naučí.",
    )),
    ("game.end.draw", (
        "Remíza, partie skončila nerozhodně.",
        "Konec, bod má každý.",
    )),
    ("check", (
        "Šach! Kryj krále.",
        "Pozor, šach.",
    )),
    ("checkmate.win", (
        "Mat! Vyhrál jsi.",
        "Šach mat. Gratuluju k výhře.",
    )),
    ("checkmate.loss", (
        "Mat. Prohrál jsi.",
        "Šach mat, tentokrát to nevyšlo.",
    )),
    ("castle", (
        "Rošáda, král je v bezpečí.",
        "Dobře, rošáda.",
    )),
    ("promotion", (
        "Proměna! Nová dáma.",
        "Pěšec se mění, výborně.",
    )),
    ("capture.big", (
        "Velké braní, to je zisk.",
        "Dobře, bereš figuru.",
    )),
    ("tenseconds", (
        "Posledních deset sekund.",
        "Deset sekund do konce.",
    )),
)

#: Puzzle deck: intro, feedback, the reveal and streak praise.
PUZZLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("puzzle.intro", (
        "Tvoje puzzle. Najdi nejlepší tah.",
        "Pozice z tvé partie. Co zahraješ?",
    )),
    ("puzzle.correct", (
        "Správně!",
        "Přesně tak, to je řešení.",
    )),
    ("puzzle.wrong", (
        "To není ono. Zkus to znovu.",
        "Ne, hledej dál.",
    )),
    ("puzzle.reveal", (
        "Řešení je tady.",
        "Ukazuju řešení.",
    )),
    ("puzzle.streak", (
        "Série roste, pokračuj!",
        "Skvělá série, jen dál!",
    )),
)

#: Encouragement after streaks and warnings when the position is about to go.
ENCOURAGEMENT: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("praise.streak3", (
        "Tři v řadě, paráda!",
        "Série tří, výborně.",
    )),
    ("praise.streak5", (
        "Pět v řadě, to je forma!",
        "Pět správných, klobouk dolů.",
    )),
    ("warn.hanging", (
        "Pozor, visí ti figura.",
        "Nekrytá figura, pozor.",
    )),
    ("warn.time", (
        "Dochází čas.",
        "Máš málo času, zrychli.",
    )),
)

#: End-of-game review summary keyed by accuracy band.
REVIEW: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("review.good", (
        "Pěkná partie, přesnost vysoká.",
        "Tohle byla slušná hra, tak dál.",
    )),
    ("review.mixed", (
        "Partie měla své světlé i temné chvíle.",
        "Mix dobrého i chybného, je na čem pracovat.",
    )),
    ("review.bad", (
        "Neber si to moc, každá partie něco naučí.",
        "Dnes to nevyšlo, zkus to znovu a půjde to lépe.",
    )),
)

#: Intents the 1.1.0 frontend still speaks by name.  They stay in the manifest
#: so no code path that the 1.2.0 rewrite has not touched yet goes silent.
LEGACY: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("capture.good", (
        "Dobré braní.",
        "Materiál navíc, dobře zahrané.",
    )),
    ("draw", (
        "Remíza.",
        "Partie skončila nerozhodně.",
    )),
    ("lesson.correct", (
        "Správně!",
        "Přesně tak, pokračuj dál.",
    )),
    ("lesson.wrong", (
        "Zkus to jinak.",
        "To není ono, zkus jiný tah.",
    )),
    ("elo.up", (
        "Zvyšuji úroveň.",
        "Jdeš nahoru, nová úroveň.",
    )),
    ("elo.down", (
        "Snižuji úroveň.",
        "Trochu zvolním, nová úroveň.",
    )),
)

#: 24 short beginner tips, two wordings each (``tip.<n>``), separated by ``|``.
TIPS: tuple[str, ...] = (
    "Nejdřív vyviď jezdce a střelce.|Na začátku dávej figury do hry.",
    "Postav pěšce do středu desky.|Střed desky ovládej pěšci.",
    "Než zahraješ, zkontroluj, co hrozí.|Vždy se podívej na soupeřovy hrozby.",
    "Nehraj jedním kusem dvakrát.|Netahej stejnou figurou znovu a znovu.",
    "Krále ukryj rošádou.|Rošáda dostane krále do bezpečí.",
    "Dámu nevystavuj na začátku.|S dámou počkej, až bude bezpečno.",
    "Každý tah musí něco dělat.|Tah bez účelu je ztracený čas.",
    "Ber, jen když je to výhodné.|Neber každou figuru, počítej výměny.",
    "Visící figura se ztrácí.|Nekrytá figura je pozvánka k útoku.",
    "Šach není cíl, mat je cíl.|Šachy dávej, jen když něco získáš.",
    "Počítej, co přijde po tvém tahu.|Dívej se o tah dopředu.",
    "V koncovce jde pěšec dopředu.|Pěšci rozhodují koncovky.",
    "Král v koncovce bojuje.|Ve finále krále zapoj.",
    "Dvojpěšci jsou slabina.|Vyhýbej se zdvojeným pěšcům.",
    "Otevřený sloupec patří věži.|Věž patří na volný sloupec.",
    "Střelec miluje dlouhé diagonály.|Střelce drž na volné diagonále.",
    "Jezdec potřebuje oporu.|Jezdec na okraji je slabý.",
    "Neotvírej krále zbytečně.|Pěšci před králem drží pevnost.",
    "Vyměňuj, když jsi vpředu.|Kdo vede, ten vyměňuje figury.",
    "Hraj na slabá pole soupeře.|Útoč tam, kde soupeř nemá krytí.",
    "Každý šach zvaž, nehraj ho slepě.|Šach, který nic nezíská, ti bere čas.",
    "Mysli na soupeřův nejlepší tah.|Počítej s tím nejlepším soupeřem.",
    "Figury drž pohromadě.|Rozházené figury se nebrání.",
    "Prohru si projdi a pouč se.|Z každé partie si vezmi jednu lekci.",
)


class Clip(NamedTuple):
    """One planned clip: what is said, and where the mp3 lives."""

    intent: str
    text: str
    file: Path  # static-relative, e.g. ``tts/cs/move-best-1.mp3``


def slug(intent: str) -> str:
    """``move.best`` -> ``move-best`` (dots are not file friendly)."""
    return intent.replace(".", "-").replace("/", "-").replace(" ", "-")


def lesson_clips() -> list[tuple[str, str]]:
    """``[(intent, czech text)]`` for every lesson goal/hint/explanation.

    The text is read from the shipped catalogs, never hand-copied: a lesson
    edit changes the plan, which re-renders the clip.
    """
    out: list[tuple[str, str]] = []
    for lesson in lessons.LESSONS:
        for part, key in (
            ("goal", lesson.goal),
            ("hint", lesson.hint),
            ("explain", lesson.explanation),
        ):
            text = i18n.t(key, LANG).strip()
            if not text:
                raise SystemExit(f"empty {LANG} text for {lesson.id}/{part}")
            out.append((f"lesson.{lesson.id}.{part}", text))
    return out


def planned_clips() -> list[Clip]:
    """Every clip the manifest must contain, in a stable order."""
    groups: list[tuple[str, tuple[str, ...]]] = [
        *VERDICTS,
        *EVENTS,
        *PUZZLES,
        *ENCOURAGEMENT,
        *REVIEW,
        *LEGACY,
    ]
    for index, tip in enumerate(TIPS, start=1):
        groups.append((f"tip.{index}", tuple(tip.split("|"))))
    groups.extend((intent, (text,)) for intent, text in lesson_clips())

    plan: list[Clip] = []
    for intent, texts in groups:
        for variant, text in enumerate(texts, start=1):
            rel = Path("tts") / CLIP_SUBDIR / f"{slug(intent)}-{variant}.mp3"
            plan.append(Clip(intent, text, rel))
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


def decode_problem(path: Path) -> str | None:
    """``None`` when the clip decodes cleanly, otherwise the first error line."""
    result = subprocess.run(
        [_binary("ffmpeg"), "-v", "error", "-i", str(path), "-f", "null", "-"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return (result.stderr or result.stdout or "ffmpeg failed").strip().splitlines()[0]
    stderr = result.stderr.strip()
    return stderr.splitlines()[0] if stderr else None


def synthesise(text: str, dest: Path) -> int:
    """Render ``text`` into ``dest``; return the final size in bytes.

    For each speaking rate the encoding ladder (``TIERS``) is walked from the
    highest-quality tier downwards; a tier is kept only when the clip decodes
    cleanly, fits ``MAX_CLIP_BYTES`` and lasts within 0.25 s of the rendered
    source.
    """
    edge_tts = _binary("edge-tts")
    ffmpeg = _binary("ffmpeg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gen-tts-") as tmp:
        encoded = Path(tmp) / "out.mp3"
        last_problem = ""
        for rate in RATES:
            raw = Path(tmp) / "raw.mp3"
            _run(
                [
                    edge_tts,
                    "--voice",
                    VOICE,
                    "--rate",
                    rate,
                    "--text",
                    text,
                    "--write-media",
                    str(raw),
                ]
            )
            if not raw.is_file() or raw.stat().st_size == 0:
                raise SystemExit(f"edge-tts produced no audio for {dest.name}")
            source_duration = probe_duration(raw)

            for sample_rate, bitrate in TIERS:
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
                        str(sample_rate),
                        "-codec:a",
                        "libmp3lame",
                        "-b:a",
                        bitrate,
                        str(encoded),
                    ]
                )
                size = encoded.stat().st_size
                if size > MAX_CLIP_BYTES:
                    last_problem = f"{size} B at {sample_rate} Hz/{bitrate}"
                    continue
                problem = decode_problem(encoded)
                if problem is not None:
                    last_problem = f"decode error at {sample_rate} Hz/{bitrate}: {problem}"
                    continue
                duration = probe_duration(encoded)
                if abs(duration - source_duration) > 0.25:
                    last_problem = (
                        f"duration {duration:.2f}s vs source {source_duration:.2f}s "
                        f"at {sample_rate} Hz/{bitrate}"
                    )
                    continue
                if duration > MAX_SECONDS:
                    last_problem = f"duration {duration:.2f}s at rate {rate}"
                    break  # a faster rate helps, a bigger bitrate does not
                if duration < MIN_SECONDS:
                    raise SystemExit(
                        f"{dest.name}: duration {duration:.2f}s below {MIN_SECONDS}s "
                        f"for {text!r}",
                    )
                staging = dest.with_name(dest.name + ".tmp")
                shutil.copyfile(encoded, staging)
                os.replace(staging, dest)
                return dest.stat().st_size
        raise SystemExit(f"{dest.name}: {last_problem} for {text!r}")


def build_manifest(plan: list[Clip], generated: str) -> dict[str, Any]:
    return {
        "version": MANIFEST_VERSION,
        "voice": VOICE,
        "lang": LANG,
        "generated": generated,
        "clips": [
            {"intent": clip.intent, "file": clip.file.as_posix(), "text": clip.text}
            for clip in plan
        ],
    }


def read_manifest() -> dict[str, Any] | None:
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def existing_texts(manifest: dict[str, Any] | None) -> dict[tuple[str, str], str]:
    """``{(intent, file): text}`` of a v2 manifest rendered with the same voice."""
    if not manifest or manifest.get("voice") != VOICE or manifest.get("lang") != LANG:
        return {}
    clips = manifest.get("clips")
    if not isinstance(clips, list):
        return {}
    out: dict[tuple[str, str], str] = {}
    for entry in clips:
        if not isinstance(entry, dict):
            continue
        intent, file, text = entry.get("intent"), entry.get("file"), entry.get("text")
        if isinstance(intent, str) and isinstance(file, str) and isinstance(text, str):
            out[(intent, file)] = text
    return out


def stale_files(plan: list[Clip]) -> list[Path]:
    """Rendered mp3s that the current plan no longer references."""
    keep = {STATIC / clip.file for clip in plan}
    directory = TTS_ROOT / CLIP_SUBDIR
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob("*.mp3") if path not in keep)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the Czech coach voice clips into chesscoach/static/tts/.",
    )
    parser.add_argument("--force", action="store_true", help="re-render clips that already exist")
    parser.add_argument("--only", metavar="PREFIX", default="",
                        help="handle only intents starting with PREFIX (e.g. lesson.)")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    args = parser.parse_args(argv)

    plan = planned_clips()
    if len(plan) > MAX_CLIPS:
        raise SystemExit(f"plan has {len(plan)} clips, budget is {MAX_CLIPS}")
    files = [clip.file for clip in plan]
    if len(set(files)) != len(files):
        raise SystemExit("plan maps two clips to the same file")
    pairs = [(clip.intent, clip.file.as_posix()) for clip in plan]
    if len(set(pairs)) != len(pairs):
        raise SystemExit("plan repeats an intent+file pair")  # pragma: no cover
    for clip in plan:
        if not clip.text.strip():
            raise SystemExit(f"empty text for {clip.intent}")

    previous = existing_texts(read_manifest())
    selected = [clip for clip in plan if clip.intent.startswith(args.only)]
    if args.only and not selected:
        raise SystemExit(f"--only {args.only!r} matched no intent")

    written = skipped = total = 0
    missing: list[str] = []
    for clip in selected:
        dest = STATIC / clip.file
        total += dest.stat().st_size if dest.is_file() else 0
        fresh = (
            not args.force
            and dest.is_file()
            and dest.stat().st_size > 0
            and previous.get((clip.intent, clip.file.as_posix())) == clip.text
        )
        if fresh:
            skipped += 1
            print(f"skip  {clip.file.as_posix():<44} {dest.stat().st_size:>6} B")
            continue
        if args.dry_run:
            written += 1
            print(f"plan  {clip.file.as_posix():<44} {clip.intent:<30} {clip.text!r}")
            continue
        size = synthesise(clip.text, dest)
        written += 1
        print(f"write {clip.file.as_posix():<44} {size:>6} B  {clip.text!r}")

    selected_files = {clip.file for clip in selected}
    extra = [clip for clip in plan if clip.file not in selected_files]
    for clip in extra:
        dest = STATIC / clip.file
        if dest.is_file() and dest.stat().st_size > 0:
            total += dest.stat().st_size
        else:
            missing.append(clip.file.as_posix())

    stale = stale_files(plan)
    if args.dry_run:
        print(
            f"\ndry run: {written} to render, {skipped} up to date, "
            f"{len(stale)} stale to delete, plan={len(plan)} clips, "
            f"total {total} B / {MAX_TOTAL_BYTES} B",
        )
        for path in stale:
            print(f"stale {path.relative_to(STATIC).as_posix()}")
        return 0

    for path in stale:
        path.unlink()
        print(f"stale {path.relative_to(STATIC).as_posix()} deleted")

    if missing:
        raise SystemExit(
            f"{len(missing)} planned clips are missing and were not selected by "
            f"--only {args.only!r}: {missing[:5]}",
        )

    generated = dt.date.today().isoformat()
    manifest = build_manifest(plan, generated)
    current = read_manifest()
    same = current is not None and current.get("clips") == manifest["clips"] \
        and current.get("version") == MANIFEST_VERSION \
        and current.get("voice") == VOICE and current.get("lang") == LANG
    if same and current is not None and isinstance(current.get("generated"), str):
        manifest["generated"] = str(current["generated"])
        print("manifest: unchanged")
    else:
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"manifest: written {MANIFEST_PATH.relative_to(ROOT)}")

    sizes = [(STATIC / clip.file).stat().st_size for clip in plan]
    largest = max(range(len(plan)), key=lambda index: sizes[index])
    intents = {clip.intent for clip in plan}
    print(
        f"\nsummary: {len(plan)} clips in {len(intents)} intents "
        f"({written} written, {skipped} up to date, {len(stale)} stale deleted), "
        f"total {sum(sizes)} B / {MAX_TOTAL_BYTES} B, "
        f"largest {plan[largest].file.name} {sizes[largest]} B, "
        f"voice {VOICE}, manifest v{MANIFEST_VERSION}",
    )
    if sum(sizes) > MAX_TOTAL_BYTES:
        raise SystemExit(f"total {sum(sizes)} B exceeds budget {MAX_TOTAL_BYTES} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
