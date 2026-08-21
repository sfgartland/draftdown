"""Correct the agent recorded against ledger commits.

Attribution is a claim about who wrote what, and claims can be wrong: a hook
that never fired because the session was rooted in a subdirectory, a sweep that
grabbed a concurrent edit from another session.  Both happened on 2026-08-20.

The ledger is append-only by construction, so correcting a record means
rewriting from the earliest corrected commit to the tip.  That is destructive,
so every run refuses to proceed while the watcher could commit underneath it,
saves a backup ref first, and demands explicit confirmation.  Recovery is:

    git --git-dir=.attribution/ledger.git update-ref refs/heads/main <backup>
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.runtime_lock import WatcherLock

BACKUP_PREFIX = "refs/backup/reattribute"


@dataclass(frozen=True)
class Correction:
    commit: str
    path: str
    old_agent: str
    new_agent: str


def _split_identity(identity: str) -> tuple[str, str]:
    """`Severin <human@attribution>` -> (`Severin`, `human@attribution`).

    The reader cross-checks the commit author against the configured identity for
    the agent, so a correction that changes only the trailer would make the
    history unreadable rather than merely wrong.
    """
    name, _, rest = identity.partition("<")
    return name.strip(), rest.rstrip(">").strip()


def _trailer_agent(message: str) -> str | None:
    for line in message.splitlines():
        if line.startswith("Attribution-Agent:"):
            return line.split(":", 1)[1].strip()
    return None


def select_commits(ledger: Ledger, *, since: str | None = None,
                   until: str | None = None, path: str | None = None,
                   from_agent: str | None = None) -> list[str]:
    """Newest-first shas matching the filters, excluding the baseline."""
    args = ["log", "--format=%H"]
    if since:
        args.append(f"--since={since}")
    if until:
        args.append(f"--until={until}")
    if path:
        args += ["--", path]
    result = ledger._git(*args, check=False)
    if result.returncode != 0:
        return []

    matched = []
    for sha in result.stdout.split():
        message = ledger._git("show", "-s", "--format=%B", sha).stdout
        agent = _trailer_agent(message)
        if agent is None or "Attribution-Capture: baseline" in message:
            continue  # never rewrite the baseline; the reader depends on it
        if from_agent and agent != from_agent:
            continue
        matched.append(sha)
    return matched


def reattribute(cfg: Config, commits: list[str], *, agent: str, reason: str,
                confirmed: bool) -> tuple[list[Correction], str]:
    """Rewrite `commits` to record `agent`. Returns (corrections, backup ref)."""
    if agent not in cfg.agents:
        raise ValueError(f"unknown agent {agent!r}; expected one of {sorted(cfg.agents)}")
    if not confirmed:
        raise ValueError(
            "reattribute rewrites ledger history; rerun with --yes"
        )
    if not commits:
        return [], ""

    ledger = Ledger(cfg.vault)
    with WatcherLock(cfg.vault):
        targets = {ledger._git("rev-parse", c).stdout.strip() for c in commits}
        order = ledger._git("rev-list", "--reverse", "HEAD").stdout.split()
        first = next((i for i, sha in enumerate(order) if sha in targets), None)
        if first is None:
            return [], ""

        backup = f"{BACKUP_PREFIX}/{int(time.time())}"
        ledger._git("update-ref", backup, "HEAD")

        name, email = _split_identity(cfg.agents[agent])
        parent = ledger._git("rev-parse", f"{order[first]}^").stdout.strip()
        corrections: list[Correction] = []

        for sha in order[first:]:
            tree = ledger._git("rev-parse", f"{sha}^{{tree}}").stdout.strip()
            meta = ledger._git(
                "show", "-s", "--format=%an%n%ae%n%aI%n%cn%n%ce%n%cI", sha
            ).stdout.strip().split("\n")
            an, ae, ad, cn, ce, cd = meta
            message = ledger._git("show", "-s", "--format=%B", sha).stdout

            if sha in targets:
                old = _trailer_agent(message) or "?"
                if old != agent:
                    message = message.replace(
                        f"Attribution-Agent: {old}", f"Attribution-Agent: {agent}"
                    )
                    message = message.rstrip("\n") + (
                        f"\nAttribution-Correction: was {old}; {reason}\n"
                    )
                    an, ae = name, email
                    subject = message.splitlines()[0]
                    corrections.append(Correction(
                        sha, subject.partition(": ")[2], old, agent
                    ))

            env = {**os.environ,
                   "GIT_AUTHOR_NAME": an, "GIT_AUTHOR_EMAIL": ae,
                   "GIT_AUTHOR_DATE": ad, "GIT_COMMITTER_NAME": cn,
                   "GIT_COMMITTER_EMAIL": ce, "GIT_COMMITTER_DATE": cd}
            parent = subprocess.run(
                ["git", f"--git-dir={ledger.git_dir}", "commit-tree", tree,
                 "-p", parent],
                input=message, capture_output=True, text=True, check=True,
                env=env, cwd=cfg.vault,
            ).stdout.strip()

        ledger._git("update-ref", "refs/heads/main", parent)
        return corrections, backup
