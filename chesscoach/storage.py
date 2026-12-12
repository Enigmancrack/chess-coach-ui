"""JSON record stores: finished games and resumable live games.

Writes go through a temporary file in the same directory followed by an
``os.replace`` so a crash can never leave a half-written record behind.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def atomic_write_json(path: Path, payload: Any) -> None:
    """Write ``payload`` as JSON atomically (fsync + rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def read_json(path: Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


class JsonStore:
    """Finished-game store used by the terminal coach."""

    def __init__(self, directory: str | Path | None = None) -> None:
        env = os.environ.get("COACH_DATA_DIR")
        self.directory = Path(directory or env or (Path.home() / ".chess_coach_games"))

    def save(self, record: dict[str, Any]) -> Path:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = self.directory / f"{stamp}-{uuid.uuid4().hex[:6]}.json"
        atomic_write_json(path, record)
        return path

    def load(self, path: str | Path) -> dict[str, Any]:
        return read_json(Path(path))

    def list(self) -> list[Path]:
        try:
            return sorted(self.directory.glob("*.json"))
        except OSError:
            return []

    def latest(self) -> Path | None:
        files = self.list()
        return files[-1] if files else None


class WebGameStore:
    """One JSON file per live web game, addressed by its public id."""

    def __init__(self, directory: str | Path | None = None) -> None:
        env = os.environ.get("COACH_DATA_DIR")
        base = Path(directory or env or (Path.home() / ".chess_coach_games"))
        self.directory = base / "web"

    def _path(self, gid: str) -> Path:
        if not _SAFE_ID.match(gid):
            raise ValueError("invalid game id")
        return self.directory / f"{gid}.json"

    def save(self, record: dict[str, Any]) -> Path:
        gid = str(record.get("id") or record.get("gid") or "")
        path = self._path(gid)
        record = dict(record)
        record["gid"] = gid
        record["saved_at"] = time.time()
        atomic_write_json(path, record)
        return path

    def get(self, gid: str) -> dict[str, Any] | None:
        try:
            return read_json(self._path(gid))
        except (OSError, ValueError, json.JSONDecodeError):
            return None

    def delete(self, gid: str) -> bool:
        try:
            self._path(gid).unlink()
            return True
        except (OSError, ValueError):
            return False

    def list(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        try:
            paths = sorted(self.directory.glob("*.json"))
        except OSError:
            return []
        for path in paths:
            try:
                record = read_json(path)
            except (OSError, json.JSONDecodeError):
                continue
            if record.get("gid"):
                rows.append(record)
        return rows


def default_store() -> JsonStore:
    return JsonStore()
