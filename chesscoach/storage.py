"""JSON record stores: finished games and resumable live games.

Writes go through a temporary file in the same directory followed by an
``os.replace`` so a crash can never leave a half-written record behind.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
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
        with contextlib.suppress(OSError):
            tmp.unlink()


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


class LessonProgress:
    """Completed lessons, kept in one small JSON file next to the game records.

    A corrupt or half-written file must never take the server down: the loader
    falls back to "nothing completed", prints one warning per process and the
    next ``mark()`` rewrites the file cleanly.
    """

    FILE_NAME = "lessons.json"

    def __init__(self, path: str | Path | None = None) -> None:
        env = os.environ.get("COACH_DATA_DIR")
        base = Path(env) if env else (Path.home() / ".chess_coach_games")
        self.path = Path(path) if path else base / self.FILE_NAME
        self._warned = False

    def _warn(self, reason: object) -> None:
        if self._warned:
            return
        self._warned = True
        print(
            f"chess-coach: {self.path} unreadable ({reason}); lesson progress starts empty",
            file=sys.stderr,
        )

    def read(self) -> dict[str, Any]:
        try:
            data = read_json(self.path)
        except FileNotFoundError:
            return {}
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            self._warn(exc)
            return {}
        completed = data.get("completed")
        if completed is not None and not isinstance(completed, list):
            return {}
        tasks = data.get("tasks")
        if tasks is not None and not isinstance(tasks, dict):
            data.pop("tasks", None)
        return data

    def completed(self) -> set[str]:
        return {str(item) for item in self.read().get("completed", []) if isinstance(item, str)}

    def mark(self, lesson_id: str) -> None:
        """Record a finished lesson; atomic, idempotent, tolerant to junk."""
        lesson_id = str(lesson_id or "").strip()
        if not lesson_id:
            return
        data = self.read()
        done = [item for item in data.get("completed", []) if isinstance(item, str)]
        if lesson_id not in done:
            done.append(lesson_id)
        payload = {
            "completed": sorted(done),
            "tasks": data.get("tasks") or {},
            "updated": time.time(),
        }
        try:
            atomic_write_json(self.path, payload)
        except OSError as exc:
            self._warn(exc)

    # ── per-task state (feeds the puzzle deck) ─────────────────────────────
    def task_key(self, lesson_id: str, index: int) -> str:
        return f"{lesson_id}:{int(index)}"

    def mark_task(self, lesson_id: str, index: int, *, correct: bool) -> None:
        """One answered task: solved stays solved, a wrong answer is counted."""
        lesson_id = str(lesson_id or "").strip()
        if not lesson_id:
            return
        key = self.task_key(lesson_id, index)
        data = self.read()
        tasks: dict[str, Any] = dict(data.get("tasks") or {})
        row = tasks.get(key)
        row = dict(row) if isinstance(row, dict) else {}
        wrong = int(row.get("wrong") or 0)
        if not correct:
            wrong += 1
        tasks[key] = {
            "solved": bool(row.get("solved")) or bool(correct),
            "wrong": wrong,
            "updated": time.time(),
        }
        payload = {
            "completed": sorted(
                str(item) for item in data.get("completed", []) if isinstance(item, str)
            ),
            "tasks": tasks,
            "updated": time.time(),
        }
        try:
            atomic_write_json(self.path, payload)
        except OSError as exc:
            self._warn(exc)

    def task_state(self, lesson_id: str, index: int) -> dict[str, Any]:
        row = (self.read().get("tasks") or {}).get(self.task_key(lesson_id, index))
        if not isinstance(row, dict):
            return {"solved": False, "wrong": 0}
        return {
            "solved": bool(row.get("solved")),
            "wrong": int(row.get("wrong") or 0),
        }

    def solved_tasks(self) -> set[str]:
        tasks = self.read().get("tasks")
        if not isinstance(tasks, dict):
            return set()
        return {key for key, row in tasks.items() if isinstance(row, dict) and row.get("solved")}

    def clear(self) -> None:
        try:
            atomic_write_json(self.path, {"completed": [], "tasks": {}, "updated": time.time()})
        except OSError as exc:
            self._warn(exc)
