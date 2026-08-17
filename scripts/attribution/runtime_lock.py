"""Exclusive process lock shared by the watcher and destructive rebuild."""
from __future__ import annotations

import fcntl
from pathlib import Path
from typing import IO


class WatcherActiveError(RuntimeError):
    """Raised when another watcher or rebuild owns the runtime lock."""


class WatcherLock:
    def __init__(self, vault: Path):
        self.path = vault / ".attribution" / "watcher.lock"
        self._file: IO[str] | None = None

    def __enter__(self) -> "WatcherLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("a", encoding="utf-8")
        try:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self._file.close()
            self._file = None
            raise WatcherActiveError(
                "watcher is active; stop it before rebuilding"
            ) from exc
        return self

    def __exit__(self, *exc_info: object) -> None:
        if self._file is not None:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
            self._file.close()
            self._file = None
