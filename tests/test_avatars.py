"""Guards for the coach avatars shipped with 1.2.0.

The avatars are build artefacts (`tools/make_avatar.py`), so the tests check what a
missing or wrongly generated file would break: both sizes must exist, be real PNGs of
the right dimensions, stay inside the size budget, and the owner's raw screenshots must
never end up in the repository.
"""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AVATARS = ROOT / "chesscoach" / "static" / "avatars"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

#: id -> the two file stems that must exist (256x256 and 96x96).
AVATAR_IDS = ("viktor", "scholar", "coach")
SIZES = {"": 256, "-96": 96}

#: The default coach comes from the owner's own photos, so the pair is capped at 120 kB.
VIKTOR_BUDGET = 120_000
#: Nothing in the folder should ever approach this, but a runaway build must fail loudly.
SINGLE_FILE_BUDGET = 120_000

SOURCE_PHOTOS = (
    Path("/home/enigma/Obrázky/Screenshot_2026-10-20_10_01_34.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_24_17.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_05.png"),
    Path("/home/enigma/Obrázky/Screenshot_2026-11-04_09_57_08.png"),
)
SKIP_DIRS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


def avatar_path(avatar_id: str, suffix: str) -> Path:
    return AVATARS / f"{avatar_id}{suffix}.png"


def png_dimensions(path: Path) -> tuple[int, int]:
    """Return the IHDR width and height, failing on anything that is not a PNG."""
    assert path.is_file(), f"missing avatar file: {path}"
    header = path.read_bytes()[:29]
    assert header[:8] == PNG_MAGIC, f"{path.name} does not start with PNG magic bytes"
    assert header[12:16] == b"IHDR", f"{path.name} has no IHDR chunk"
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def repo_files() -> list[Path]:
    """Every file in the working tree except caches, the VCS store and vendored builds."""
    found: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        found.append(path)
    return found


@pytest.mark.parametrize("avatar_id", AVATAR_IDS)
def test_avatar_files_exist(avatar_id: str) -> None:
    for suffix in SIZES:
        assert avatar_path(avatar_id, suffix).is_file(), f"{avatar_id}{suffix}.png is missing"


@pytest.mark.parametrize("avatar_id", AVATAR_IDS)
def test_avatar_is_png_of_expected_size(avatar_id: str) -> None:
    for suffix, expected in SIZES.items():
        path = avatar_path(avatar_id, suffix)
        width, height = png_dimensions(path)
        assert (width, height) == (expected, expected), f"{path.name} is {width}x{height}"


@pytest.mark.parametrize("avatar_id", AVATAR_IDS)
def test_avatar_size_budget(avatar_id: str) -> None:
    sizes = {suffix: avatar_path(avatar_id, suffix).stat().st_size for suffix in SIZES}
    for suffix, size in sizes.items():
        assert size < SINGLE_FILE_BUDGET, f"{avatar_id}{suffix}.png is {size} bytes"
    if avatar_id == "viktor":
        total = sum(sizes.values())
        assert total < VIKTOR_BUDGET, f"viktor.png + viktor-96.png are {total} bytes"


def test_avatars_are_not_empty_placeholders() -> None:
    payloads = {
        avatar_path(avatar_id, suffix).read_bytes() for avatar_id in AVATAR_IDS for suffix in SIZES
    }
    assert len(payloads) == len(AVATAR_IDS) * len(SIZES), "two avatars share the same bytes"


def test_no_raw_screenshot_is_committed() -> None:
    """The owner's source photos must stay outside the repository."""
    if not all(photo.is_file() for photo in SOURCE_PHOTOS):
        pytest.skip("source photos are not present on this machine")
    photo_digests = {hashlib.sha256(photo.read_bytes()).hexdigest() for photo in SOURCE_PHOTOS}
    photo_sizes = {photo.stat().st_size for photo in SOURCE_PHOTOS}

    offenders: list[str] = []
    for path in repo_files():
        rel = path.relative_to(ROOT).as_posix()
        if path.name.startswith("Screenshot_"):
            offenders.append(rel)
            continue
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            continue
        if path.stat().st_size not in photo_sizes:
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() in photo_digests:
            offenders.append(rel)
    assert not offenders, f"raw source photos leaked into the repo: {offenders}"


def test_avatar_manifest_documents_every_licence() -> None:
    licence_doc = ROOT / "docs" / "avatars" / "LICENSE.md"
    assert licence_doc.is_file(), "docs/avatars/LICENSE.md is missing"
    text = licence_doc.read_text(encoding="utf-8")
    for avatar_id in AVATAR_IDS:
        assert f"`{avatar_id}`" in text, f"{avatar_id} has no provenance entry"
    assert "CC0 1.0" in text
    assert "openclipart.org/detail/302477" in text
    assert "openclipart.org/detail/275254" in text
    assert "own photos provided by the repository owner" in text
