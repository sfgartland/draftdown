"""Destructive creation of a fresh unknown attribution baseline."""
from __future__ import annotations

import shutil
from pathlib import Path

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.runtime_lock import WatcherLock


def _validated_state_dir(vault: Path, name: str) -> Path:
    state_root = (vault / ".attribution").resolve()
    target = (state_root / name).resolve()
    if target.parent != state_root or target.name != name:
        raise RuntimeError(f"refusing unsafe attribution state path: {target}")
    return target


def rebuild_unknown_baseline(cfg: Config, *, confirmed: bool) -> str:
    if not confirmed:
        raise ValueError(
            "rebuild permanently discards the attribution ledger; rerun with --yes"
        )

    with WatcherLock(cfg.vault):
        for name in ("ledger.git", "cache", "claims"):
            target = _validated_state_dir(cfg.vault, name)
            if target.exists():
                shutil.rmtree(target)

        ledger = Ledger(cfg.vault)
        ledger.init()
        sha = ledger.baseline(cfg)
        if not ledger.has_baseline():
            raise RuntimeError("rebuilt ledger has no unknown baseline")
        return sha
