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
import time
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # scripts/

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.observer.correlate import attribute

AGENT = "claude"
HEARTBEAT_STALE = 10.0  # seconds; watcher touches every TICK=0.5s
# One Bash call plausibly rewrites a draft or two.  Ten in-scope files dirty at
# once looks like a backlog rather than a single edit, and claiming a backlog for
# the agent is the exact failure this hook exists to prevent -- so decline, loudly.
MAX_SWEEP_FILES = 10
SKIP_LOG = "bash-sweep-skips.log"
MISMATCH_LOG = "observer-mismatches.log"

# A Bash call can write to an in-scope draft without ever naming a file the hook
# can see: a heredoc, `sed -i`, a `python3 - <<PY` script.  Those edits file no
# claim, so the watcher's audit presumption records the agent's prose as the
# author's own.  Detection is deliberately liberal -- a false positive costs one
# `git status`, while a false negative silently misattributes writing.
_NULL_REDIRECTS = ("2>/dev/null", "&>/dev/null", ">/dev/null", "2>&1")
_WRITE_TOKENS = (
    "sed -i", "tee ", "cp ", "mv ", "rm ", "touch ", "install ", "dd ",
    "truncate", "python", "perl", "ruby", "node ", "chmod", "mkdir",
    "git apply", "git checkout", "git restore", "git stash", "git reset",
    "git merge", "git rebase", "git revert", "git commit",
)


def looks_like_a_write(command: str) -> bool:
    stripped = command
    for noise in _NULL_REDIRECTS:
        stripped = stripped.replace(noise, "")
    if ">" in stripped:  # redirection to an actual file, once /dev/null is gone
        return True
    lowered = stripped.lower()
    return any(token in lowered for token in _WRITE_TOKENS)


def paths_named_in(command: str, dirty: list[str]) -> list[str]:
    """Narrow dirty paths to the ones the command actually refers to.

    "Whatever is dirty" cannot tell *which* session dirtied it.  On 2026-08-20 a
    sweep triggered by one session's unrelated Bash call claimed a draft that a
    different session was editing, and recorded 130 words of it against the wrong
    author.  A path the command never names was almost certainly not written by
    that command.  Dropping it means falling back to `human`, which is merely the
    old behaviour -- the safe direction -- whereas claiming it is a fresh lie.

    A command that computes its filenames therefore attributes nothing.  That is
    intended: silence beats a confident wrong answer here.
    """
    named = []
    for rel in dirty:
        if rel in command or PurePosixPath(rel).name in command:
            named.append(rel)
    return named


def _note(vault: Path, message: str, log: str = SKIP_LOG) -> None:
    """Record a declined sweep.

    Kept out of hook-failures.log on purpose: nothing broke, so counting these
    as failures would inflate the number the audit reads as lost confidence.
    """
    try:
        target = vault / ".attribution" / log
        target.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        with target.open("a", encoding="utf-8") as fh:
            fh.write(f"{stamp} {message}\n")
    except Exception:
        pass


def _watcher_is_healthy(vault: Path) -> bool:
    try:
        beat = (vault / ".attribution" / "watcher.heartbeat").stat().st_mtime
    except OSError:
        return False
    return time.time() - beat < HEARTBEAT_STALE


def run_bash_sweep(payload: dict, vault: Path) -> int:
    """Claim in-scope files dirtied by a Bash call for the agent.

    Relies on the watcher holding uncaptured drift at ~zero: with it running,
    anything dirty immediately after a Bash call came from that call.  Both
    guards below fail toward `human`, which is merely the status quo, rather
    than toward crediting the agent with writing it did not do.
    """
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not looks_like_a_write(command):
        return 0

    cfg = Config.load(vault)
    ledger = Ledger(vault)
    if not ledger.has_baseline():
        return 0
    if not _watcher_is_healthy(vault):
        _note(vault, f"skipped, watcher not running: {command[:80]!r}")
        return 0

    dirty = ledger.dirty_paths(cfg)
    if not dirty:
        return 0
    if len(dirty) > MAX_SWEEP_FILES:
        _note(vault, f"skipped, {len(dirty)} files dirty: {command[:80]!r}")
        return 0

    unnamed = [rel for rel in dirty if rel not in paths_named_in(command, dirty)]
    dirty = paths_named_in(command, dirty)
    if unnamed:
        # Left to the audit presumption rather than guessed at.  Worth recording:
        # it marks a window where an agent edit may read as the author's.
        _note(vault, f"left unclaimed, not named by the command: {unnamed}")
    if not dirty:
        return 0

    session = payload.get("session_id")
    claims = Claims(vault)
    for rel in dirty:
        path = cfg.vault / rel
        decided = attribute(cfg, rel, claimed_agent=AGENT)
        if decided.mismatch:
            _note(vault, decided.mismatch, log=MISMATCH_LOG)
        if path.exists():
            claims.write(rel, content_hash(path.read_bytes()), decided.agent, session)
        ledger.snapshot(cfg, rel, decided.agent, cfg.agents[decided.agent],
                        "hook-bash", session, evidence=decided.evidence)
    return 0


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
        if (payload.get("tool_name") or "") == "Bash":
            return run_bash_sweep(payload, vault)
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
        # The hook knows the session and the tool; only the kernel knows who
        # actually wrote. Where both spoke, observation decides and the claim
        # enriches -- and where they disagree, that disagreement is the single
        # most valuable thing this system can tell you, so it is recorded.
        decided = attribute(cfg, rel, claimed_agent=AGENT)
        if decided.mismatch:
            _note(vault, decided.mismatch, log=MISMATCH_LOG)
        Claims(vault).write(rel, digest, decided.agent, session)
        ledger.snapshot(cfg, rel, decided.agent, cfg.agents[decided.agent],
                        "hook", session, evidence=decided.evidence)
        return 0
    except Exception as exc:  # noqa: BLE001 — never break the session
        _beacon(vault, payload, exc)
        return 0


def resolve_vault() -> Path:
    """Find the vault, which is *not* necessarily CLAUDE_PROJECT_DIR.

    A session started inside a subdirectory of the vault -- say the folder of the
    paper being drafted -- gets its own project scope, so CLAUDE_PROJECT_DIR can
    sit several levels below the ledger.  Trusting it blindly is what let every
    agent edit made from a paper's own folder be recorded as the author's own
    writing: the hook resolved a vault with no `.attribution`, failed, and the
    watcher's audit presumption did the rest.  Walk up to the ledger instead, and
    fall back to this file's own location, which is always inside the vault.
    """
    start = os.environ.get("CLAUDE_PROJECT_DIR")
    if start:
        here = Path(start).resolve()
        for candidate in (here, *here.parents):
            if (candidate / ".attribution").is_dir():
                return candidate
    return Path(__file__).resolve().parents[2]


def main() -> int:
    vault = resolve_vault()
    try:
        return run(json.load(sys.stdin), vault)
    except Exception as exc:  # noqa: BLE001 — never break the session
        _beacon(vault, {}, exc)
        return 0


if __name__ == "__main__":
    sys.exit(main())
