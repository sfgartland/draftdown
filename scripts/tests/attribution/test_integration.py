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
    return [
        tuple(line.split("|"))
        for line in out.splitlines()
        if line and "|" in line
    ]


def test_full_session_story(tmp_vault):
    cfg = Config.load(tmp_vault)
    f = tmp_vault / "drafts" / "paper.md"

    led = Ledger(tmp_vault)
    led.init()
    led.baseline(cfg)

    # 1. Agent writes a paragraph (hook fires)
    f.write_text("The soul is the first actuality of a natural body.\n")
    hook_snapshot.run({"tool_name": "Write", "session_id": "s1",
                       "tool_input": {"file_path": str(f)}}, tmp_vault)

    # 2. Watcher sees the same change on disk — must NOT double-capture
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
        ("Unknown", "baseline"),      # pre-existing prose boundary
        ("Claude", "hook"),           # step 1 — and nothing from step 2
        ("Severin", "watcher"),       # step 3
        ("Severin", "catchup"),       # step 4
    ]
