import subprocess

from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.watcher_core import DEBOUNCE, WatcherCore


def make_core(tmp_vault):
    cfg = Config.load(tmp_vault)
    led = Ledger(tmp_vault)
    led.init()
    led.baseline(cfg)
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
    assert core.flush_due(now=DEBOUNCE - 0.5) == []
    core.on_change("drafts/a.md", now=DEBOUNCE - 0.5)
    assert core.flush_due(now=DEBOUNCE + 0.5) == []
    assert core.flush_due(now=2 * DEBOUNCE) == ["drafts/a.md"]
    assert last_author(led) == "Severin <human@attribution>"


def test_claimed_content_is_not_recaptured_as_human(tmp_vault):
    core, led = make_core(tmp_vault)
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("agent content\n")
    Claims(tmp_vault).write("drafts/a.md", content_hash(f.read_bytes()), "claude", None)
    led.snapshot(
        core.cfg,
        "drafts/a.md",
        "claude",
        core.cfg.agents["claude"],
        "hook",
    )
    core.on_change("drafts/a.md", now=0.0)
    core.flush_due(now=DEBOUNCE + 0.1)
    assert last_author(led) == "Claude <claude@attribution>"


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
