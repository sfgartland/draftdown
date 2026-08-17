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
