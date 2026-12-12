# Avatar provenance and licences

The three coach avatars in `chesscoach/static/avatars/` are built by
`tools/make_avatar.py` (dev-only, needs Pillow). Each one ships as a 256×256 PNG plus a
96×96 thumbnail:

| id | file | thumb | source | author | licence |
|---|---|---|---|---|---|
| `viktor` | `viktor.png` | `viktor-96.png` | own photos provided by the repository owner | repository owner | owned by the repository owner, published here under the project licence (GPL-3.0-or-later) |
| `scholar` | `scholar.png` | `scholar-96.png` | [Owl Instructor](https://openclipart.org/detail/302477/owl-instructor) | oksmith | CC0 1.0 Public Domain Dedication |
| `coach` | `coach.png` | `coach-96.png` | [Chess Piece Symbol – White Knight – Caballo Blanco](https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco) | DG-RA | CC0 1.0 Public Domain Dedication |

## `viktor` — the default coach

Source photos provided by the repository owner, who holds the rights; the portrait is
derived with their consent. The raw screenshots stay outside the repository and are never
committed — only the derived, downscaled portrait is. Reference photos the owner supplied
for 1.2.0:

- `/home/enigma/Obrázky/Screenshot_2026-10-20_10_01_34.png`
- `/home/enigma/Obrázky/Screenshot_2026-11-04_09_24_17.png`
- `/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_05.png`
- `/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png`

Derivation (`python3 tools/make_avatar.py --only viktor`): the face was located in
`Screenshot_2026-11-04_09_57_08.png` (1920×1080), cropped to the square
`(430, 70, 1290, 930)`, downscaled to 256×256 with Lanczos, then given a mild contrast
lift (+5 %), a small saturation lift (+3 %) and an unsharp mask, and saved as an optimised
RGB PNG. `viktor-96.png` is a Lanczos downscale of that 256×256 file. The pair is
103 756 bytes, under the 120 kB budget.

## `scholar`

- Title: **Owl Instructor**
- Author: **oksmith** (Openclipart)
- Source page: <https://openclipart.org/detail/302477/owl-instructor>
- Image used: <https://openclipart.org/image/800px/302477> (800×706 PNG-RGBA,
  sha256 `068811880d8bb896550d2f908ee18e7862567959fefd9a98fa356ac62ad7365d`)
- Licence: **CC0 1.0 Public Domain Dedication** —
  <https://creativecommons.org/publicdomain/zero/1.0/> (declared in the page's
  JSON-LD `"license"` field)
- Conversion: centre square `(47, 0, 753, 706)` of the source, downscaled to 256×256 with
  the alpha channel preserved; the 96×96 thumbnail is a Lanczos downscale of that.

## `coach`

- Title: **Chess Piece Symbol – White Knight – Caballo Blanco**
- Author: **DG-RA** (Openclipart); the collection is described as "Educational resources
  for teachers of chess"
- Source page: <https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco>
- Image used: <https://openclipart.org/image/800px/275254> (800×800 PNG, 8-bit
  grey+alpha, sha256 `ef77520402e6758f7ea2ac49a3a6101744169098a35970bf0f41bca5253230bd`)
- Licence: **CC0 1.0 Public Domain Dedication** —
  <https://creativecommons.org/publicdomain/zero/1.0/> (declared in the page's
  JSON-LD `"license"` field)
- Conversion: the source is already square, so it is only downscaled to 256×256 (alpha
  preserved) and to 96×96.

CC0 files carry no attribution requirement; the credits above are recorded anyway so the
provenance is auditable. None of these images is a trademark or a likeness of a real
person, and none is covered by the `chesscoach/static/vendor/` restriction in
`NOTICE-assets.md`.

## Rebuilding

```bash
python3 -m pip install --user pillow      # dev-only, not a runtime dependency
python3 tools/make_avatar.py              # writes what is missing or stale, prints every file
python3 tools/make_avatar.py --check      # exit 1 if an output is stale
python3 tools/make_avatar.py --offline    # reuse the cached Openclipart downloads
```

Clipart sources are cached in `~/.cache/chess-coach-ui/avatars/` and checked against the
pinned sha256, so a rebuild is reproducible offline. The script compares bytes before
writing, so a second run prints `unchanged` and leaves the files untouched.
