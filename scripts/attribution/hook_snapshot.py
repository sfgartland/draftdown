#!/usr/bin/env python3
"""Claude Code PostToolUse hook: snapshot agent edits into the Palimpsest ledger.

Stdlib-only; runs outside the venv. Must NEVER fail the editing session:
errors append to .attribution/hook-failures.log and exit 0 (the failure log is
surfaced by `attr status` and Phase-2 audit, since an uncaptured agent edit
would otherwise be presumed human).
"""
from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger

AGENT = "claude"


def _beacon(vault: Path, payload: object, exc: Exception) -> None:
    try:
        beacon = vault / ".attribution" / "hook-failures.log"
        beacon.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        with beacon.open("a", encoding="utf-8") as fh:
            fh.write(f"{stamp} {payload!r}: {exc!r}\n")
    except Exception:
        pass


def run(payload: dict, vault: Path) -> int:
    try:
        tool_input = payload.get("tool_input") or {}
        fp = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not fp:
            return 0
        path = Path(fp)
        cfg = Config.load(vault)
        if not cfg.in_scope(path):
            return 0
        rel = cfg.rel(path)
        session = payload.get("session_id")
        digest = content_hash(path.read_bytes())
        ledger = Ledger(vault)
        if not ledger.has_baseline():
            raise RuntimeError("ledger has no unknown baseline")
        Claims(vault).write(rel, digest, AGENT, session)
        ledger.snapshot(cfg, rel, AGENT, cfg.agents[AGENT], "hook", session)
        return 0
    except Exception as exc:  # noqa: BLE001 — never break the session
        _beacon(vault, payload, exc)
        return 0


def main() -> int:
    vault = Path(os.environ.get("CLAUDE_PROJECT_DIR")
                 or Path(__file__).resolve().parents[2])
    try:
        return run(json.load(sys.stdin), vault)
    except Exception as exc:  # noqa: BLE001 — never break the session
        _beacon(vault, {}, exc)
        return 0


if __name__ == "__main__":
    sys.exit(main())
