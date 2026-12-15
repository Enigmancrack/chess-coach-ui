# chess-coach-ui

[English](README.md) · **Čeština** · [Deutsch](README.de.md) · [Español](README.es.md)

> Kanonická dokumentace pro 1.4.0 je [README.md](README.md); tento překlad popisuje základní instalaci a ovládání.

Lokální šachovnice, trenér a poherní review ve stylu chess.com nad
Stockfishem. Vše běží na `127.0.0.1`: žádný účet, žádný cloud, žádný síťový
požadavek za běhu. Desky, figury a zvuky jsou vendornuté v `chesscoach/static/vendor/`
(chess.com artwork, jen pro osobní lokální použití). Stejný kód umí importovat
partie zaznamenané Python botem a zreviewsovat je z botových vlastních evaluací,
bez přehrávání přes engine.

## Co to umí

| Funkce | Co dělá |
|---|---|
| Lekce | 24 interaktivních lekcí od nuly (deska, každá figura, šach, mat jedním tahem, rošáda, en passant, proměna, pat, vidličky, vazby, odtažené útoky, základy zahájení, koncovka král+pěšec, typické chyby) a zkouška z pěti pozic; každá má úlohu na desce, nápovědu, vysvětlení a postup uložený v `~/.chess_coach_games/lessons.json` — a každá běží jako průvodce krok za krokem: stepper `1 / N` s tečkami, „Proč?“ s teorií, mluvená nápověda, mluvené vysvětlení po správném tahu a „Další“ |
| Avatar a bublina | portrét kouče (`viktor` jako výchozí, dále `scholar` a `coach`) a komiksová bublina, která ukazuje přesně text právě přehrávaného klipu z manifestu, takže neříká nic jiného než hlas; je čitelná i při ztlumeném zvuku, po skončení klipu se po 6 s schová a drží se při hoveru i fokusu |
| Frekvence řeči | `every_move` (výchozí — verdikt na každý tah hráče v Hrát, Trénink, Moje puzzle i Practice), `teaching` (jen lekce a puzzle) nebo `off`; jeden viditelný přepínač „Hlas trenéra“, hlasitost a minimální odstup 900 ms v `every_move` |
| Hlas kouče | 223 předpřipravených českých klipů (`cs-CZ-AntoninNeural`) pro 134 záměrů — devět verdiktů s pěti mluvčími variantami, události partie, cíl/nápověda/vysvětlení každé lekce, zpětná vazba k puzzlím, 24 tipů pro začátečníky, pochvaly a varování; za běhu se nic nesyntetizuje ani nestahuje. Balík je jen český: anglické UI hlas i bublinu potlačí, dokud nevznikne lokalizovaný anglický balík |
| Puzzle deck | `chesscoach/puzzles.py` udělá kartu z každé hrubky, chyby a přehlédnutí v uložených partiích a z každé nevyřešené nebo špatně zodpovězené lekce; řešením je uložený nejlepší tah enginu nebo omezená reanalýza, deck leží v `~/.chess_coach_games/puzzles.json` (deduplikace podle id, 500 nejnovějších) a sekce **Moje puzzle** ho hraje na běžné desce |
| Spaced repetition | každé puzzle a každá úloha lekce jde na žebřík `INTERVALS_DAYS = (1, 3, 7, 21)`: správná odpověď zvýší `reps` (max 4) a nastaví `due = now + interval`, špatná odpověď `reps` vynuluje, přičte lapse a položku vystaví hned; `GET /api/puzzles/next` vrací nejbližší splatnou kartu (staré karty s `due=0` jsou splatné) a `GET /api/progress` hlásí počty splatných a učících se |
| Přehled pokroku | režim **Pokrok / Progress** ukazuje `GET /api/progress`: lekce dokončené / celkem úloh a počet splatných, puzzle vyřešené / celkem, splatné a učící se, a počty zdrojů puzzlí (`game` / `lesson`) |
| Procvičení z hrubky | každý řádek nejhoršího momentu v review má tlačítko **Procvičit / Practice**: `POST /api/puzzles/practice` s `{gid, ply}` postaví kartu pro jeden tah ze uložené partie přes `puzzle_from_ply(record, ply, engine=ENGINE)`, sloučí ji bez ztráty stávajícího pokroku a otevře v **Moje puzzle** |
| ELO presety | 800 / 1000 / 1200 / 1500 / 1800 / 2100 nebo vypnuto; `UCI_Elo` od 1320, pod tím Skill Level 0–4; adaptivní režim posune rating po partii (výhra +60, remíza +30, prohra −40, rozsah 800–2100) |
| Deska a ovládání | drag & drop i klik–klik, braní kliknutím na soupeřovu figuru, přepnutí výběru, výběr Q/R/B/N při proměně, snap-back se zatřesením při nelegálním položení, druhé kliknutí zruší výběr, drag ghost a kroužek původu, touch drag s long-press 120 ms, `Esc` zruší výběr i premove; nelegální UCI se nikdy neodešle |
| Pravé tlačítko (poznámky) | označení desky ve stylu chess.com: tažením pravým tlačítkem šipka (výchozí žlutá, Ctrl červená, Alt modrá, Shift zelená), kliknutí pravým tlačítkem na pole zvýrazní pole (výchozí červeně, Ctrl žlutě, Alt modře, Shift zeleně), levý klik kdekoliv na desce všechna označení smaže, nabídka prohlížeče se na desce neotvírá, poznámky zůstávají vidět i v review vedle šipek review |
| Klávesnice a přístupnost | šipky pohybují kurzorem po desce, `Enter`/`Space` vybírá a potvrzuje cíl, takže celou partii jde odehrát bez myši; `role="grid"` s `aria-label` u každého pole, `aria-live` hlášení, focus ring, skip link a respektovaný `prefers-reduced-motion` |
| Stav desky | tečky legálních tahů, kroužky braní, žlutě poslední tah obou stran, červený král v šachu, animace tahu 200 ms, během partie se deska nepřekresluje celá |
| Témata | 9 desek, 8 sad figur, 2 zvuková témata (`default`, `beat`), zvuky pro tah, braní, rošádu, šach, proměnu, start/konec, deset sekund a ilegální tah |
| Režimy | **Hrát** (volná hra), **Trénink** (lekce), **Moje puzzle** (deck z vlastních partií a nevyřešených lekcí), **Practice** (partie s botem a hlasem), **Pokrok** (přehled pokroku); chipy kouče zůstávají `training`/`sharp`/`analysis` a read-only `import` |
| Hodiny | server-authoritative pro obě strany: čas se odečítá tomu, kdo je na tahu (i Stockfishe, dokud přemýšlí), po tahu se přičte increment, detekuje se pád vlajky a výsledek |
| Živý trenér | okamžitý odznak (brilliant / great / best / good / book / inaccuracy / mistake / blunder / miss) a jedna věta, co bylo lepší a o kolik centipawnů |
| Review | přesnost, počty kategorií, průměrná ztráta, nejhorší momenty s nejlepší alternativou, canvas eval graf, šipky nejlepší/sehraný tah, ovládání klávesnicí, export PGN |
| Import partií bota | čte `~/.chess_bot_journals/*.jsonl` a `~/.chess_coach_games/*.json`; použije uložené evaluace místo opakovaného spouštění Stockfishe; deník začínající v průběhu partie ukotví na zaznamenaný FEN |
| Terminálový trenér | `chess-coach-cli play|review|import|games` pro partii, uložený review, import deníku nebo výpis |

## Rychlý start

```bash
cd ~/projekty/chess-coach-ui

# Systémy s PEP 668 (Kali, Debian) odmítnou instalaci do systému; použij venv.
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Spuštění serveru (blokuje; Ctrl+C ukončí). `./run.sh` dělá totéž
# se systémovým python3.
.venv/bin/python -m chesscoach.server --port 8770
curl -s http://127.0.0.1:8770/api/health
# {"ok": true, "stockfish": "...", "engine_present": true}
```

Otevři `http://127.0.0.1:8770`. Pro PWA instalaci a service worker na LAN je
potřeba HTTPS — možnosti jsou v [`docs/HTTPS.md`](docs/HTTPS.md). Jiný host,
port nebo Stockfish:

```bash
.venv/bin/python -m chesscoach.server --host 127.0.0.1 --port 9000
COACH_STOCKFISH=/cesta/stockfish .venv/bin/python -m chesscoach.server
```

Kontroly:

```bash
.venv/bin/python -m pytest -q           # 379 testů, fake engine
node --check chesscoach/static/app.js
node --check chesscoach/static/motion.js
node --check chesscoach/static/sw.js
.venv/bin/python tests/e2e_api.py       # celý API průchod, potřebuje Stockfish (~15 s)
.venv/bin/ruff check chesscoach tests tools
.venv/bin/mypy chesscoach
```

`pre-commit install` (po `pip install -e ".[dev]"`) spustí před commitem ruff,
ruff-format a `node --check` na třech browser skriptech.

Hlas kouče: 223 klipů v `chesscoach/static/tts/cs/` (celkem 2 206 468 B,
největší 22 561 B) jsou build artefakt v repu, aplikace jen čte
`tts/manifest.json` a přehrává uvedené soubory. Manifest je v2 — plochý seznam,
kde každý klip nese vlastní `text`, a právě ten text vykresluje bublina.
V 1.3.0 má každý verdikt pět mluvených variant, po dohrání partie kouč jednou
shrne výsledek (`review.good` / `review.mixed` / `review.bad` podle přesnosti)
a klipy jsou generované v 22,05 kHz / 24 kbps.
Přegenerování na build stroji (potřebuje `edge-tts`, `ffmpeg`, `ffprobe`):

```bash
python3 -m pip install edge-tts
python3 tools/gen_tts.py                  # doplní chybějící klipy
python3 tools/gen_tts.py --force          # přerenderuje vše
python3 tools/gen_tts.py --only move.     # jedna rodina záměrů
python3 tools/gen_tts.py --dry-run        # vypíše plán, nic nezapíše
```

Generátor hlídá rozpočet (150–320 klipů, ≤ 40 kB na klip, ≤ 2,5 MB celkem,
mono 22,05 kHz / 24 kbps MP3, pro vzácné dlouhé klipy fallback 22,05 kHz /
16 kbps a 16 kHz / 16 kbps), bere texty lekcí z `lessons.py` a `i18n.py` místo
ručně opsaných řetězců a `manifest.json` přepisuje atomicky.

Service worker (`chesscoach/static/sw.js`) přednačte `./tts/manifest.json` a
odpovědi pod `/tts/` (manifest i MP3) ukládá do samostatné cache `coach-tts-v1`
(cache-first, fallback na síť), takže hlas funguje i offline; `/api/*` se nikdy
nezachytává ani neukládá do cache. Cache shellu je `coach-1.4.0`. Anglické UI
český hlasový balík nepřehrává: `app.js` hlas i bublinu potlačí a při změně
jazyka okamžitě zastaví běžící klip. Anglické klipy v 1.3.0 neexistují.

## Avatary kouče

V `chesscoach/static/avatars/` jsou tři portréty, každý jako PNG 256×256
a náhled 96×96. `GET /api/avatars` vrací `id`, `file`, `thumb`, `label`
a `license`; UI si cestu nikdy neskládá samo a nastavení ukládá jen id.

| id | Popisek (cs / en) | Zdroj | Licence |
|---|---|---|---|
| `viktor` | Viktor / Viktor | odvozeno z vlastních fotek vlastníka repozitáře | vlastní vlastník repozitáře, zde zveřejněno pod GPL-3.0-or-later |
| `scholar` | Učitel / Scholar | [Owl Instructor](https://openclipart.org/detail/302477/owl-instructor), autor oksmith | CC0 1.0, public domain |
| `coach` | Trenér / Coach | [White Knight](https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco), autor DG-RA | CC0 1.0, public domain |

Výchozí je `viktor`; zdrojové fotky se **necommitují** a neznámé id se odmítne
(`avatar_invalid`); UI spadne na `viktor`, když id neumí vykreslit. Plná provenance,
připnuté hashe zdrojů a příkaz pro rebuild
(`python3 tools/make_avatar.py`) jsou v
[`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).

Terminálový trenér:

```bash
.venv/bin/chess-coach-cli games
.venv/bin/chess-coach-cli review
.venv/bin/chess-coach-cli import ~/.chess_bot_journals/<partie>.done.jsonl
.venv/bin/chess-coach-cli play --level 8 --player viktor
```

Server odmítne start, pokud Stockfish na cestě není. Statické soubory servíruje
z `chesscoach/static/`, API je pod `/api/*` a autentizace není, protože vše je jen
loopback.

## Konfigurace

| Proměnná | Význam | Default |
|---|---|---|
| `COACH_STOCKFISH` | cesta k Stockfishi | první `stockfish` v `PATH`, jinak známá instalační cesta, jinak autorova build |
| `COACH_DEPTH` | hloubka analýzy při hře | `10` |
| `COACH_REVIEW_DEPTH` | hloubka analýzy pro review | `12` |
| `COACH_DATA_DIR` | kam ukládat JSON partií | `~/.chess_coach_games` |
| `COACH_JOURNAL_DIR` | adresář deníků bota | `~/.chess_bot_journals` |
| `COACH_MODEL_FILE` | model soupeře, jen pro čtení | `~/.chess_opponent_model.json` |
| `COACH_LANG` | jazyk UI (`cs`, `en`) | `cs` |
| `COACH_HTTP_LOG` | `1` zapne HTTP log | vypnuto |

## Nastavení

Stav kouče žije v `/api/settings`, mění se v kartě nastavení a po reloadu se
obnoví — žádná z těchto voleb nepotřebuje proměnnou prostředí.

| Klíč | Typ | Výchozí | Význam |
|---|---|---|---|
| `voice` | bool | `true` | hlavní přepínač hlasu kouče |
| `voice_volume` | float 0–1 | `0.8` | hlasitost přehrávání |
| `speech_mode` | `every_move` / `teaching` / `off` | `every_move` | kdy kouč mluví: každý tah kdekoli, jen lekce a puzzle, nebo nic |
| `avatar` | id avatara (`viktor`, `scholar`, `coach`) | `viktor` | kdo stojí u bubliny; neznámé id se odmítne s `avatar_invalid` |
| `bubble` | bool | `true` | zobrazit komiksovou bublinu (textový kanál funguje i bez zvuku) |
| `puzzle_hint` | bool | `true` | nabízet tlačítko nápovědy v puzzle decku |

Množství komentáře řídí jeden viditelný prvek: **Hlas trenéra** přepíná mezi
`off` a posledním ne-vypnutým režimem, takže hlas jde ztišit bez ztráty
zvolené frekvence.

## Architektura

| Soubor | Role |
|---|---|
| `chesscoach/server.py` | stdlib HTTP server, JSON API, statické soubory, životní cyklus her, allowlist pro import |
| `chesscoach/game.py` | jedna partie: deska, hodiny, bot, takeback, review worker, pohled na importovanou partii |
| `rules.py` | legalita, normalizace UCI, flagy tahů, materiál, detekce oběti |
| `clock.py` | serverové hodiny s injektovatelným časem pro testy |
| `engine.py` | adaptér na Stockfish (`analyse`, `play`, úrovně 4–16, ELO presety přes `UCI_Elo`/Skill Level) |
| `lessons.py` | data-only kurz 24 lekcí: FEN, přijímané UCI tahy, vynucená odpověď, klíče nápovědy/vysvětlení, koncepty |
| `puzzles.py` | `Puzzle` a `PuzzleDeck`: sken uložených partií a postupu lekcí, deduplikace podle `sha1(fen + played_uci)[:12]`, SRS plánování (`reps`, `due`, `last`, `lapses`, `INTERVALS_DAYS` 1/3/7/21 dní), `next`/`stats`, `puzzle_from_ply`, deck v `~/.chess_coach_games/puzzles.json` |
| `chesscoach/static/tts/` | předrenderované české klipy kouče + `manifest.json` v2 (jeden plochý seznam `{intent, file, text}`, hlas, rozpočet) |
| `chesscoach/static/avatars/` | tři portréty kouče a jejich náhledy (provenance v `docs/avatars/LICENSE.md`) |
| `review.py` | klasifikace, accuracy, analýza celé partie, PGN, profil hráče |
| `importer.py` | parsování deníků a uložených partií, ukotvení v průběhu hry, reuse uložených evaluací |
| `chesscoach/coach.py` | terminálový klient |
| `i18n.py` | české a anglické texty UI |
| `chesscoach/storage.py` | atomické JSON úložiště partií, webových her a `LessonProgress` (`lessons.json`, SRS `mark_task`/`due_tasks`); definuje `INTERVALS_DAYS` |
| `chesscoach/static/` | `index.html`, `style.css`, `app.js`, `motion.js`, vendornuté assety |

API: `GET /api/health|themes|avatars|settings|state|review|pgn|games|lessons|lessons/<id>|puzzles|puzzles/next|progress`,
`POST /api/new|move|takeback|resign|review|import|settings|lesson|lesson/hint|delete|puzzles/attempt|puzzles/scan|puzzles/practice`,
`DELETE /api/puzzles/<id>`.
Chyby jsou JSON se statusem 400/404/409. `state` vrací FEN, tahy, legální cíle
(jen když je na tahu člověk), hodiny, výsledek, eval a poznámku trenéra.
`settings` nese `elo`, `elo_presets`, `elo_effective`, `adaptive`, `voice`,
`voice_volume`, `speech_mode`, `avatar`, `avatar_ids`, `bubble` a `puzzle_hint`;
`lessons` vrací kurz i s postupem, `puzzles` deck se `stats` (včetně `learning`
a `by_verdict`), `puzzles/next` nejbližší splatnou kartu nebo `{"puzzle": null}`,
`puzzles/attempt` vrací přenaplánovanou kartu, `puzzles/practice` bere `{gid, ply}`
a vrací spuštěnou kartu (`puzzle_id`) a `progress` vrací
`{lessons: {total, completed, due}, puzzles: <stats>}`.

## Ověření

| Kontrola | Výsledek |
|---|---|
| `python3 -m pytest -q` | **191 prošlo** |
| `node --check chesscoach/static/app.js`, `motion.js`, `sw.js` | všechny tři čisté |
| `ruff check chesscoach tests tools` | bez nálezů |
| `mypy chesscoach` | bez chyb |
| `python3 tests/e2e_api.py` | projde end to end proti skutečnému Stockfishi |

E2E běh projde health, témata (9 desek, 8 sad figur, zvuky `beat`/`default`),
novou partii za bílé, odečet hodin (59,997 → 58,793), tah hráče a odpověď bota,
takeback, ilegální tah s 400, partii za černé s úvodním tahem bota, vlastní FEN,
proměnu na poslední řadě s braním a šachem, review (přesnost 87,6 %, průměrná
ztráta 32,0 cp), PGN a rezignaci.

## Omezení

- **Webové partie se ukládají jen jako snapshot.** Server drží nejvýš 40 partií
  v paměti a každou ukládá do `~/.chess_coach_games/web/<gid>.json`; reload nebo
  restart serveru partii obnoví.
- **Jeden proces Stockfishe za zámkem.** Review a tah bota se serializují;
  dlouhý review zdrží další odpověď bota.
- **Adaptivní ELO se učí jen z dohraných partií, ne z importovaných dat.**
  Spaced repetition plánuje jen puzzle a úlohy lekcí; samostatné drilly nad
  rámec lekcí nejsou.
- **Vizuál je ověřený jen syntakticky a přes API.** V prostředí buildu neběžel
  prohlížeč, takže rozměry na malých displejích a přesné barvy nejsou
  zkontrolované.
- **Cesty importu jsou omezené.** Číst se smí jen pod `~/.chess_bot_journals`
  a `~/.chess_coach_games`; cokoli jiného server odmítne s 400.

## Licence

Kód je **GPL-3.0-or-later** (`LICENSE`). `python-chess` a Stockfish jsou
GPL-3.0-or-later, takže distribuovaný bundle, který je obsahuje, spadá pod
GPLv3. Vendornutý chess.com artwork a zvuky nemají licenci k redistribuci
a jsou určené jen pro osobní lokální použití.

Avatary kouče mají licenci vlastní a redistribuovat je lze: `viktor` je odvozený
z fotek, které poskytl vlastník repozitáře a drží k nim práva (zde pod
GPL-3.0-or-later), `scholar` a `coach` pocházejí z Openclipartu pod CC0 1.0.
Detaily a odkazy na zdroje jsou v [`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).
