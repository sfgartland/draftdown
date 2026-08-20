import os
import subprocess
import time

import pytest

from attribution.config import Config
from attribution.ledger import Ledger


def log_last(ledger):
    r = subprocess.run(
        ["git", f"--git-dir={ledger.git_dir}", "log", "-1", "--format=%an <%ae>%n%B"],
        capture_output=True, text=True, check=True,
    )
    return r.stdout


def initialized_ledger(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    return cfg, ledger


def test_init_is_idempotent_and_creates_head(tmp_vault):
    led = Ledger(tmp_vault)
    led.init()
    led.init()
    assert led.tip() is not None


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


def test_baseline_cannot_be_created_twice(tmp_vault):
    cfg, ledger = initialized_ledger(tmp_vault)
    with pytest.raises(RuntimeError, match="already has an unknown baseline"):
        ledger.baseline(cfg)


def test_catchup_and_snapshot_require_unknown_baseline(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    path = tmp_vault / "drafts" / "a.md"
    path.write_text("unclassified\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="unknown baseline"):
        ledger.catchup(cfg)
    with pytest.raises(RuntimeError, match="unknown baseline"):
        ledger.snapshot(
            cfg, "drafts/a.md", "human", cfg.agents["human"], "manual"
        )
    with pytest.raises(RuntimeError, match="unknown baseline"):
        ledger.dirty_paths(cfg)


def test_snapshot_commits_with_author_and_trailers(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("one house\n")
    sha = led.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook", "sess-1"
    )
    assert sha
    out = log_last(led)
    assert "Claude <claude@attribution>" in out
    assert "Attribution-Agent: claude" in out
    assert "Attribution-Capture: hook" in out
    assert "Attribution-Session: sess-1" in out


def test_snapshot_noop_when_content_unchanged(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("one house\n")
    assert led.snapshot(
        cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher"
    )
    assert (
        led.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")
        is None
    )


def test_snapshot_records_deletion(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("x\n")
    led.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")
    (tmp_vault / "drafts" / "a.md").unlink()
    assert led.snapshot(
        cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher"
    )


def test_snapshot_ignores_in_scope_untracked_missing_file(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    assert (
        led.snapshot(
            cfg,
            "drafts/never-existed.md",
            "human",
            cfg.agents["human"],
            "watcher",
        )
        is None
    )


def test_snapshot_rejects_existing_out_of_scope_file(tmp_vault):
    cfg, ledger = initialized_ledger(tmp_vault)
    path = tmp_vault / "outside.md"
    path.write_text("outside", encoding="utf-8")
    assert ledger.snapshot(
        cfg, "outside.md", "human", cfg.agents["human"], "watcher"
    ) is None
    assert "outside.md" not in ledger._git(
        "ls-tree", "-r", "--name-only", "HEAD"
    ).stdout.splitlines()


def test_snapshot_captures_new_ignored_file(tmp_vault):
    cfg, ledger = initialized_ledger(tmp_vault)
    (tmp_vault / ".gitignore").write_text("generated.md\n", encoding="utf-8")
    path = tmp_vault / "projects" / "Course" / "generated.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("generated", encoding="utf-8")
    assert ledger.snapshot(
        cfg,
        "projects/Course/generated.md",
        "claude",
        cfg.agents["claude"],
        "hook",
    )
    assert "projects/Course/generated.md" in ledger._git(
        "ls-tree", "-r", "--name-only", "HEAD"
    ).stdout.splitlines()


def test_catchup_captures_scope_only_and_reports_drift(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("in scope\n")
    (tmp_vault / "outside.md").write_text("out of scope\n")
    assert led.dirty_paths(cfg) == ["drafts/a.md"]
    sha = led.catchup(cfg)
    assert sha
    assert "Attribution-Capture: catchup" in log_last(led)
    assert led.dirty_paths(cfg) == []
    assert led.catchup(cfg) is None


def test_catchup_discovers_new_ignored_markdown(tmp_vault):
    cfg, ledger = initialized_ledger(tmp_vault)
    (tmp_vault / ".gitignore").write_text("generated.md\n", encoding="utf-8")
    path = tmp_vault / "projects" / "Course" / "generated.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("generated", encoding="utf-8")

    assert ledger.dirty_paths(cfg) == ["projects/Course/generated.md"]
    assert ledger.catchup(cfg)
    assert cfg.rel(path) in ledger._git(
        "ls-tree", "-r", "--name-only", "HEAD"
    ).stdout.splitlines()


def test_dirty_paths_round_trips_non_ascii_filename(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    path = tmp_vault / "drafts" / "førsteutkast.md"
    path.write_text("et utkast\n", encoding="utf-8")

    assert "drafts/førsteutkast.md" in led.dirty_paths(cfg)
    assert led.catchup(cfg)
    assert "drafts/førsteutkast.md" not in led.dirty_paths(cfg)


def test_dirty_paths_reports_staged_rename_once(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text(
        "some content\nfor rename detection\nacross a few lines\n"
    )
    led.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")
    (tmp_vault / "drafts" / "a.md").rename(tmp_vault / "drafts" / "b.md")
    led._git("add", "-A", "--", "drafts")

    dirty = led.dirty_paths(cfg)
    assert dirty == ["drafts/b.md"]
    assert "drafts/a.md" not in dirty
    assert "drafts/a.md -> drafts/b.md" not in dirty


def test_dirty_paths_is_independent_of_process_cwd(tmp_vault, monkeypatch):
    """Git resolves pathspecs against the cwd prefix when the cwd sits inside
    the work tree, so scope pathspecs must be anchored at the vault root."""
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("in scope\n")
    led.catchup(cfg)
    assert led.dirty_paths(cfg) == []

    monkeypatch.chdir(tmp_vault / "drafts")
    assert led.dirty_paths(cfg) == []


def test_catchup_surfaces_index_failure(tmp_vault):
    cfg, led = initialized_ledger(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("in scope\n")
    (led.git_dir / "index.lock").write_text("")
    try:
        led.catchup(cfg)
    except RuntimeError as exc:
        assert "index.lock" in str(exc)
    else:
        raise AssertionError("catchup should surface git add failure")


def _write_index_lock(ledger, age_seconds: float):
    """Plant an index.lock with no holder, aged `age_seconds` into the past."""
    lock = ledger.git_dir / "index.lock"
    lock.write_text("")
    stamp = time.time() - age_seconds
    os.utime(lock, (stamp, stamp))
    return lock


def test_an_abandoned_index_lock_is_cleared_and_the_write_retried(tmp_vault):
    """A lock left by a killed git process must not wedge the ledger forever.

    One SIGTERM mid-`git add` previously cost 17 hours of silent capture loss:
    every later write failed identically because git cannot distinguish an
    abandoned lock from a live one.
    """
    cfg, ledger = initialized_ledger(tmp_vault)
    lock = _write_index_lock(ledger, age_seconds=3600)

    (tmp_vault / "drafts" / "a.md").write_text("Fresh human prose.\n")
    head = ledger.snapshot(
        cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher"
    )

    assert head is not None, "the write should succeed once the stale lock is cleared"
    assert not lock.exists()


def test_a_fresh_index_lock_is_left_alone(tmp_vault):
    """A young lock may belong to a running git process; deleting it corrupts it."""
    cfg, ledger = initialized_ledger(tmp_vault)
    lock = _write_index_lock(ledger, age_seconds=1)

    assert ledger.clear_stale_index_lock() is False
    assert lock.exists(), "a lock young enough to be live must survive"


def test_clearing_reports_whether_it_removed_anything(tmp_vault):
    _, ledger = initialized_ledger(tmp_vault)
    assert ledger.clear_stale_index_lock() is False, "no lock present"
    _write_index_lock(ledger, age_seconds=3600)
    assert ledger.clear_stale_index_lock() is True
    assert ledger.clear_stale_index_lock() is False, "already cleared"


def test_recent_reports_word_level_edit_sizes(tmp_vault):
    """Line counts are useless here -- a reworded paragraph is one line.

    So `recent` must report words, and must attribute each snapshot to the agent
    that made it rather than to whoever committed last.
    """
    cfg, ledger = initialized_ledger(tmp_vault)
    target = tmp_vault / "drafts" / "a.md"

    target.write_text("The argument turns on a single distinction.\n")
    ledger.snapshot(cfg, "drafts/a.md", "human", cfg.agents["human"], "watcher")
    target.write_text("The argument turns on one careful and load-bearing distinction.\n")
    ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    edits = ledger.recent(2)

    assert [e["agent"] for e in edits] == ["claude", "human"], "newest first"
    newest = edits[0]
    assert newest["paths"] == ["drafts/a.md"]
    # "a single" -> "one careful and load-bearing": a one-line change, but the
    # whole point is that it must not be reported as a one-word change.
    assert newest["added"] > 1
    assert newest["removed"] > 0
    assert newest["epoch"] > 0


def test_recent_skips_word_counting_for_sprawling_commits(tmp_vault):
    """A catch-up can span the whole scope; word-diffing that on a poll is waste."""
    cfg, ledger = initialized_ledger(tmp_vault)
    for i in range(ledger._WORD_COUNT_FILE_LIMIT + 1):
        (tmp_vault / "drafts" / f"f{i}.md").write_text(f"draft number {i}\n")
    ledger.catchup(cfg)

    newest = ledger.recent(1)[0]

    assert len(newest["paths"]) > ledger._WORD_COUNT_FILE_LIMIT
    assert newest["added"] is None, "oversized commits report file counts, not words"
    assert newest["removed"] is None


def test_recent_is_empty_on_a_fresh_ledger(tmp_vault):
    ledger = Ledger(tmp_vault)
    assert ledger.recent(5) == []
