# Palimpsest Phase 1 — Capture Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and deploy the Palimpsest capture layer — shadow git ledger, Claude Code hook, human-edit watcher, Codex shim, and the `attr snap`/`attr status` CLI — so every edit to covered draft files is recorded with an author stamp.

**Architecture:** A shadow bare git repo (`.attribution/ledger.git`, worktree = vault root) receives one commit per edit event, author-encoded (`human`/`claude`/`codex`), never touching the main repo. Agent edits are captured exactly by a Claude Code `PostToolUse` hook that writes a content-hash claim then commits; a watchdog-based daemon captures everything else as human after a 2 s debounce, skipping hook-claimed content. Analysis layers (Phases 2–3) are separate plans.

**Tech Stack:** Python ≥3.11 (stdlib `tomllib`; the scripts venv), `watchdog` (watcher only — the hook is stdlib-only), git CLI via subprocess, systemd user service.

**Spec:** `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` (§§2–4, 7 `snap`/`status` rows, 8, 9 Phase 1)

## Global Constraints

- The hook script must be **stdlib-only** (it runs outside the venv via `#!/usr/bin/env python3`).
- All git subprocess calls set `LC_ALL=C` (porcelain-message detection) and pass `--git-dir`/`--work-tree` explicitly; the ledger **never** stages anything without an explicit pathspec.
- Author identities verbatim: `Severin <human@attribution>`, `Claude <claude@attribution>`, `Codex <codex@attribution>`. Trailer keys verbatim: `Attribution-Agent`, `Attribution-Capture`, `Attribution-Session`. Capture values: `hook|watcher|catchup|manual`.
- Constants: debounce `2.0` s; claim TTL `60.0` s; content hash `blake2b(digest_size=16)`.
- The hook must **never** fail the editing session: any error → beacon line appended to `.attribution/hook-failures.log`, exit 0.
- The main repo's working tree is dirty with the user's draft work. Every plan commit stages by **explicit pathspec only** — `git add -A` or bare `git commit -a` are forbidden.
- Nothing in this plan ever commits, stages, or modifies the **main** repo's history beyond the new files listed per task.

## File Structure

```
scripts/attribution/
  __init__.py          # empty package marker
  config.py            # Config dataclass, TOML load, glob scope matching
  ledger.py            # Ledger: shadow-repo init/snapshot/catchup/status
  claims.py            # content_hash, Claims write/consume/gc
  hook_snapshot.py     # Claude Code PostToolUse entry point (stdlib-only, executable)
  watcher_core.py      # pure debounce/attribution logic (no watchdog import)
  watcher.py           # daemon: observers, inotify self-test, heartbeat, main loop
  cli.py               # `attr` argparse CLI: snap, status
  codex-tracked        # bash wrapper: active-agent marker around codex runs
  palimpsest-watcher.service  # systemd user unit (template, installed in Task 9)
scripts/attr           # bash launcher for cli.py via the venv
scripts/tests/attribution/
  conftest.py          # sys.path shim + tmp_vault fixture
  test_config.py  test_ledger.py  test_claims.py  test_hook.py
  test_watcher_core.py  test_integration.py
```

Each module has one responsibility; `watcher_core.py` is deliberately watchdog-free so all attribution logic is unit-testable with a fake clock.

---

### Task 1: Package scaffold and config module

**Files:**
- Create: `scripts/attribution/__init__.py` (empty)
- Create: `scripts/attribution/config.py`
- Create: `scripts/tests/attribution/conftest.py`
- Test: `scripts/tests/attribution/test_config.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `Config.load(vault: Path) -> Config` with fields `vault: Path`, `scope: tuple[str, ...]`, `agents: dict[str, str]`, `thresholds: dict[str, float]`; method `in_scope(path: Path) -> bool`; helper `rel(path: Path) -> str` (posix path relative to vault). The `tmp_vault` pytest fixture (returns a `Path` to a temp vault containing `.attribution/config.toml` with scope `["drafts/**/*.md"]` and a `drafts/` dir).

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/conftest.py`:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # scripts/ on sys.path

import pytest

CONFIG_TOML = '''\
[scope]
paths = ["drafts/**/*.md", "projects/*/term-paper/**/*.md"]

[agents]
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"
'''


@pytest.fixture
def tmp_vault(tmp_path: Path) -> Path:
    (tmp_path / ".attribution").mkdir()
    (tmp_path / ".attribution" / "config.toml").write_text(CONFIG_TOML)
    (tmp_path / "drafts").mkdir()
    return tmp_path
```

`scripts/tests/attribution/test_config.py`:

```python
from pathlib import Path

from attribution.config import Config


def test_load_reads_scope_agents_and_default_thresholds(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.vault == tmp_vault
    assert cfg.scope == ("drafts/**/*.md", "projects/*/term-paper/**/*.md")
    assert cfg.agents["claude"] == "Claude <claude@attribution>"
    assert cfg.thresholds == {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


def test_in_scope_matches_globstar_and_rejects_outside(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "drafts" / "a.md")
    assert cfg.in_scope(tmp_vault / "drafts" / "deep" / "nested" / "a.md")
    assert not cfg.in_scope(tmp_vault / "drafts" / "a.txt")
    assert not cfg.in_scope(tmp_vault / "sources" / "a.md")
    assert not cfg.in_scope(Path("/elsewhere/drafts/a.md"))


def test_single_star_does_not_cross_slashes(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "projects" / "Course X" / "term-paper" / "d.md")
    assert not cfg.in_scope(
        tmp_vault / "projects" / "a" / "b" / "term-paper" / "d.md"
    )  # '*' must not match 'a/b'


def test_rel_returns_posix_relative_path(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.rel(tmp_vault / "drafts" / "a.md") == "drafts/a.md"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution'`

- [ ] **Step 3: Implement**

`scripts/attribution/__init__.py`: empty file.

`scripts/attribution/config.py`:

```python
"""Palimpsest configuration: scope allowlist, agent identities, thresholds."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

DEFAULT_THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


def _glob_to_re(pat: str) -> re.Pattern[str]:
    # Translate a scope glob: '**/' spans directories, '*'/'?' stay within one.
    out, i = [], 0
    while i < len(pat):
        c = pat[i]
        if c == "*":
            if pat.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
            elif pat.startswith("**", i):
                out.append(".*")
                i += 2
            else:
                out.append("[^/]*")
                i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    return re.compile("^" + "".join(out) + "$")


@dataclass(frozen=True)
class Config:
    vault: Path
    scope: tuple[str, ...]
    agents: dict[str, str]
    thresholds: dict[str, float]

    @classmethod
    def load(cls, vault: Path) -> "Config":
        data = tomllib.loads(
            (vault / ".attribution" / "config.toml").read_text(encoding="utf-8")
        )
        return cls(
            vault=vault,
            scope=tuple(data["scope"]["paths"]),
            agents=dict(data["agents"]),
            thresholds={**DEFAULT_THRESHOLDS, **data.get("thresholds", {})},
        )

    def rel(self, path: Path) -> str:
        return str(PurePosixPath(path.resolve().relative_to(self.vault.resolve())))

    def in_scope(self, path: Path) -> bool:
        try:
            rel = self.rel(path)
        except ValueError:
            return False
        return any(_glob_to_re(p).match(rel) for p in self.scope)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_config.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit (pathspec only)**

```bash
git add scripts/attribution/__init__.py scripts/attribution/config.py \
        scripts/tests/attribution/conftest.py scripts/tests/attribution/test_config.py
git commit -m "palimpsest: config module with globstar scope matching"
```

---

### Task 2: Ledger module (shadow git repo)

**Files:**
- Create: `scripts/attribution/ledger.py`
- Test: `scripts/tests/attribution/test_ledger.py`

**Interfaces:**
- Consumes: `Config` (Task 1) — `cfg.scope`, `cfg.agents`, `cfg.vault`.
- Produces: class `Ledger(vault: Path)` with methods `init() -> None` (idempotent; creates bare repo + empty root commit so HEAD always exists), `snapshot(rel_path: str, agent_key: str, author: str, capture: str, session: str | None = None) -> str | None` (commit sha, or None if no content change), `catchup(cfg: Config) -> str | None`, `dirty_paths(cfg: Config) -> list[str]`, `tip() -> tuple[str, str] | None` (sha, iso date). Module constant `LEDGER_DIR = ".attribution/ledger.git"`.

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/test_ledger.py`:

```python
import subprocess

from attribution.config import Config
from attribution.ledger import Ledger


def log_last(ledger):
    r = subprocess.run(
        ["git", f"--git-dir={ledger.git_dir}", "log", "-1", "--format=%an <%ae>%n%B"],
        capture_output=True, text=True, check=True,
    )
    return r.stdout


def test_init_is_idempotent_and_creates_head(tmp_vault):
    led = Ledger(tmp_vault)
    led.init()
    led.init()
    assert led.tip() is not None


def test_snapshot_commits_with_author_and_trailers(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    (tmp_vault / "drafts" / "a.md").write_text("one house\n")
    sha = led.snapshot("drafts/a.md", "claude", cfg.agents["claude"], "hook", "sess-1")
    assert sha
    out = log_last(led)
    assert "Claude <claude@attribution>" in out
    assert "Attribution-Agent: claude" in out
    assert "Attribution-Capture: hook" in out
    assert "Attribution-Session: sess-1" in out


def test_snapshot_noop_when_content_unchanged(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    (tmp_vault / "drafts" / "a.md").write_text("one house\n")
    assert led.snapshot("drafts/a.md", "human", cfg.agents["human"], "watcher")
    assert led.snapshot("drafts/a.md", "human", cfg.agents["human"], "watcher") is None


def test_snapshot_records_deletion(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    (tmp_vault / "drafts" / "a.md").write_text("x\n")
    led.snapshot("drafts/a.md", "human", cfg.agents["human"], "watcher")
    (tmp_vault / "drafts" / "a.md").unlink()
    assert led.snapshot("drafts/a.md", "human", cfg.agents["human"], "watcher")


def test_snapshot_ignores_out_of_scope_untracked_missing_file(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    assert led.snapshot("drafts/never-existed.md", "human", cfg.agents["human"], "watcher") is None


def test_catchup_captures_scope_only_and_reports_drift(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    (tmp_vault / "drafts" / "a.md").write_text("in scope\n")
    (tmp_vault / "outside.md").write_text("out of scope\n")
    assert led.dirty_paths(cfg) == ["drafts/a.md"]
    sha = led.catchup(cfg)
    assert sha
    assert "Attribution-Capture: catchup" in log_last(led)
    assert led.dirty_paths(cfg) == []
    assert led.catchup(cfg) is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution.ledger'`

- [ ] **Step 3: Implement**

`scripts/attribution/ledger.py`:

```python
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
        subprocess.run(["git", "init", "--bare", "-b", "main", str(self.git_dir)],
                       capture_output=True, check=True)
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
            return None  # e.g. never-tracked file already gone
        msg = self._message(f"snapshot: {rel_path}", agent_key, capture, session)
        commit = self._git("commit", f"--author={author}", "-m", msg,
                           "--", rel_path, check=False)
        if commit.returncode != 0:
            blob = commit.stdout + commit.stderr
            # LC_ALL=C porcelain variants: "nothing to commit", "nothing added
            # to commit", "no changes added to commit"
            if "nothing" in blob or "no changes" in blob:
                return None
            raise RuntimeError(f"ledger commit failed: {blob.strip()}")
        return self._git("rev-parse", "HEAD").stdout.strip()

    def _scope_pathspecs(self, cfg: Config) -> list[str]:
        return [f":(glob){p}" for p in cfg.scope]

    def catchup(self, cfg: Config, capture: str = "catchup") -> str | None:
        self._git("add", "-A", "--", *self._scope_pathspecs(cfg))
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return None
        msg = self._message("catchup: scope drift", "human", capture, None)
        self._git("commit", f"--author={cfg.agents['human']}", "-m", msg)
        return self._git("rev-parse", "HEAD").stdout.strip()

    def dirty_paths(self, cfg: Config) -> list[str]:
        # -uall: without it git collapses untracked dirs to "drafts/" and hides files
        out = self._git("status", "--porcelain", "-uall", "--",
                        *self._scope_pathspecs(cfg)).stdout
        return sorted(line[3:] for line in out.splitlines() if line)

    def tip(self) -> tuple[str, str] | None:
        r = self._git("log", "-1", "--format=%H %cI", check=False)
        if r.returncode != 0 or not r.stdout.strip():
            return None
        sha, date = r.stdout.strip().split(" ", 1)
        return sha, date
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit (pathspec only)**

```bash
git add scripts/attribution/ledger.py scripts/tests/attribution/test_ledger.py
git commit -m "palimpsest: shadow git ledger with author-stamped snapshots"
```

---

### Task 3: Claims module

**Files:**
- Create: `scripts/attribution/claims.py`
- Test: `scripts/tests/attribution/test_claims.py`

**Interfaces:**
- Consumes: nothing beyond stdlib.
- Produces: `content_hash(data: bytes) -> str` (blake2b, digest_size=16, hexdigest); class `Claims(vault: Path)` with `write(rel_path: str, digest: str, agent: str, session: str | None) -> None`, `consume(digest: str, now: float | None = None) -> dict | None` (returns and deletes a fresh claim; deletes-and-returns-None if stale), `pending_count() -> int`, `gc(now: float | None = None) -> int`. Constant `TTL = 60.0`.

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/test_claims.py`:

```python
import time

from attribution.claims import TTL, Claims, content_hash


def test_content_hash_is_stable_hex():
    h = content_hash(b"one house")
    assert h == content_hash(b"one house")
    assert len(h) == 32  # blake2b digest_size=16 → 32 hex chars
    assert h != content_hash(b"two trees")


def test_write_then_consume_returns_claim_once(tmp_vault):
    claims = Claims(tmp_vault)
    digest = content_hash(b"abc")
    claims.write("drafts/a.md", digest, "claude", "sess-1")
    claim = claims.consume(digest)
    assert claim["agent"] == "claude"
    assert claim["path"] == "drafts/a.md"
    assert claims.consume(digest) is None  # consumed


def test_stale_claim_is_not_honoured(tmp_vault):
    claims = Claims(tmp_vault)
    digest = content_hash(b"abc")
    claims.write("drafts/a.md", digest, "claude", None)
    assert claims.consume(digest, now=time.time() + TTL + 1) is None


def test_gc_removes_only_stale(tmp_vault):
    claims = Claims(tmp_vault)
    claims.write("drafts/a.md", content_hash(b"old"), "claude", None)
    later = time.time() + TTL + 1
    claims_dir = tmp_vault / ".attribution" / "claims"
    assert len(list(claims_dir.glob("*.json"))) == 1
    assert claims.gc(now=later) == 1
    assert claims.pending_count() == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_claims.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution.claims'`

- [ ] **Step 3: Implement**

`scripts/attribution/claims.py`:

```python
"""Hook→watcher handshake: content-hash claims marking agent-captured changes."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

TTL = 60.0


def content_hash(data: bytes) -> str:
    return hashlib.blake2b(data, digest_size=16).hexdigest()


class Claims:
    def __init__(self, vault: Path):
        self.dir = vault / ".attribution" / "claims"
        self.dir.mkdir(parents=True, exist_ok=True)

    def write(self, rel_path: str, digest: str, agent: str,
              session: str | None) -> None:
        (self.dir / f"{digest}.json").write_text(json.dumps({
            "path": rel_path, "hash": digest, "agent": agent,
            "session": session, "ts": time.time(),
        }), encoding="utf-8")

    def consume(self, digest: str, now: float | None = None) -> dict | None:
        f = self.dir / f"{digest}.json"
        if not f.exists():
            return None
        claim = json.loads(f.read_text(encoding="utf-8"))
        f.unlink(missing_ok=True)
        if (now if now is not None else time.time()) - claim["ts"] > TTL:
            return None
        return claim

    def pending_count(self) -> int:
        return len(list(self.dir.glob("*.json")))

    def gc(self, now: float | None = None) -> int:
        t = now if now is not None else time.time()
        removed = 0
        for f in self.dir.glob("*.json"):
            try:
                if t - json.loads(f.read_text(encoding="utf-8"))["ts"] > TTL:
                    f.unlink(missing_ok=True)
                    removed += 1
            except (ValueError, KeyError):
                f.unlink(missing_ok=True)
                removed += 1
        return removed
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_claims.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit (pathspec only)**

```bash
git add scripts/attribution/claims.py scripts/tests/attribution/test_claims.py
git commit -m "palimpsest: content-hash claims with TTL"
```

---

### Task 4: Claude Code hook

**Files:**
- Create: `scripts/attribution/hook_snapshot.py` (mode 755)
- Modify: `.claude/settings.json` (merge a hooks entry; create the file if absent)
- Test: `scripts/tests/attribution/test_hook.py`

**Interfaces:**
- Consumes: `Config.load`, `Config.in_scope`, `Config.rel` (Task 1); `Ledger.init`, `Ledger.snapshot` (Task 2); `Claims.write`, `content_hash` (Task 3).
- Produces: `run(payload: dict, vault: Path) -> int` (testable core) and `main() -> int` (stdin/env wrapper). Beacon file `.attribution/hook-failures.log`. Hook config in `.claude/settings.json`.

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/test_hook.py`:

```python
import subprocess

from attribution import hook_snapshot
from attribution.claims import Claims, content_hash
from attribution.ledger import Ledger


def payload_for(path, session="sess-1", tool="Edit"):
    return {"tool_name": tool, "session_id": session,
            "tool_input": {"file_path": str(path)}}


def test_in_scope_edit_writes_claim_and_ledger_commit(tmp_vault):
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("agent wrote this\n")
    assert hook_snapshot.run(payload_for(f), tmp_vault) == 0
    led = Ledger(tmp_vault)
    log = subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", "-1", "--format=%an%n%B"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "Claude" in log
    assert "Attribution-Capture: hook" in log
    assert "Attribution-Session: sess-1" in log
    # claim left for the watcher to consume
    assert Claims(tmp_vault).consume(content_hash(f.read_bytes())) is not None


def test_out_of_scope_edit_is_ignored(tmp_vault):
    f = tmp_vault / "outside.md"
    f.write_text("not covered\n")
    assert hook_snapshot.run(payload_for(f), tmp_vault) == 0
    assert Ledger(tmp_vault).tip() is None  # ledger never initialised


def test_payload_without_file_path_is_ignored(tmp_vault):
    assert hook_snapshot.run({"tool_name": "Bash", "tool_input": {}}, tmp_vault) == 0


def test_errors_never_raise_and_leave_beacon(tmp_vault):
    f = tmp_vault / "drafts" / "ghost.md"  # does not exist → read_bytes fails
    assert hook_snapshot.run(payload_for(f), tmp_vault) == 0
    beacon = tmp_vault / ".attribution" / "hook-failures.log"
    assert beacon.exists() and "ghost.md" in beacon.read_text()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_hook.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution.hook_snapshot'`

- [ ] **Step 3: Implement**

`scripts/attribution/hook_snapshot.py` (then `chmod 755` it):

```python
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
        ledger.init()
        Claims(vault).write(rel, digest, AGENT, session)
        ledger.snapshot(rel, AGENT, cfg.agents[AGENT], "hook", session)
        return 0
    except Exception as exc:  # noqa: BLE001 — never break the session
        try:
            beacon = vault / ".attribution" / "hook-failures.log"
            beacon.parent.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().isoformat(timespec="seconds")
            with beacon.open("a", encoding="utf-8") as fh:
                fh.write(f"{stamp} {payload.get('tool_input', {})!r}: {exc!r}\n")
        except OSError:
            pass
        return 0


def main() -> int:
    payload = json.load(sys.stdin)
    vault = Path(os.environ.get("CLAUDE_PROJECT_DIR")
                 or Path(__file__).resolve().parents[2])
    return run(payload, vault)


if __name__ == "__main__":
    sys.exit(main())
```

Merge into `.claude/settings.json` (preserve any existing keys; create the file with exactly this object if it does not exist):

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "\"$CLAUDE_PROJECT_DIR\"/scripts/attribution/hook_snapshot.py",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_hook.py -v && python3 -c "import ast,sys; [print(n.module or n.names[0].name) for n in ast.walk(ast.parse(open('attribution/hook_snapshot.py').read())) if isinstance(n,(ast.Import,ast.ImportFrom))]"`
Expected: 4 passed; the import list contains only stdlib modules and `attribution.*` (which are themselves stdlib-only through Task 3).

- [ ] **Step 5: Commit (pathspec only)**

```bash
chmod 755 scripts/attribution/hook_snapshot.py
git add scripts/attribution/hook_snapshot.py scripts/tests/attribution/test_hook.py .claude/settings.json
git commit -m "palimpsest: Claude Code PostToolUse capture hook"
```

---

### Task 5: Watcher core (pure logic)

**Files:**
- Create: `scripts/attribution/watcher_core.py`
- Test: `scripts/tests/attribution/test_watcher_core.py`

**Interfaces:**
- Consumes: `Config` (Task 1), `Ledger.snapshot` (Task 2), `Claims.consume` + `content_hash` (Task 3).
- Produces: constant `DEBOUNCE = 2.0`; constant `CODEX_MARKER = ".attribution/agent-active-codex"`; class `WatcherCore(cfg: Config, ledger: Ledger, claims: Claims)` with `on_change(rel_path: str, now: float) -> None` and `flush_due(now: float) -> list[str]` (returns rel paths captured this call). Task 6's daemon drives these two methods; nothing else is public.

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/test_watcher_core.py`:

```python
import subprocess

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.watcher_core import DEBOUNCE, WatcherCore


def make_core(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    return WatcherCore(cfg, led, Claims(tmp_vault)), led


def last_author(led):
    return subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", "-1", "--format=%an <%ae>"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def test_debounce_waits_for_quiet_period(tmp_vault):
    core, led = make_core(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    core.on_change("drafts/a.md", now=0.0)
    assert core.flush_due(now=DEBOUNCE - 0.5) == []      # too soon
    core.on_change("drafts/a.md", now=DEBOUNCE - 0.5)    # re-touch resets timer
    assert core.flush_due(now=DEBOUNCE + 0.5) == []
    assert core.flush_due(now=2 * DEBOUNCE) == ["drafts/a.md"]
    assert last_author(led) == "Severin <human@attribution>"


def test_claimed_content_is_not_recaptured_as_human(tmp_vault):
    core, led = make_core(tmp_vault)
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("agent content\n")
    # simulate the hook: claim + agent commit already made
    Claims(tmp_vault).write("drafts/a.md", content_hash(f.read_bytes()), "claude", None)
    led.snapshot("drafts/a.md", "claude", core.cfg.agents["claude"], "hook")
    core.on_change("drafts/a.md", now=0.0)
    core.flush_due(now=DEBOUNCE + 0.1)
    assert last_author(led) == "Claude <claude@attribution>"  # no human commit on top


def test_codex_marker_attributes_to_codex(tmp_vault):
    core, led = make_core(tmp_vault)
    (tmp_vault / ".attribution" / "agent-active-codex").touch()
    (tmp_vault / "drafts" / "a.md").write_text("codex content\n")
    core.on_change("drafts/a.md", now=0.0)
    core.flush_due(now=DEBOUNCE + 0.1)
    assert last_author(led) == "Codex <codex@attribution>"


def test_deletion_is_captured(tmp_vault):
    core, led = make_core(tmp_vault)
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("v1\n")
    core.on_change("drafts/a.md", now=0.0)
    core.flush_due(now=DEBOUNCE + 0.1)
    f.unlink()
    core.on_change("drafts/a.md", now=10.0)
    core.flush_due(now=10.0 + DEBOUNCE + 0.1)
    out = subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", "--format=%s"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert out.splitlines()[0] == "snapshot: drafts/a.md"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_watcher_core.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution.watcher_core'`

- [ ] **Step 3: Implement**

`scripts/attribution/watcher_core.py`:

```python
"""Debounce + attribution decisions for human-side capture. No watchdog imports:
this module is driven by the daemon (real clock) and by tests (fake clock)."""
from __future__ import annotations

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger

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
        if (self.cfg.vault / CODEX_MARKER).exists():
            agent = "codex"
        else:
            agent = "human"
        return self.ledger.snapshot(rel, agent, self.cfg.agents[agent],
                                    "watcher") is not None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_watcher_core.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit (pathspec only)**

```bash
git add scripts/attribution/watcher_core.py scripts/tests/attribution/test_watcher_core.py
git commit -m "palimpsest: watcher core with debounce, claim skip, codex marker"
```

---

### Task 6: Watcher daemon, Codex wrapper, systemd unit

**Files:**
- Create: `scripts/attribution/watcher.py`
- Create: `scripts/attribution/codex-tracked` (mode 755)
- Create: `scripts/attribution/palimpsest-watcher.service`
- Test: manual smoke in Step 4 (the event-loop glue is thin by design; all logic already unit-tested in Tasks 2–5)

**Interfaces:**
- Consumes: `WatcherCore`, `DEBOUNCE` (Task 5); `Ledger.init`, `Ledger.catchup` (Task 2); `Claims.gc` (Task 3); `Config` (Task 1).
- Produces: `python watcher.py [vault]` long-running daemon; heartbeat file `.attribution/watcher.heartbeat` (mtime refreshed every loop tick); `codex-tracked` wrapper; systemd unit template with `@@VAULT@@` placeholder substituted at install (Task 9).

- [ ] **Step 1: Install the watchdog dependency**

The scripts project is uv-managed (`pyproject.toml` + `uv.lock`); do not bare-pip:

```bash
cd scripts && uv add watchdog
.venv/bin/python -c "import watchdog; print(watchdog.__version__)"
```

This updates `pyproject.toml` and `uv.lock` — both go into this task's commit.

- [ ] **Step 2: Implement the daemon**

`scripts/attribution/watcher.py`:

```python
"""Palimpsest watcher daemon: capture human-side edits to covered paths.

Startup: init ledger, catch up drift, self-test inotify (unreliable on the
Windows mount) and fall back to polling. Loop: flush debounced events,
refresh heartbeat, GC stale claims.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from attribution.claims import Claims
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.watcher_core import WatcherCore

TICK = 0.5
GC_EVERY = 300.0


def sd_notify(msg: str) -> None:
    """Ping systemd (Type=notify + WatchdogSec); silently no-op outside systemd."""
    sock_path = os.environ.get("NOTIFY_SOCKET")
    if not sock_path:
        return
    if sock_path.startswith("@"):
        sock_path = "\0" + sock_path[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.connect(sock_path)
            s.send(msg.encode())
    except OSError:
        pass


class _Handler(FileSystemEventHandler):
    def __init__(self, cfg: Config, core: WatcherCore, lock: threading.Lock):
        self.cfg, self.core, self.lock = cfg, core, lock

    def _note(self, raw_path: str) -> None:
        path = Path(raw_path)
        if path.is_dir() or not self.cfg.in_scope(path):
            return
        with self.lock:
            self.core.on_change(self.cfg.rel(path), time.monotonic())

    def on_modified(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_created(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_deleted(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)
        self._note(event.dest_path)


def inotify_works(vault: Path, timeout: float = 2.0) -> bool:
    probe_dir = vault / ".attribution" / "selftest"
    probe_dir.mkdir(parents=True, exist_ok=True)
    seen = threading.Event()

    class Probe(FileSystemEventHandler):
        def on_any_event(self, event: FileSystemEvent) -> None:
            seen.set()

    obs = Observer()
    obs.schedule(Probe(), str(probe_dir))
    obs.start()
    try:
        (probe_dir / "probe").write_text("x")
        return seen.wait(timeout)
    finally:
        obs.stop()
        obs.join()


def main() -> int:
    vault = Path(sys.argv[1]) if len(sys.argv) > 1 \
        else Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    ledger = Ledger(vault)
    ledger.init()
    if ledger.catchup(cfg):
        print("watcher: catch-up snapshot committed", flush=True)

    claims = Claims(vault)
    core = WatcherCore(cfg, ledger, claims)
    lock = threading.Lock()

    if inotify_works(vault):
        observer = Observer()
        print("watcher: inotify mode", flush=True)
    else:
        observer = PollingObserver(timeout=2)
        print("watcher: polling mode (inotify self-test failed)", flush=True)
    observer.schedule(_Handler(cfg, core, lock), str(vault), recursive=True)
    observer.start()
    sd_notify("READY=1")

    heartbeat = vault / ".attribution" / "watcher.heartbeat"
    last_gc = 0.0
    try:
        while True:
            time.sleep(TICK)
            now = time.monotonic()
            with lock:
                for rel in core.flush_due(now):
                    print(f"watcher: captured {rel}", flush=True)
            heartbeat.touch()
            sd_notify("WATCHDOG=1")
            if now - last_gc > GC_EVERY:
                claims.gc()
                last_gc = now
    finally:
        observer.stop()
        observer.join()
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

`scripts/attribution/codex-tracked` (then `chmod 755`):

```bash
#!/usr/bin/env bash
# Run codex with the Palimpsest active-agent marker set, so the watcher
# attributes in-scope changes to Codex instead of human for the run's duration.
set -euo pipefail
VAULT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MARKER="$VAULT/.attribution/agent-active-codex"
mkdir -p "$VAULT/.attribution"
touch "$MARKER"
trap 'rm -f "$MARKER"' EXIT
codex "$@"
```

`scripts/attribution/palimpsest-watcher.service`:

```ini
[Unit]
Description=Palimpsest attribution watcher

[Service]
Type=notify
NotifyAccess=main
ExecStart=@@VAULT@@/scripts/.venv/bin/python @@VAULT@@/scripts/attribution/watcher.py @@VAULT@@
WatchdogSec=30
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

- [ ] **Step 3: Run the full unit suite (regression check)**

Run: `cd scripts && .venv/bin/pytest tests/attribution/ -v`
Expected: all tests from Tasks 1–5 still pass

- [ ] **Step 4: Manual smoke test of the daemon**

```bash
cd scripts && mkdir -p /tmp/palimpsest-smoke/drafts /tmp/palimpsest-smoke/.attribution
cat > /tmp/palimpsest-smoke/.attribution/config.toml <<'EOF'
[scope]
paths = ["drafts/**/*.md"]
[agents]
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"
EOF
.venv/bin/python attribution/watcher.py /tmp/palimpsest-smoke &
WPID=$!; sleep 3
echo "hello" > /tmp/palimpsest-smoke/drafts/a.md; sleep 4
git --git-dir=/tmp/palimpsest-smoke/.attribution/ledger.git log --format='%an %s'
kill $WPID
```

Expected: log shows `Severin snapshot: drafts/a.md` (plus the `Palimpsest ledger init` root commit), and the daemon printed either `inotify mode` or `polling mode`.

- [ ] **Step 5: Commit (pathspec only)**

```bash
chmod 755 scripts/attribution/codex-tracked
git add scripts/attribution/watcher.py scripts/attribution/codex-tracked \
        scripts/attribution/palimpsest-watcher.service \
        scripts/pyproject.toml scripts/uv.lock
git commit -m "palimpsest: watcher daemon with polling fallback, codex wrapper, systemd unit"
```

---

### Task 7: `attr` CLI — snap and status

**Files:**
- Create: `scripts/attribution/cli.py`
- Create: `scripts/attr` (mode 755)
- Test: `scripts/tests/attribution/test_cli.py`

**Interfaces:**
- Consumes: `Config` (Task 1), `Ledger` (Task 2), `Claims.pending_count` (Task 3).
- Produces: `attr snap [path]` (path → single-file human/manual snapshot; no path → whole-scope catchup with capture `manual`), `attr status` (ledger tip, drift list, heartbeat age, pending claims, hook-failure tail). Entry: `main(argv: list[str] | None = None, vault: Path | None = None) -> int`. Phase 2 extends this same `cli.py` with `audit`/`blame`/`stats`/`report`/`view`.

- [ ] **Step 1: Write the failing tests**

`scripts/tests/attribution/test_cli.py`:

```python
from attribution.cli import main
from attribution.ledger import Ledger


def test_snap_path_snapshots_as_human_manual(tmp_vault, capsys):
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap", "drafts/a.md"], vault=tmp_vault) == 0
    tip = Ledger(tmp_vault).tip()
    assert tip is not None


def test_snap_no_args_runs_scope_catchup(tmp_vault):
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    (tmp_vault / "drafts" / "b.md").write_text("v2\n")
    assert main(["snap"], vault=tmp_vault) == 0
    led = Ledger(tmp_vault)
    from attribution.config import Config
    assert led.dirty_paths(Config.load(tmp_vault)) == []


def test_status_reports_drift_and_no_watcher(tmp_vault, capsys):
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap"], vault=tmp_vault) == 0   # init ledger + baseline
    (tmp_vault / "drafts" / "b.md").write_text("new, uncaptured\n")
    assert main(["status"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "drafts/b.md" in out           # drift listed
    assert "watcher: not running" in out  # no heartbeat file
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'attribution.cli'`

- [ ] **Step 3: Implement**

`scripts/attribution/cli.py`:

```python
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

HEARTBEAT_STALE = 10.0  # seconds; watcher touches every TICK=0.5s


def cmd_snap(cfg: Config, ledger: Ledger, path: str | None) -> int:
    ledger.init()
    if path is None:
        sha = ledger.catchup(cfg, capture="manual")
        print(f"catchup: {sha or 'nothing to capture'}")
        return 0
    target = (cfg.vault / path).resolve()
    if not cfg.in_scope(target):
        print(f"error: {path} is not in scope", file=sys.stderr)
        return 2
    sha = ledger.snapshot(cfg.rel(target), "human", cfg.agents["human"], "manual")
    print(f"snapshot: {sha or 'no content change'}")
    return 0


def cmd_status(cfg: Config, ledger: Ledger) -> int:
    tip = ledger.tip()
    print(f"ledger tip: {tip[0][:12]} ({tip[1]})" if tip else "ledger: not initialised")

    hb = cfg.vault / ".attribution" / "watcher.heartbeat"
    if hb.exists() and time.time() - hb.stat().st_mtime < HEARTBEAT_STALE:
        print("watcher: running")
    else:
        print("watcher: not running")

    drift = ledger.dirty_paths(cfg) if tip else []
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
    return 0


def main(argv: list[str] | None = None, vault: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attr", description="Palimpsest attribution")
    sub = parser.add_subparsers(dest="command", required=True)
    p_snap = sub.add_parser("snap", help="force a human/manual snapshot")
    p_snap.add_argument("path", nargs="?", default=None)
    sub.add_parser("status", help="capture-layer health")
    args = parser.parse_args(argv)

    vault = vault or Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    ledger = Ledger(vault)
    if args.command == "snap":
        return cmd_snap(cfg, ledger, args.path)
    return cmd_status(cfg, ledger)


if __name__ == "__main__":
    sys.exit(main())
```

`scripts/attr` (then `chmod 755`):

```bash
#!/usr/bin/env bash
SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHONPATH="$SCRIPTS_DIR" exec "$SCRIPTS_DIR/.venv/bin/python" -m attribution.cli "$@"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_cli.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit (pathspec only)**

```bash
chmod 755 scripts/attr
git add scripts/attribution/cli.py scripts/attr scripts/tests/attribution/test_cli.py
git commit -m "palimpsest: attr CLI with snap and status"
```

---

### Task 8: End-to-end integration test

**Files:**
- Test: `scripts/tests/attribution/test_integration.py`

**Interfaces:**
- Consumes: everything from Tasks 1–5 and 7 (the daemon's glue from Task 6 is exercised manually; here the hook and watcher-core are driven directly, which covers the full attribution logic deterministically).
- Produces: a regression test of the agreed session story: hook-captured agent edit → human revision → deletion → catchup.

- [ ] **Step 1: Write the test (it should pass immediately — this is an integration regression net, not TDD of new code)**

`scripts/tests/attribution/test_integration.py`:

```python
import subprocess

from attribution import hook_snapshot
from attribution.claims import Claims
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.watcher_core import DEBOUNCE, WatcherCore


def history(led):
    out = subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", "--reverse",
         "--format=%an|%(trailers:key=Attribution-Capture,valueonly)"],
        capture_output=True, text=True, check=True,
    ).stdout
    return [tuple(l.split("|")) for l in out.splitlines() if l and "|" in l]


def test_full_session_story(tmp_vault):
    cfg = Config.load(tmp_vault)
    f = tmp_vault / "drafts" / "paper.md"

    # 1. Agent writes a paragraph (hook fires)
    f.write_text("The soul is the first actuality of a natural body.\n")
    hook_snapshot.run({"tool_name": "Write", "session_id": "s1",
                       "tool_input": {"file_path": str(f)}}, tmp_vault)

    # 2. Watcher sees the same change on disk — must NOT double-capture
    led = Ledger(tmp_vault)
    core = WatcherCore(cfg, led, Claims(tmp_vault))
    core.on_change("drafts/paper.md", now=0.0)
    core.flush_due(now=DEBOUNCE + 0.1)

    # 3. Human revises in Helix (no claim)
    f.write_text("The soul, Aristotle argues, is the body's first actuality.\n")
    core.on_change("drafts/paper.md", now=10.0)
    core.flush_due(now=10.0 + DEBOUNCE + 0.1)

    # 4. Human edits while watcher is down; catchup on restart
    f.write_text("The soul, Aristotle argues, is actuality of the organic body.\n")
    led.catchup(cfg)

    authors = history(led)
    assert authors == [
        ("Palimpsest", ""),           # ledger init
        ("Claude", "hook"),           # step 1 — and nothing from step 2
        ("Severin", "watcher"),       # step 3
        ("Severin", "catchup"),       # step 4
    ]
```

- [ ] **Step 2: Run the full suite**

Run: `cd scripts && .venv/bin/pytest tests/attribution/ -v`
Expected: all tests pass, including the new integration test

- [ ] **Step 3: Commit (pathspec only)**

```bash
git add scripts/tests/attribution/test_integration.py
git commit -m "palimpsest: end-to-end capture integration test"
```

---

### Task 9: Deployment to the live vault

**Files:**
- Create: `.attribution/config.toml` (vault root — the real scope)
- Modify: `.gitignore` (vault root — append three lines)
- Create: `~/.config/systemd/user/palimpsest-watcher.service` (from the Task 6 template)

**Interfaces:**
- Consumes: everything; this task turns the system on.
- Produces: a live, verified capture layer.

- [ ] **Step 1: Write the real config**

`.attribution/config.toml`:

```toml
[scope]
paths = [
  "projects/Research Paper/drafts/**/*.md",
  "projects/*/term-paper/**/*.md",
  "projects/*/final-paper/**/*.md",
  "projects/*/final-exam/**/*.md",
]

[agents]
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"

[thresholds]
surv  = 0.20
edit  = 0.50
vocab = 0.50
```

- [ ] **Step 2: Append to the main repo's `.gitignore`**

```
.attribution/ledger.git/
.attribution/cache/
.attribution/claims/
```

Also add `.attribution/selftest/` and the runtime files:

```
.attribution/selftest/
.attribution/watcher.heartbeat
.attribution/hook-failures.log
.attribution/agent-active-codex
```

- [ ] **Step 3: Install and start the watcher service**

```bash
VAULT="$HOME/windows/Users/sfgar/Documents/Study/_Zettlekasten"
mkdir -p ~/.config/systemd/user
sed "s|@@VAULT@@|$VAULT|g" \
    "$VAULT/scripts/attribution/palimpsest-watcher.service" \
    > ~/.config/systemd/user/palimpsest-watcher.service
systemctl --user daemon-reload
systemctl --user enable --now palimpsest-watcher
sleep 5 && systemctl --user status palimpsest-watcher --no-pager | head -5
journalctl --user -u palimpsest-watcher -n 5 --no-pager
```

Expected: service active; journal shows `inotify mode` or `polling mode`, and a `catch-up snapshot committed` line (the baseline commit of all covered drafts).

- [ ] **Step 4: Live verification (scratch file — never touch real drafts)**

```bash
cd "$HOME/windows/Users/sfgar/Documents/Study/_Zettlekasten"
scripts/attr status
SMOKE="projects/Research Paper/drafts/palimpsest-smoke.md"
echo "capture check" > "$SMOKE"; sleep 5
git --git-dir=.attribution/ledger.git log -1 --format='%an | %s'
rm "$SMOKE"; sleep 5
git --git-dir=.attribution/ledger.git log -2 --format='%an | %s'
scripts/attr status
```

Expected: after the write, newest ledger commit is `Severin | snapshot: projects/Research Paper/drafts/palimpsest-smoke.md`; after the delete, a second Severin snapshot for the same path (deletion captured). Final `attr status`: `watcher: running`, zero drift, zero pending claims, zero hook failures.

- [ ] **Step 5: Verify hook capture in a real Claude Code session** (user-assisted)

In a Claude Code session in the vault, ask for a trivial edit to a covered draft file, then run `scripts/attr status` and `git --git-dir=.attribution/ledger.git log -1 --format='%an %(trailers)'`. Expected: a `Claude` commit with `Attribution-Capture: hook`, and the watcher did not add a duplicate human commit for the same content. Revert the trivial edit afterward (it will be captured as a Severin snapshot — correct behavior).

- [ ] **Step 6: Check installed Codex hook support** (decision point from spec §4.3)

Run `codex --help` and check current Codex CLI docs for post-edit hook support. If hooks exist: implement the equivalent of Task 4 for Codex (same claim + snapshot calls, `AGENT = "codex"`) as a follow-up task. If not: `codex-tracked` (Task 6) is the interface — add a shell alias `alias codex=codex-tracked` note to the user.

- [ ] **Step 7: Commit deployment files (pathspec only)**

```bash
git add .attribution/config.toml .gitignore
git commit -m "palimpsest: live capture config and ignores"
```

---

## Verification of the Whole Phase

After Task 9, the acceptance test for Phase 1 is a normal working day: edit drafts in Helix, run a Claude session, then `scripts/attr status` — expect running watcher, zero drift, zero stale claims, zero hook failures, and `git --git-dir=.attribution/ledger.git log` reading as an interleaved, correctly-attributed session history. Phase 2 (origin engine: graph, `attr audit`, `attr blame`, `attr stats`, viewer blame mode) gets its own plan on top of this ledger.
