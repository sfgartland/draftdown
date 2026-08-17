# Palimpsest Unknown Baseline Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild Palimpsest from an honest unknown baseline containing every Markdown file under `projects/` except `_Archive`, then capture tracked, untracked, and ignored Markdown changes without traversing the archive.

**Architecture:** Extend the scope policy with exclusions and filesystem enumeration, then make ledger initialization and baseline creation separate states so no pre-existing prose can silently become human. A process lock serializes the watcher and destructive rebuild; the watcher observes `projects/` shallowly plus each allowed project subtree, while the ledger force-adds covered ignored files through path-scoped operations. The live ledger is discarded only after code, tests, configuration, and an exact baseline manifest have been prepared.

**Tech Stack:** Python 3.11+, stdlib (`argparse`, `fcntl`, `pathlib`, `shutil`, `subprocess`, `tomllib`), watchdog, shadow Git repository, pytest, systemd user service.

**Spec:** `docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md` (§§3–4, 8, 9 Phase 1)

## Global Constraints

- Covered content is every lowercase-extension `.md` file beneath `projects/`, whether main-repo tracked, untracked, or ignored.
- Everything beneath `projects/_Archive/` is excluded from baseline, capture, drift, analysis input, and reports.
- The existing `.attribution/ledger.git` is discarded without backup only during Task 6 after explicit manifest and service checks.
- The baseline identity is exactly `Unknown <unknown@attribution>` with trailers `Attribution-Agent: unknown` and `Attribution-Capture: baseline`.
- Post-baseline capture identities remain `Severin <human@attribution>`, `Claude <claude@attribution>`, and `Codex <codex@attribution>`.
- The main repo's unrelated tracked and untracked changes must never be staged, committed, overwritten, or deleted.
- All Git staging is path-scoped; no unscoped `git add -A` is permitted.
- A missing or baseline-less ledger is an initialization error for hooks, watcher startup, catch-up, and manual snapshots.
- Hook errors continue to append `.attribution/hook-failures.log` and return zero so an editing session is never broken.
- The watcher must issue `READY=1` only after all allowed roots are registered, and startup must not recurse into `projects/_Archive/`.

## File Structure

```text
scripts/attribution/
  config.py          # include/exclude policy and covered-files enumeration
  ledger.py          # staging, baseline state, snapshots, catch-up, drift
  runtime_lock.py    # non-blocking exclusive watcher/rebuild lock
  rebuild.py         # explicit destructive reset and unknown baseline creation
  cli.py             # rebuild command and baseline-aware snap/status
  hook_snapshot.py   # baseline-aware, ignored-file-safe agent capture
  watcher_core.py    # baseline-aware, ignored-file-safe human/Codex capture
  watcher.py         # shallow parent watch + dynamic allowed subtree watches
scripts/tests/attribution/
  conftest.py
  test_config.py
  test_ledger.py
  test_runtime_lock.py
  test_rebuild.py
  test_cli.py
  test_hook.py
  test_watcher_core.py
  test_watcher.py
  test_integration.py
.attribution/config.toml
.gitignore
```

`config.py` owns all path-policy decisions. `ledger.py` consumes that policy but never invents paths. `runtime_lock.py` has no service or ledger knowledge. `rebuild.py` is the only production module allowed to delete ledger state. `watcher.py` owns observer topology; `watcher_core.py` remains watchdog-free.

---

### Task 1: Filesystem Scope Policy

**Files:**
- Modify: `scripts/attribution/config.py`
- Modify: `scripts/tests/attribution/conftest.py`
- Modify: `scripts/tests/attribution/test_config.py`

**Interfaces:**
- Consumes: `.attribution/config.toml`.
- Produces: `Config.exclude: tuple[str, ...]`, `Config.include_ignored: bool`, `Config.matching: dict[str, int]`, `Config.in_scope(path: Path) -> bool`, `Config.excludes_subtree(path: Path) -> bool`, and `Config.covered_files() -> tuple[Path, ...]` returning resolved, sorted existing files.

- [ ] **Step 1: Extend the shared test configuration**

Change `CONFIG_TOML` in `conftest.py` to include the unknown identity, exclusion, ignored-file policy, and matching threshold:

```toml
[scope]
paths = ["drafts/**/*.md", "projects/**/*.md"]
exclude = ["projects/_Archive/**"]
include_ignored = true

[agents]
unknown = "Unknown <unknown@attribution>"
human = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex = "Codex <codex@attribution>"

[matching]
copy_min_tokens = 12
```

- [ ] **Step 2: Write failing scope tests**

Add tests that assert exclusion wins and enumeration includes ordinary and ignored-looking files without consulting the main Git index:

```python
def test_exclusion_wins_over_inclusion(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "projects" / "Course" / "paper.md")
    assert not cfg.in_scope(tmp_vault / "projects" / "_Archive" / "old.md")
    assert cfg.excludes_subtree(tmp_vault / "projects" / "_Archive")
    assert not cfg.excludes_subtree(tmp_vault / "projects" / "Course")


def test_covered_files_enumerates_existing_markdown_only(tmp_vault):
    for rel in (
        "drafts/a.md",
        "drafts/generated.md",
        "projects/Course/root.md",
        "projects/_Archive/old.md",
    ):
        path = tmp_vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rel, encoding="utf-8")
    (tmp_vault / "drafts" / "not-markdown.txt").write_text("x", encoding="utf-8")
    cfg = Config.load(tmp_vault)
    assert [cfg.rel(path) for path in cfg.covered_files()] == [
        "drafts/a.md",
        "drafts/generated.md",
        "projects/Course/root.md",
    ]
    assert cfg.include_ignored is True
    assert cfg.matching == {"copy_min_tokens": 12}
```

- [ ] **Step 3: Run the tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_config.py -q`

Expected: failures for missing `exclude`, `include_ignored`, `matching`, or `covered_files`.

- [ ] **Step 4: Implement exclusion and filesystem enumeration**

Extend `Config` with defaults that preserve compatibility for older test configs:

```python
DEFAULT_MATCHING = {"copy_min_tokens": 12}

@dataclass(frozen=True)
class Config:
    vault: Path
    scope: tuple[str, ...]
    exclude: tuple[str, ...]
    include_ignored: bool
    agents: dict[str, str]
    thresholds: dict[str, float]
    matching: dict[str, int]

    def in_scope(self, path: Path) -> bool:
        try:
            rel = self.rel(path)
        except ValueError:
            return False
        included = any(_glob_to_re(pattern).match(rel) for pattern in self.scope)
        excluded = any(_glob_to_re(pattern).match(rel) for pattern in self.exclude)
        return included and not excluded

    def covered_files(self) -> tuple[Path, ...]:
        files = {
            path.resolve()
            for pattern in self.scope
            for path in self.vault.glob(pattern)
            if path.is_file() and self.in_scope(path)
        }
        return tuple(sorted(files, key=lambda path: self.rel(path)))

    def excludes_subtree(self, path: Path) -> bool:
        probe = path / "__palimpsest_probe__.md"
        try:
            rel = self.rel(probe)
        except ValueError:
            return True
        return any(_glob_to_re(pattern).match(rel) for pattern in self.exclude)
```

In `load`, read `scope_data = data["scope"]`, use `tuple(scope_data.get("exclude", ()))`, `bool(scope_data.get("include_ignored", False))`, and merge `DEFAULT_MATCHING` with `data.get("matching", {})`.

- [ ] **Step 5: Run focused and existing attribution tests**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_config.py tests/attribution/test_ledger.py -q`

Expected: all tests pass; ledger tests remain unchanged at this boundary.

- [ ] **Step 6: Commit the policy unit**

```bash
git add scripts/attribution/config.py scripts/tests/attribution/conftest.py scripts/tests/attribution/test_config.py
git commit -m "feat: add excluded filesystem attribution scope"
```

---

### Task 2: Unknown Baseline and Ignored-File Ledger Staging

**Files:**
- Modify: `scripts/attribution/ledger.py`
- Modify: `scripts/tests/attribution/test_ledger.py`

**Interfaces:**
- Consumes: `Config.covered_files()`, `Config.scope`, `Config.exclude`, and `Config.include_ignored` from Task 1.
- Produces: `Ledger.has_baseline() -> bool`, `Ledger.baseline(cfg: Config) -> str`, `Ledger.snapshot(cfg: Config, rel_path: str, agent_key: str, author: str, capture: str, session: str | None = None) -> str | None`; `Ledger.catchup` and `Ledger.dirty_paths` require an existing baseline.

- [ ] **Step 1: Add a test helper that initializes an empty unknown baseline**

Add to `test_ledger.py`:

```python
def initialized_ledger(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    return cfg, ledger
```

Update existing snapshot tests to pass `cfg` as the first `snapshot` argument and use `initialized_ledger` where ordinary post-baseline capture is intended.

- [ ] **Step 2: Write failing baseline and staging tests**

Add tests for exact metadata, exclusions, ignored-file force-add, deletions, and refusal before baseline:

```python
def test_baseline_is_unknown_and_contains_all_covered_files(tmp_vault):
    cfg = Config.load(tmp_vault)
    included = tmp_vault / "projects" / "Course" / "paper.md"
    ignored = tmp_vault / "projects" / "Course" / "generated.md"
    archived = tmp_vault / "projects" / "_Archive" / "old.md"
    for path in (included, ignored, archived):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(path.name, encoding="utf-8")
    (tmp_vault / ".gitignore").write_text("generated.md\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    sha = ledger.baseline(cfg)
    assert sha and ledger.has_baseline()
    out = log_last(ledger)
    assert "Unknown <unknown@attribution>" in out
    assert "Attribution-Agent: unknown" in out
    assert "Attribution-Capture: baseline" in out
    tree = ledger._git("ls-tree", "-r", "--name-only", "HEAD").stdout.splitlines()
    assert "projects/Course/paper.md" in tree
    assert "projects/Course/generated.md" in tree
    assert "projects/_Archive/old.md" not in tree


def test_catchup_requires_baseline(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    with pytest.raises(RuntimeError, match="unknown baseline"):
        ledger.catchup(cfg)


def test_catchup_discovers_new_ignored_markdown(tmp_vault):
    cfg, ledger = initialized_ledger(tmp_vault)
    (tmp_vault / ".gitignore").write_text("generated.md\n", encoding="utf-8")
    path = tmp_vault / "projects" / "Course" / "generated.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("generated", encoding="utf-8")
    assert ledger.dirty_paths(cfg) == ["projects/Course/generated.md"]
    assert ledger.catchup(cfg)
    assert cfg.rel(path) in ledger._git("ls-tree", "-r", "--name-only", "HEAD").stdout
```

- [ ] **Step 3: Run the ledger tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger.py -q`

Expected: failures for missing baseline APIs and changed snapshot signature.

- [ ] **Step 4: Implement baseline detection and path-scoped staging**

Add these internal operations to `Ledger`:

```python
def has_baseline(self) -> bool:
    result = self._git("log", "--format=%B%x00", check=False)
    return result.returncode == 0 and any(
        "Attribution-Capture: baseline" in message
        and "Attribution-Agent: unknown" in message
        for message in result.stdout.split("\0")
    )

def _scope_pathspecs(self, cfg: Config) -> list[str]:
    includes = [f":(glob){pattern}" for pattern in cfg.scope]
    excludes = [f":(exclude,glob){pattern}" for pattern in cfg.exclude]
    return includes + excludes

def _stage_scope(self, cfg: Config) -> None:
    result = self._git("add", "-A", "--", *self._scope_pathspecs(cfg), check=False)
    if result.returncode != 0 and "did not match any files" not in result.stderr:
        raise RuntimeError(f"ledger add failed: {result.stderr.strip()}")
    current = [cfg.rel(path) for path in cfg.covered_files()]
    for start in range(0, len(current), 100):
        args = ["add"]
        if cfg.include_ignored:
            args.append("-f")
        forced = self._git(*args, "--", *current[start:start + 100], check=False)
        if forced.returncode != 0:
            raise RuntimeError(f"ledger add failed: {forced.stderr.strip()}")
```

`baseline` must require `cfg.agents["unknown"]`, refuse a second baseline, call `_stage_scope`, and commit with `--allow-empty`, title `baseline: pre-existing project prose`, author unknown, and the two exact trailers. `snapshot` must require the baseline, reject paths outside `cfg.in_scope`, use `git add -f` only when `include_ignored` is true, and retain the current no-change behavior. `catchup` and `dirty_paths` must raise `RuntimeError("ledger has no unknown baseline")` when `has_baseline()` is false; catch-up uses `_stage_scope` before its human commit. `dirty_paths` unions pathspec-scoped Git status with `covered_files() - ledger ls-files`, so new ignored Markdown is visible before staging.

- [ ] **Step 5: Run ledger and integration tests**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_ledger.py tests/attribution/test_integration.py -q`

Expected: ledger tests pass; integration failures are limited to callers that still need the Task 4 signature/baseline update.

- [ ] **Step 6: Commit the ledger unit**

```bash
git add scripts/attribution/ledger.py scripts/tests/attribution/test_ledger.py
git commit -m "feat: create explicit unknown attribution baseline"
```

---

### Task 3: Exclusive Runtime Lock and Destructive Rebuild Command

**Files:**
- Create: `scripts/attribution/runtime_lock.py`
- Create: `scripts/attribution/rebuild.py`
- Create: `scripts/tests/attribution/test_runtime_lock.py`
- Create: `scripts/tests/attribution/test_rebuild.py`
- Modify: `scripts/attribution/cli.py`
- Modify: `scripts/tests/attribution/test_cli.py`

**Interfaces:**
- Consumes: `Ledger.init()` and `Ledger.baseline(cfg)` from Task 2.
- Produces: `WatcherActiveError`, `WatcherLock(vault: Path)`, `rebuild_unknown_baseline(cfg: Config, *, confirmed: bool) -> str`, and CLI `attr rebuild --yes`.

- [ ] **Step 1: Write the lock tests**

```python
def test_second_runtime_lock_is_rejected(tmp_vault):
    with WatcherLock(tmp_vault):
        with pytest.raises(WatcherActiveError, match="watcher is active"):
            with WatcherLock(tmp_vault):
                pass


def test_lock_is_reusable_after_release(tmp_vault):
    with WatcherLock(tmp_vault):
        pass
    with WatcherLock(tmp_vault):
        pass
```

- [ ] **Step 2: Implement the non-blocking process lock**

`WatcherLock.__enter__` creates `.attribution/watcher.lock`, opens it in append mode, and calls `fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)`. Translate `BlockingIOError` to `WatcherActiveError("watcher is active; stop it before rebuilding")`. `__exit__` unlocks and closes the file. Do not unlink the lock path; the lock belongs to the open descriptor, and a stable path prevents inode races.

- [ ] **Step 3: Run the lock tests**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_runtime_lock.py -q`

Expected: 2 passed.

- [ ] **Step 4: Write destructive rebuild tests**

```python
def test_rebuild_requires_confirmation(tmp_vault):
    cfg = Config.load(tmp_vault)
    with pytest.raises(ValueError, match="--yes"):
        rebuild_unknown_baseline(cfg, confirmed=False)


def test_rebuild_discards_old_ledger_cache_and_claims(tmp_vault):
    cfg = Config.load(tmp_vault)
    old = Ledger(tmp_vault)
    old.init()
    (tmp_vault / "drafts" / "old.md").write_text("old", encoding="utf-8")
    old.baseline(cfg)
    old_sha = old.tip()[0]
    cache = tmp_vault / ".attribution" / "cache"
    claims = tmp_vault / ".attribution" / "claims"
    cache.mkdir(); claims.mkdir()
    (cache / "stale").write_text("x", encoding="utf-8")
    (claims / "stale.json").write_text("{}", encoding="utf-8")
    (tmp_vault / "drafts" / "old.md").write_text("current", encoding="utf-8")
    new_sha = rebuild_unknown_baseline(cfg, confirmed=True)
    rebuilt = Ledger(tmp_vault)
    assert new_sha != old_sha
    assert rebuilt.has_baseline()
    assert not cache.exists()
    assert not claims.exists()
    assert old_sha not in rebuilt._git("rev-list", "--all").stdout
```

- [ ] **Step 5: Implement the sole destructive production function**

In `rebuild.py`, validate confirmation before touching the filesystem. Resolve and assert each deletion target has the exact expected parent/name beneath `cfg.vault / ".attribution"`; then, within `WatcherLock(cfg.vault)`, use `shutil.rmtree` on `ledger.git_dir`, `.attribution/cache`, and `.attribution/claims` when present. Create a fresh `Ledger`, call `init`, call `baseline`, assert `has_baseline`, and return the baseline SHA. Never delete `.attribution/config.toml`, heartbeat, hook-failure logs, or anything outside those three exact state directories.

- [ ] **Step 6: Add and test `attr rebuild --yes` plus baseline-aware status/snap**

Add a `rebuild` subparser with `--yes` using `action="store_true"`. `cmd_rebuild` prints the full SHA on success. Without `--yes`, print `error: rebuild permanently discards the attribution ledger; rerun with --yes` to stderr and return 2. Translate `WatcherActiveError` and `ValueError` to stderr and return 2. `cmd_snap` no longer calls `ledger.init`; it catches the missing-baseline `RuntimeError`, prints the error, and returns 2. `cmd_status` prints `baseline: missing`, skips drift calculation, and returns 2 when a ledger exists without the baseline; a valid ledger prints `baseline: unknown` and retains exit 0.

Add CLI tests asserting: `snap` on a missing ledger returns 2 without creating `.attribution/ledger.git`; `status` on an init-only ledger returns 2 with `baseline: missing`; and `status` after `baseline(cfg)` returns 0 with `baseline: unknown`.

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_runtime_lock.py tests/attribution/test_rebuild.py tests/attribution/test_cli.py -q`

Expected: all tests pass, including a CLI test that asserts the old SHA is unreachable after `main(["rebuild", "--yes"], vault=tmp_vault)`.

- [ ] **Step 7: Commit the rebuild unit**

```bash
git add scripts/attribution/runtime_lock.py scripts/attribution/rebuild.py scripts/attribution/cli.py scripts/tests/attribution/test_runtime_lock.py scripts/tests/attribution/test_rebuild.py scripts/tests/attribution/test_cli.py
git commit -m "feat: add locked destructive attribution rebuild"
```

---

### Task 4: Baseline-Aware Capture and Archive-Pruning Watcher

**Files:**
- Modify: `scripts/attribution/hook_snapshot.py`
- Modify: `scripts/attribution/watcher_core.py`
- Modify: `scripts/attribution/watcher.py`
- Modify: `scripts/tests/attribution/test_hook.py`
- Modify: `scripts/tests/attribution/test_watcher_core.py`
- Modify: `scripts/tests/attribution/test_watcher.py`
- Modify: `scripts/tests/attribution/test_integration.py`

**Interfaces:**
- Consumes: baseline-aware `Ledger`, `WatcherLock`, and `Config.in_scope`.
- Produces: `WatchRootManager(observer, handler, cfg)` with `start() -> None`, `on_top_level_created(path: Path) -> None`, `on_top_level_removed(path: Path) -> None`; all snapshot callers pass `cfg`.

- [ ] **Step 1: Update capture fixtures to establish a baseline**

Before post-baseline hook/watcher actions in tests, use:

```python
ledger = Ledger(tmp_vault)
ledger.init()
ledger.baseline(Config.load(tmp_vault))
```

Update every `ledger.snapshot(...)` call to `ledger.snapshot(cfg, ...)`. Add a hook test with an initialized-but-baseline-less ledger and assert `run(...) == 0`, no content commit is created, and `hook-failures.log` contains `unknown baseline`.

- [ ] **Step 2: Write watcher topology tests**

Use a fake observer whose `schedule` returns opaque handles and whose `unschedule` records handles. Configure `projects/**/*.md` with `_Archive` excluded. Assert `WatchRootManager.start()` schedules:

```python
[
    (vault / "projects", False),
    (vault / "projects" / "Course A", True),
    (vault / "projects" / "Course B", True),
]
```

and never schedules `_Archive`. Create `projects/Course C`, call `on_top_level_created`, and assert it receives a recursive watch; call the same method for `_Archive` and assert no watch. Remove Course C, call `on_top_level_removed`, and assert its handle is unscheduled.

- [ ] **Step 3: Run capture/watcher tests to verify RED**

Run: `cd scripts && .venv/bin/pytest tests/attribution/test_hook.py tests/attribution/test_watcher_core.py tests/attribution/test_watcher.py tests/attribution/test_integration.py -q`

Expected: failures for old snapshot calls, absent baseline guards, and absent root manager.

- [ ] **Step 4: Update capture callers**

In `hook_snapshot.run`, remove automatic `ledger.init()`, require `ledger.has_baseline()`, and call `ledger.snapshot(cfg, rel, ...)`; the existing broad exception handler records failures and returns zero. In `WatcherCore._capture`, call `ledger.snapshot(self.cfg, rel, ...)`.

- [ ] **Step 5: Implement root management without archive traversal**

Replace `_covered_roots` with `WatchRootManager`. `start` schedules `projects/` non-recursively, then iterates sorted immediate directories and schedules each recursively only when `cfg.excludes_subtree(path)` is false. The parent-level event handler forwards immediate directory create/delete/move events to the manager; the file handler continues to gate every event through `cfg.in_scope`.

- [ ] **Step 6: Hold the runtime lock for the watcher lifetime**

Wrap watcher initialization, catch-up, observer startup, notification loop, and observer shutdown in `with WatcherLock(vault):`. After `ledger.init()`, require `ledger.has_baseline()` before catch-up. A missing baseline raises before observer registration and before `READY=1`, causing systemd to report startup failure instead of creating a human baseline.

- [ ] **Step 7: Run focused and full attribution verification**

Run: `cd scripts && .venv/bin/pytest tests/attribution -q`

Expected: all attribution tests pass.

Run: `cd scripts && .venv/bin/ruff check attribution tests/attribution`

Expected: no diagnostics.

- [ ] **Step 8: Commit capture integration**

```bash
git add scripts/attribution/cli.py scripts/attribution/hook_snapshot.py scripts/attribution/watcher_core.py scripts/attribution/watcher.py scripts/tests/attribution/test_hook.py scripts/tests/attribution/test_watcher_core.py scripts/tests/attribution/test_watcher.py scripts/tests/attribution/test_integration.py
git commit -m "feat: capture all active project markdown"
```

---

### Task 5: Policy Configuration and Pre-Deployment Verification

**Files:**
- Modify: `.attribution/config.toml`
- Modify: `.gitignore`
- Test: `scripts/tests/attribution/`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces: the live policy consumed by CLI, hooks, and watcher.

- [ ] **Step 1: Render the approved policy**

Set `.attribution/config.toml` to:

```toml
[scope]
paths = ["projects/**/*.md"]
exclude = ["projects/_Archive/**"]
include_ignored = true

[agents]
unknown = "Unknown <unknown@attribution>"
human = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex = "Codex <codex@attribution>"

[thresholds]
surv = 0.20
edit = 0.50
vocab = 0.50

[matching]
copy_min_tokens = 12
```

Keep the existing `.gitignore` entries for ledger, cache, claims, self-test, heartbeat, hook-failure log, and Codex marker; add `.attribution/watcher.lock`.

- [ ] **Step 2: Verify configuration enumeration against the live tree without mutating the ledger**

Run:

```bash
PYTHONPATH=scripts scripts/.venv/bin/python -c 'from pathlib import Path; from attribution.config import Config; v=Path.cwd(); c=Config.load(v); files=c.covered_files(); print(len(files)); assert files; assert all(c.rel(p).startswith("projects/") for p in files); assert all(not c.rel(p).startswith("projects/_Archive/") for p in files)'
```

Expected: a positive count and exit 0.

Create two sorted manifests in `/tmp`: one from `Config.covered_files()` and one from `find projects -path projects/_Archive -prune -o -type f -name '*.md' -print`. Compare with `diff -u`; expected: no output.

- [ ] **Step 3: Run regression verification**

Run: `cd scripts && .venv/bin/pytest tests/attribution -q`

Expected: all attribution tests pass.

Run: `cd scripts && .venv/bin/pytest tests -q`

Expected: the attribution changes introduce no new failures. The already documented unrelated `tests/test_template_lib.py::test_extract_field_raw_wikilink_with_hash` failure may remain; record it separately rather than changing template code.

- [ ] **Step 4: Review the exact staged policy/code set**

Run `git diff --check`, `git status --short`, and `git diff --cached --name-only`. Stage only Tasks 1–5 files. Expected cached paths are only attribution modules/tests, `.attribution/config.toml`, and `.gitignore`; user prose and generated artifacts are absent.

- [ ] **Step 5: Commit policy**

```bash
git add .attribution/config.toml .gitignore
git commit -m "config: cover active project markdown attribution"
```

---

### Task 6: Destructive Live Rebuild and Service Verification

**Files:**
- Delete and recreate state: `.attribution/ledger.git/`
- Delete if present: `.attribution/cache/`, `.attribution/claims/`
- Do not modify: any covered Markdown file

**Interfaces:**
- Consumes: committed Tasks 1–5 and the rendered systemd user unit.
- Produces: live unknown baseline, active watcher, exact baseline manifest evidence.

- [ ] **Step 1: Capture non-destructive preflight evidence**

Record `git rev-parse HEAD`, `git status --short`, `systemctl --user is-active palimpsest-watcher.service`, `systemctl --user is-enabled palimpsest-watcher.service`, and `scripts/attr status`. Generate `/tmp/palimpsest-expected-baseline.txt` from `Config.covered_files()`. Confirm it contains no `projects/_Archive/` lines.

- [ ] **Step 2: Stop the watcher and prove the lock is free**

Run `systemctl --user stop palimpsest-watcher.service`, then verify `systemctl --user is-active` prints `inactive`. Enter and exit `WatcherLock(vault)` once through a Python one-liner; expected exit 0.

- [ ] **Step 3: Perform the explicitly authorized destructive rebuild**

Run: `scripts/attr rebuild --yes`

Expected: prints one new full SHA. This is the sole step that discards the old ledger, cache, and claims; there is no backup.

- [ ] **Step 4: Verify baseline metadata and exact tree before restarting**

Verify the ledger's latest commit author is `Unknown <unknown@attribution>`, title is `baseline: pre-existing project prose`, and trailers are exactly `unknown` and `baseline`. Save `git --git-dir=.attribution/ledger.git ls-tree -r --name-only HEAD` sorted to `/tmp/palimpsest-actual-baseline.txt` and compare it with `/tmp/palimpsest-expected-baseline.txt`; expected: no diff. Explicitly search the actual manifest for `^projects/_Archive/`; expected: no match.

- [ ] **Step 5: Restart and verify service health**

Run `systemctl --user start palimpsest-watcher.service`. Within 45 seconds, require `systemctl --user is-active` = `active`, `systemctl --user is-enabled` = `enabled`, and journal output containing `inotify mode` or the documented polling fallback. Run `scripts/attr status`; require watcher running, uncaptured drift 0, pending claims 0, and hook failures none.

- [ ] **Step 6: Smoke-test ordinary human capture and deletion**

Create a uniquely named `.md` file under a non-archive project directory, wait for the watcher, and verify the resulting ledger commit has author Severin and capture `watcher`. Delete the file, wait again, and verify its deletion is captured. Confirm the smoke file is absent afterward and `scripts/attr status` again reports zero drift.

- [ ] **Step 7: Re-verify repository isolation**

Compare `git status --short` with the preflight record. Expected differences are only deliberate committed attribution policy/code; every pre-existing user modification and untracked file remains present, and no covered Markdown content changed during baseline creation.

---

### Task 7: Capture-Layer Final Review

**Files:**
- Review: all files listed in Tasks 1–5
- Evidence: `/tmp/palimpsest-expected-baseline.txt`, `/tmp/palimpsest-actual-baseline.txt`, systemd journal, `scripts/attr status`

**Interfaces:**
- Consumes: all preceding tasks.
- Produces: reviewed, deployed Phase-1 capture boundary ready for the separate origin-analysis plan.

- [ ] **Step 1: Run fresh verification**

Run `cd scripts && .venv/bin/pytest tests/attribution -q`, `cd scripts && .venv/bin/ruff check attribution tests/attribution`, and repository-root `git diff --check`. Record exact pass counts and any already documented unrelated full-suite failure.

- [ ] **Step 2: Review safety invariants**

Inspect the diff and confirm: only `rebuild.py` recursively deletes state; deletion targets are exact descendants of `.attribution`; rebuild requires `--yes` and the exclusive lock; every snapshot/catch-up path applies inclusion and exclusion; ignored files are force-added path-by-path; missing baseline cannot become human; archive roots are never scheduled recursively.

- [ ] **Step 3: Review deployment evidence**

Require exact manifest equality, archive absence, unknown baseline metadata, active/enabled watcher, zero drift, zero claims, no hook failures, and successful write/delete smoke capture.

- [ ] **Step 4: Commit any review correction as its own scoped commit**

If review changes code, repeat the focused tests and commit only the corrected attribution paths with a message describing the concrete correction. If no correction is needed, create no empty commit.
