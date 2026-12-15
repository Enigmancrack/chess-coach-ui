# chess-coach-ui

[English](README.md) · [Čeština](README.cs.md) · **Deutsch** · [Español](README.es.md)

> Die kanonische Dokumentation für 1.4.1 ist [README.md](README.md); diese Übersetzung beschreibt Installation und Bedienung.
>
> Seit 1.2.2 cached der Service Worker die TTS-Clips (`tts/`, nie `/api/*`) für den Offline-PWA-Betrieb; die englische UI unterdrückt das tschechische Sprachpaket (Stimme und Sprechblase), bis ein englischer Clip-Pack erscheint.

Lokales Schachbrett, Trainer und Partienachbesprechung im Stil von chess.com,
angetrieben von Stockfish. Alles läuft auf `127.0.0.1`: kein Konto, keine Cloud,
keine Netzwerkanfrage zur Laufzeit. Bretter, Figuren und Klänge liegen unter
`chesscoach/static/vendor/` (chess.com-Artwork, nur für persönliche lokale Nutzung). Derselbe
Code importiert auch Partien des Python-Bots und bespricht sie anhand der
gespeicherten Bewertungen des Bots, ohne sie durch eine Engine zu schicken.

## Funktionen

| Funktion | Was sie tut |
|---|---|
| Lektionen | 24 interaktive Lektionen von null (Brett, jede Figur, Schach, Matt in einem Zug, Rochade, en passant, Umwandlung, Patt, Gabeln, Fesselungen, Abzugsschach, Eröffnungsgrundlagen, Bauernendspiel, typische Fehler) plus eine Prüfung mit fünf Aufgaben; jede mit Brettaufgabe, Hinweis, Erklärung und Fortschritt in `~/.chess_coach_games/lessons.json` — und jede läuft als Assistent Schritt für Schritt: Stepper `1 / N` mit Punkten, „Proč?“ mit Theorie, gesprochener Hinweis, gesprochene Erklärung nach dem richtigen Zug und „Další“ |
| Avatar und Sprechblase | Porträt des Trainers (`viktor` als Standard, dazu `scholar` und `coach`) und eine Sprechblase, die genau den Text des gerade gespielten Clips aus dem Manifest zeigt — sie sagt nie etwas anderes als die Stimme; lesbar auch bei stummgeschaltetem Ton, blendet 6 s nach dem Clip aus und bleibt bei Hover/Fokus stehen |
| Sprechfrequenz | `every_move` (Standard — ein Urteil zu jedem Spielerzug in Hrát, Trénink, Moje puzzle und Practice), `teaching` (nur Lektionen und Puzzles) oder `off`; ein sichtbarer Schalter „Hlas trenéra“, Lautstärke und mindestens 900 ms Abstand in `every_move` |
| Trainerstimme | 199 vorgerenderte tschechische Clips (`cs-CZ-AntoninNeural`) für 131 Absichten — neun Urteile, Spielereignisse, Ziel/Hinweis/Erklärung je Lektion, Puzzle-Feedback, 24 Tipps für Anfänger, Lob und Warnungen; zur Laufzeit wird nichts synthetisiert oder geladen |
| Puzzle-Deck | `chesscoach/puzzles.py` macht aus jedem Fehler und Patzer in gespeicherten Partien sowie aus jeder ungelösten oder falsch beantworteten Lektion eine Karte; Lösung ist der gespeicherte beste Engine-Zug oder eine begrenzte Neuanalyse, das Deck liegt in `~/.chess_coach_games/puzzles.json` (Dedupe per id, 500 neueste) und der Bereich **Moje puzzle** spielt es auf dem normalen Brett |
| ELO-Presets | 800 / 1000 / 1200 / 1500 / 1800 / 2100 oder aus; `UCI_Elo` ab 1320, darunter Skill Level 0–4; der adaptive Modus verschiebt die Wertung nach jeder Partie (Sieg +60, Remis +30, Niederlage −40, Bereich 800–2100) |
| Brett und Bedienung | Drag & Drop und Klick–Klick, Schlagen per Klick auf die gegnerische Figur, Auswahlwechsel, Umwandlungswahl D/T/L/S, Zurückschnappen mit Rütteln bei illegalem Ablegen, zweiter Klick hebt die Auswahl auf, Drag-Ghost und Ursprungsring, Touch-Drag mit 120 ms Long-Press, `Esc` bricht Auswahl und Premove ab; illegales UCI wird nie gesendet |
| Tastatur und Barrierefreiheit | Pfeiltasten bewegen den Brettcursor, `Enter`/`Space` wählen und bestätigen, sodass eine ganze Partie ohne Maus spielbar ist; `role="grid"` mit `aria-label` je Feld, `aria-live`-Ansagen, Fokusringe, Skip-Link und respektiertes `prefers-reduced-motion` |
| Brettzustand | Punkte für legale Züge, Ringe für Schlagzüge, letzter Zug beider Seiten gelb, roter König bei Schach, 200-ms-Zuganimation, kein vollständiges Neuzeichnen während der Partie |
| Themes | 9 Bretter, 8 Figurensätze, 2 Klangthemen (`default`, `beat`), Klänge für Zug, Schlagen, Rochade, Schach, Umwandlung, Start/Ende, zehn Sekunden und illegalen Zug |
| Modi | **Hrát** (freies Spiel), **Trénink** (Lektionen), **Moje puzzle** (Deck aus eigenen Partien und ungelösten Lektionen), **Practice** (Botpartie mit Stimme); die Trainer-Chips bleiben `training`/`sharp`/`analysis`, dazu `import` nur zum Lesen |
| Uhr | serverseitig autoritativ für beide Seiten: die Zeit der Seite am Zug läuft ab (auch die von Stockfish, solange es rechnet), Inkrement nach dem Zug, Flaggenfall und Ergebnis |
| Live-Trainer | sofortiges Abzeichen (brilliant / great / best / good / book / inaccuracy / mistake / blunder / miss) und ein Satz dazu, was besser war und um wie viele Centipawns |
| Nachbesprechung | Genauigkeit, Kategoriezahlen, durchschnittlicher Verlust, schlechteste Momente mit der besten Alternative, Eval-Grafik auf Canvas, Pfeile für besten/gespielten Zug, Tastatursteuerung, PGN-Export |
| Import von Botpartien | liest `~/.chess_bot_journals/*.jsonl` und `~/.chess_coach_games/*.json`; nutzt gespeicherte Bewertungen statt Stockfish erneut zu starten; Journale, die mitten in der Partie beginnen, werden am gespeicherten FEN verankert |
| Terminal-Trainer | `chess-coach-cli play|review|import|games` für eine Partie, eine gespeicherte Analyse, einen Journal-Import oder eine Liste |

## Schnellstart

```bash
cd ~/projekty/chess-coach-ui

# Systeme mit PEP 668 (Kali, Debian) verweigern eine systemweite pip-Installation; venv nutzen.
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Server starten (blockiert; Ctrl+C beendet). `./run.sh` macht dasselbe
# mit dem systemweiten python3.
.venv/bin/python -m chesscoach.server --port 8770
curl -s http://127.0.0.1:8770/api/health
# {"ok": true, "stockfish": "...", "engine_present": true}
```

Dann `http://127.0.0.1:8770` öffnen. Anderer Host, Port oder Stockfish:

```bash
.venv/bin/python -m chesscoach.server --host 127.0.0.1 --port 9000
COACH_STOCKFISH=/pfad/zu/stockfish .venv/bin/python -m chesscoach.server
```

Prüfungen:

```bash
.venv/bin/python -m pytest -q           # 340 Tests, Fake-Engine
node --check chesscoach/static/app.js
node --check chesscoach/static/motion.js
node --check chesscoach/static/sw.js
.venv/bin/python tests/e2e_api.py       # kompletter API-Durchlauf, braucht Stockfish (~15 s)
.venv/bin/ruff check chesscoach tests tools
.venv/bin/mypy chesscoach
```

`pre-commit install` (nach `pip install -e ".[dev]"`) führt vor jedem Commit
ruff, ruff-format und `node --check` für die drei Browser-Skripte aus.

Trainerstimme: die 199 Clips in `chesscoach/static/tts/cs/` (zusammen
1.345.040 B, größter 15.128 B) sind Build-Artefakte im Repo, die App liest nur
`tts/manifest.json` und spielt die dort gelisteten Dateien. Das Manifest ist v2 —
eine flache Liste, in der jeder Clip seinen eigenen `text` trägt, und genau
dieser Text steht in der Sprechblase. Neu erzeugen auf dem Build-Rechner
(braucht `edge-tts`, `ffmpeg`, `ffprobe`):

```bash
python3 -m pip install edge-tts
python3 tools/gen_tts.py                  # fehlende Clips ergänzen
python3 tools/gen_tts.py --force          # alles neu rendern
python3 tools/gen_tts.py --only move.     # eine Intent-Familie
python3 tools/gen_tts.py --dry-run        # Plan ausgeben, nichts schreiben
```

Der Generator hält das Budget ein (150–320 Clips, ≤ 40 kB pro Clip, ≤ 2,5 MB
gesamt, mono 22,05 kHz MP3), zieht die Lektionstexte aus `lessons.py` und
`i18n.py` statt aus abgeschriebenen Strings und schreibt `manifest.json`
atomar.

## Avatare des Trainers

In `chesscoach/static/avatars/` liegen drei Porträts, jedes als 256×256-PNG und
als 96×96-Vorschau. `GET /api/avatars` liefert `id`, `file`, `thumb`, `label`
und `license`; die UI baut nie selbst einen Pfad und die Einstellungen speichern
nur die id.

| id | Beschriftung (cs / en) | Quelle | Lizenz |
|---|---|---|---|
| `viktor` | Viktor / Viktor | aus eigenen Fotos des Repository-Eigentümers abgeleitet | gehört dem Repository-Eigentümer, hier unter GPL-3.0-or-later veröffentlicht |
| `scholar` | Učitel / Scholar | [Owl Instructor](https://openclipart.org/detail/302477/owl-instructor) von oksmith | CC0 1.0, Public Domain |
| `coach` | Trenér / Coach | [White Knight](https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco) von DG-RA | CC0 1.0, Public Domain |

Standard ist `viktor`; die Quellfotos werden **nicht** committet und eine
unbekannte id wird mit `avatar_invalid` abgelehnt; die UI fällt auf `viktor`
zurück, wenn sie eine id nicht rendern kann. Vollständige Provenienz, die
festgeschriebenen Hashes der Quellen und der Rebuild-Befehl
(`python3 tools/make_avatar.py`) stehen in
[`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).

Terminal-Trainer:

```bash
.venv/bin/chess-coach-cli games
.venv/bin/chess-coach-cli review
.venv/bin/chess-coach-cli import ~/.chess_bot_journals/<partie>.done.jsonl
.venv/bin/chess-coach-cli play --level 8 --player viktor
```

Der Server startet nicht, wenn der Stockfish-Pfad fehlt. Statische Dateien
kommen aus `chesscoach/static/`, die API liegt unter `/api/*`, und es gibt keine
Authentifizierung, weil alles nur über Loopback läuft.

## Konfiguration

| Variable | Bedeutung | Standard |
|---|---|---|
| `COACH_STOCKFISH` | Pfad zur Stockfish-Binärdatei | erstes `stockfish` im `PATH`, sonst ein bekannter Installationspfad, sonst der Build des Autors |
| `COACH_DEPTH` | Analysetiefe während der Partie | `10` |
| `COACH_REVIEW_DEPTH` | Analysetiefe für die Nachbesprechung | `12` |
| `COACH_DATA_DIR` | Ablage der Partie-JSONs | `~/.chess_coach_games` |
| `COACH_JOURNAL_DIR` | Journalverzeichnis des Bots | `~/.chess_bot_journals` |
| `COACH_MODEL_FILE` | Gegnermodell, nur lesen | `~/.chess_opponent_model.json` |
| `COACH_LANG` | UI-Sprache (`cs`, `en`) | `cs` |
| `COACH_HTTP_LOG` | `1` aktiviert das HTTP-Log | aus |

## Einstellungen

Der Zustand des Trainers liegt in `/api/settings`, wird in der
Einstellungskarte geändert und nach einem Reload wiederhergestellt — keine
dieser Optionen braucht eine Umgebungsvariable.

| Schlüssel | Typ | Standard | Bedeutung |
|---|---|---|---|
| `voice` | bool | `true` | Hauptschalter für die Trainerstimme |
| `voice_volume` | float 0–1 | `0.8` | Lautstärke |
| `speech_mode` | `every_move` / `teaching` / `off` | `every_move` | wann gesprochen wird: jeder Zug überall, nur Lektionen und Puzzles, oder gar nicht |
| `avatar` | Avatar-id (`viktor`, `scholar`, `coach`) | `viktor` | wer neben der Sprechblase steht; eine unbekannte id wird mit `avatar_invalid` abgelehnt |
| `bubble` | bool | `true` | Sprechblase anzeigen (der Textkanal funktioniert auch ohne Ton) |
| `puzzle_hint` | bool | `true` | Hinweis-Knopf im Puzzle-Deck anbieten |

Wie viel der Trainer sagt, steuert ein einziger sichtbarer Schalter:
**Hlas trenéra** wechselt zwischen `off` und dem letzten nicht abgeschalteten
Modus, sodass die Stimme stumm werden kann, ohne die gewählte Frequenz zu
verlieren.

## Architektur

| Datei | Rolle |
|---|---|
| `chesscoach/server.py` | HTTP-Server nur mit stdlib, JSON-API, statische Dateien, Spiel-Lebenszyklus, Import-Allowlist |
| `chesscoach/game.py` | eine Partie: Brett, Uhr, Bot, Takeback, Review-Worker, Ansicht einer importierten Partie |
| `rules.py` | Legalität, UCI-Normalisierung, Zugflags, Material, Erkennung von Opfern |
| `clock.py` | Serveruhr mit injizierbarer Zeit für Tests |
| `engine.py` | Stockfish-Adapter (`analyse`, `play`, Stufen 4–16, ELO-Presets über `UCI_Elo`/Skill Level) |
| `lessons.py` | reines Datenmodul mit 24 Lektionen: FEN, akzeptierte UCI-Züge, erzwungene Antwort, Hinweis-/Erklärungsschlüssel, Konzept-Tags |
| `puzzles.py` | `Puzzle` und `PuzzleDeck`: Scan gespeicherter Partien und des Lektionsfortschritts, Dedupe per `sha1(fen + played_uci)[:12]`, Deck in `~/.chess_coach_games/puzzles.json` |
| `chesscoach/static/tts/` | vorgerenderte tschechische Trainer-Clips + `manifest.json` v2 (eine flache Liste `{intent, file, text}`, Stimme, Budget) |
| `chesscoach/static/avatars/` | die drei Trainer-Porträts und ihre Vorschauen (Provenienz in `docs/avatars/LICENSE.md`) |
| `review.py` | Klassifikation, Genauigkeit, Analyse der ganzen Partie, PGN, Spielerprofil |
| `importer.py` | Parsen von Journalen und gespeicherten Partien, Verankerung mitten in der Partie, Wiederverwendung gespeicherter Bewertungen |
| `chesscoach/coach.py` | Terminal-Client |
| `i18n.py` | tschechische und englische UI-Texte |
| `chesscoach/storage.py` | JSON-Spielspeicher (Nahtstelle für ein späteres SQLite) |
| `chesscoach/static/` | `index.html`, `style.css`, `app.js`, `motion.js`, eingebundene Assets |

API: `GET /api/health|themes|avatars|settings|state|review|pgn|games|lessons|lessons/<id>|puzzles|puzzles/next`,
`POST /api/new|move|takeback|resign|review|import|settings|lesson|lesson/hint|delete|puzzles/attempt|puzzles/scan`,
`DELETE /api/puzzles/<id>`.
Fehler sind JSON mit Status 400/404/409. `state` liefert FEN, Züge, legale Ziele
(nur wenn der Mensch am Zug ist), Uhren, Ergebnis, Bewertung und den
Trainerhinweis. `settings` enthält `elo`, `elo_presets`, `elo_effective`,
`adaptive`, `voice`, `voice_volume`, `speech_mode`, `avatar`, `avatar_ids`,
`bubble` und `puzzle_hint`; `lessons` liefert den Kurs samt Fortschritt,
`puzzles` das Deck mit `stats` und `puzzles/next` die älteste ungelöste Karte.

## Verifikation

| Prüfung | Ergebnis |
|---|---|
| `python3 -m pytest -q` | **191 bestanden** |
| `node --check chesscoach/static/app.js`, `motion.js`, `sw.js` | alle drei sauber |
| `ruff check chesscoach tests tools` | ohne Befund |
| `mypy chesscoach` | ohne Fehler |
| `python3 tests/e2e_api.py` | läuft Ende zu Ende gegen echtes Stockfish |

Der E2E-Lauf prüft Health, Themes (9 Bretter, 8 Figurensätze, Klänge
`beat`/`default`), eine neue Partie mit Weiß, den Uhrenabbau (59,997 → 58,793),
einen Spielerzug und die Bot-Antwort, Takeback, einen illegalen Zug mit 400,
eine Partie mit Schwarz samt Bot-Eröffnungszug, ein eigenes FEN, Umwandlung auf
der Grundreihe mit Schlagen und Schach, die Nachbesprechung (Genauigkeit
87,6 %, durchschnittlicher Verlust 32,0 cp), PGN und Aufgabe.

## Grenzen

- **Webpartien werden als Snapshot gespeichert.** Der Server hält höchstens 40
  Partien im Speicher und schreibt jede nach `~/.chess_coach_games/web/<gid>.json`;
  Reload oder Serverneustart stellt sie wieder her.
- **Ein Stockfish-Prozess hinter einem Lock.** Nachbesprechung und Bot-Zug
  serialisieren; eine lange Analyse verzögert die nächste Bot-Antwort.
- **Adaptives ELO lernt nur aus beendeten Partien, nicht aus importierten
  Daten.** Spaced Repetition und Drills über die Lektionen hinaus fehlen.
- **Die Optik ist nur syntaktisch und über die API geprüft.** In der
  Build-Umgebung lief kein Browser, daher sind Layout auf kleinen Displays und
  genaue Farben ungeprüft.
- **Importpfade sind beschränkt.** Gelesen wird nur unter
  `~/.chess_bot_journals` und `~/.chess_coach_games`; alles andere lehnt der
  Server mit 400 ab.

## Lizenz

Der Code steht unter **GPL-3.0-or-later** (`LICENSE`). `python-chess` und Stockfish sind
GPL-3.0-or-later; ein verteiltes Bündel, das beide enthält, fällt unter GPLv3.
Das eingebundene chess.com-Artwork und die Klänge sind nicht zur Weitergabe
lizenziert und nur für die persönliche lokale Nutzung gedacht.

Die Trainer-Avatare haben eigene Lizenzen und dürfen weitergegeben werden:
`viktor` ist aus Fotos abgeleitet, die der Repository-Eigentümer bereitgestellt
hat und an denen er die Rechte hält (hier unter GPL-3.0-or-later), `scholar` und
`coach` stammen von Openclipart unter CC0 1.0. Details und Quellen stehen in
[`docs/avatars/LICENSE.md`](docs/avatars/LICENSE.md).
