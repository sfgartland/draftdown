import io
import subprocess
import time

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


def bash_payload(command, session="sess-bash"):
    return {"tool_name": "Bash", "session_id": session,
            "tool_input": {"command": command}}


def beat(tmp_vault, age=0.0):
    """Make the watcher look alive (or stale), which gates the sweep."""
    hb = tmp_vault / ".attribution" / "watcher.heartbeat"
    hb.parent.mkdir(parents=True, exist_ok=True)
    hb.touch()
    if age:
        import os
        stamp = time.time() - age
        os.utime(hb, (stamp, stamp))
    return hb


def ledger_authors(tmp_vault, count=1):
    led = Ledger(tmp_vault)
    out = subprocess.run(
        ["git", f"--git-dir={led.git_dir}", "log", f"-{count}", "--format=%an"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    return out


def test_bash_write_claims_the_edit_for_the_agent(tmp_vault):
    """A heredoc edit names no file, so without this it lands as the author's."""
    baseline(tmp_vault)
    beat(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("prose the agent wrote\n")

    assert hook_snapshot.run(bash_payload("cat > drafts/a.md <<'EOF'"), tmp_vault) == 0

    assert ledger_authors(tmp_vault)[0] == "Claude"
    assert Claims(tmp_vault).pending_count() == 1


def test_read_only_bash_does_not_sweep(tmp_vault):
    baseline(tmp_vault)
    beat(tmp_vault)
    before = ledger_authors(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("the author's own prose\n")

    assert hook_snapshot.run(bash_payload("grep -rn foo . 2>/dev/null"), tmp_vault) == 0

    assert ledger_authors(tmp_vault) == before, "a read-only call must claim nothing"


def test_sweep_declines_when_the_watcher_is_not_running(tmp_vault):
    """Without the watcher, dirt may be a backlog of the author's own work."""
    baseline(tmp_vault)
    beat(tmp_vault, age=hook_snapshot.HEARTBEAT_STALE + 60)
    (tmp_vault / "drafts" / "a.md").write_text("could be anyone's\n")
    before = ledger_authors(tmp_vault)

    assert hook_snapshot.run(bash_payload("sed -i s/x/y/ drafts/a.md"), tmp_vault) == 0

    assert ledger_authors(tmp_vault) == before
    log = tmp_vault / ".attribution" / hook_snapshot.SKIP_LOG
    assert "watcher not running" in log.read_text()


def test_sweep_declines_an_implausible_number_of_dirty_files(tmp_vault):
    baseline(tmp_vault)
    beat(tmp_vault)
    for i in range(hook_snapshot.MAX_SWEEP_FILES + 1):
        (tmp_vault / "drafts" / f"f{i}.md").write_text(f"draft {i}\n")
    before = ledger_authors(tmp_vault)

    assert hook_snapshot.run(bash_payload("python3 rewrite_everything.py"), tmp_vault) == 0

    assert ledger_authors(tmp_vault) == before, "a backlog must never become one claim"
    assert "files dirty" in (tmp_vault / ".attribution" / hook_snapshot.SKIP_LOG).read_text()


def test_write_heuristic_ignores_null_redirection_but_catches_real_writes():
    assert not hook_snapshot.looks_like_a_write("ls -la 2>/dev/null")
    assert not hook_snapshot.looks_like_a_write("git log --oneline")
    assert hook_snapshot.looks_like_a_write("echo hi > drafts/a.md")
    assert hook_snapshot.looks_like_a_write("sed -i 's/a/b/' drafts/a.md")
    assert hook_snapshot.looks_like_a_write("python3 - <<'PY'")


def test_resolve_vault_walks_up_from_a_subdirectory_session(tmp_vault, monkeypatch):
    """A session rooted in a paper's own folder is not rooted at the vault.

    CLAUDE_PROJECT_DIR then points below the ledger, and trusting it is what let
    every agent edit made from that folder be recorded as the author's writing.
    """
    baseline(tmp_vault)
    deep = tmp_vault / "drafts" / "nested" / "deeper"
    deep.mkdir(parents=True)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(deep))

    assert hook_snapshot.resolve_vault() == tmp_vault


def test_resolve_vault_falls_back_when_project_dir_has_no_ledger(tmp_path, monkeypatch):
    """A user-level hook fires in unrelated projects too; it must not crash."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    # Falls back to the package location, which is always inside the real vault.
    assert (hook_snapshot.resolve_vault() / "scripts" / "attribution").exists()


def test_edit_from_a_subdirectory_session_is_attributed_to_the_agent(
    tmp_vault, monkeypatch
):
    """The end-to-end case that was silently broken."""
    baseline(tmp_vault)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_vault / "drafts"))
    f = tmp_vault / "drafts" / "a.md"
    f.write_text("the agent wrote this from the paper's own folder\n")

    assert hook_snapshot.run(payload_for(f), hook_snapshot.resolve_vault()) == 0

    assert ledger_authors(tmp_vault)[0] == "Claude"


def test_sweep_ignores_a_dirty_file_the_command_never_names(tmp_vault):
    """The exact 2026-08-20 incident, as a regression test.

    A sweep fired by one session's unrelated Bash call must not claim a draft
    that a different session is editing.
    """
    baseline(tmp_vault)
    beat(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("another session is writing this\n")
    before = ledger_authors(tmp_vault)

    # The agent was editing something else entirely.
    assert hook_snapshot.run(
        bash_payload("python3 - <<'PY'\nopen('tray.py','w')\nPY"), tmp_vault
    ) == 0

    assert ledger_authors(tmp_vault) == before, "must not claim an unnamed file"
    log = (tmp_vault / ".attribution" / hook_snapshot.SKIP_LOG).read_text()
    assert "not named by the command" in log


def test_sweep_still_claims_a_file_the_command_does_name(tmp_vault):
    baseline(tmp_vault)
    beat(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("the agent really did write this\n")

    assert hook_snapshot.run(
        bash_payload("cat > drafts/a.md <<'EOF'"), tmp_vault
    ) == 0

    assert ledger_authors(tmp_vault)[0] == "Claude"


def test_paths_named_in_matches_full_path_or_basename():
    dirty = ["projects/paper/draft.md", "projects/paper/notes.md"]
    assert hook_snapshot.paths_named_in("sed -i s/a/b/ draft.md", dirty) == [
        "projects/paper/draft.md"
    ]
    assert hook_snapshot.paths_named_in(
        "tee 'projects/paper/notes.md'", dirty
    ) == ["projects/paper/notes.md"]
    assert hook_snapshot.paths_named_in("echo hi > unrelated.txt", dirty) == []
