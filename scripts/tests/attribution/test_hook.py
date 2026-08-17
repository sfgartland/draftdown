import io
import subprocess

from attribution import hook_snapshot
from attribution.claims import Claims, content_hash
from attribution.config import Config
from attribution.ledger import Ledger


def payload_for(path, session="sess-1", tool="Edit"):
    return {"tool_name": tool, "session_id": session,
            "tool_input": {"file_path": str(path)}}


def baseline(tmp_vault):
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(Config.load(tmp_vault))
    return ledger


def test_in_scope_edit_writes_claim_and_ledger_commit(tmp_vault):
    baseline(tmp_vault)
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


def test_in_scope_edit_without_baseline_beacons_and_does_not_commit(tmp_vault):
    ledger = Ledger(tmp_vault)
    ledger.init()
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("unclassified\n", encoding="utf-8")
    assert hook_snapshot.run(payload_for(f), tmp_vault) == 0
    assert not ledger.has_baseline()
    assert Claims(tmp_vault).pending_count() == 0
    assert "unknown baseline" in (
        tmp_vault / ".attribution" / "hook-failures.log"
    ).read_text(encoding="utf-8")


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


def test_main_beacons_and_returns_zero_for_invalid_or_empty_stdin(
        tmp_vault, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_vault))
    for raw in ("{", ""):
        monkeypatch.setattr(hook_snapshot.sys, "stdin", io.StringIO(raw))
        assert hook_snapshot.main() == 0
    assert (tmp_vault / ".attribution" / "hook-failures.log").exists()


def test_non_mapping_payload_beacons_and_returns_zero(tmp_vault):
    assert hook_snapshot.run([], tmp_vault) == 0
    assert (tmp_vault / ".attribution" / "hook-failures.log").exists()
