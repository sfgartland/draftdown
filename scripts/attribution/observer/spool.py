"""The on-disk contract between the root observer and the user-space watcher.

Root appends, the user reads. Nothing the user does needs to modify a
root-owned file, so pruning belongs to the daemon: records are bucketed into
per-hour files and whole files are unlinked once old, which also means pruning
never rewrites a file another process is appending to.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

SPOOL_DIR = ".attribution/observed"
BUCKET_SECONDS = 3600


@dataclass(frozen=True)
class Observation:
    path: str          # vault-relative
    pid: int
    comm: str
    ancestry: tuple[str, ...]
    at: float

    def to_line(self) -> str:
        return json.dumps({
            "path": self.path, "pid": self.pid, "comm": self.comm,
            "ancestry": list(self.ancestry), "at": self.at,
        }, separators=(",", ":"))

    @classmethod
    def from_line(cls, line: str) -> "Observation | None":
        """Return None for anything unreadable rather than raising.

        A malformed line must not stop capture: losing one observation degrades
        an event to `hook` or `presumed`, which is recorded and visible, whereas
        an exception here would take the watcher down.
        """
        try:
            d = json.loads(line)
            return cls(str(d["path"]), int(d["pid"]), str(d["comm"]),
                       tuple(str(a) for a in d["ancestry"]), float(d["at"]))
        except (ValueError, KeyError, TypeError):
            return None


class Spool:
    def __init__(self, vault: Path):
        self.dir = vault / SPOOL_DIR

    def _bucket(self, at: float) -> Path:
        return self.dir / f"{int(at // BUCKET_SECONDS)}.jsonl"

    def append(self, obs: Observation) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with self._bucket(obs.at).open("a", encoding="utf-8") as fh:
            fh.write(obs.to_line() + "\n")

    def read_since(self, since: float, path: str | None = None
                   ) -> tuple[list[Observation], int]:
        """Observations at or after `since`. Returns (records, malformed count)."""
        if not self.dir.is_dir():
            return [], 0
        first = int(since // BUCKET_SECONDS)
        found: list[Observation] = []
        malformed = 0
        for bucket in sorted(self.dir.glob("*.jsonl")):
            try:
                if int(bucket.stem) < first:
                    continue
            except ValueError:
                continue
            try:
                lines = bucket.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                if not line.strip():
                    continue
                obs = Observation.from_line(line)
                if obs is None:
                    malformed += 1
                    continue
                if obs.at >= since and (path is None or obs.path == path):
                    found.append(obs)
        found.sort(key=lambda o: o.at)
        return found, malformed

    def prune(self, max_age: float, now: float | None = None) -> int:
        """Drop whole buckets older than `max_age`. Daemon-side only."""
        now = time.time() if now is None else now
        cutoff = int((now - max_age) // BUCKET_SECONDS)
        removed = 0
        if not self.dir.is_dir():
            return 0
        for bucket in self.dir.glob("*.jsonl"):
            try:
                if int(bucket.stem) < cutoff:
                    bucket.unlink()
                    removed += 1
            except (ValueError, OSError):
                continue
        return removed

    def size_bytes(self) -> int:
        if not self.dir.is_dir():
            return 0
        return sum(f.stat().st_size for f in self.dir.glob("*.jsonl"))


def read_ancestry(pid: int, max_depth: int = 24) -> tuple[str, tuple[str, ...]]:
    """`(comm, ancestor comms)` for `pid`, read from /proc.

    Racy by nature: the writer may already be gone. A missing process yields
    what was readable rather than an error, and the caller degrades the event
    instead of guessing.
    """
    def comm_of(p: int) -> str | None:
        try:
            return (Path(f"/proc/{p}/comm").read_text().strip() or None)
        except OSError:
            return None

    def ppid_of(p: int) -> int | None:
        try:
            for line in Path(f"/proc/{p}/status").read_text().splitlines():
                if line.startswith("PPid:"):
                    return int(line.split()[1])
        except (OSError, ValueError, IndexError):
            return None
        return None

    comm = comm_of(pid) or ""
    chain: list[str] = []
    current = pid
    for _ in range(max_depth):
        parent = ppid_of(current)
        if not parent or parent == current or parent == 0:
            break
        name = comm_of(parent)
        if name is None:
            break
        chain.append(name)
        current = parent
    return comm, tuple(chain)


def self_ancestry() -> tuple[str, tuple[str, ...]]:
    return read_ancestry(os.getpid())
