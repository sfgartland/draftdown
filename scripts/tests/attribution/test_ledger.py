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


def test_catchup_surfaces_index_failure(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    (tmp_vault / "drafts" / "a.md").write_text("in scope\n")
    (led.git_dir / "index.lock").write_text("")
    try:
        led.catchup(cfg)
    except RuntimeError as exc:
        assert "index.lock" in str(exc)
    else:
        raise AssertionError("catchup should surface git add failure")
