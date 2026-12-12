# chess-coach-ui

[English](README.md) · [Čeština](README.cs.md) · **Deutsch** · [Español](README.es.md)

> Die kanonische Dokumentation für 1.1.0 ist [README.md](README.md); diese Übersetzung beschreibt Installation und Bedienung.

Lokales Schachbrett, Trainer und Partienachbesprechung im Stil von chess.com,
angetrieben von Stockfish. Alles läuft auf `127.0.0.1`: kein Konto, keine Cloud,
keine Netzwerkanfrage zur Laufzeit. Bretter, Figuren und Klänge liegen unter
`chesscoach/static/vendor/` (chess.com-Artwork, nur für persönliche lokale Nutzung). Derselbe
Code importiert auch Partien des Python-Bots und bespricht sie anhand der
gespeicherten Bewertungen des Bots, ohne sie durch eine Engine zu schicken.

## Funktionen

| Funktion | Was sie tut |
|---|---|
| Lektionen | 24 interaktive Lektionen von null (Brett, jede Figur, Schach, Matt in einem Zug, Rochade, en passant, Umwandlung, Patt, Gabeln, Fesselungen, Abzugsschach, Eröffnungsgrundlagen, Bauernendspiel, typische Fehler) plus eine Prüfung mit fünf Aufgaben; jede mit Brettaufgabe, Hinweis, Erklärung und Fortschritt in `~/.chess_coach_games/lessons.json` |
| Trainerstimme | 34 vorgerenderte tschechische Clips (`cs-CZ-AntoninNeural`) für 17 Absichten, gesprochen nach einem Zug in der Practice-Partie und bei offener Lektion; Schalter und Lautstärke in den Einstellungen, zur Laufzeit wird nichts synthetisiert oder geladen |
| ELO-Presets | 800 / 1000 / 1200 / 1500 / 1800 / 2100 oder aus; `UCI_Elo` ab 1320, darunter Skill Level 0–4; der adaptive Modus verschiebt die Wertung nach jeder Partie (Sieg +60, Remis +30, Niederlage −40, Bereich 800–2100) |
| Brett und Bedienung | Drag & Drop und Klick–Klick, Schlagen per Klick auf die gegnerische Figur, Auswahlwechsel, Umwandlungswahl D/T/L/S, Zurückschnappen mit Rütteln bei illegalem Ablegen, zweiter Klick hebt die Auswahl auf, Drag-Ghost und Ursprungsring, Touch-Drag mit 120 ms Long-Press, `Esc` bricht Auswahl und Premove ab; illegales UCI wird nie gesendet |
| Tastatur und Barrierefreiheit | Pfeiltasten bewegen den Brettcursor, `Enter`/`Space` wählen und bestätigen, sodass eine ganze Partie ohne Maus spielbar ist; `role="grid"` mit `aria-label` je Feld, `aria-live`-Ansagen, Fokusringe, Skip-Link und respektiertes `prefers-reduced-motion` |
| Brettzustand | Punkte für legale Züge, Ringe für Schlagzüge, letzter Zug beider Seiten gelb, roter König bei Schach, 200-ms-Zuganimation, kein vollständiges Neuzeichnen während der Partie |
| Themes | 9 Bretter, 8 Figurensätze, 2 Klangthemen (`default`, `beat`), Klänge für Zug, Schlagen, Rochade, Schach, Umwandlung, Start/Ende, zehn Sekunden und illegalen Zug |
| Modi | **Hrát** (freies Spiel), **Trénink** (Lektionen), **Practice** (Botpartie mit Stimme); die Trainer-Chips bleiben `training`/`sharp`/`analysis`, dazu `import` nur zum Lesen |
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
.venv/bin/python -m pytest -q           # 191 Tests, Fake-Engine
node --check chesscoach/static/app.js
node --check chesscoach/static/motion.js
node --check chesscoach/static/sw.js
.venv/bin/python tests/e2e_api.py       # kompletter API-Durchlauf, braucht Stockfish (~15 s)
.venv/bin/ruff check chesscoach tests tools
.venv/bin/mypy chesscoach
```

`pre-commit install` (nach `pip install -e ".[dev]"`) führt vor jedem Commit
ruff, ruff-format und `node --check` für die drei Browser-Skripte aus.

Trainerstimme: die Clips in `chesscoach/static/tts/cs/` sind Build-Artefakte im
Repo, die App liest nur `tts/manifest.json` und spielt die dort gelisteten
Dateien. Neu erzeugen auf dem Build-Rechner (braucht `edge-tts`, `ffmpeg`,
`ffprobe`):

```bash
python3 -m pip install edge-tts
python3 tools/gen_tts.py             # fehlende Clips ergänzen
python3 tools/gen_tts.py --force     # alles neu rendern
python3 tools/gen_tts.py --dry-run   # Plan ausgeben, nichts schreiben
```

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

## Architektur

| Datei | Rolle |
|---|---|
| `chesscoach/server.py` | HTTP-Server nur mit stdlib, JSON-API, statische Dateien, Spiel-Lebenszyklus, Import-Allowlist |
| `chesscoach/game.py` | eine Partie: Brett, Uhr, Bot, Takeback, Review-Worker, Ansicht einer importierten Partie |
| `rules.py` | Legalität, UCI-Normalisierung, Zugflags, Material, Erkennung von Opfern |
| `clock.py` | Serveruhr mit injizierbarer Zeit für Tests |
| `engine.py` | Stockfish-Adapter (`analyse`, `play`, Stufen 4–16, ELO-Presets über `UCI_Elo`/Skill Level) |
| `lessons.py` | reines Datenmodul mit 24 Lektionen: FEN, akzeptierte UCI-Züge, erzwungene Antwort, Hinweis-/Erklärungsschlüssel, Konzept-Tags |
| `chesscoach/static/tts/` | vorgerenderte tschechische Trainer-Clips + `manifest.json` (Absicht → Dateien, Stimme, Budget) |
| `review.py` | Klassifikation, Genauigkeit, Analyse der ganzen Partie, PGN, Spielerprofil |
| `importer.py` | Parsen von Journalen und gespeicherten Partien, Verankerung mitten in der Partie, Wiederverwendung gespeicherter Bewertungen |
| `chesscoach/coach.py` | Terminal-Client |
| `i18n.py` | tschechische und englische UI-Texte |
| `chesscoach/storage.py` | JSON-Spielspeicher (Nahtstelle für ein späteres SQLite) |
| `chesscoach/static/` | `index.html`, `style.css`, `app.js`, `motion.js`, eingebundene Assets |

API: `GET /api/health|themes|settings|state|review|pgn|games|lessons|lessons/<id>`,
`POST /api/new|move|takeback|resign|review|import|settings|lesson|lesson/hint|delete`.
Fehler sind JSON mit Status 400/404/409. `state` liefert FEN, Züge, legale Ziele
(nur wenn der Mensch am Zug ist), Uhren, Ergebnis, Bewertung und den
Trainerhinweis. `settings` enthält `elo`, `elo_presets`, `elo_effective`,
`adaptive`, `voice` und `voice_volume`; `lessons` liefert den Kurs samt
Fortschritt.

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
