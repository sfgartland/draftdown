from attribution.config import Config
from attribution.cli import main
from attribution.ledger import Ledger


def baseline(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    return ledger


def test_snap_path_snapshots_as_human_manual(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap", "drafts/a.md"], vault=tmp_vault) == 0
    tip = Ledger(tmp_vault).tip()
    assert tip is not None


def test_snap_no_args_runs_scope_catchup(tmp_vault):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    (tmp_vault / "drafts" / "b.md").write_text("v2\n")
    assert main(["snap"], vault=tmp_vault) == 0
    led = Ledger(tmp_vault)
    assert led.dirty_paths(Config.load(tmp_vault)) == []


def test_status_reports_drift_and_no_watcher(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap"], vault=tmp_vault) == 0
    (tmp_vault / "drafts" / "b.md").write_text("new, uncaptured\n")
    assert main(["status"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "drafts/b.md" in out           # drift listed
    assert "watcher: not running" in out  # no heartbeat file


def test_snap_missing_ledger_returns_two_without_initializing(tmp_vault, capsys):
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap", "drafts/a.md"], vault=tmp_vault) == 2
    assert "unknown baseline" in capsys.readouterr().err
    assert not (tmp_vault / ".attribution" / "ledger.git").exists()


def test_status_reports_missing_and_present_baseline(tmp_vault, capsys):
    ledger = Ledger(tmp_vault)
    ledger.init()
    assert main(["status"], vault=tmp_vault) == 2
    assert "baseline: missing" in capsys.readouterr().out
    ledger.baseline(Config.load(tmp_vault))
    assert main(["status"], vault=tmp_vault) == 0
    assert "baseline: unknown" in capsys.readouterr().out


def test_rebuild_requires_yes_and_creates_unknown_baseline(tmp_vault, capsys):
    assert main(["rebuild"], vault=tmp_vault) == 2
    assert "rerun with --yes" in capsys.readouterr().err
    assert main(["rebuild", "--yes"], vault=tmp_vault) == 0
    output = capsys.readouterr().out
    assert "baseline:" in output
    assert Ledger(tmp_vault).has_baseline()
