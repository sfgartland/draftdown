"""attr — Palimpsest CLI. Phase 1: snap, status."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from attribution.claims import Claims
from attribution.config import RESERVED_AGENT_STATES, Config
from attribution.disclose import SKIP_LOG_RELATIVE, disclose
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.observer.spool import Spool
from attribution.reattribute import reattribute, select_commits
from attribution.rebuild import rebuild_unknown_baseline
from attribution.reports import agent_report, audit, blame, lineage, stats, worklist
from attribution.runs import WATERMARK_CAVEATS, agent_runs
from attribution.runtime_lock import WatcherActiveError
from attribution.store import GraphStore
from attribution.viewer import write as write_report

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
    sha = ledger.snapshot(cfg, cfg.rel(target), "human", cfg.agents["human"], "manual")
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

    observer_unit = subprocess.run(
        ["systemctl", "is-active", "palimpsest-observer"],
        capture_output=True, text=True, check=False,
    ).stdout.strip()
    spool = Spool(cfg.vault)
    if observer_unit == "active":
        print(f"observer: running (spool {spool.size_bytes() / 1024:.0f} KB)")
    else:
        # Not an error: attribution degrades to hook/presumed and says so per
        # event. Worth stating plainly, because that degradation is invisible
        # in any single commit.
        print(f"observer: {observer_unit or 'not installed'} "
              "(new events will be hook/presumed)")

    mismatches = cfg.vault / ".attribution" / "observer-mismatches.log"
    if mismatches.exists():
        lines = mismatches.read_text(encoding="utf-8").splitlines()
        print(f"observer mismatches: {len(lines)} (kernel disagreed with a claim)")
        for line in lines[-3:]:
            print(f"  {line}")

    skips = cfg.vault / SKIP_LOG_RELATIVE
    if skips.exists():
        lines = skips.read_text(encoding="utf-8").splitlines()
        # Not a failure, but a window where an agent's Bash edit may have been
        # left to the audit presumption and recorded as the author's own prose.
        print(f"declined bash sweeps: {len(lines)} (attribution may read as human)")
        for line in lines[-3:]:
            print(f"  {line}")

    beacon = cfg.vault / ".attribution" / "hook-failures.log"
    if beacon.exists():
        lines = beacon.read_text(encoding="utf-8").splitlines()
        print(f"hook failures: {len(lines)} (investigate — audit confidence)")
        for line in lines[-3:]:
            print(f"  {line}")
    else:
        print("hook failures: none")
    return 0 if baseline else 2


def format_age(seconds: float) -> str:
    """Compact age: 45s, 12m, 3h, 5d -- three characters wherever possible."""
    if seconds < 60:
        return f"{int(seconds)}s"
    if seconds < 3600:
        return f"{int(seconds / 60)}m"
    if seconds < 86400:
        return f"{int(seconds / 3600)}h"
    return f"{int(seconds / 86400)}d"


def cmd_recent(cfg: Config, ledger: Ledger, limit: int, as_json: bool) -> int:
    edits = ledger.recent(limit)
    if as_json:
        print(json.dumps(edits, indent=2))
        return 0
    if not edits:
        print("no snapshots yet")
        return 0
    now = time.time()
    for edit in edits:
        paths = edit["paths"] or []
        name = Path(paths[0]).name if paths else "?"
        if len(paths) > 1:
            name += f" (+{len(paths) - 1})"
        if edit["added"] is None:
            size = f"{len(paths)} files"
        else:
            size = f"+{edit['added']} -{edit['removed']}"
        age = format_age(now - float(edit["epoch"]))
        # One letter, because the column exists to be scanned: o)bserved by the
        # kernel, h)ook claim only, p)resumed by the audit rule.
        mark = str(edit.get("evidence", "presumed"))[:1]
        print(f"{age:>4}  {mark}  {edit['author']:<9} {size:>12}  {name}")
    return 0


def cmd_reattribute(cfg: Config, ledger: Ledger, commits: list[str],
                    agent: str, reason: str, since: str | None,
                    until: str | None, path: str | None, from_agent: str | None,
                    confirmed: bool) -> int:
    if not commits:
        commits = select_commits(ledger, since=since, until=until, path=path,
                                 from_agent=from_agent)
    if not commits:
        print("no matching commits")
        return 0
    try:
        corrections, backup = reattribute(
            cfg, commits, agent=agent, reason=reason, confirmed=confirmed
        )
    except (ValueError, WatcherActiveError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not corrections:
        print("nothing to correct")
        return 0
    print(f"backup ref: {backup}")
    for c in corrections:
        print(f"  {c.commit[:7]} {c.old_agent} -> {c.new_agent}  {c.path}")
    print(f"{len(corrections)} commit(s) reattributed")
    return 0


def cmd_rebuild(cfg: Config, confirmed: bool) -> int:
    try:
        sha = rebuild_unknown_baseline(cfg, confirmed=confirmed)
    except (ValueError, WatcherActiveError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"baseline: {sha}")
    return 0


def _result(cfg: Config, ledger: Ledger):
    """Open the disposable derived cache and return the current graph result."""
    try:
        with GraphStore(cfg.vault / ".attribution" / "cache" / "graph.sqlite") as store:
            return OriginEngine(cfg, ledger, store).analyze()
    except RuntimeError as exc:
        raise ValueError(str(exc)) from exc


def _drift(cfg: Config, ledger: Ledger, paths: tuple[str, ...]) -> tuple[str, ...]:
    """Uncaptured working-tree paths the analysis provably has not seen.

    Analysis is a pure function of the ledger, so anything not captured is
    invisible to it.  Reporting on stale content as if it were the file on disk
    is the one failure this system exists to prevent.
    """
    dirty = ledger.dirty_paths(cfg)
    return tuple(sorted(dirty if not paths else set(dirty) & set(paths)))


def _report_path(cfg: Config, path: str) -> str | None:
    target = (cfg.vault / path).resolve()
    if not cfg.in_scope(target):
        print(f"error: {path} is not in scope", file=sys.stderr)
        return None
    return cfg.rel(target)


def _paths_for_command(
    cfg: Config, path: str | None, all_paths: bool
) -> tuple[str, ...] | None:
    if all_paths:
        if path is not None:
            print("error: specify a file or --all, not both", file=sys.stderr)
            return None
        # All report rows come from the immutable derived result, rather than
        # re-scanning the working tree and risking a different view of scope.
        return ()
    if path is None:
        print("error: specify a file or --all", file=sys.stderr)
        return None
    resolved = _report_path(cfg, path)
    return (resolved,) if resolved is not None else None


def _hooked_agents(cfg: Config) -> tuple[str, ...]:
    return tuple(
        sorted(agent for agent in cfg.agents if agent not in RESERVED_AGENT_STATES)
    )


def _validate_derived_paths(result, paths: tuple[str, ...]) -> bool:
    current = {file.path for file in result.files}
    missing = tuple(path for path in paths if path not in current)
    if not missing:
        return True
    for path in missing:
        print(f"error: {path} is not in the current derived analysis", file=sys.stderr)
    return False


def cmd_audit(
    cfg: Config,
    ledger: Ledger,
    path: str | None,
    all_paths: bool,
    submitted_only: bool,
    as_json: bool,
) -> int:
    paths = _paths_for_command(cfg, path, all_paths)
    if paths is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not all_paths and not _validate_derived_paths(result, paths):
            return 2
        report = audit(
            result,
            None if all_paths else paths,
            submitted_only,
            hooked_agents=_hooked_agents(cfg),
            drift_paths=_drift(cfg, ledger, paths),
        )
    except (RuntimeError, ValueError) as exc:
        # An audit that cannot be computed reports "cannot determine", never
        # a verdict.
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return report.exit_code


def cmd_worklist(
    cfg: Config,
    ledger: Ledger,
    path: str | None,
    all_paths: bool,
    submitted_only: bool,
    as_json: bool,
    broken: bool = False,
) -> int:
    paths = _paths_for_command(cfg, path, all_paths)
    if paths is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not all_paths and not _validate_derived_paths(result, paths):
            return 2
        report = worklist(
            result,
            None if all_paths else paths,
            submitted_only,
            hooked_agents=_hooked_agents(cfg),
            thresholds=cfg.thresholds,
            broken=broken,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return 0


def cmd_blame(cfg: Config, ledger: Ledger, path: str, as_json: bool) -> int:
    resolved = _report_path(cfg, path)
    if resolved is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not _validate_derived_paths(result, (resolved,)):
            return 2
        report = blame(result, resolved)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return 0


def cmd_lineage(
    cfg: Config, ledger: Ledger, path: str, locator: str, as_json: bool
) -> int:
    resolved = _report_path(cfg, path)
    if resolved is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not _validate_derived_paths(result, (resolved,)):
            return 2
        report = lineage(result, resolved, locator, cfg.thresholds)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return 0


def cmd_view(
    cfg: Config,
    ledger: Ledger,
    path: str | None,
    all_paths: bool,
    do_open: bool,
) -> int:
    paths = _paths_for_command(cfg, path, all_paths)
    if paths is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not all_paths and not _validate_derived_paths(result, paths):
            return 2
        entry = write_report(result, cfg, paths, cfg.vault / ".attribution" / "report")
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(entry)
    if do_open:
        webbrowser.open(entry.resolve().as_uri())
    return 0


def cmd_stats(cfg: Config, ledger: Ledger, since: str | None, as_json: bool) -> int:
    try:
        report = stats(_result(cfg, ledger), since)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return 0


def cmd_runs(cfg: Config, ledger: Ledger, min_tokens: int, as_json: bool) -> int:
    try:
        runs = agent_runs(_result(cfg, ledger), min_tokens)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if as_json:
        print(
            json.dumps(
                {
                    "caveats": list(WATERMARK_CAVEATS),
                    "runs": [
                        {
                            "path": run.path,
                            "start": run.start,
                            "end": run.end,
                            "token_count": run.token_count,
                            "origin_agent": run.origin_agent,
                            "origin_commit": run.origin_commit,
                            "origin_path": run.origin_path,
                        }
                        for run in runs
                    ],
                },
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
        )
        return 0
    for caveat in WATERMARK_CAVEATS:
        print(f"NOTE: {caveat}")
    for run in runs:
        print(
            f"{run.path}:{run.start}-{run.end}\t{run.token_count}\t"
            f"{run.origin_agent}\t{run.origin_commit}\t{run.origin_path}"
        )
    return 0


def cmd_disclose(
    cfg: Config,
    ledger: Ledger,
    path: str | None,
    all_paths: bool,
    as_json: bool,
) -> int:
    paths = _paths_for_command(cfg, path, all_paths)
    if paths is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not all_paths and not _validate_derived_paths(result, paths):
            return 2
        report = disclose(
            result,
            None if all_paths else paths,
            hooked_agents=_hooked_agents(cfg),
            thresholds=cfg.thresholds,
            # The decline log lives on disk, not in the ledger, so the report
            # needs the vault to read it. Without this it renders "not
            # inspected" -- honest, but the CLI can do better.
            vault=cfg.vault,
        )
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.to_json() if as_json else report.text)
    return 0


def cmd_agent_report(
    cfg: Config, ledger: Ledger, path: str, by: str, only_flagged: bool, output: str
) -> int:
    resolved = _report_path(cfg, path)
    if resolved is None:
        return 2
    try:
        result = _result(cfg, ledger)
        if not _validate_derived_paths(result, (resolved,)):
            return 2
        print(
            agent_report(
                result,
                resolved,
                by=by,
                only_flagged=only_flagged,
                output=output,
                hooked_agents=_hooked_agents(cfg),
                thresholds=cfg.thresholds,
            )
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str] | None = None, vault: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attr", description="Palimpsest attribution")
    sub = parser.add_subparsers(dest="command", required=True)
    p_snap = sub.add_parser("snap", help="force a human/manual snapshot")
    p_snap.add_argument("path", nargs="?", default=None)
    sub.add_parser("status", help="capture-layer health")
    p_rebuild = sub.add_parser("rebuild", help="discard ledger and baseline unknown")
    p_rebuild.add_argument("--yes", action="store_true")
    for name in ("audit", "worklist"):
        report_parser = sub.add_parser(name, help=f"{name} current token origins")
        report_parser.add_argument("path", nargs="?")
        report_parser.add_argument("--all", action="store_true")
        report_parser.add_argument("--submitted-only", action="store_true")
        report_parser.add_argument("--json", action="store_true")
        if name == "worklist":
            report_parser.add_argument(
                "--broken",
                action="store_true",
                help=(
                    "list sentences whose every taint root has broken -- a "
                    "style-check handoff, never a provenance verdict"
                ),
            )
    p_recent = sub.add_parser("recent", help="most recent snapshots, newest first")
    p_recent.add_argument("--limit", type=int, default=5)
    p_recent.add_argument("--json", action="store_true")
    p_reattr = sub.add_parser(
        "reattribute", help="correct the agent recorded against ledger commits"
    )
    p_reattr.add_argument("commits", nargs="*", help="commits; else use filters")
    p_reattr.add_argument("--agent", required=True)
    p_reattr.add_argument("--reason", default="manual correction")
    p_reattr.add_argument("--since")
    p_reattr.add_argument("--until")
    p_reattr.add_argument("--path")
    p_reattr.add_argument("--from-agent", dest="from_agent")
    p_reattr.add_argument("--yes", action="store_true")
    p_blame = sub.add_parser("blame", help="show sentence origin states")
    p_blame.add_argument("path")
    p_blame.add_argument("--json", action="store_true")
    p_lineage = sub.add_parser(
        "lineage", help="show one sentence's revision ancestry"
    )
    p_lineage.add_argument("path")
    p_lineage.add_argument(
        "locator",
        help=(
            "which sentence: a 1-based line number (matches every sentence "
            "whose lines contain it -- often more than one, since this "
            "vault packs several sentences per Markdown line; ambiguous "
            "matches are listed with a #<index> for each), a #<index> "
            "sentence index (0-based, from a listing above or a previous "
            "--json sentence_index -- never collides with a line number), "
            "or a text substring. An all-digit string is ALWAYS read as a "
            "line number or #index, never as a substring -- a sentence "
            "whose text is itself all-digit cannot be found by substring"
        ),
    )
    p_lineage.add_argument("--json", action="store_true")
    p_view = sub.add_parser(
        "view", help="render a self-contained HTML report to read in a browser"
    )
    p_view.add_argument("path", nargs="?")
    p_view.add_argument("--all", action="store_true")
    p_view.add_argument("--open", action="store_true")
    p_stats = sub.add_parser("stats", help="show surviving token contribution totals")
    p_stats.add_argument("--since")
    p_stats.add_argument("--json", action="store_true")
    p_runs = sub.add_parser(
        "runs", help="contiguous same-origin agent token runs (forensic)"
    )
    p_runs.add_argument("--min-tokens", type=int, default=0)
    p_runs.add_argument("--json", action="store_true")
    p_disclose = sub.add_parser(
        "disclose",
        help="disclosure statement for a file or the whole project (Layer 3)",
    )
    p_disclose.add_argument("path", nargs="?")
    p_disclose.add_argument("--all", action="store_true")
    p_disclose.add_argument("--json", action="store_true")
    p_report = sub.add_parser("report", help="terse per-unit agent report")
    p_report.add_argument("path")
    p_report.add_argument(
        "--by", choices=("sentence", "paragraph"), default="paragraph"
    )
    p_report.add_argument("--only-flagged", action="store_true")
    p_report.add_argument("--format", choices=("tsv", "jsonl"), default="tsv")
    args = parser.parse_args(argv)

    vault = vault or Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    ledger = Ledger(vault)
    if args.command == "snap":
        return cmd_snap(cfg, ledger, args.path)
    if args.command == "status":
        return cmd_status(cfg, ledger)
    if args.command == "rebuild":
        return cmd_rebuild(cfg, args.yes)
    if args.command == "audit":
        return cmd_audit(
            cfg, ledger, args.path, args.all, args.submitted_only, args.json
        )
    if args.command == "worklist":
        return cmd_worklist(
            cfg, ledger, args.path, args.all, args.submitted_only, args.json, args.broken
        )
    if args.command == "recent":
        return cmd_recent(cfg, ledger, args.limit, args.json)
    if args.command == "reattribute":
        return cmd_reattribute(
            cfg, ledger, args.commits, args.agent, args.reason, args.since,
            args.until, args.path, args.from_agent, args.yes,
        )
    if args.command == "blame":
        return cmd_blame(cfg, ledger, args.path, args.json)
    if args.command == "lineage":
        return cmd_lineage(cfg, ledger, args.path, args.locator, args.json)
    if args.command == "view":
        return cmd_view(cfg, ledger, args.path, args.all, args.open)
    if args.command == "stats":
        return cmd_stats(cfg, ledger, args.since, args.json)
    if args.command == "runs":
        return cmd_runs(cfg, ledger, args.min_tokens, args.json)
    if args.command == "disclose":
        return cmd_disclose(cfg, ledger, args.path, args.all, args.json)
    return cmd_agent_report(
        cfg, ledger, args.path, args.by, args.only_flagged, args.format
    )


if __name__ == "__main__":
    sys.exit(main())
