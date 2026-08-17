"""attr — Palimpsest CLI. Phase 1: snap, status."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from attribution.claims import Claims
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.rebuild import rebuild_unknown_baseline
from attribution.runtime_lock import WatcherActiveError

HEARTBEAT_STALE = 10.0  # seconds; watcher touches every TICK=0.5s


def cmd_snap(cfg: Config, ledger: Ledger, path: str | None) -> int:
    if not ledger.has_baseline():
        print("error: ledger has no unknown baseline", file=sys.stderr)
        return 2
    if path is None:
        sha = ledger.catchup(cfg, capture="manual")
        print(f"catchup: {sha or 'nothing to capture'}")
        return 0
    target = (cfg.vault / path).resolve()
    if not cfg.in_scope(target):
        print(f"error: {path} is not in scope", file=sys.stderr)
        return 2
    sha = ledger.snapshot(
        cfg, cfg.rel(target), "human", cfg.agents["human"], "manual"
    )
    print(f"snapshot: {sha or 'no content change'}")
    return 0


def cmd_status(cfg: Config, ledger: Ledger) -> int:
    tip = ledger.tip()
    print(f"ledger tip: {tip[0][:12]} ({tip[1]})" if tip else "ledger: not initialised")
    baseline = bool(tip and ledger.has_baseline())
    print("baseline: unknown" if baseline else "baseline: missing")

    hb = cfg.vault / ".attribution" / "watcher.heartbeat"
    if hb.exists() and time.time() - hb.stat().st_mtime < HEARTBEAT_STALE:
        print("watcher: running")
    else:
        print("watcher: not running")

    drift = ledger.dirty_paths(cfg) if baseline else []
    print(f"uncaptured drift: {len(drift)}")
    for p in drift:
        print(f"  {p}")

    print(f"pending claims: {Claims(cfg.vault).pending_count()}")

    beacon = cfg.vault / ".attribution" / "hook-failures.log"
    if beacon.exists():
        lines = beacon.read_text(encoding="utf-8").splitlines()
        print(f"hook failures: {len(lines)} (investigate — audit confidence)")
        for line in lines[-3:]:
            print(f"  {line}")
    else:
        print("hook failures: none")
    return 0 if baseline else 2


def cmd_rebuild(cfg: Config, confirmed: bool) -> int:
    try:
        sha = rebuild_unknown_baseline(cfg, confirmed=confirmed)
    except (ValueError, WatcherActiveError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"baseline: {sha}")
    return 0


def main(argv: list[str] | None = None, vault: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attr", description="Palimpsest attribution")
    sub = parser.add_subparsers(dest="command", required=True)
    p_snap = sub.add_parser("snap", help="force a human/manual snapshot")
    p_snap.add_argument("path", nargs="?", default=None)
    sub.add_parser("status", help="capture-layer health")
    p_rebuild = sub.add_parser("rebuild", help="discard ledger and baseline unknown")
    p_rebuild.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)

    vault = vault or Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    ledger = Ledger(vault)
    if args.command == "snap":
        return cmd_snap(cfg, ledger, args.path)
    if args.command == "status":
        return cmd_status(cfg, ledger)
    return cmd_rebuild(cfg, args.yes)


if __name__ == "__main__":
    sys.exit(main())
