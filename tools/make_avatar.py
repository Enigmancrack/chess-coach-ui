#!/usr/bin/env python3
"""Build the coach avatars shipped in ``chesscoach/static/avatars/`` (dev-only).

The application never runs this script: it is a build-time helper so the committed
portraits can be reproduced from their sources.  It drives ImageMagick (``magick``),
which is present on the operator's box; the runtime keeps no image dependency.

``viktor`` (default coach)
    A cartoon derivation of the repository owner, made from his own screenshot
    ``/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png``.  Recipe approved by
    the owner for 1.2.0 ("comic", not a photo crop)::

        magick "$SRC" -crop 660x660+560+130 +repage -resize 256x256^ \\
               -gravity center -extent 256x256 face.png
        magick face.png -kuwahara 5 -dither None -colors 24 \\
               -modulate 104,120 -unsharp 0x1+0.7+0 a4.png
        magick face.png -colorspace gray -kuwahara 4 \\
               -morphology EdgeIn Octagon:1 -negate -threshold 55% ink.png
        magick a4.png ink.png -compose multiply -composite -strip viktor.png

    ``-dither None`` has to precede ``-colors`` or the fills dither.  The raw
    screenshots stay outside the repository; only the derived portrait is committed,
    with the owner's consent recorded in ``docs/avatars/LICENSE.md``.

``scholar`` / ``coach``
    Two CC0 clipart avatars from Openclipart (see ``docs/avatars/LICENSE.md``),
    cropped square and downscaled with Lanczos, alpha preserved.

Every avatar ships as a 256x256 PNG plus a 96x96 thumbnail.  Outputs are compared
byte-for-byte with what is on disk before writing, and ``-strip`` keeps the PNG
metadata-free, so a second run prints ``unchanged`` and touches nothing.

Usage::

    python3 tools/make_avatar.py                     # build viktor + the two clipart ids
    python3 tools/make_avatar.py --style comic       # try the harder posterised style
    python3 tools/make_avatar.py --check             # exit 1 when an output is stale
    python3 tools/make_avatar.py --preview /tmp/x    # write every style elsewhere, no repo write
    python3 tools/make_avatar.py --offline           # reuse cached Openclipart downloads
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "chesscoach" / "static" / "avatars"
CACHE_DIR = Path.home() / ".cache" / "chess-coach-ui" / "avatars"

USER_AGENT = "chess-coach-ui-avatar-builder/1.2 (+https://github.com/Enigmancrack/chess-coach-ui)"

#: Photos the owner supplied for 1.2.0.  Only the fourth is used; the list stays here so
#: the provenance of the crop is auditable.
PHOTOS = (
    Path("/home/enigma/Obrázky/Screenshot_2026-10-20_10_01_34.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_24_17.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_05.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png"),
)
VIKTOR_PHOTO = PHOTOS[3]
#: Face crop in source pixels; 660x660 around the head, tighter than the 860 box first tried.
VIKTOR_CROP = "660x660+560+130"
CANVAS = 256
THUMB = 96

#: ``fill`` paints the flat shapes, ``ink`` derives the line work, ``multiply`` composites it.
#: ``cartoon`` is the operator-approved default; ``soft`` is variant B; ``comic`` is the
#: hardest posterisation for comparison.
STYLES: dict[str, dict[str, Any]] = {
    "cartoon": {
        "fill": [
            "-kuwahara",
            "5",
            "-dither",
            "None",
            "-colors",
            "24",
            "-modulate",
            "104,120",
            "-unsharp",
            "0x1+0.7+0",
        ],
        "ink": [
            "-colorspace",
            "gray",
            "-kuwahara",
            "4",
            "-morphology",
            "EdgeIn",
            "Octagon:1",
            "-negate",
            "-threshold",
            "55%",
        ],
    },
    "comic": {
        "fill": [
            "-kuwahara",
            "5",
            "-dither",
            "None",
            "-colors",
            "16",
            "-modulate",
            "104,128",
            "-unsharp",
            "0x1+1.0+0",
        ],
        "ink": [
            "-colorspace",
            "gray",
            "-kuwahara",
            "4",
            "-morphology",
            "EdgeIn",
            "Octagon:1",
            "-negate",
            "-threshold",
            "62%",
        ],
    },
    "soft": {
        "fill": ["-paint", "4", "-dither", "None", "-colors", "20", "-blur", "0x0.6"],
        "ink": None,
    },
}
DEFAULT_STYLE = "cartoon"

CLIPART: dict[str, dict[str, Any]] = {
    "scholar": {
        "url": "https://openclipart.org/image/800px/302477",
        "sha256": "068811880d8bb896550d2f908ee18e7862567959fefd9a98fa356ac62ad7365d",
        "crop": "706x706+47+0",
        "author": "oksmith",
        "title": "Owl Instructor",
        "license": "CC0 1.0 Public Domain Dedication",
        "page": "https://openclipart.org/detail/302477/owl-instructor",
    },
    "coach": {
        "url": "https://openclipart.org/image/800px/275254",
        "sha256": "ef77520402e6758f7ea2ac49a3a6101744169098a35970bf0f41bca5253230bd",
        "crop": "800x800+0+0",
        "author": "DG-RA",
        "title": "Chess Piece Symbol - White Knight - Caballo Blanco",
        "license": "CC0 1.0 Public Domain Dedication",
        "page": "https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco",
    },
}


class BuildError(RuntimeError):
    """Raised when ImageMagick or a source file is not usable."""


def _magick() -> str:
    binary = shutil.which("magick") or shutil.which("convert")
    if binary is None:
        raise BuildError("ImageMagick not found: install 'magick' or 'convert'")
    return binary


def run_magick(args: list[str]) -> None:
    """Run one ImageMagick invocation, surfacing its stderr on failure."""
    binary = _magick()
    try:
        completed = subprocess.run(  # noqa: S603 - fixed binary, list args, dev-only tool
            [binary, *args], capture_output=True, text=True, timeout=120, check=False
        )
    except OSError as error:  # pragma: no cover - depends on the developer machine
        raise BuildError(f"cannot run {binary}: {error}") from error
    if completed.returncode != 0:
        raise BuildError(f"{binary} {' '.join(args[:6])} ... failed: {completed.stderr.strip()}")


def png_bytes(magick_args: list[str]) -> bytes:
    """Render into a temp directory and return the PNG payload."""
    with tempfile.TemporaryDirectory(prefix="avatar-") as tmp:
        target = Path(tmp) / "out.png"
        run_magick([*magick_args, "-strip", str(target)])
        return target.read_bytes()


def face_png() -> bytes:
    """Crop the owner's photo to the approved square and return it as PNG bytes."""
    if not VIKTOR_PHOTO.is_file():
        raise BuildError(f"source photo missing: {VIKTOR_PHOTO}")
    return png_bytes(
        [
            str(VIKTOR_PHOTO),
            "-crop",
            VIKTOR_CROP,
            "+repage",
            "-resize",
            f"{CANVAS}x{CANVAS}^",
            "-gravity",
            "center",
            "-extent",
            f"{CANVAS}x{CANVAS}",
        ]
    )


def style_png(style: str) -> bytes:
    """Apply one style recipe to the face crop and return the 256x256 PNG payload."""
    recipe = STYLES[style]
    with tempfile.TemporaryDirectory(prefix="avatar-") as tmp:
        tmp_path = Path(tmp)
        face = tmp_path / "face.png"
        face.write_bytes(face_png())
        fill = tmp_path / "fill.png"
        run_magick([str(face), *recipe["fill"], str(fill)])
        ink_args = recipe["ink"]
        if not ink_args:
            run_magick([str(fill), "-strip", str(tmp_path / "plain.png")])
            return (tmp_path / "plain.png").read_bytes()
        ink = tmp_path / "ink.png"
        run_magick([str(face), *ink_args, str(ink)])
        composed = tmp_path / "composed.png"
        run_magick(
            [
                str(fill),
                str(ink),
                "-compose",
                "multiply",
                "-composite",
                "-resize",
                f"{CANVAS}x{CANVAS}",
                "-strip",
                str(composed),
            ]
        )
        return composed.read_bytes()


def thumbnail_png(payload: bytes, size: int = THUMB) -> bytes:
    with tempfile.TemporaryDirectory(prefix="avatar-") as tmp:
        source = Path(tmp) / "source.png"
        source.write_bytes(payload)
        target = Path(tmp) / "thumb.png"
        run_magick(
            [str(source), "-filter", "Lanczos", "-resize", f"{size}x{size}", "-strip", str(target)]
        )
        return target.read_bytes()


def clipart_png(avatar_id: str, *, offline: bool) -> bytes:
    """Crop a CC0 clipart file to a square and downscale it, keeping the alpha."""
    meta = CLIPART[avatar_id]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = CACHE_DIR / f"{avatar_id}-source.png"
    if not cached.exists():
        if offline:
            raise BuildError(f"{cached} is missing and --offline was given")
        request = urllib.request.Request(meta["url"], headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - https, dev tool
            payload = response.read()
        actual = hashlib.sha256(payload).hexdigest()
        if actual != meta["sha256"]:
            raise BuildError(
                f"{meta['url']} served sha256 {actual}, expected {meta['sha256']}; "
                "refusing to derive from an unexpected file"
            )
        cached.write_bytes(payload)
        print(f"fetched {meta['url']} -> {cached} ({len(payload)} bytes)")
    return png_bytes(
        [
            str(cached),
            "-crop",
            meta["crop"],
            "+repage",
            "-filter",
            "Lanczos",
            "-resize",
            f"{CANVAS}x{CANVAS}",
        ]
    )


def outputs_for(avatar_id: str, style: str, *, offline: bool) -> list[tuple[Path, bytes]]:
    main = style_png(style) if avatar_id == "viktor" else clipart_png(avatar_id, offline=offline)
    return [
        (OUT_DIR / f"{avatar_id}.png", main),
        (OUT_DIR / f"{avatar_id}-{THUMB}.png", thumbnail_png(main)),
    ]


def write_png(path: Path, payload: bytes) -> bool:
    """Write only when the bytes differ; return True when the file changed."""
    if path.is_file() and path.read_bytes() == payload:
        print(f"unchanged {path.relative_to(ROOT)} ({len(payload)} bytes)")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)
    print(f"wrote {path.relative_to(ROOT)} ({len(payload)} bytes)")
    return True


def preview(directory: Path, style: str, *, offline: bool) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    payload = style_png(style)
    target = directory / f"{style}.png"
    target.write_bytes(payload)
    print(f"preview {target} ({len(payload)} bytes, {CANVAS}x{CANVAS})")
    for avatar_id in ("scholar", "coach"):
        payload = clipart_png(avatar_id, offline=offline)
        target = directory / f"{avatar_id}.png"
        target.write_bytes(payload)
        print(f"preview {target} ({len(payload)} bytes)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the coach avatars (dev-only).")
    parser.add_argument(
        "--style",
        choices=sorted(STYLES),
        default=DEFAULT_STYLE,
        help=f"viktor stylisation (default: {DEFAULT_STYLE})",
    )
    parser.add_argument(
        "--only",
        choices=("viktor", "scholar", "coach"),
        action="append",
        help="build just these avatars (repeatable; default: all three)",
    )
    parser.add_argument("--check", action="store_true", help="do not write, exit 1 when stale")
    parser.add_argument(
        "--preview", metavar="DIR", help="write the styled previews into DIR instead of the repo"
    )
    parser.add_argument("--offline", action="store_true", help="never download clipart sources")
    args = parser.parse_args(argv)

    try:
        if args.preview:
            return preview(Path(args.preview), args.style, offline=args.offline)
        wanted = args.only or ["viktor", "scholar", "coach"]
        total = 0
        stale = False
        for avatar_id in wanted:
            for path, payload in outputs_for(avatar_id, args.style, offline=args.offline):
                total += len(payload)
                if args.check:
                    current = path.read_bytes() if path.is_file() else b""
                    state = "ok" if current == payload else "STALE"
                    print(f"{state:5} {path.relative_to(ROOT)} ({len(payload)} bytes)")
                    stale = stale or current != payload
                else:
                    write_png(path, payload)
    except BuildError as error:
        sys.exit(f"make_avatar: {error}")
    print(f"{len(wanted)} avatar(s), style {args.style}, {total} bytes")
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    raise SystemExit(main())
