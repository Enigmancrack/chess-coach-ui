# Third-party assets and licences

## Code

The original code in this repository is licensed under the GNU General Public
License v3.0 or later; see `LICENSE`. The project depends on `python-chess` and
Stockfish, both GPL-3.0-or-later.

## Vendored artwork and sounds

`static/vendor/` contains board and piece artwork and sounds in the style of
chess.com. **They are not covered by the GPL and are not licensed for
redistribution.** They are present for personal local use only. If you fork or
redistribute this repository, remove `static/vendor/` first and supply your own
assets under a licence you can comply with.

The application does not require those exact files to run; it requires a board
theme, piece set and sound theme in the expected layout.

## App icon

`static/icons/icon-192.png`, `static/icons/icon-512.png`, `docs/knightmare-icon.png`
and the Android launcher mipmaps/adaptive foreground are derived from
**“Chess piece - Black knight.JPG”** by **MichaelMaggs**, Wikimedia Commons,
licensed **CC BY-SA 2.5** (https://creativecommons.org/licenses/by-sa/2.5/).
The knight was cut out and combined with generated artwork (obsidian metallic
duotone, neon crimson rim light with a small cyan accent, dark crimson-glow
background and subtle embers). The icon files are distributed under the same
**CC BY-SA 2.5** licence with attribution.
