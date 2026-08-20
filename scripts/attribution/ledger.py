"""Shadow git ledger: one commit per edit event, pathspec-scoped, main repo untouched."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from attribution.config import Config

LEDGER_DIR = ".attribution/ledger.git"
_COMMITTER = ("-c", "user.name=Palimpsest", "-c", "user.email=ledger@attribution")

# A git write killed mid-operation leaves `index.lock` behind with no holder, and
# every later write then fails identically -- git cannot tell an abandoned lock
# from a live one, so it refuses both.  On 2026-08-19 a suspend/resume thrash loop
# froze the watcher through systemd's deadlines; one of the resulting kills landed
# mid-`git add` and turned a transient power event into 17 hours of silent capture
# loss and 5,815 identical crash-restarts.  See
# docs/superpowers/handoffs/2026-08-19-watcher-crashloop-diagnosis.md.  Only a
# lock older than any plausible in-flight operation is treated as abandoned.
_INDEX_LOCK_STALE_SECONDS = 300


class Ledger:
    def __init__(self, vault: Path):
        self.vault = vault.resolve()
        self.git_dir = self.vault / LEDGER_DIR

    def _run_git(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "LC_ALL": "C"}
        return subprocess.run(
            ["git", f"--git-dir={self.git_dir}", f"--work-tree={self.vault}",
             *_COMMITTER, *args],
            # Anchor at the vault root: git resolves pathspecs against the cwd
            # prefix, so scope globs silently match nothing when `attr` is run
            # from a subdirectory of the vault.
            cwd=self.vault,
            capture_output=True, text=True, check=False, env=env,
        )

    def clear_stale_index_lock(self) -> bool:
        """Drop an abandoned `index.lock`; True when one was actually removed.

        Deliberately age-gated rather than unconditional: a lock younger than
        the threshold may belong to a git process that is still running, and
        deleting that one would corrupt a live write.
        """
        lock = self.git_dir / "index.lock"
        try:
            age = time.time() - lock.stat().st_mtime
        except OSError:
            return False
        if age < _INDEX_LOCK_STALE_SECONDS:
            return False
        try:
            lock.unlink()
        except OSError:
            return False
        print(f"ledger: cleared abandoned index.lock (age {age:.0f}s)", flush=True)
        return True

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = self._run_git(*args)
        if (
            result.returncode != 0
            and "index.lock" in result.stderr
            and self.clear_stale_index_lock()
        ):
            result = self._run_git(*args)
        if check and result.returncode != 0:
            raise subprocess.CalledProcessError(
                result.returncode, result.args, result.stdout, result.stderr
            )
        return result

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
                 session: str | None, evidence: str = "presumed") -> str:
        # Evidence records how the attribution was established, not what it is.
        # Degradation then shows up in the data instead of only in a log, which
        # is the difference between the 2026-08-19 outage being noticed and not.
        msg = (f"{title}\n\nAttribution-Agent: {agent_key}\n"
               f"Attribution-Capture: {capture}\n"
               f"Attribution-Evidence: {evidence}")
        if session:
            msg += f"\nAttribution-Session: {session}"
        return msg

    def snapshot(self, cfg: Config, rel_path: str, agent_key: str, author: str,
                 capture: str, session: str | None = None,
                 evidence: str = "presumed") -> str | None:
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
        msg = self._message(f"snapshot: {rel_path}", agent_key, capture, session,
                            evidence)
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

    # Prose here lives one paragraph to a line, so git's line-based `--numstat`
    # says almost nothing about an edit: rewording an entire paragraph reads as
    # +1/-1.  Word-level counts are the unit the author actually works in.
    # Commits touching more than this many files are summarised by file count
    # instead -- a catch-up can span the whole scope, and word-diffing that on a
    # tray poll would be gratuitous.
    _WORD_COUNT_FILE_LIMIT = 5

    def recent(self, limit: int = 5) -> list[dict[str, object]]:
        """Most recent snapshots, newest first, with word-level edit sizes."""
        # `separator=` suppresses the newline git otherwise appends to each
        # trailer value, which would split the header line mid-record.
        fields = ("%H", "%at", "%an",
                  "%(trailers:key=Attribution-Agent,valueonly,separator=)",
                  "%(trailers:key=Attribution-Evidence,valueonly,separator=)")
        fmt = "%x01" + "%x1f".join(fields)
        log = self._git("log", f"-{limit}", f"--format={fmt}", "--name-only",
                        check=False)
        if log.returncode != 0:
            return []

        edits: list[dict[str, object]] = []
        for chunk in log.stdout.split("\x01"):
            if not chunk.strip():
                continue
            head, _, rest = chunk.partition("\n")
            parts = head.split("\x1f")
            if len(parts) < 5:
                continue
            commit, epoch, author, agent, evidence = (p.strip() for p in parts[:5])
            paths = [line for line in rest.splitlines() if line.strip()]
            edit: dict[str, object] = {
                "commit": commit,
                "epoch": int(epoch) if epoch.isdigit() else 0,
                "author": author,
                "agent": agent or "unknown",
                "evidence": evidence or "presumed",
                "paths": paths,
            }
            edit.update(self._word_delta(commit, paths))
            edits.append(edit)
        return edits

    def _word_delta(self, commit: str, paths: list[str]) -> dict[str, object]:
        if not paths or len(paths) > self._WORD_COUNT_FILE_LIMIT:
            return {"added": None, "removed": None}
        shown = self._git("show", "--word-diff=porcelain", "--unified=0",
                          "--format=", commit, "--", *paths, check=False)
        if shown.returncode != 0:
            return {"added": None, "removed": None}
        added = removed = 0
        for line in shown.stdout.splitlines():
            # Porcelain word-diff emits one line per changed *chunk*, not per
            # word -- `+one careful and load-bearing` is a single line holding
            # four words -- so the words within each chunk have to be counted.
            # Everything else is diff furniture (`+++`, `---`, `@@`, `~`).
            if line.startswith("+") and not line.startswith("+++"):
                added += len(line[1:].split())
            elif line.startswith("-") and not line.startswith("---"):
                removed += len(line[1:].split())
        return {"added": added, "removed": removed}

    def tip(self) -> tuple[str, str] | None:
        r = self._git("log", "-1", "--format=%H %cI", check=False)
        if r.returncode != 0 or not r.stdout.strip():
            return None
        sha, date = r.stdout.strip().split(" ", 1)
        return sha, date
