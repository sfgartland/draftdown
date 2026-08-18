"""Shadow git ledger: one commit per edit event, pathspec-scoped, main repo untouched."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from attribution.config import Config

LEDGER_DIR = ".attribution/ledger.git"
_COMMITTER = ("-c", "user.name=Palimpsest", "-c", "user.email=ledger@attribution")


class Ledger:
    def __init__(self, vault: Path):
        self.vault = vault.resolve()
        self.git_dir = self.vault / LEDGER_DIR

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "LC_ALL": "C"}
        return subprocess.run(
            ["git", f"--git-dir={self.git_dir}", f"--work-tree={self.vault}",
             *_COMMITTER, *args],
            # Anchor at the vault root: git resolves pathspecs against the cwd
            # prefix, so scope globs silently match nothing when `attr` is run
            # from a subdirectory of the vault.
            cwd=self.vault,
            capture_output=True, text=True, check=check, env=env,
        )

    def init(self) -> None:
        if (self.git_dir / "HEAD").exists():
            return
        self.git_dir.parent.mkdir(parents=True, exist_ok=True)
        self._git("init", "-b", "main")
        self._git("config", "core.bare", "true")
        self._git("config", "core.worktree", str(self.vault))
        self._git("commit", "--allow-empty", "--author=Palimpsest <ledger@attribution>",
                  "-m", "ledger init")

    def _message(self, title: str, agent_key: str, capture: str,
                 session: str | None) -> str:
        msg = (f"{title}\n\nAttribution-Agent: {agent_key}\n"
               f"Attribution-Capture: {capture}")
        if session:
            msg += f"\nAttribution-Session: {session}"
        return msg

    def snapshot(self, cfg: Config, rel_path: str, agent_key: str, author: str,
                 capture: str, session: str | None = None) -> str | None:
        if not self.has_baseline():
            raise RuntimeError("ledger has no unknown baseline")
        if not cfg.in_scope(cfg.vault / rel_path):
            return None
        args = ["add"]
        if cfg.include_ignored:
            args.append("-f")
        add = self._git(*args, "--", rel_path, check=False)
        if add.returncode != 0:
            return None
        msg = self._message(f"snapshot: {rel_path}", agent_key, capture, session)
        commit = self._git("commit", f"--author={author}", "-m", msg,
                           "--", rel_path, check=False)
        if commit.returncode != 0:
            blob = commit.stdout + commit.stderr
            if "nothing" in blob or "no changes" in blob:
                return None
            raise RuntimeError(f"ledger commit failed: {blob.strip()}")
        return self._git("rev-parse", "HEAD").stdout.strip()

    def _scope_pathspecs(self, cfg: Config) -> list[str]:
        includes = [f":(glob){p}" for p in cfg.scope]
        excludes = [f":(exclude,glob){p}" for p in cfg.exclude]
        return includes + excludes

    def _stage_scope(self, cfg: Config) -> None:
        add = self._git("add", "-A", "--", *self._scope_pathspecs(cfg), check=False)
        if add.returncode != 0 and "did not match any files" not in add.stderr:
            raise RuntimeError(f"ledger add failed: {add.stderr.strip()}")
        current = [cfg.rel(path) for path in cfg.covered_files()]
        for start in range(0, len(current), 100):
            args = ["add"]
            if cfg.include_ignored:
                args.append("-f")
            forced = self._git(
                *args, "--", *current[start:start + 100], check=False
            )
            if forced.returncode != 0:
                raise RuntimeError(f"ledger add failed: {forced.stderr.strip()}")

    def has_baseline(self) -> bool:
        result = self._git("log", "--format=%B%x00", check=False)
        return result.returncode == 0 and any(
            "Attribution-Capture: baseline" in message
            and "Attribution-Agent: unknown" in message
            for message in result.stdout.split("\0")
        )

    def baseline(self, cfg: Config) -> str:
        if self.has_baseline():
            raise RuntimeError("ledger already has an unknown baseline")
        self._stage_scope(cfg)
        msg = self._message(
            "baseline: pre-existing project prose", "unknown", "baseline", None
        )
        self._git(
            "commit", "--allow-empty", f"--author={cfg.agents['unknown']}", "-m", msg
        )
        return self._git("rev-parse", "HEAD").stdout.strip()

    def catchup(self, cfg: Config, capture: str = "catchup") -> str | None:
        if not self.has_baseline():
            raise RuntimeError("ledger has no unknown baseline")
        self._stage_scope(cfg)
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return None
        msg = self._message("catchup: scope drift", "human", capture, None)
        self._git("commit", f"--author={cfg.agents['human']}", "-m", msg)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def dirty_paths(self, cfg: Config) -> list[str]:
        if not self.has_baseline():
            raise RuntimeError("ledger has no unknown baseline")
        out = self._git("status", "--porcelain", "-uall", "-z", "--",
                        *self._scope_pathspecs(cfg)).stdout
        records = out.split("\0")
        changed: set[str] = set()
        i = 0
        while i < len(records):
            record = records[i]
            if not record:
                i += 1
                continue
            status, path = record[:2], record[3:]
            changed.add(path)
            if "R" in status or "C" in status:
                # -z emits the old path as its own record right after a
                # rename/copy entry; consume it so it isn't treated as a
                # separately changed file.
                i += 1
            i += 1
        tracked = {
            path for path in self._git(
                "ls-files", "-z", "--", *self._scope_pathspecs(cfg)
            ).stdout.split("\0") if path
        }
        current = {cfg.rel(path) for path in cfg.covered_files()}
        return sorted(changed | (current - tracked))

    def tip(self) -> tuple[str, str] | None:
        r = self._git("log", "-1", "--format=%H %cI", check=False)
        if r.returncode != 0 or not r.stdout.strip():
            return None
        sha, date = r.stdout.strip().split(" ", 1)
        return sha, date
