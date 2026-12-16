"""One home for every user-facing string the coach prints or sends.

Machine-readable values (category ids, UCI/SAN, JSON keys, result codes) never
live here: only display text.  Catalogs are TypedDicts, so a language missing a
key is a type error, and `t()` raises `KeyError` at runtime instead of falling
back to another language – a silent fallback would ship half-translated output.

    from i18n import t, plural
    t("errors.game_over", "en")                 # "the game is already over"
    plural("games", 5, "cs")                    # "partií"
"""

from __future__ import annotations

import os
from typing import Any, Final, Literal, TypedDict, cast

Lang = Literal["cs", "en"]
LANGS: Final[tuple[Lang, ...]] = ("cs", "en")
DEFAULT_LANG: Final[Lang] = "cs"
ENV_VAR: Final[str] = "COACH_LANG"


class ErrorText(TypedDict):
    unknown_game: str
    unknown_endpoint: str
    missing_game_path: str
    invalid_fen: str
    invalid_fen_bare: str
    game_over: str
    engine_thinking: str
    not_your_turn: str
    illegal_move: str
    out_of_time: str
    wait_engine: str
    nothing_to_take_back: str
    read_only: str
    review_engine_missing: str
    stockfish_missing: str
    env_hint: str
    unknown_language: str
    unknown_lesson: str
    lesson_wrong: str
    lesson_takeback: str
    elo_invalid: str
    volume_invalid: str
    unknown_puzzle: str
    puzzle_move_invalid: str
    puzzle_attempt_invalid: str
    avatar_invalid: str
    speech_mode_invalid: str
    scan_failed: str
    practice_unavailable: str


class CategoryText(TypedDict):
    brilliant: str
    great: str
    best: str
    good: str
    book: str
    inaccuracy: str
    mistake: str
    blunder: str
    miss: str


class CoachText(TypedDict):
    brilliant: str
    great: str
    miss: str
    book: str
    best_equal: str
    best_exact: str
    good: str
    generic: str
    better: str
    puzzle_correct: str
    puzzle_wrong: str
    puzzle_reveal: str


class ReviewText(TypedDict):
    accuracy: str
    band_clean: str
    band_solid: str
    band_loose: str
    model_elo: str
    weakness: str
    three_blunders: str


class AdviceText(TypedDict):
    blunders: str
    missed_win: str
    mistakes: str
    inaccuracies: str
    clean: str


class InsightText(TypedDict):
    empty: str
    line: str
    elo: str
    variance: str
    style: str
    weakness: str
    games: str
    estimate_only: str
    blank: str


class CliText(TypedDict):
    opponent_move: str
    prompt: str
    ended_early: str
    unclear: str
    move_loss: str
    result: str
    analysing: str
    saved: str
    review_head: str
    review_line: str
    accuracy_bar: str
    worst_head: str
    worst_line: str
    better: str
    no_saved_game: str
    file_missing: str
    error_line: str
    rejected: str
    import_failed: str
    import_title: str
    import_who: str
    import_date: str
    import_result: str
    import_termination: str
    import_review: str
    import_no_review: str
    source_journal: str
    source_stored: str
    source_engine: str
    eval_note: str
    no_imports: str
    import_hint: str
    list_date: str
    list_result: str
    list_moves: str
    list_accuracy: str
    list_opponent: str
    list_footer: str
    stopped: str
    help_play: str
    help_review: str
    help_import: str
    help_games: str
    help_import_file: str
    help_lang: str


class ServerText(TypedDict):
    start: str
    description: str
    open_browser: str
    already_running: str
    port_busy: str


class PgnText(TypedDict):
    bot_name: str


class CommonText(TypedDict):
    opponent: str


class UiText(TypedDict):
    board: str
    pieces: str
    sound: str
    animation: str
    language: str
    sound_toggle: str
    eval_toggle: str
    flip_board: str
    new_game: str
    local_stockfish: str
    coach: str
    moves: str
    bot_games: str
    web_games: str
    imported_games: str
    import_label: str
    import_placeholder: str
    refresh: str
    loading: str
    no_imports: str
    resume: str
    delete: str
    takeback: str
    analyse: str
    resign: str
    accuracy: str
    close_review: str
    review_hint: str
    prev_ply: str
    next_ply: str
    analysing: str
    setup_title: str
    setup_sub: str
    color: str
    white: str
    black: str
    random: str
    time: str
    no_bullet: str
    base_min: str
    increment_s: str
    opponent_level: str
    mode: str
    training: str
    sharp: str
    analysis: str
    training_hint: str
    sharp_hint: str
    analysis_hint: str
    name: str
    back_to_game: str
    play: str
    thinking: str
    your_turn: str
    opponent_turn: str
    game_over_hint: str
    hidden_until_end: str
    review_after: str
    no_moves: str
    you: str
    stockfish: str
    opponent: str
    sharp_note: str
    draw: str
    white_wins: str
    black_wins: str
    time_out: str
    resigned: str
    confirm_resign: str
    toast_lang_failed: str
    toast_takeback_failed: str
    toast_resign_failed: str
    toast_library_failed: str
    toast_game_failed: str
    toast_import_missing: str
    toast_import_failed: str
    toast_base_invalid: str
    toast_inc_invalid: str
    engine_error: str
    eval_before: str
    hint_best: str
    hint_played: str
    hint_no_alt: str
    no_mistakes: str
    start_position: str
    model_thinks: str
    token_title: str
    token_hint: str
    token_placeholder: str
    token_submit: str
    token_invalid: str
    token_required: str
    offline_ready: str
    install_app: str
    animate_default: str
    animate_none: str
    animate_fast: str
    animate_normal: str
    animate_slow: str
    sound_default: str
    sound_beat: str

    moves_word: str
    loss: str
    your_turn_move: str
    review: str
    ply: str
    game_over: str
    checkmate: str
    end: str
    show_review: str
    confirm_delete: str
    toast_delete_failed: str
    toast_move_failed: str
    promotion_q: str
    promotion_r: str
    promotion_b: str
    promotion_n: str
    eval_journal: str
    eval_stored: str
    eval_engine: str
    insight_foot: str
    toast_import_ok: str
    toast_review_failed: str
    toast_start_failed: str
    toast_stockfish_missing: str
    toast_pgn_failed: str
    lessons: str
    lesson_goal: str
    lesson_hint: str
    lesson_theory: str
    lesson_next: str
    lesson_correct: str
    lesson_wrong: str
    lesson_done: str
    lesson_progress: str
    lesson_position: str
    lesson_exam: str
    practice: str
    elo: str
    elo_off: str
    elo_hint: str
    adaptive: str
    adaptive_hint: str
    voice: str
    voice_volume: str
    speech_mode: str
    speech_every_move: str
    speech_teaching: str
    speech_off: str
    avatar: str
    avatar_hint: str
    avatar_viktor: str
    avatar_scholar: str
    avatar_coach: str
    bubble: str
    puzzle_hint: str
    puzzles: str
    puzzle_source_game: str
    puzzle_source_lesson: str
    puzzle_next: str
    puzzle_show_solution: str
    puzzle_your_move: str
    puzzle_best: str
    puzzle_empty: str
    puzzle_scan: str
    puzzle_attempts: str
    puzzle_solved: str
    progress: str
    progress_lessons: str
    progress_puzzles: str
    progress_due: str
    progress_completed: str
    progress_total: str
    progress_learning: str
    due_now: str
    due_later: str
    practice_blunder: str
    puzzle_none_due: str


class Catalog(TypedDict):
    errors: ErrorText
    categories: CategoryText
    coach: CoachText
    review: ReviewText
    advice: AdviceText
    insight: InsightText
    cli: CliText
    ui: UiText
    server: ServerText
    pgn: PgnText
    common: CommonText
    #: dotted lesson keys ("01.goal", "01.hint", ...) rendered by t()
    lesson: dict[str, str]
    #: dotted concept keys ("pawn.name", "pawn.text") used by the theory card
    concept: dict[str, str]


class PluralText(TypedDict):
    plies: tuple[str, ...]
    moves: tuple[str, ...]
    games: tuple[str, ...]


STRINGS: Final[dict[Lang, Catalog]] = {}


def _plural_cs(forms: tuple[str, ...], count: int) -> str:
    """Czech: 1 partie / 2 partie / 5 partií."""
    number = abs(int(count))
    if number == 1:
        return forms[0]
    if 2 <= number <= 4:
        return forms[1]
    return forms[2]


def _plural_en(forms: tuple[str, ...], count: int) -> str:
    return forms[0] if abs(int(count)) == 1 else forms[1]


PLURALS: Final[dict[Lang, PluralText]] = {
    "cs": {
        "plies": ("půltah", "půltahy", "půltahů"),
        "moves": ("tah", "tahy", "tahů"),
        "games": ("partie", "partie", "partií"),
    },
    "en": {
        "plies": ("ply", "plies"),
        "moves": ("move", "moves"),
        "games": ("game", "games"),
    },
}


def is_lang(value: object) -> bool:
    """True for exactly one of the supported language codes."""
    return isinstance(value, str) and value in LANGS


def default_lang() -> Lang:
    """`COACH_LANG` when valid, else Czech."""
    value = os.environ.get(ENV_VAR)
    return value if is_lang(value) else DEFAULT_LANG  # type: ignore[return-value]


def resolve(value: str | None = None) -> Lang:
    """An explicit language wins; otherwise the environment, else the default."""
    if value is None:
        return default_lang()
    return value if is_lang(value) else default_lang()  # type: ignore[return-value]


def t(key: str, lang: str | None = None, **values: Any) -> str:
    """Look up `section.name` and fill its placeholders.

    A missing section or key raises `KeyError` – deliberately, so tests and the
    first run of a new language fail loudly instead of printing the other one.
    """
    section, _, name = key.partition(".")
    catalog = STRINGS[resolve(lang)]
    if not name or section not in catalog:
        raise KeyError(f"missing translation: {key}")
    try:
        text = catalog[section][name]  # type: ignore[literal-required]
    except KeyError:
        raise KeyError(f"missing translation: {key}") from None
    return text.format(**values)


def plural(name: str, count: int, lang: str | None = None) -> str:
    """The right word form for a count in the given language."""
    forms = PLURALS[resolve(lang)][name]  # type: ignore[literal-required]
    return _plural_cs(forms, count) if resolve(lang) == "cs" else _plural_en(forms, count)


def category_label(category: str, lang: str | None = None) -> str:
    """Display label for a category id; the id itself is never translated."""
    return t(f"categories.{category}", lang)


def category_labels(lang: str | None = None) -> dict[str, str]:
    return {key: t(f"categories.{key}", lang) for key in sorted(CategoryText.__required_keys__)}


def ui_labels(lang: str | None = None) -> dict[str, str]:
    """Every static UI string, keyed by the key used in `data-i18n`."""
    catalog = cast(UiText, STRINGS[resolve(lang)]["ui"])
    return {key: str(value) for key, value in catalog.items()}


def plural_forms(lang: str | None = None) -> dict[str, list[str]]:
    """Word forms for client-side counts; machine plural rules stay here."""
    catalog = cast(dict[str, list[str]], PLURALS[resolve(lang)])
    return {name: list(forms) for name, forms in catalog.items()}


#: Lesson texts.  Keys are dotted ("01.goal") so that `t("lesson.01.goal")`
#: resolves section "lesson" + name "01.goal"; `lessons.Lesson` only stores
#: the key, never the translation.
LESSON_CS: Final[dict[str, str]] = {
    "01.title": "Deska a souřadnice",
    "01.goal": "Přesuň věž z a1 na a8.",
    "01.hint": "Sloupce se čtou a–h, řady 1–8. Věž táhne po sloupci a po řadě.",
    "01.explanation": "Věž na a8 stojí na průsečíku sloupce a a řady 8.",
    "02.title": "Pěšec",
    "02.goal": "Zahraj pěšcem z e2 na e4.",
    "02.hint": "Z výchozí pozice může pěšec o jedno nebo o dvě pole vpřed.",
    "02.explanation": "Dvojkrok e2–e4 uvolnil cestu střelci a dámě.",
    "03.title": "Jezdec",
    "03.goal": "Vyviď jezdce z b1 na c3.",
    "03.hint": "Jezdec táhne do L: dvě pole jedním směrem a jedno kolmo. Přeskakuje figury.",
    "03.explanation": "Jezdec na c3 míří do středu desky.",
    "04.title": "Střelec",
    "04.goal": "Přesuň střelce z c1 na f4.",
    "04.hint": "Střelec jde jen šikmo a zůstává na jedné barvě.",
    "04.explanation": "Střelec na f4 míří na diagonálu c1–h6.",
    "05.title": "Věž",
    "05.goal": "Zahraj věží z d4 na h4.",
    "05.hint": "Věž táhne rovně po sloupci nebo po řadě, libovolně daleko.",
    "05.explanation": "Věž na h4 ovládá celou řadu 4.",
    "06.title": "Dáma",
    "06.goal": "Zahraj dámou z d1 na h5 a dej šach.",
    "06.hint": "Dáma spojuje věž a střelce: rovně i šikmo.",
    "06.explanation": "Dáma na h5 dává šach králi na h8 podél h-sloupce.",
    "07.title": "Král a šach",
    "07.goal": "Jsi v šachu. Ustup králem na bezpečné pole.",
    "07.hint": "Král nesmí zůstat na sloupci, odkud ho věž ohrožuje.",
    "07.explanation": "Král uhnul z e-sloupce a šach pominul.",
    "08.title": "Braní a hodnota figur",
    "08.goal": "Vezmi černou dámu věží z d1.",
    "08.hint": "Braní je tah na pole soupeřovy figury. Hodnoty: pěšec 1, jezdec 3, střelec 3, věž 5, dáma 9.",
    "08.explanation": "Věž bere dámu: 5 bodů za 9.",
    "09.title": "Únik ze šachu",
    "09.goal": "Jsi v šachu od střelce. Ustup králem.",
    "09.hint": "Šach se řeší třemi způsoby: ústup, krytí, braní útočníka.",
    "09.explanation": "Král ustoupil z diagonály střelce.",
    "10.title": "Mat jedním tahem",
    "10.goal": "Dej mat věží na e8.",
    "10.hint": "Černý král na g8 je uzavřený vlastními pěšci — hlídej zadní řadu.",
    "10.explanation": "Věž na e8 dává mat: král nemá kam.",
    "11.title": "Rošáda",
    "11.goal": "Zahraj malou rošádu (0-0).",
    "11.hint": "Král jde o dvě pole k věži a věž skočí přes něj. Ne v šachu a jen jednou za partii.",
    "11.explanation": "Rošáda schovala krále a spojila věž s h-sloupcem.",
    "12.title": "Braní mimochodem",
    "12.goal": "Vezmi pěšce braním mimochodem.",
    "12.hint": "Pěšce, který právě přešel o dvě pole, lze vzít, jako by šel jen o jedno.",
    "12.explanation": "En passant: pěšec z e5 bere na d6.",
    "13.title": "Proměna pěšce",
    "13.goal": "Doveď pěšce na poslední řadu a proměň ho.",
    "13.hint": "Na 8. řadě se pěšec mění v dámu, věž, střelce nebo jezdce.",
    "13.explanation": "Pěšec se proměnil v dámu.",
    "14.title": "Pat a remíza",
    "14.goal": "Dostaň černého krále do patu.",
    "14.hint": "Pat znamená: soupeř nemá žádný legální tah, ale není v šachu. Hra končí remízou.",
    "14.explanation": "Král na h8 nemá tah a není v šachu — pat, remíza.",
    "15.title": "Vidlička dámou",
    "15.goal": "Zahraj dámou vidličku na krále a jezdce.",
    "15.hint": "Hledej pole, odkud dáma ohrožuje dvě figury naráz.",
    "15.explanation": "Dáma na d5 dává šach a zároveň bere jezdce na a5.",
    "16.title": "Vazba",
    "16.goal": "Připni černého jezdce střelcem na b5.",
    "16.hint": "Vázaná figura nesmí odejít, protože by vystavila krále šachu.",
    "16.explanation": "Jezdec na c6 je vázaný: kryje krále na e8.",
    "17.title": "Odtažený útok",
    "17.goal": "Odtáhni střelce a ohroz věží černou dámu na d8.",
    "17.hint": "Uvolni linii silnější figuře, která stojí za tou pohyblivou.",
    "17.explanation": "Věž na d1 teď útočí na dámu na d8.",
    "18.title": "Vidlička jezdcem",
    "18.goal": "Skoč jezdcem na vidličku krále a věže.",
    "18.hint": "Jezdec je pro vidličku nejlepší: ohrožené figury ho nemohou vzít.",
    "18.explanation": "Jezdec na c7 dává šach a bere věž na a8.",
    "19.title": "Základy zahájení",
    "19.goal": "Vyviď jezdce do středu.",
    "19.hint": "V zahájení vyvíjej figury, ovládni střed a brzy rošuj.",
    "19.explanation": "Jezdec z b1 nebo g1 míří do středu desky.",
    "20.title": "Dvojí útok na mat",
    "20.goal": "Dej mat dámou na h7.",
    "20.hint": "Dáma na h7 je krytá střelcem z d3 a druhý střelec hlídá únikové pole f8.",
    "20.explanation": "Mat: král na g8 nemá únik, h7 kryje střelec.",
    "21.title": "Koncovka král a pěšec",
    "21.goal": "Veď krále před pěšcem.",
    "21.hint": "Král patří před pěšce, ne za něj — uvolní mu cestu k proměně.",
    "21.explanation": "Král na d6 nebo f6 uvolnil pěšci cestu.",
    "22.title": "Objevený šach",
    "22.goal": "Odtáhni střelce a objev šach věží.",
    "22.hint": "Střelec blokuje věž. Každý jeho tah po diagonále objeví šach.",
    "22.explanation": "Věž na e1 dává šach, jakmile střelec opustí e-sloupec.",
    "23.title": "Typické chyby začátečníka",
    "23.goal": "Zachraň jezdce na c3 na bezpečné pole.",
    "23.hint": "Ohroženou figuru přesuň dřív, než ji soupeř vezme. Bezpečná pole jsou b1, d1, e2 a e4.",
    "23.explanation": "Jezdec je v bezpečí a nic neceníš.",
    "24.title": "Zkouška",
    "24.goal": "Vyřeš pět pozic: mat, braní, únik ze šachu, proměnu a rošádu.",
    "24.hint": "V každé pozici hledej nejdřív šach, braní a hrozby soupeře.",
    "24.explanation": "Zkouška splněna — základy máš!",
}

LESSON_EN: Final[dict[str, str]] = {
    "01.title": "Board and coordinates",
    "01.goal": "Move the rook from a1 to a8.",
    "01.hint": "Files run a–h, ranks 1–8. A rook moves along a file or a rank.",
    "01.explanation": "The rook on a8 stands where file a meets rank 8.",
    "02.title": "Pawn",
    "02.goal": "Play the pawn from e2 to e4.",
    "02.hint": "From its start square a pawn may move one or two squares forward.",
    "02.explanation": "The double step e2–e4 opened the way for the bishop and queen.",
    "03.title": "Knight",
    "03.goal": "Develop the knight from b1 to c3.",
    "03.hint": "A knight moves in an L: two squares one way, one square across. It jumps over pieces.",
    "03.explanation": "The knight on c3 aims at the centre.",
    "04.title": "Bishop",
    "04.goal": "Move the bishop from c1 to f4.",
    "04.hint": "A bishop moves diagonally only, always on one colour.",
    "04.explanation": "The bishop on f4 controls the c1–h6 diagonal.",
    "05.title": "Rook",
    "05.goal": "Play the rook from d4 to h4.",
    "05.hint": "A rook moves straight along a file or a rank, any distance.",
    "05.explanation": "The rook on h4 controls the whole fourth rank.",
    "06.title": "Queen",
    "06.goal": "Play the queen from d1 to h5 and give check.",
    "06.hint": "The queen combines rook and bishop: straight and diagonal.",
    "06.explanation": "The queen on h5 checks the king on h8 down the h-file.",
    "07.title": "King and check",
    "07.goal": "You are in check. Step the king to a safe square.",
    "07.hint": "The king must leave the file the rook attacks.",
    "07.explanation": "The king left the e-file and the check was gone.",
    "08.title": "Captures and piece values",
    "08.goal": "Capture the black queen with the rook on d1.",
    "08.hint": "A capture moves onto an enemy piece. Values: pawn 1, knight 3, bishop 3, rook 5, queen 9.",
    "08.explanation": "The rook wins a queen: 5 points for 9.",
    "09.title": "Escaping check",
    "09.goal": "You are in check from the bishop. Move the king away.",
    "09.hint": "There are three answers to a check: move away, block, capture the attacker.",
    "09.explanation": "The king stepped off the bishop diagonal.",
    "10.title": "Mate in one",
    "10.goal": "Deliver mate with the rook on e8.",
    "10.hint": "The black king on g8 is boxed in by its own pawns — watch the back rank.",
    "10.explanation": "The rook on e8 mates: the king has nowhere to go.",
    "11.title": "Castling",
    "11.goal": "Play the short castle (0-0).",
    "11.hint": "The king moves two squares to the rook and the rook jumps over. Not in check, once per game.",
    "11.explanation": "Castling tucked the king away and connected the rook.",
    "12.title": "En passant",
    "12.goal": "Capture the pawn en passant.",
    "12.hint": "A pawn that just moved two squares can be taken as if it moved one.",
    "12.explanation": "En passant: the pawn on e5 captures on d6.",
    "13.title": "Promotion",
    "13.goal": "Walk the pawn to the last rank and promote it.",
    "13.hint": "On the eighth rank a pawn becomes a queen, rook, bishop or knight.",
    "13.explanation": "The pawn promoted to a queen.",
    "14.title": "Stalemate and draws",
    "14.goal": "Stalemate the black king.",
    "14.hint": "Stalemate means the opponent has no legal move but is not in check. The game is drawn.",
    "14.explanation": "The king on h8 has no move and is not in check — stalemate, a draw.",
    "15.title": "Queen fork",
    "15.goal": "Fork the king and the knight with your queen.",
    "15.hint": "Look for a square where the queen attacks two pieces at once.",
    "15.explanation": "The queen on d5 checks the king and attacks the knight on a5.",
    "16.title": "Pin",
    "16.goal": "Pin the black knight with the bishop on b5.",
    "16.hint": "A pinned piece cannot move because it would expose its king.",
    "16.explanation": "The knight on c6 is pinned: it shields the king on e8.",
    "17.title": "Discovered attack",
    "17.goal": "Step the bishop aside and hit the black queen on d8 with the rook.",
    "17.hint": "Clear the line of the stronger piece standing behind.",
    "17.explanation": "The rook on d1 now attacks the queen on d8.",
    "18.title": "Knight fork",
    "18.goal": "Fork the king and the rook with your knight.",
    "18.hint": "A knight is the best forker: the attacked pieces cannot take it.",
    "18.explanation": "The knight on c7 checks the king and wins the rook on a8.",
    "19.title": "Opening principles",
    "19.goal": "Develop a knight toward the centre.",
    "19.hint": "In the opening develop pieces, control the centre and castle early.",
    "19.explanation": "A knight from b1 or g1 heads for the centre.",
    "20.title": "Double attack on mate",
    "20.goal": "Deliver mate with the queen on h7.",
    "20.hint": "The queen on h7 is protected by the bishop on d3, the other bishop covers f8.",
    "20.explanation": "Mate: the king on g8 has no escape, h7 is guarded by a bishop.",
    "21.title": "King and pawn endgame",
    "21.goal": "Lead with the king in front of the pawn.",
    "21.hint": "The king belongs in front of the pawn, not behind it — it clears the road to promotion.",
    "21.explanation": "The king on d6 or f6 cleared the way for the pawn.",
    "22.title": "Discovered check",
    "22.goal": "Step the bishop aside and uncover a check from the rook.",
    "22.hint": "The bishop blocks the rook. Any diagonal move uncovers the check.",
    "22.explanation": "The rook on e1 checks as soon as the bishop leaves the e-file.",
    "23.title": "Typical beginner mistakes",
    "23.goal": "Save the knight on c3 on a safe square.",
    "23.hint": "Move an attacked piece before it is taken. The safe squares are b1, d1, e2 and e4.",
    "23.explanation": "The knight is safe and nothing is lost.",
    "24.title": "Exam",
    "24.goal": "Solve five positions: mate, capture, escaping check, promotion and castling.",
    "24.hint": "In every position look at checks, captures and threats first.",
    "24.explanation": "Exam passed — you know the basics!",
}

CONCEPT_CS: Final[dict[str, str]] = {
    "coords.name": "Souřadnice",
    "coords.text": "Sloupce a–h zleva doprava, řady 1–8 zdola nahoru. Každé pole má jediné jméno.",
    "pawn.name": "Pěšec",
    "pawn.text": "Jde vpřed o jedno pole, z výchozí pozice o dvě. Bere šikmo vpřed.",
    "knight.name": "Jezdec",
    "knight.text": "Táhne do L (dvě a jedno) a přeskakuje figury. Nejsilnější je ve středu.",
    "bishop.name": "Střelec",
    "bishop.text": "Jen šikmo, celou partii na jedné barvě.",
    "rook.name": "Věž",
    "rook.text": "Rovně po sloupci a po řadě, libovolně daleko.",
    "queen.name": "Dáma",
    "queen.text": "Nejsilnější figura: rovně i šikmo.",
    "king_check.name": "Král a šach",
    "king_check.text": "Král se hýbe o jedno pole. Šach znamená, že je ohrožený a musí se hned řešit.",
    "capture_value.name": "Hodnota figur",
    "capture_value.text": "Pěšec 1, jezdec 3, střelec 3, věž 5, dáma 9. Ber, když získáš víc, než dáš.",
    "escape_check.name": "Únik ze šachu",
    "escape_check.text": "Tři možnosti: ustoupit, krýt nebo vzít útočníka.",
    "mate_one.name": "Mat",
    "mate_one.text": "Šach, ze kterého není únik. Hra končí.",
    "castling.name": "Rošáda",
    "castling.text": "Král o dvě pole k věži, věž přes něj. Jednou za partii a nikdy v šachu.",
    "en_passant.name": "En passant",
    "en_passant.text": "Pěšce, který právě přešel o dvě pole, lze vzít mimochodem.",
    "promotion.name": "Proměna",
    "promotion.text": "Pěšec na poslední řadě se mění v dámu, věž, střelce nebo jezdce.",
    "stalemate.name": "Pat",
    "stalemate.text": "Soupeř nemá tah a není v šachu — remíza.",
    "queen_fork.name": "Vidlička",
    "queen_fork.text": "Jeden tah ohrozí dvě figury, soupeř zachrání jen jednu.",
    "pin.name": "Vazba",
    "pin.text": "Figura nesmí odejít, protože by vystavila krále šachu.",
    "discovered_attack.name": "Odtažený útok",
    "discovered_attack.text": "Uvolníš linii a zadní figura zaútočí na soupeře.",
    "knight_fork.name": "Vidlička jezdcem",
    "knight_fork.text": "Jezdec je pro vidličku nejlepší — ohrožené figury ho nemohou vzít.",
    "opening_principles.name": "Zásady zahájení",
    "opening_principles.text": "Střed, vývin figur, bezpečný král a brzká rošáda.",
    "mate_pattern.name": "Matové vzory",
    "mate_pattern.text": "Krytá dáma u krále a střelec na únikové diagonále dávají mat.",
    "king_pawn_endgame.name": "Koncovka",
    "king_pawn_endgame.text": "Král jde před pěšce a tlačí ho k proměně.",
    "discovered_check.name": "Objevený šach",
    "discovered_check.text": "Odtáhneš figuru a šach dává figura stojící za ní.",
    "hanging_piece.name": "Volná figura",
    "hanging_piece.text": "Nekrytá figura je pozvánka pro soupeře. Hlídej si je.",
    "exam.name": "Zkouška",
    "exam.text": "Pět pozic dohromady: mat, braní, únik, proměna a rošáda.",
}

CONCEPT_EN: Final[dict[str, str]] = {
    "coords.name": "Coordinates",
    "coords.text": "Files a–h left to right, ranks 1–8 bottom up. Every square has one name.",
    "pawn.name": "Pawn",
    "pawn.text": "Moves one square forward, two from the start. Captures diagonally forward.",
    "knight.name": "Knight",
    "knight.text": "Moves in an L (two and one) and jumps over pieces. Strongest in the centre.",
    "bishop.name": "Bishop",
    "bishop.text": "Diagonals only, on one colour for the whole game.",
    "rook.name": "Rook",
    "rook.text": "Straight along files and ranks, any distance.",
    "queen.name": "Queen",
    "queen.text": "The strongest piece: straight and diagonal.",
    "king_check.name": "King and check",
    "king_check.text": "The king moves one square. A check means it is attacked and must be answered at once.",
    "capture_value.name": "Piece values",
    "capture_value.text": "Pawn 1, knight 3, bishop 3, rook 5, queen 9. Capture when you gain more than you give.",
    "escape_check.name": "Escaping check",
    "escape_check.text": "Three answers: move away, block, capture the attacker.",
    "mate_one.name": "Checkmate",
    "mate_one.text": "A check with no escape. The game ends.",
    "castling.name": "Castling",
    "castling.text": "King two squares toward the rook, the rook jumps over. Once per game, never in check.",
    "en_passant.name": "En passant",
    "en_passant.text": "A pawn that just moved two squares can be captured in passing.",
    "promotion.name": "Promotion",
    "promotion.text": "A pawn on the last rank becomes a queen, rook, bishop or knight.",
    "stalemate.name": "Stalemate",
    "stalemate.text": "No legal move and not in check — a draw.",
    "queen_fork.name": "Fork",
    "queen_fork.text": "One move attacks two pieces; the opponent can save only one.",
    "pin.name": "Pin",
    "pin.text": "A piece cannot move because it would expose its king.",
    "discovered_attack.name": "Discovered attack",
    "discovered_attack.text": "You clear a line and the piece behind attacks.",
    "knight_fork.name": "Knight fork",
    "knight_fork.text": "A knight is the best forker — the attacked pieces cannot capture it.",
    "opening_principles.name": "Opening principles",
    "opening_principles.text": "Centre, develop pieces, keep the king safe, castle early.",
    "mate_pattern.name": "Mate patterns",
    "mate_pattern.text": "A protected queen next to the king plus a bishop on the escape diagonal mate.",
    "king_pawn_endgame.name": "Endgame",
    "king_pawn_endgame.text": "The king walks in front of the pawn and pushes it to promotion.",
    "discovered_check.name": "Discovered check",
    "discovered_check.text": "Move a piece aside and the piece behind gives check.",
    "hanging_piece.name": "Hanging piece",
    "hanging_piece.text": "An undefended piece invites a capture. Keep them safe.",
    "exam.name": "Exam",
    "exam.text": "Five positions together: mate, capture, escape, promotion and castling.",
}


STRINGS["cs"] = cast(
    Catalog,
    {
        "errors": {
            "unknown_game": "neznámá partie",
            "unknown_endpoint": "neznámý endpoint",
            "missing_game_path": "chybí cesta k partii",
            "invalid_fen": "neplatná FEN: {error}",
            "invalid_fen_bare": "neplatná FEN",
            "game_over": "partie už skončila",
            "engine_thinking": "engine právě přemýšlí",
            "not_your_turn": "nejsi na tahu",
            "illegal_move": "nelegální tah",
            "out_of_time": "vypršel čas",
            "wait_engine": "počkej, engine přemýšlí",
            "nothing_to_take_back": "není co vracet",
            "read_only": "importovaná partie je jen ke čtení",
            "review_engine_missing": "chybí engine pro dopočítání review",
            "stockfish_missing": "Stockfish nenalezen: {path}",
            "env_hint": "Nastav COACH_STOCKFISH.",
            "unknown_language": "neznámý jazyk: {value}",
            "unknown_lesson": "neznámá lekce: {value}",
            "lesson_wrong": "tento tah lekci neřeší",
            "lesson_takeback": "lekci nelze vracet — spusť ji znovu",
            "elo_invalid": "ELO musí být 800 až 2400 (nebo prázdné)",
            "volume_invalid": "hlasitost musí být 0 až 1",
            "unknown_puzzle": "neznámé puzzle: {value}",
            "puzzle_move_invalid": "tohle v puzzle nejde zahrát",
            "puzzle_attempt_invalid": "chybí id nebo tah",
            "avatar_invalid": "neplatný avatar",
            "speech_mode_invalid": "neznámý režim řeči",
            "scan_failed": "prohledání partií selhalo",
            "practice_unavailable": "tuto pozici nelze procvičit",
            "unauthorized": "chybí přístupový token",
            "forbidden": "zamítnuto",
            "unsupported_media": "čekám JSON",
            "body_too_large": "požadavek je příliš velký",
        },
        "categories": {
            "brilliant": "Brilantní",
            "great": "Skvělý",
            "best": "Nejlepší",
            "good": "Dobrý",
            "book": "Teorie",
            "inaccuracy": "Nepřesnost",
            "mistake": "Chyba",
            "blunder": "Hrubka",
            "miss": "Promarněná výhra",
        },
        "coach": {
            "brilliant": "{san} je brilantní oběť — pozice drží.",
            "great": "{san} je jediný tah, který drží.",
            "miss": "Promarněná výhra: {san}.",
            "book": "{san} je teorie.",
            "best_equal": "{san} — stejně dobré jako {best}.",
            "best_exact": "{san} — přesně podle enginu.",
            "good": "{san} je dobrý tah.",
            "generic": "{san} je {label}.",
            "better": " Lepší bylo {best} (−{loss} cp).",
            "puzzle_correct": "Přesně tak — {san} je řešení.",
            "puzzle_wrong": "To není ono. Nejlepší byl {best}.",
            "puzzle_reveal": "Řešení je {best}.",
        },
        "review": {
            "accuracy": "Přesnost {accuracy} % ({band}).",
            "band_clean": "čistá",
            "band_solid": "solidní",
            "band_loose": "volnější",
            "model_elo": "Model tě odhaduje na {elo} Elo.",
            "weakness": "Známá slabina: {weakness}.",
            "three_blunders": "Tři a více hrubek — příště taktika.",
        },
        "advice": {
            "blunders": "{blunders} hrubek: před každým braním nebo šachem si "
            "řekni, co soupeř bere. Začni tou nejhorší (tah "
            "{ply}, {san} — {best} bylo lepší).",
            "missed_win": "Měl jsi vynucenou výhru a pustil ji — trénuj matové obrazy.",
            "mistakes": "{mistakes} chyb: zpomal ve střední hře, jeden kandidát.",
            "inaccuracies": "Hodně malých nepřesností: kontroluj celou desku každý tah.",
            "clean": "Čistá partie. Zvedni úroveň o jedna a hraj stejně.",
        },
        "insight": {
            "empty": "  model si o soupeři nic nepamatuje.",
            "line": "  model si o soupeři myslí (read-only z botu): {body}",
            "elo": "elo≈{elo}",
            "variance": " (σ {variance})",
            "style": "styl {style}",
            "weakness": "slabina {weakness}",
            "games": "{count} {games} ({wins}-{losses}-{draws})",
            "estimate_only": "bez sehrávek — jen odhad",
            "blank": "jen prázdný záznam",
        },
        "cli": {
            "opponent_move": "  soupeř: {san}",
            "prompt": "\n  tvůj tah (SAN/UCI), 'quit' ukončí: ",
            "ended_early": "  konec předčasně",
            "unclear": "  nerozumím / nelegální tah",
            "move_loss": "  (−{loss} cp, lepší {best})",
            "result": "\n  výsledek: {result}   ({plies} {plies_word})",
            "analysing": "  analyzuji partii…",
            "saved": "  uloženo: {path}",
            "review_head": "  REVIEW  {player}  vs  engine (lvl {level})",
            "review_line": "  výsledek {result}  ·  {moves} {moves_word}"
            "  ·  průměrná ztráta {avg} cp",
            "accuracy_bar": "  přesnost {accuracy} %  {bar}",
            "worst_head": "\n  nejhorší momenty:",
            "worst_line": "   ply {ply:>3}  {san:<6} {verdict:<11} −{loss} cp{better}",
            "better": " lepší: {best}",
            "no_saved_game": "žádná uložená partie",
            "file_missing": "soubor neexistuje: {path}",
            "error_line": "  {error}",
            "rejected": "  odmítnuto: {error}",
            "import_failed": "  import selhal: {error}",
            "import_title": "  IMPORT  {name}",
            "import_who": "  {who} vs {other}",
            "import_date": "  datum  {date}   ·   čas {time_control}",
            "import_result": "  výsledek {result} ({label})   ·   {moves} {moves_word}",
            "import_termination": "   ·   {termination}",
            "import_review": "  review {source}{note}   ·   přesnost "
            "{accuracy:.1f} %   ·   průměrná ztráta {avg} cp",
            "import_no_review": "  review není v datech — otevři partii v aplikaci, "
            "dopočítá Stockfish",
            "source_journal": "z deníku",
            "source_stored": "z uložené partie",
            "source_engine": "Stockfish",
            "eval_note": " — eval před tvými tahy",
            "no_imports": "  žádné importované partie ({dir})",
            "import_hint": "  naimportuj: python3 coach.py import "
            "~/.chess_bot_journals/<game>.jsonl",
            "list_date": "datum",
            "list_result": "výsledek",
            "list_moves": "tahy",
            "list_accuracy": "přesnost",
            "list_opponent": "soupeř",
            "list_footer": "\n  {count} {games_word} · {dir}",
            "stopped": "\n  ukončeno",
            "help_play": "hrát partii a dostat review",
            "help_review": "review uložené partie",
            "help_import": "naimportovat partii bota",
            "help_games": "seznam importovaných partií",
            "help_import_file": ".jsonl deník nebo .json partie",
            "help_lang": "jazyk výstupu",
        },
        "ui": {
            "board": "Deska",
            "pieces": "Figury",
            "sound": "Zvuk",
            "animation": "Animace",
            "language": "Jazyk",
            "sound_toggle": "Zapnout / vypnout zvuk",
            "eval_toggle": "Skrýt / zobrazit eval bar",
            "flip_board": "Otočit desku",
            "new_game": "Nová partie",
            "local_stockfish": "lokální · Stockfish",
            "coach": "Kouč",
            "moves": "Tahy",
            "bot_games": "Partie bota",
            "web_games": "Rozehrané",
            "imported_games": "Importované",
            "import_label": "Import",
            "import_placeholder": "~/.chess_bot_journals/123456.done.jsonl",
            "refresh": "Obnovit seznam",
            "loading": "Načítám…",
            "no_imports": "Zatím žádné partie.",
            "resume": "Pokračovat",
            "delete": "Smazat",
            "takeback": "↶ Vzít tah zpět",
            "analyse": "Analyzovat partii",
            "resign": "Vzdát partii",
            "accuracy": "Přesnost",
            "close_review": "Zavřít review",
            "review_hint": "zelená = nejlepší · červená = sehráno",
            "prev_ply": "Předchozí půltah",
            "next_ply": "Další půltah",
            "analysing": "Analyzuji…",
            "setup_title": "Nová partie",
            "setup_sub": "lokálně, bez internetu",
            "color": "Barva",
            "white": "Bílá",
            "black": "Černá",
            "random": "Náhodně",
            "time": "Tempo",
            "no_bullet": "(bez bulletu)",
            "base_min": "Základ (min)",
            "increment_s": "Přírůstek (s)",
            "opponent_level": "Úroveň soupeře",
            "mode": "Režim",
            "training": "Trénink",
            "sharp": "Ostrá",
            "analysis": "Analýza",
            "training_hint": "okamžitá rada",
            "sharp_hint": "bez rad do konce",
            "analysis_hint": "rady + eval bar",
            "name": "Jméno",
            "back_to_game": "Zpět do partie",
            "play": "Hrát",
            "thinking": "Stockfish přemýšlí…",
            "your_turn": "Jsi na tahu. Vyber figuru a cíl.",
            "opponent_turn": "Na tahu je soupeř.",
            "game_over_hint": "Partie skončila. Spusť review.",
            "hidden_until_end": "Ostrá partie — bez rad do konce.",
            "review_after": "Vše uvidíš v review po partii.",
            "no_moves": "Zatím žádné tahy.",
            "you": "Ty",
            "stockfish": "Stockfish",
            "opponent": "soupeř",
            "sharp_note": "Ostrá partie",
            "draw": "remíza",
            "white_wins": "1–0 (bílý)",
            "black_wins": "0–1 (černý)",
            "time_out": "čas vypršel ({side})",
            "resigned": "vzdání",
            "confirm_resign": "Vzdát partii?",
            "toast_lang_failed": "Jazyk se nepodařilo změnit",
            "toast_takeback_failed": "Vzetí tahu zpět selhalo",
            "toast_resign_failed": "Vzdání selhalo",
            "toast_library_failed": "Seznam partií se nenačetl",
            "toast_game_failed": "Partii nelze otevřít",
            "toast_import_missing": "Vlož cestu k deníku nebo partii",
            "toast_import_failed": "Import selhal",
            "toast_base_invalid": "Základ musí být 10 s – 180 min.",
            "toast_inc_invalid": "Přírůstek musí být 0–180 s.",
            "engine_error": "engine selhal",
            "eval_before": "(eval před tvými tahy)",
            "hint_best": "zelená = nejlepší · červená = sehráno",
            "hint_played": "modrá = sehráno · deník nemá uloženou alternativu",
            "hint_no_alt": "deník nemá uloženou alternativu",
            "no_mistakes": "Žádné chyby — čistá partie.",
            "start_position": "výchozí pozice",
            "model_thinks": "Model si o soupeři myslí…",
            "token_title": "Přístupový token",
            "token_hint": "Server běží v síti. Vlož token, který vypsal při startu.",
            "token_placeholder": "token",
            "token_submit": "Připojit",
            "token_invalid": "Neplatný token",
            "token_required": "Je potřeba přístupový token",
            "offline_ready": "Připraveno offline",
            "install_app": "Nainstalovat aplikaci",
            "animate_default": "výchozí 200 ms",
            "animate_none": "žádná",
            "animate_fast": "rychlá",
            "animate_normal": "normální",
            "animate_slow": "pomalá",
            "sound_default": "default",
            "moves_word": "půltahů",
            "loss": "ztráta",
            "your_turn_move": "Jsi na tahu. Vyber figuru a cíl.",
            "review": "Review",
            "ply": "půltah",
            "game_over": "konec",
            "checkmate": "mat",
            "end": "Konec",
            "show_review": "Zobrazit review",
            "confirm_delete": "Smazat tuto partii?",
            "toast_delete_failed": "Smazání selhalo.",
            "toast_move_failed": "Tah se nepovedl.",
            "promotion_q": "Dáma",
            "promotion_r": "Věž",
            "promotion_b": "Střelec",
            "promotion_n": "Jezdec",
            "eval_journal": "eval z deníku",
            "eval_stored": "eval z uložené partie",
            "eval_engine": "dopočítáno Stockfishem",
            "insight_foot": "read-only data z bota (.chess_opponent_model.json)",
            "toast_import_ok": "Importováno",
            "toast_review_failed": "Review se nepovedl",
            "toast_start_failed": "Start selhal",
            "toast_stockfish_missing": "Stockfish nenalezen — nastav COACH_STOCKFISH.",
            "toast_pgn_failed": "PGN se nepodařilo stáhnout.",
            "sound_beat": "beat",
            "lessons": "Lekce",
            "lesson_goal": "Cíl",
            "lesson_hint": "Nápověda",
            "lesson_theory": "Teorie",
            "lesson_next": "Další lekce",
            "lesson_correct": "Výborně, přesně tak!",
            "lesson_wrong": "Tohle není řešení — zkus to znovu.",
            "lesson_done": "Lekce splněna",
            "lesson_progress": "Pokrok",
            "lesson_position": "Pozice",
            "lesson_exam": "Zkouška",
            "practice": "Practice",
            "elo": "Síla soupeře (ELO)",
            "elo_off": "vypnuto",
            "elo_hint": "Vyber sílu soupeře, nebo nech volnou hru.",
            "adaptive": "Adaptivní obtížnost",
            "adaptive_hint": "Po každé partii se úroveň posune podle výsledku.",
            "voice": "Hlas trenéra",
            "voice_volume": "Hlasitost hlasu",
            "speech_mode": "Kdy mluvit",
            "speech_every_move": "Každý tah",
            "speech_teaching": "Lekce a puzzle",
            "speech_off": "Potichu",
            "avatar": "Avatar",
            "avatar_hint": "Vyber, kdo tě povede.",
            "avatar_viktor": "Viktor",
            "avatar_scholar": "Učitel",
            "avatar_coach": "Trenér",
            "bubble": "Komiksová bublina",
            "puzzle_hint": "Nápověda u puzzlí",
            "puzzles": "Moje puzzle",
            "puzzle_source_game": "z partie",
            "puzzle_source_lesson": "z lekce",
            "puzzle_next": "Další",
            "puzzle_show_solution": "Ukázat řešení",
            "puzzle_your_move": "Tvůj tah",
            "puzzle_best": "nejlepší",
            "puzzle_empty": "Zatím žádné puzzle. Vzniknou z tvých partií a nevyřešených lekcí.",
            "puzzle_scan": "Prohledat moje partie",
            "puzzle_attempts": "pokusů",
            "puzzle_solved": "Vyřešeno",
            "progress": "Pokrok",
            "progress_lessons": "Lekce",
            "progress_puzzles": "Puzzle",
            "progress_due": "K opakování",
            "progress_completed": "Dokončeno",
            "progress_total": "Celkem",
            "progress_learning": "Učím se",
            "due_now": "K opakování",
            "due_later": "Naplánováno",
            "practice_blunder": "Procvičit",
            "puzzle_none_due": "Žádné puzzle k opakování.",
        },
        "server": {
            "start": "KNIGHTMARE na http://{host}:{port}  (engine {engine})",
            "description": "Lokální šachový kouč",
            "open_browser": "Otevři v prohlížeči: {url}",
            "token": "token: {token}",
            "already_running": "KNIGHTMARE už běží na {url} (verze {version}) — otevři ho v prohlížeči, nebo nejdřív ukonči běžící instanci.",
            "port_busy": "Port {port} je obsazený jinou službou. Spusť `chess-bot coach --port <jiný_port>`.",
        },
        "pgn": {"bot_name": "Stockfish lvl {level}"},
        "common": {"opponent": "soupeř"},
        "lesson": LESSON_CS,
        "concept": CONCEPT_CS,
    },
)

STRINGS["en"] = cast(
    Catalog,
    {
        "errors": {
            "unknown_game": "unknown game",
            "unknown_endpoint": "unknown endpoint",
            "missing_game_path": "missing path to a game",
            "invalid_fen": "invalid FEN: {error}",
            "invalid_fen_bare": "invalid FEN",
            "game_over": "the game is already over",
            "engine_thinking": "the engine is thinking",
            "not_your_turn": "it is not your turn",
            "illegal_move": "illegal move",
            "out_of_time": "time is up",
            "wait_engine": "wait, the engine is thinking",
            "nothing_to_take_back": "nothing to take back",
            "read_only": "an imported game is read-only",
            "review_engine_missing": "no engine available to compute the review",
            "stockfish_missing": "Stockfish not found: {path}",
            "env_hint": "Set COACH_STOCKFISH.",
            "unknown_language": "unknown language: {value}",
            "unknown_lesson": "unknown lesson: {value}",
            "lesson_wrong": "this move does not solve the lesson",
            "lesson_takeback": "a lesson cannot be taken back — start it again",
            "elo_invalid": "ELO must be between 800 and 2400 (or empty)",
            "volume_invalid": "volume must be between 0 and 1",
            "unknown_puzzle": "unknown puzzle: {value}",
            "puzzle_move_invalid": "that move cannot be played in this puzzle",
            "puzzle_attempt_invalid": "missing puzzle id or move",
            "avatar_invalid": "invalid avatar",
            "speech_mode_invalid": "unknown speech mode",
            "scan_failed": "scanning the stored games failed",
            "practice_unavailable": "this position cannot be practiced",
            "unauthorized": "a token is required",
            "forbidden": "forbidden",
            "unsupported_media": "expected JSON",
            "body_too_large": "request body is too large",
        },
        "categories": {
            "brilliant": "Brilliant",
            "great": "Great",
            "best": "Best",
            "good": "Good",
            "book": "Book",
            "inaccuracy": "Inaccuracy",
            "mistake": "Mistake",
            "blunder": "Blunder",
            "miss": "Missed win",
        },
        "coach": {
            "brilliant": "{san} is a brilliant sacrifice — the position holds.",
            "great": "{san} is the only move that holds.",
            "miss": "Missed win: {san}.",
            "book": "{san} is book.",
            "best_equal": "{san} — as good as {best}.",
            "best_exact": "{san} — exactly what the engine wanted.",
            "good": "{san} is a good move.",
            "generic": "{san} is classed as {label}.",
            "better": " Better was {best} (−{loss} cp).",
            "puzzle_correct": "Exactly right — {san} is the solution.",
            "puzzle_wrong": "Not quite. The best move was {best}.",
            "puzzle_reveal": "The solution is {best}.",
        },
        "review": {
            "accuracy": "Accuracy {accuracy} % ({band}).",
            "band_clean": "clean",
            "band_solid": "solid",
            "band_loose": "loose",
            "model_elo": "The model rates you at about {elo} Elo.",
            "weakness": "Known weakness: {weakness}.",
            "three_blunders": "Three or more blunders — practise tactics.",
        },
        "advice": {
            "blunders": "{blunders} blunders: before every capture or check, say "
            "what the opponent takes. Start with the worst one (move "
            "{ply}, {san} — {best} was better).",
            "missed_win": "You had a forced win and let it go — practise mating patterns.",
            "mistakes": "{mistakes} mistakes: slow down in the middlegame, one candidate move.",
            "inaccuracies": "Many small inaccuracies: scan the whole board on every move.",
            "clean": "A clean game. Raise the level by one and play like this.",
        },
        "insight": {
            "empty": "  the model remembers nothing about this opponent.",
            "line": "  what the model thinks about the opponent (read-only from the bot): {body}",
            "elo": "elo≈{elo}",
            "variance": " (σ {variance})",
            "style": "style {style}",
            "weakness": "weakness {weakness}",
            "games": "{count} {games} ({wins}-{losses}-{draws})",
            "estimate_only": "no games yet — estimate only",
            "blank": "an empty record",
        },
        "cli": {
            "opponent_move": "  opponent: {san}",
            "prompt": "\n  your move (SAN/UCI), 'quit' to end: ",
            "ended_early": "  ended early",
            "unclear": "  I do not understand / illegal move",
            "move_loss": "  (−{loss} cp, better {best})",
            "result": "\n  result: {result}   ({plies} {plies_word})",
            "analysing": "  analysing the game…",
            "saved": "  saved: {path}",
            "review_head": "  REVIEW  {player}  vs  engine (lvl {level})",
            "review_line": "  result {result}  ·  {moves} {moves_word}  ·  average loss {avg} cp",
            "accuracy_bar": "  accuracy {accuracy} %  {bar}",
            "worst_head": "\n  worst moments:",
            "worst_line": "   ply {ply:>3}  {san:<6} {verdict:<11} −{loss} cp{better}",
            "better": " better: {best}",
            "no_saved_game": "no saved game",
            "file_missing": "file does not exist: {path}",
            "error_line": "  {error}",
            "rejected": "  rejected: {error}",
            "import_failed": "  import failed: {error}",
            "import_title": "  IMPORT  {name}",
            "import_who": "  {who} vs {other}",
            "import_date": "  date  {date}   ·   time {time_control}",
            "import_result": "  result {result} ({label})   ·   {moves} {moves_word}",
            "import_termination": "   ·   {termination}",
            "import_review": "  review {source}{note}   ·   accuracy "
            "{accuracy:.1f} %   ·   average loss {avg} cp",
            "import_no_review": "  no review in the data — open the game in the app "
            "and Stockfish will compute it",
            "source_journal": "from the journal",
            "source_stored": "from the saved game",
            "source_engine": "Stockfish",
            "eval_note": " — eval before your moves",
            "no_imports": "  no imported games ({dir})",
            "import_hint": "  import one: python3 coach.py import "
            "~/.chess_bot_journals/<game>.jsonl",
            "list_date": "date",
            "list_result": "result",
            "list_moves": "moves",
            "list_accuracy": "accuracy",
            "list_opponent": "opponent",
            "list_footer": "\n  {count} {games_word} · {dir}",
            "stopped": "\n  stopped",
            "help_play": "play a game and get the review",
            "help_review": "review a saved game",
            "help_import": "import one of the bot's games",
            "help_games": "list imported games",
            "help_import_file": ".jsonl journal or .json game",
            "help_lang": "output language",
        },
        "ui": {
            "board": "Board",
            "pieces": "Pieces",
            "sound": "Sound",
            "animation": "Animation",
            "language": "Language",
            "sound_toggle": "Toggle sound",
            "eval_toggle": "Hide / show the eval bar",
            "flip_board": "Flip the board",
            "new_game": "New game",
            "local_stockfish": "local · Stockfish",
            "coach": "Coach",
            "moves": "Moves",
            "bot_games": "Bot games",
            "web_games": "In progress",
            "imported_games": "Imported",
            "import_label": "Import",
            "import_placeholder": "~/.chess_bot_journals/123456.done.jsonl",
            "refresh": "Refresh the list",
            "loading": "Loading…",
            "no_imports": "No games yet.",
            "resume": "Resume",
            "delete": "Delete",
            "takeback": "↶ Take back",
            "analyse": "Analyse game",
            "resign": "Resign",
            "accuracy": "Accuracy",
            "close_review": "Close the review",
            "review_hint": "green = best · red = played",
            "prev_ply": "Previous ply",
            "next_ply": "Next ply",
            "analysing": "Analysing…",
            "setup_title": "New game",
            "setup_sub": "local, no internet",
            "color": "Colour",
            "white": "White",
            "black": "Black",
            "random": "Random",
            "time": "Time control",
            "no_bullet": "(no bullet)",
            "base_min": "Base (min)",
            "increment_s": "Increment (s)",
            "opponent_level": "Opponent level",
            "mode": "Mode",
            "training": "Training",
            "sharp": "Sharp",
            "analysis": "Analysis",
            "training_hint": "instant advice",
            "sharp_hint": "no advice until the end",
            "analysis_hint": "advice + eval bar",
            "name": "Name",
            "back_to_game": "Back to the game",
            "play": "Play",
            "thinking": "Stockfish is thinking…",
            "your_turn": "Your turn. Pick a piece and a target.",
            "opponent_turn": "The opponent is to move.",
            "game_over_hint": "The game is over. Run the review.",
            "hidden_until_end": "Sharp game — no advice until the end.",
            "review_after": "You will see everything in the review after the game.",
            "no_moves": "No moves yet.",
            "you": "You",
            "stockfish": "Stockfish",
            "opponent": "opponent",
            "sharp_note": "Sharp game",
            "draw": "draw",
            "white_wins": "1–0 (White)",
            "black_wins": "0–1 (Black)",
            "time_out": "time out ({side})",
            "resigned": "resignation",
            "confirm_resign": "Resign the game?",
            "toast_lang_failed": "Could not change the language",
            "toast_takeback_failed": "Takeback failed",
            "toast_resign_failed": "Resign failed",
            "toast_library_failed": "Could not load the game list",
            "toast_game_failed": "Could not open the game",
            "toast_import_missing": "Enter a journal or game path",
            "toast_import_failed": "Import failed",
            "toast_base_invalid": "Base must be 10 s – 180 min.",
            "toast_inc_invalid": "Increment must be 0–180 s.",
            "engine_error": "engine failure",
            "eval_before": "(eval before your moves)",
            "hint_best": "green = best · red = played",
            "hint_played": "blue = played · no stored alternative in the journal",
            "hint_no_alt": "no stored alternative in the journal",
            "no_mistakes": "No mistakes — a clean game.",
            "start_position": "starting position",
            "model_thinks": "The model thinks this about the opponent…",
            "token_title": "Access token",
            "token_hint": "The server is on the network. Paste the token it printed on start.",
            "token_placeholder": "token",
            "token_submit": "Connect",
            "token_invalid": "Invalid token",
            "token_required": "An access token is required",
            "offline_ready": "Ready offline",
            "install_app": "Install the app",
            "animate_default": "default 200 ms",
            "animate_none": "none",
            "animate_fast": "fast",
            "animate_normal": "normal",
            "animate_slow": "slow",
            "sound_default": "default",
            "moves_word": "plies",
            "loss": "loss",
            "your_turn_move": "Your turn. Pick a piece and a target.",
            "review": "Review",
            "ply": "ply",
            "game_over": "over",
            "checkmate": "checkmate",
            "end": "End",
            "show_review": "Show review",
            "confirm_delete": "Delete this game?",
            "toast_delete_failed": "Delete failed.",
            "toast_move_failed": "The move failed.",
            "promotion_q": "Queen",
            "promotion_r": "Rook",
            "promotion_b": "Bishop",
            "promotion_n": "Knight",
            "eval_journal": "eval from the journal",
            "eval_stored": "eval from the stored game",
            "eval_engine": "recomputed by Stockfish",
            "insight_foot": "read-only data from the bot (.chess_opponent_model.json)",
            "toast_import_ok": "Imported",
            "toast_review_failed": "The review failed.",
            "toast_start_failed": "The game could not start.",
            "toast_stockfish_missing": "Stockfish was not found — set COACH_STOCKFISH.",
            "toast_pgn_failed": "The PGN could not be downloaded.",
            "sound_beat": "beat",
            "lessons": "Lessons",
            "lesson_goal": "Goal",
            "lesson_hint": "Hint",
            "lesson_theory": "Theory",
            "lesson_next": "Next lesson",
            "lesson_correct": "Correct, well done!",
            "lesson_wrong": "That is not the solution — try again.",
            "lesson_done": "Lesson completed",
            "lesson_progress": "Progress",
            "lesson_position": "Position",
            "lesson_exam": "Exam",
            "practice": "Practice",
            "elo": "Opponent strength (ELO)",
            "elo_off": "off",
            "elo_hint": "Pick the opponent strength or leave the game free.",
            "adaptive": "Adaptive difficulty",
            "adaptive_hint": "After each game the level shifts with the result.",
            "voice": "Coach voice",
            "voice_volume": "Voice volume",
            "speech_mode": "When to speak",
            "speech_every_move": "Every move",
            "speech_teaching": "Lessons and puzzles",
            "speech_off": "Silent",
            "avatar": "Avatar",
            "avatar_hint": "Pick who guides you.",
            "avatar_viktor": "Viktor",
            "avatar_scholar": "Scholar",
            "avatar_coach": "Coach",
            "bubble": "Comic bubble",
            "puzzle_hint": "Puzzle hint",
            "puzzles": "My puzzles",
            "puzzle_source_game": "from a game",
            "puzzle_source_lesson": "from a lesson",
            "puzzle_next": "Next",
            "puzzle_show_solution": "Show solution",
            "puzzle_your_move": "Your move",
            "puzzle_best": "best",
            "puzzle_empty": "No puzzles yet. They come from your games and unsolved lessons.",
            "puzzle_scan": "Scan my games",
            "puzzle_attempts": "attempts",
            "puzzle_solved": "Solved",
            "progress": "Progress",
            "progress_lessons": "Lessons",
            "progress_puzzles": "Puzzles",
            "progress_due": "Due for review",
            "progress_completed": "Completed",
            "progress_total": "Total",
            "progress_learning": "Learning",
            "due_now": "Due now",
            "due_later": "Scheduled",
            "practice_blunder": "Practice",
            "puzzle_none_due": "No puzzles due right now.",
        },
        "server": {
            "start": "KNIGHTMARE on http://{host}:{port}  (engine {engine})",
            "description": "Local chess coach",
            "open_browser": "Open in your browser: {url}",
            "token": "token: {token}",
            "already_running": "KNIGHTMARE is already running at {url} (version {version}) — open it in your browser, or stop the running instance first.",
            "port_busy": "Port {port} is already in use by another service. Try `chess-bot coach --port <other_port>`.",
        },
        "pgn": {"bot_name": "Stockfish lvl {level}"},
        "common": {"opponent": "opponent"},
        "lesson": LESSON_EN,
        "concept": CONCEPT_EN,
    },
)


def _key_shape(catalog: Any) -> dict[str, set[str]]:
    return {section: set(values) for section, values in catalog.items()}


def check_catalogs() -> None:
    """Fail at import time when a language drifts from the others."""
    first = _key_shape(STRINGS[DEFAULT_LANG])
    for lang in LANGS[1:]:
        other = _key_shape(STRINGS[lang])
        if first != other:
            missing = {
                section: sorted(first.get(section, set()) - other.get(section, set()))
                for section in set(first) | set(other)
            }
            extra = {
                section: sorted(other.get(section, set()) - first.get(section, set()))
                for section in set(first) | set(other)
            }
            raise RuntimeError(
                f"translation catalogs differ for {lang}: missing={missing} extra={extra}"
            )


check_catalogs()
