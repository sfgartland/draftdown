"""Debounce + attribution decisions for human-side capture. No watchdog imports:
this module is driven by the daemon (real clock) and by tests (fake clock)."""
from __future__ import annotations

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.observer.correlate import attribute

DEBOUNCE = 2.0
CODEX_MARKER = ".attribution/agent-active-codex"


class WatcherCore:
    def __init__(self, cfg: Config, ledger: Ledger, claims: Claims):
        self.cfg = cfg
        self.ledger = ledger
        self.claims = claims
        self.pending: dict[str, float] = {}  # rel_path -> last event time

    def on_change(self, rel_path: str, now: float) -> None:
        self.pending[rel_path] = now

    def flush_due(self, now: float) -> list[str]:
        due = [p for p, t in self.pending.items() if now - t >= DEBOUNCE]
        captured = []
        for rel in due:
            del self.pending[rel]
            if self._capture(rel):
                captured.append(rel)
        return captured

    def _capture(self, rel: str) -> bool:
        path = self.cfg.vault / rel
        if path.exists():
            digest = content_hash(path.read_bytes())
            if self.claims.consume(digest):
                return False  # this exact content was hook-captured already
        presumed = "codex" if (self.cfg.vault / CODEX_MARKER).exists() else "human"
        # No claim was consumed above, so there is no hook to enrich this one:
        # either the kernel saw who wrote it, or we are back to presuming.
        decided = attribute(self.cfg, rel, presumed_agent=presumed)
        return self.ledger.snapshot(
            self.cfg, rel, decided.agent, self.cfg.agents[decided.agent],
            "watcher", evidence=decided.evidence,
        ) is not None
