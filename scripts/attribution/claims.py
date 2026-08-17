"""Hook→watcher handshake: content-hash claims marking agent-captured changes."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

TTL = 60.0


def content_hash(data: bytes) -> str:
    return hashlib.blake2b(data, digest_size=16).hexdigest()


class Claims:
    def __init__(self, vault: Path):
        self.dir = vault / ".attribution" / "claims"
        self.dir.mkdir(parents=True, exist_ok=True)

    def write(self, rel_path: str, digest: str, agent: str,
              session: str | None) -> None:
        (self.dir / f"{digest}.json").write_text(json.dumps({
            "path": rel_path, "hash": digest, "agent": agent,
            "session": session, "ts": time.time(),
        }), encoding="utf-8")

    def consume(self, digest: str, now: float | None = None) -> dict | None:
        f = self.dir / f"{digest}.json"
        if not f.exists():
            return None
        claim = json.loads(f.read_text(encoding="utf-8"))
        f.unlink(missing_ok=True)
        if (now if now is not None else time.time()) - claim["ts"] > TTL:
            return None
        return claim

    def pending_count(self) -> int:
        return len(list(self.dir.glob("*.json")))

    def gc(self, now: float | None = None) -> int:
        t = now if now is not None else time.time()
        removed = 0
        for f in self.dir.glob("*.json"):
            try:
                if t - json.loads(f.read_text(encoding="utf-8"))["ts"] > TTL:
                    f.unlink(missing_ok=True)
                    removed += 1
            except (ValueError, KeyError):
                f.unlink(missing_ok=True)
                removed += 1
        return removed
