"""The 24 beginner lessons: pure data, no engine, no I/O.

Every position is a legal FEN with white to move and at least one accepted
UCI solution.  ``tests/test_lessons.py`` parses each one with python-chess, so
a broken FEN or an illegal solution fails the build instead of the user.

A lesson is played as a short task chain: the player has to find an accepted
move, an optional forced reply is played instantly for the opponent, and then
the lesson is either done or continues with the next task (used by the final
exam, which is five positions in one lesson).
"""
from __future__ import annotations

from dataclasses import dataclass

from . import i18n

CATEGORIES: tuple[str, ...] = (
    "basics", "rules", "tactics", "endgame", "opening", "exam")


@dataclass(frozen=True, slots=True)
class Lesson:
    id: str                 # "01-board", unique, zero-padded order
    order: int              # 1..24
    category: str           # one of CATEGORIES
    fen: str                # start position, white to move
    goal: str               # i18n key, e.g. "lesson.01.goal"
    solutions: tuple[str, ...]  # accepted UCI moves, first one is canonical
    reply: str | None       # optional forced reply UCI (played instantly)
    hint: str               # i18n key
    explanation: str        # i18n key, shown after the correct move
    teaches: tuple[str, ...]    # concept tags, used for the theory card
    #: extra positions of a multi-task lesson (fen, solutions); the exam uses
    #: four of them so that lesson 24 covers five positions in total.
    exam: tuple[tuple[str, tuple[str, ...]], ...] = ()


@dataclass(frozen=True, slots=True)
class Task:
    """One position of a lesson: the accepted moves and the forced reply."""
    fen: str
    solutions: tuple[str, ...]
    reply: str | None


LESSONS: tuple[Lesson, ...] = (
    Lesson(
        id="01-board", order=1, category="basics",
        fen="6k1/8/8/8/8/8/8/R3K2R w KQ - 0 1",
        goal="lesson.01.goal", solutions=("a1a8",), reply=None,
        hint="lesson.01.hint", explanation="lesson.01.explanation",
        teaches=("coords",)),
    Lesson(
        id="02-pawn", order=2, category="basics",
        fen="7k/8/8/8/8/8/4P3/4K3 w - - 0 1",
        goal="lesson.02.goal", solutions=("e2e4",), reply="h8g8",
        hint="lesson.02.hint", explanation="lesson.02.explanation",
        teaches=("pawn",)),
    Lesson(
        id="03-knight", order=3, category="basics",
        fen="7k/7p/8/8/8/8/8/1N2K3 w - - 0 1",
        goal="lesson.03.goal", solutions=("b1c3",), reply="h8g8",
        hint="lesson.03.hint", explanation="lesson.03.explanation",
        teaches=("knight",)),
    Lesson(
        id="04-bishop", order=4, category="basics",
        fen="7k/7p/8/8/8/8/8/2B1K3 w - - 0 1",
        goal="lesson.04.goal", solutions=("c1f4",), reply=None,
        hint="lesson.04.hint", explanation="lesson.04.explanation",
        teaches=("bishop",)),
    Lesson(
        id="05-rook", order=5, category="basics",
        fen="7k/8/8/8/3R4/8/8/4K3 w - - 0 1",
        goal="lesson.05.goal", solutions=("d4h4",), reply=None,
        hint="lesson.05.hint", explanation="lesson.05.explanation",
        teaches=("rook",)),
    Lesson(
        id="06-queen", order=6, category="basics",
        fen="7k/8/8/8/8/8/8/3QK3 w - - 0 1",
        goal="lesson.06.goal", solutions=("d1h5",), reply="h8g8",
        hint="lesson.06.hint", explanation="lesson.06.explanation",
        teaches=("queen",)),
    Lesson(
        id="07-king-check", order=7, category="rules",
        fen="k3r3/8/8/8/8/8/8/4K3 w - - 0 1",
        goal="lesson.07.goal",
        solutions=("e1d1", "e1d2", "e1f1", "e1f2"), reply=None,
        hint="lesson.07.hint", explanation="lesson.07.explanation",
        teaches=("king_check",)),
    Lesson(
        id="08-capture", order=8, category="rules",
        fen="k7/8/8/3q4/8/8/8/3RK3 w - - 0 1",
        goal="lesson.08.goal", solutions=("d1d5",), reply=None,
        hint="lesson.08.hint", explanation="lesson.08.explanation",
        teaches=("capture_value",)),
    Lesson(
        id="09-escape-check", order=9, category="rules",
        fen="k7/p7/8/8/1b6/8/8/4K3 w - - 0 1",
        goal="lesson.09.goal",
        solutions=("e1e2", "e1d1", "e1f1", "e1f2"), reply=None,
        hint="lesson.09.hint", explanation="lesson.09.explanation",
        teaches=("escape_check",)),
    Lesson(
        id="10-mate-one", order=10, category="tactics",
        fen="6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
        goal="lesson.10.goal", solutions=("e1e8",), reply=None,
        hint="lesson.10.hint", explanation="lesson.10.explanation",
        teaches=("mate_one",)),
    Lesson(
        id="11-castling", order=11, category="rules",
        fen="4k3/8/8/8/8/8/8/4K2R w K - 0 1",
        goal="lesson.11.goal", solutions=("e1g1",), reply=None,
        hint="lesson.11.hint", explanation="lesson.11.explanation",
        teaches=("castling",)),
    Lesson(
        id="12-en-passant", order=12, category="rules",
        fen="4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
        goal="lesson.12.goal", solutions=("e5d6",), reply=None,
        hint="lesson.12.hint", explanation="lesson.12.explanation",
        teaches=("en_passant",)),
    Lesson(
        id="13-promotion", order=13, category="rules",
        fen="k7/4P3/8/8/8/8/8/4K3 w - - 0 1",
        goal="lesson.13.goal", solutions=("e7e8q", "e7e8n"), reply=None,
        hint="lesson.13.hint", explanation="lesson.13.explanation",
        teaches=("promotion",)),
    Lesson(
        id="14-stalemate", order=14, category="rules",
        # Kf1+Qg1 vs Kh8: g1g6 is the *only* legal move that stalemates, and the
        # position holds no mating move at all, so the task cannot be "solved"
        # by a mate (tests/test_lessons.py enumerates every legal move).
        fen="7k/8/8/8/8/8/8/5KQ1 w - - 0 1",
        goal="lesson.14.goal", solutions=("g1g6",), reply=None,
        hint="lesson.14.hint", explanation="lesson.14.explanation",
        teaches=("stalemate",)),
    Lesson(
        id="15-queen-fork", order=15, category="tactics",
        fen="3k4/8/8/n7/8/8/8/6KQ w - - 0 1",
        goal="lesson.15.goal", solutions=("h1d5",), reply=None,
        hint="lesson.15.hint", explanation="lesson.15.explanation",
        teaches=("queen_fork",)),
    Lesson(
        id="16-pin", order=16, category="tactics",
        fen="4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1",
        goal="lesson.16.goal", solutions=("f1b5",), reply=None,
        hint="lesson.16.hint", explanation="lesson.16.explanation",
        teaches=("pin",)),
    Lesson(
        id="17-discovered-attack", order=17, category="tactics",
        fen="k2q4/8/8/8/3B4/8/8/3R2K1 w - - 0 1",
        goal="lesson.17.goal",
        solutions=("d4c5", "d4b6", "d4a7", "d4e5", "d4f6", "d4g7",
                   "d4h8", "d4c3", "d4b2", "d4a1", "d4e3", "d4f2"),
        reply=None,
        hint="lesson.17.hint", explanation="lesson.17.explanation",
        teaches=("discovered_attack",)),
    Lesson(
        id="18-knight-fork", order=18, category="tactics",
        fen="r3k3/8/8/1N6/8/8/8/6K1 w - - 0 1",
        goal="lesson.18.goal", solutions=("b5c7",), reply=None,
        hint="lesson.18.hint", explanation="lesson.18.explanation",
        teaches=("knight_fork",)),
    Lesson(
        id="19-opening", order=19, category="opening",
        fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        goal="lesson.19.goal", solutions=("g1f3", "b1c3"), reply="e7e5",
        hint="lesson.19.hint", explanation="lesson.19.explanation",
        teaches=("opening_principles",)),
    Lesson(
        id="20-mate-pattern", order=20, category="tactics",
        fen="6k1/5p1p/8/7Q/1B6/3B4/8/6K1 w - - 0 1",
        goal="lesson.20.goal", solutions=("h5h7",), reply=None,
        hint="lesson.20.hint", explanation="lesson.20.explanation",
        teaches=("mate_pattern",)),
    Lesson(
        id="21-king-pawn-endgame", order=21, category="endgame",
        fen="4k3/8/8/4K3/4P3/8/8/8 w - - 0 1",
        goal="lesson.21.goal", solutions=("e5d6", "e5f6"), reply=None,
        hint="lesson.21.hint", explanation="lesson.21.explanation",
        teaches=("king_pawn_endgame",)),
    Lesson(
        id="22-discovered-check", order=22, category="tactics",
        fen="4k3/8/8/8/4B3/8/8/4R1K1 w - - 0 1",
        goal="lesson.22.goal",
        solutions=("e4c6", "e4d5", "e4b7", "e4f5", "e4a8", "e4g6",
                   "e4h7", "e4d3", "e4c2", "e4b1", "e4f3", "e4g2",
                   "e4h1"),
        reply=None,
        hint="lesson.22.hint", explanation="lesson.22.explanation",
        teaches=("discovered_check",)),
    Lesson(
        id="23-mistakes", order=23, category="basics",
        fen="4k3/6b1/8/r7/8/2N5/8/4K3 w - - 0 1",
        goal="lesson.23.goal",
        solutions=("c3b1", "c3d1", "c3e2", "c3e4"), reply=None,
        hint="lesson.23.hint", explanation="lesson.23.explanation",
        teaches=("hanging_piece",)),
    Lesson(
        id="24-exam", order=24, category="exam",
        fen="6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
        goal="lesson.24.goal", solutions=("e1e8",), reply=None,
        hint="lesson.24.hint", explanation="lesson.24.explanation",
        teaches=("exam", "mate_one", "promotion"),
        exam=(
            ("k7/8/8/3q4/8/8/8/3RK3 w - - 0 1", ("d1d5",)),
            ("k7/p7/8/8/1b6/8/8/4K3 w - - 0 1",
             ("e1e2", "e1d1", "e1f1", "e1f2")),
            ("k7/4P3/8/8/8/8/8/4K3 w - - 0 1", ("e7e8q", "e7e8n")),
            ("4k3/8/8/8/8/8/8/4K2R w K - 0 1", ("e1g1",)),
        )),
)

BY_ID: dict[str, Lesson] = {lesson.id: lesson for lesson in LESSONS}


def get(lesson_id: str) -> Lesson | None:
    """The lesson with this id, or None (no exception: ids come from HTTP)."""
    return BY_ID.get(str(lesson_id or "").strip())


def tasks(lesson: Lesson) -> tuple[Task, ...]:
    """The task chain of a lesson: main position first, exam positions after."""
    first = Task(fen=lesson.fen, solutions=lesson.solutions, reply=lesson.reply)
    rest = tuple(Task(fen=fen, solutions=tuple(solutions), reply=None)
                 for fen, solutions in lesson.exam)
    return (first, *rest)


def theory(lesson: Lesson, lang: str | None = None) -> str:
    """The theory card: one paragraph per concept tag, in the request language."""
    paragraphs: list[str] = []
    for tag in lesson.teaches:
        name = i18n.t(f"concept.{tag}.name", lang)
        text = i18n.t(f"concept.{tag}.text", lang)
        paragraphs.append(f"{name}: {text}")
    return "\n\n".join(paragraphs)


def total() -> int:
    return len(LESSONS)
