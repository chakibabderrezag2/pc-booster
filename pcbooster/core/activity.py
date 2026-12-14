"""Activity log: every program ended and every startup change, so users can see what happened and undo it."""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_ENTRIES = 500


@dataclass
class Entry:
    ts: float
    kind: str               # "end" | "startup_off" | "startup_on" | "keep" | "unkeep"
    name: str               # display name
    detail: str = ""        # e.g. "freed 586 MB" or exe path
    undo: dict = field(default_factory=dict)   # data needed to undo (startup entries only)
    undone: bool = False

    @property
    def when(self) -> str:
        return time.strftime("%d %b %H:%M", time.localtime(self.ts))

    @property
    def can_undo(self) -> bool:
        return bool(self.undo) and not self.undone


class ActivityLog:
    def __init__(self, home: Path):
        self.path = home / "activity.jsonl"
        self._lock = threading.Lock()
        self.entries: list[Entry] = []
        try:
            for line in self.path.read_text(encoding="utf-8").splitlines()[-MAX_ENTRIES:]:
                try:
                    self.entries.append(Entry(**json.loads(line)))
                except (ValueError, TypeError):
                    continue
        except OSError:
            pass

    def add(self, kind: str, name: str, detail: str = "", undo: dict | None = None) -> Entry:
        e = Entry(time.time(), kind, name, detail, undo or {})
        with self._lock:
            self.entries.append(e)
            self.entries = self.entries[-MAX_ENTRIES:]
            self._save()
        return e

    def mark_undone(self, e: Entry) -> None:
        with self._lock:
            e.undone = True
            self._save()

    def clear(self) -> None:
        with self._lock:
            self.entries = []
            self._save()

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(asdict(e)) + "\n" for e in self.entries), encoding="utf-8")
        tmp.replace(self.path)
