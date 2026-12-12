#!/usr/bin/env python3
"""Build the coach avatars shipped in ``chesscoach/static/avatars/`` (dev-only).

The application never runs this script: it is a build-time helper so the derived
portraits in the repository can be reproduced from their sources.  It needs
Pillow (``python3 -m pip install --user pillow``); the runtime has no image
dependency.

Three avatars, each at 256x256 plus a 96x96 thumbnail:

``viktor`` (default coach)
    Derived portrait of the repository owner.  Source: the owner's own
    screenshot ``/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png``
    (the most frontal of the four photos supplied for 1.2.0).  The face is
    located by hand and cropped to the square box
    ``(430, 70, 1290, 930)`` of the 1920x1080 frame, which keeps the hairline
    and the shoulders inside the square.  The crop is downscaled to 256x256
    with Lanczos, given a mild contrast lift and a light unsharp mask, then
    saved as an optimised RGB PNG.  The raw screenshots are deliberately *not*
    copied into the repository - only this derived portrait is committed, with
    the owner's consent recorded in ``docs/avatars/LICENSE.md``.

``scholar``
    "Owl Instructor" by oksmith, Openclipart id 302477, CC0 1.0.  The 800x706
    PNG is cropped to the centred square ``(47, 0, 753, 706)`` and downscaled
    with its alpha channel kept, so the UI can place it on any background.

``coach``
    "Chess Piece Symbol - White Knight" by DG-RA, Openclipart id 275254,
    CC0 1.0.  The 800x800 badge is square already, so it is only downscaled;
    the transparent corners stay transparent.

Both clipart files are cached under ``~/.cache/chess-coach-ui/avatars/`` and
downloaded only when missing, so a rebuild works offline.  Every output is
byte-compared with what is on disk before it is written, which makes the script
idempotent: a second run reports ``unchanged`` and touches nothing.

Usage::

    python3 tools/make_avatar.py              # write what is missing or stale
    python3 tools/make_avatar.py --check      # exit 1 if anything is stale
    python3 tools/make_avatar.py --only viktor
    python3 tools/make_avatar.py --offline    # never touch the network
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "chesscoach" / "static" / "avatars"
CACHE_DIR = Path.home() / ".cache" / "chess-coach-ui" / "avatars"

USER_AGENT = "chess-coach-ui-avatar-builder/1.2 (+https://github.com/Enigmancrack/chess-coach-ui)"

#: The photos the owner supplied for 1.2.0.  Only the third one is used for the
#: crop; the others are listed so the provenance stays auditable.
PHOTOS = (
    Path("/home/enigma/Obrázky/Screenshot_2026-10-20_10_01_34.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_24_17.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_05.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png"),
)
VIKTOR_PHOTO = PHOTOS[3]
VIKTOR_CROP = (430, 70, 1290, 930)

CLIPART: dict[str, dict[str, Any]] = {
    "scholar": {
        "url": "https://openclipart.org/image/800px/302477",
        "sha256": "068811880d8bb896550d2f908ee18e7862567959fefd9a98fa356ac62ad7365d",
        "crop": (47, 0, 753, 706),
        "author": "oksmith",
        "title": "Owl Instructor",
        "license": "CC0 1.0 Public Domain Dedication",
        "page": "https://openclipart.org/detail/302477/owl-instructor",
    },
    "coach": {
        "url": "https://openclipart.org/image/800px/275254",
        "sha256": "ef77520402e6758f7ea2ac49a3a6101744169098a35970bf0f41bca5253230bd",
        "crop": (0, 0, 800, 800),
        "author": "DG-RA",
        "title": "Chess Piece Symbol - White Knight - Caballo Blanco",
        "license": "CC0 1.0 Public Domain Dedication",
        "page": "https://openclipart.org/detail/275254/chess-piece-symbol-white-knight-caballo-blanco",
    },
}

SIZES = (256, 96)


def _pillow() -> Any:
    """Import Pillow lazily so ``--help`` works without it installed."""
    try:
        from PIL import Image, ImageEnhance, ImageFilter
    except ImportError:  # pragma: no cover - depends on the developer machine
        sys.exit("make_avatar: Pillow is required (python3 -m pip install --user pillow)")
    return Image, ImageEnhance, ImageFilter


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_source(avatar_id: str, *, offline: bool) -> Path:
    """Return the cached source file, downloading it once when needed."""
    meta = CLIPART[avatar_id]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = CACHE_DIR / f"{avatar_id}-source.png"
    if cached.exists():
        return cached
    if offline:
        sys.exit(f"make_avatar: {cached} is missing and --offline was given")
    request = urllib.request.Request(meta["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - dev tool, https URL
        payload = response.read()
    actual = hashlib.sha256(payload).hexdigest()
    if actual != meta["sha256"]:
        sys.exit(
            f"make_avatar: {meta['url']} served sha256 {actual}, expected {meta['sha256']}; "
            "refusing to derive from an unexpected file"
        )
    cached.write_bytes(payload)
    print(f"fetched {meta['url']} -> {cached} ({len(payload)} bytes)")
    return cached


def derive_viktor() -> Any:
    """Crop the owner's portrait, square it and apply the finishing grade."""
    Image, ImageEnhance, ImageFilter = _pillow()
    if not VIKTOR_PHOTO.is_file():
        sys.exit(f"make_avatar: source photo missing: {VIKTOR_PHOTO}")
    with Image.open(VIKTOR_PHOTO) as handle:
        source = handle.convert("RGB")
    crop = VIKTOR_CROP
    if crop[2] > source.width or crop[3] > source.height:
        sys.exit(f"make_avatar: crop {crop} does not fit {source.size} in {VIKTOR_PHOTO}")
    print(f"viktor: crop {crop} of {VIKTOR_PHOTO.name} {source.size[0]}x{source.size[1]}")
    portrait = source.crop(crop).resize((SIZES[0], SIZES[0]), Image.LANCZOS)
    portrait = ImageEnhance.Contrast(portrait).enhance(1.05)
    portrait = ImageEnhance.Color(portrait).enhance(1.03)
    return portrait.filter(ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=3))


def derive_clipart(avatar_id: str, *, offline: bool) -> Any:
    """Crop a CC0 clipart file to a square and downscale, keeping the alpha."""
    Image, _, _ = _pillow()
    meta = CLIPART[avatar_id]
    source_path = fetch_source(avatar_id, offline=offline)
    with Image.open(source_path) as handle:
        source = handle.convert("RGBA")
    crop = meta["crop"]
    if crop[2] > source.width or crop[3] > source.height:
        sys.exit(f"make_avatar: crop {crop} does not fit {source.size} in {source_path}")
    return source.crop(crop).resize((SIZES[0], SIZES[0]), Image.LANCZOS)


def png_bytes(image: Any) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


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


def build(avatar_id: str, *, offline: bool, check: bool) -> list[tuple[Path, bytes]]:
    Image, _, _ = _pillow()
    base = derive_viktor() if avatar_id == "viktor" else derive_clipart(avatar_id, offline=offline)
    outputs: list[tuple[Path, bytes]] = []
    for size in SIZES:
        image = base if size == SIZES[0] else base.resize((size, size), Image.LANCZOS)
        name = f"{avatar_id}.png" if size == SIZES[0] else f"{avatar_id}-{size}.png"
        outputs.append((OUT_DIR / name, png_bytes(image)))
    if check:
        for path, payload in outputs:
            current = path.read_bytes() if path.is_file() else b""
            state = "ok" if current == payload else "STALE"
            print(f"{state:5} {path.relative_to(ROOT)} ({len(payload)} bytes)")
        return outputs
    for path, payload in outputs:
        write_png(path, payload)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the coach avatars (dev-only).")
    parser.add_argument(
        "--only",
        choices=("viktor", "scholar", "coach"),
        action="append",
        help="build just these avatars (repeatable; default: all three)",
    )
    parser.add_argument("--check", action="store_true", help="do not write, exit 1 when stale")
    parser.add_argument("--offline", action="store_true", help="never download clipart sources")
    args = parser.parse_args(argv)

    wanted = args.only or ["viktor", "scholar", "coach"]
    total = 0
    stale = False
    for avatar_id in wanted:
        if not args.check and avatar_id == "viktor":
            for other in PHOTOS:
                if not other.is_file():
                    print(f"note: supplied photo not found, not used: {other}")
        for path, payload in build(avatar_id, offline=args.offline, check=args.check):
            total += len(payload)
            if args.check and (not path.is_file() or path.read_bytes() != payload):
                stale = True
    print(f"{len(wanted)} avatar(s), {total} bytes on disk")
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    raise SystemExit(main())
