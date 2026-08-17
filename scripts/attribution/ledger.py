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

    def snapshot(self, rel_path: str, agent_key: str, author: str, capture: str,
                 session: str | None = None) -> str | None:
        add = self._git("add", "--", rel_path, check=False)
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
        return [f":(glob){p}" for p in cfg.scope]

    def catchup(self, cfg: Config, capture: str = "catchup") -> str | None:
        for pathspec in self._scope_pathspecs(cfg):
            add = self._git("add", "-A", "--", pathspec, check=False)
            if add.returncode != 0 and "did not match any files" not in add.stderr:
                raise RuntimeError(f"ledger add failed: {add.stderr.strip()}")
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return None
        msg = self._message("catchup: scope drift", "human", capture, None)
        self._git("commit", f"--author={cfg.agents['human']}", "-m", msg)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def dirty_paths(self, cfg: Config) -> list[str]:
        out = self._git("status", "--porcelain", "-uall", "--",
                        *self._scope_pathspecs(cfg)).stdout
        return sorted(line[3:] for line in out.splitlines() if line)

    def tip(self) -> tuple[str, str] | None:
        r = self._git("log", "-1", "--format=%H %cI", check=False)
        if r.returncode != 0 or not r.stdout.strip():
            return None
        sha, date = r.stdout.strip().split(" ", 1)
        return sha, date
