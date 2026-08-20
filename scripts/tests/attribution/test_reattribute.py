import subprocess

import pytest

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.reattribute import reattribute, select_commits
from attribution.runtime_lock import WatcherLock


def seeded(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    return cfg, ledger


def log(tmp_vault, fmt, n=5):
    led = Ledger(tmp_vault)
    return subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", f"-{n}", f"--format={fmt}"],
        capture_output=True, text=True, check=True,
    ).stdout.strip().splitlines()


def snap(cfg, ledger, text, agent="human"):
    (cfg.vault / "drafts" / "a.md").write_text(text)
    return ledger.snapshot(cfg, "drafts/a.md", agent, cfg.agents[agent], "watcher")


def test_reattribute_fixes_author_and_trailer_together(tmp_vault):
    """The reader cross-checks author against the agent trailer.

    Correcting one without the other would make the history unparseable rather
    than merely wrong, so this is the property that matters most.
    """
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "the agent wrote this\n", agent="human")
    snap(cfg, ledger, "and then more\n", agent="human")

    corrections, backup = reattribute(
        cfg, [bad], agent="claude", reason="hook never fired", confirmed=True
    )

    assert [c.old_agent for c in corrections] == ["human"]
    assert [c.new_agent for c in corrections] == ["claude"]
    authors = log(tmp_vault, "%an", 2)
    assert authors == ["Severin", "Claude"], "only the target changes"
    body = subprocess.run(
        ["git", f"--git-dir={Ledger(tmp_vault).git_dir}", "log", "--format=%B",
         "--author=Claude", "-1"],
        capture_output=True, text=True, check=True).stdout
    assert "Attribution-Agent: claude" in body
    assert "Attribution-Correction: was human; hook never fired" in body
    assert backup.startswith("refs/backup/reattribute/")


def test_reattribute_preserves_trees_and_dates(tmp_vault):
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "content that must survive\n")
    before_tree = log(tmp_vault, "%T", 1)
    before_date = log(tmp_vault, "%aI", 1)

    reattribute(cfg, [bad], agent="claude", reason="x", confirmed=True)

    assert log(tmp_vault, "%T", 1) == before_tree, "content must not change"
    assert log(tmp_vault, "%aI", 1) == before_date, "authored time must not change"


def test_backup_ref_restores_the_original_history(tmp_vault):
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "one\n")
    original = log(tmp_vault, "%H", 1)[0]

    _, backup = reattribute(cfg, [bad], agent="claude", reason="x", confirmed=True)
    assert log(tmp_vault, "%H", 1)[0] != original

    led = Ledger(tmp_vault)
    subprocess.run(["git", f"--git-dir={led.git_dir}", "update-ref",
                    "refs/heads/main", backup], check=True)
    assert log(tmp_vault, "%H", 1)[0] == original, "backup must be a real undo"


def test_reattribute_requires_confirmation(tmp_vault):
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "one\n")
    with pytest.raises(ValueError, match="--yes"):
        reattribute(cfg, [bad], agent="claude", reason="x", confirmed=False)


def test_reattribute_rejects_an_unknown_agent(tmp_vault):
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "one\n")
    with pytest.raises(ValueError, match="unknown agent"):
        reattribute(cfg, [bad], agent="gpt", reason="x", confirmed=True)


def test_reattribute_refuses_while_the_watcher_holds_the_lock(tmp_vault):
    """A rewrite racing a live watcher commit would drop captures."""
    cfg, ledger = seeded(tmp_vault)
    bad = snap(cfg, ledger, "one\n")
    with WatcherLock(tmp_vault):
        with pytest.raises(Exception):
            reattribute(cfg, [bad], agent="claude", reason="x", confirmed=True)


def test_select_never_returns_the_baseline(tmp_vault):
    """The reader requires the baseline to stay unknown/baseline."""
    cfg, ledger = seeded(tmp_vault)
    snap(cfg, ledger, "one\n")
    picked = select_commits(ledger, from_agent="unknown")
    assert picked == [], "baseline must be unselectable"


def test_select_filters_by_path_and_agent(tmp_vault):
    cfg, ledger = seeded(tmp_vault)
    a = snap(cfg, ledger, "human one\n", agent="human")
    (cfg.vault / "drafts" / "b.md").write_text("agent file\n")
    ledger.snapshot(cfg, "drafts/b.md", "claude", cfg.agents["claude"], "hook")

    picked = select_commits(ledger, path="drafts/a.md", from_agent="human")

    assert picked == [a]
