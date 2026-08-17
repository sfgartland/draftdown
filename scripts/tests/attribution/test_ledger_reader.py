import pytest

from attribution.config import Config
from attribution.ledger import Ledger
from attribution.ledger_reader import (
    FileSnapshot,
    LedgerFormatError,
    LedgerReader,
    RevisionEvent,
)

CLAUDE_ALPHA = "claude alpha\n" * 100


def set_commit_date(monkeypatch, value):
    monkeypatch.setenv("GIT_AUTHOR_DATE", value)
    monkeypatch.setenv("GIT_COMMITTER_DATE", value)


def commit(ledger, message, *, author, paths=()):
    if paths:
        ledger._git("add", "-A", "--", *paths)
    ledger._git("commit", "--allow-empty", f"--author={author}", "-m", message)
    return ledger._git("rev-parse", "HEAD").stdout.strip()


def test_reader_replays_real_ledger_in_commit_order(monkeypatch, tmp_vault):
    cfg = Config.load(tmp_vault)
    alpha = tmp_vault / "drafts" / "alpha.md"
    beta = tmp_vault / "drafts" / "beta.md"
    alpha.write_text("unknown alpha\n", encoding="utf-8")
    beta.write_text("unknown beta\n", encoding="utf-8")

    ledger = Ledger(tmp_vault)
    set_commit_date(monkeypatch, "2026-08-17T09:00:00+00:00")
    ledger.init()
    baseline = ledger.baseline(cfg)

    alpha.write_text(CLAUDE_ALPHA, encoding="utf-8")
    set_commit_date(monkeypatch, "2026-08-17T09:01:00+00:00")
    claude_edit = ledger.snapshot(
        cfg, "drafts/alpha.md", "claude", cfg.agents["claude"], "hook", "sess-claude"
    )

    renamed = tmp_vault / "drafts" / "renamed.md"
    alpha.rename(renamed)
    set_commit_date(monkeypatch, "2026-08-17T09:02:00+00:00")
    human_rename = commit(
        ledger,
        "catchup: scope drift\n\nAttribution-Agent: human\nAttribution-Capture: catchup",
        author=cfg.agents["human"],
        paths=("drafts",),
    )

    beta.unlink()
    set_commit_date(monkeypatch, "2026-08-17T09:03:00+00:00")
    human_deletion = commit(
        ledger,
        "catchup: scope drift\n\nAttribution-Agent: human\nAttribution-Capture: catchup",
        author=cfg.agents["human"],
        paths=("drafts",),
    )

    (tmp_vault / "drafts" / "zeta.md").write_text("zeta\n", encoding="utf-8")
    (tmp_vault / "drafts" / "gamma.md").write_text("gamma\n", encoding="utf-8")
    set_commit_date(monkeypatch, "2026-08-17T09:04:00+00:00")
    catchup = ledger.catchup(cfg)

    assert LedgerReader(ledger).events(tip=ledger.tip()[0]) == (
        RevisionEvent(
            commit=baseline,
            parent=ledger._git("rev-parse", f"{baseline}^").stdout.strip(),
            authored_at="2026-08-17T09:00:00Z",
            agent="unknown",
            capture="baseline",
            session=None,
            files=(
                FileSnapshot("drafts/alpha.md", None, "unknown alpha\n"),
                FileSnapshot("drafts/beta.md", None, "unknown beta\n"),
            ),
        ),
        RevisionEvent(
            commit=claude_edit,
            parent=baseline,
            authored_at="2026-08-17T09:01:00Z",
            agent="claude",
            capture="hook",
            session="sess-claude",
            files=(FileSnapshot("drafts/alpha.md", None, CLAUDE_ALPHA),),
        ),
        RevisionEvent(
            commit=human_rename,
            parent=claude_edit,
            authored_at="2026-08-17T09:02:00Z",
            agent="human",
            capture="catchup",
            session=None,
            files=(FileSnapshot("drafts/renamed.md", "drafts/alpha.md", CLAUDE_ALPHA),),
        ),
        RevisionEvent(
            commit=human_deletion,
            parent=human_rename,
            authored_at="2026-08-17T09:03:00Z",
            agent="human",
            capture="catchup",
            session=None,
            files=(FileSnapshot("drafts/beta.md", None, None),),
        ),
        RevisionEvent(
            commit=catchup,
            parent=human_deletion,
            authored_at="2026-08-17T09:04:00Z",
            agent="human",
            capture="catchup",
            session=None,
            files=(
                FileSnapshot("drafts/gamma.md", None, "gamma\n"),
                FileSnapshot("drafts/zeta.md", None, "zeta\n"),
            ),
        ),
    )


def test_reader_rejects_content_commit_without_agent_trailer(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "missing-agent.md"
    path.write_text("baseline\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)

    path.write_text("malformed\n", encoding="utf-8")
    malformed = commit(
        ledger,
        "missing agent\n\nAttribution-Capture: hook",
        author=cfg.agents["human"],
        paths=("drafts/missing-agent.md",),
    )

    with pytest.raises(LedgerFormatError, match=malformed):
        LedgerReader(ledger).events(tip=ledger.tip()[0])


def test_reader_rejects_agent_not_declared_in_configuration(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "unknown-agent.md"
    path.write_text("baseline\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)

    path.write_text("forged\n", encoding="utf-8")
    malformed = commit(
        ledger,
        "forged agent\n\nAttribution-Agent: imposter\nAttribution-Capture: hook",
        author=cfg.agents["human"],
        paths=("drafts/unknown-agent.md",),
    )

    with pytest.raises(LedgerFormatError, match=malformed):
        LedgerReader(ledger).events(tip=ledger.tip()[0])


def test_reader_rejects_baseline_that_is_not_unknown(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    bad_baseline = commit(
        ledger,
        "baseline: wrong agent\n\nAttribution-Agent: human\nAttribution-Capture: baseline",
        author=cfg.agents["human"],
    )

    with pytest.raises(LedgerFormatError, match=f"{bad_baseline}: baseline must be unknown"):
        LedgerReader(ledger).events(tip=ledger.tip()[0])


def test_reader_omits_only_empty_administrative_init(tmp_vault):
    ledger = Ledger(tmp_vault)
    ledger.init()

    assert LedgerReader(ledger).events(tip=ledger.tip()[0]) == ()


def test_reader_filters_out_of_scope_ledger_paths(tmp_vault):
    cfg = Config.load(tmp_vault)
    in_scope = tmp_vault / "drafts" / "included.md"
    out_of_scope = tmp_vault / "outside.md"
    in_scope.write_text("included\n", encoding="utf-8")
    out_of_scope.write_text("outside\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    commit(
        ledger,
        "baseline: mixed paths\n\nAttribution-Agent: unknown\nAttribution-Capture: baseline",
        author=cfg.agents["unknown"],
        paths=("drafts/included.md", "outside.md"),
    )

    events = LedgerReader(ledger).events(tip=ledger.tip()[0])
    assert events[0].files == (FileSnapshot("drafts/included.md", None, "included\n"),)


def test_reader_replays_unicode_scoped_path_without_git_quoting(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    path = tmp_vault / "drafts" / "café.md"
    path.write_text("bonjour\n", encoding="utf-8")
    ledger.snapshot(cfg, "drafts/café.md", "human", cfg.agents["human"], "hook")

    events = LedgerReader(ledger).events(tip=ledger.tip()[0])
    assert events[-1].files == (FileSnapshot("drafts/café.md", None, "bonjour\n"),)


def test_reader_replays_only_the_prefix_ending_at_the_requested_tip(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    path = tmp_vault / "drafts" / "frozen.md"
    path.write_text("frozen main\n", encoding="utf-8")
    frozen_tip = ledger.snapshot(
        cfg,
        "drafts/frozen.md",
        "human",
        cfg.agents["human"],
        "hook",
    )
    assert frozen_tip is not None

    path.write_text("advanced main\n", encoding="utf-8")
    advanced_tip = ledger.snapshot(
        cfg,
        "drafts/frozen.md",
        "claude",
        cfg.agents["claude"],
        "hook",
    )
    assert advanced_tip is not None

    events = LedgerReader(ledger).events(tip=frozen_tip)

    assert events[-1].commit == frozen_tip
    assert advanced_tip not in {event.commit for event in events}
    assert events[-1].files == (
        FileSnapshot("drafts/frozen.md", None, "frozen main\n"),
    )
