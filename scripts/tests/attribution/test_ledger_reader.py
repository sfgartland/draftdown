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


def commit_tree(ledger, tree, message, *parents):
    args = ["commit-tree", tree]
    for parent in parents:
        args.extend(("-p", parent))
    return ledger._git(*args, "-m", message).stdout.strip()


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


def test_reader_rejects_declared_agent_with_forged_author(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "forged-author.md"
    path.write_text("baseline\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)

    path.write_text("forged\n", encoding="utf-8")
    forged = commit(
        ledger,
        "forged author\n\nAttribution-Agent: claude\nAttribution-Capture: hook",
        author=cfg.agents["human"],
        paths=("drafts/forged-author.md",),
    )

    with pytest.raises(LedgerFormatError, match=f"{forged}: author does not match"):
        LedgerReader(ledger).events(tip=forged)


def test_reader_rejects_empty_baseline_with_forged_author(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    forged = commit(
        ledger,
        "baseline: forged\n\nAttribution-Agent: unknown\nAttribution-Capture: baseline",
        author=cfg.agents["human"],
    )

    with pytest.raises(LedgerFormatError, match=f"{forged}: author does not match"):
        LedgerReader(ledger).events(tip=forged)


def test_reader_rejects_baseline_that_is_not_unknown(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    bad_baseline = commit(
        ledger,
        "baseline: wrong agent\n\nAttribution-Agent: human\nAttribution-Capture: baseline",
        author=cfg.agents["human"],
    )

    with pytest.raises(
        LedgerFormatError, match=f"{bad_baseline}: baseline must be unknown"
    ):
        LedgerReader(ledger).events(tip=ledger.tip()[0])


def test_reader_rejects_later_unknown_baseline(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "later-baseline.md"
    path.write_text("initial\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)

    path.write_text("reset\n", encoding="utf-8")
    later_baseline = commit(
        ledger,
        "baseline: reset\n\nAttribution-Agent: unknown\nAttribution-Capture: baseline",
        author=cfg.agents["unknown"],
        paths=("drafts/later-baseline.md",),
    )

    with pytest.raises(
        LedgerFormatError, match=f"{later_baseline}: baseline must be first"
    ):
        LedgerReader(ledger).events(tip=later_baseline)


@pytest.mark.parametrize("paths", [(), ("drafts/later-unknown.md",)])
def test_reader_rejects_later_unknown_nonbaseline_event(tmp_vault, paths):
    cfg = Config.load(tmp_vault)
    initial = tmp_vault / "drafts" / "initial.md"
    initial.write_text("initial\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    if paths:
        (tmp_vault / paths[0]).write_text("later\n", encoding="utf-8")
    later_unknown = commit(
        ledger,
        "later unknown\n\nAttribution-Agent: unknown\nAttribution-Capture: hook",
        author=cfg.agents["unknown"],
        paths=paths,
    )

    with pytest.raises(LedgerFormatError, match=f"{later_unknown}: unknown agent"):
        LedgerReader(ledger).events(tip=later_unknown)


def test_reader_requires_unknown_baseline_as_first_content_event(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "wrong-first.md"
    path.write_text("wrong first\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    wrong_first = commit(
        ledger,
        "snapshot: wrong first\n\nAttribution-Agent: unknown\nAttribution-Capture: hook",
        author=cfg.agents["unknown"],
        paths=("drafts/wrong-first.md",),
    )

    with pytest.raises(
        LedgerFormatError,
        match=f"{wrong_first}: first content event must be unknown baseline",
    ):
        LedgerReader(ledger).events(tip=wrong_first)


def test_reader_omits_only_empty_administrative_init(tmp_vault):
    ledger = Ledger(tmp_vault)
    ledger.init()

    assert LedgerReader(ledger).events(tip=ledger.tip()[0]) == ()


def test_reader_allows_explicit_empty_unknown_baseline_before_content(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    path = tmp_vault / "drafts" / "after-empty-baseline.md"
    path.write_text("content\n", encoding="utf-8")
    content = ledger.snapshot(
        cfg,
        "drafts/after-empty-baseline.md",
        "human",
        cfg.agents["human"],
        "hook",
    )

    events = LedgerReader(ledger).events(tip=content)
    assert [event.capture for event in events] == ["baseline", "hook"]


def test_reader_rejects_merge_history(tmp_vault):
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "merge.md"
    path.write_text("baseline\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    baseline = ledger.baseline(cfg)

    path.write_text("left\n", encoding="utf-8")
    left = ledger.snapshot(cfg, "drafts/merge.md", "human", cfg.agents["human"], "hook")
    tree = ledger._git("rev-parse", f"{left}^{{tree}}").stdout.strip()
    side = commit_tree(
        ledger,
        tree,
        "side branch\n\nAttribution-Agent: human\nAttribution-Capture: hook",
        baseline,
    )
    merge = commit_tree(
        ledger,
        tree,
        "merge branch\n\nAttribution-Agent: human\nAttribution-Capture: hook",
        left,
        side,
    )
    ledger._git("update-ref", "refs/heads/main", merge)

    with pytest.raises(
        LedgerFormatError, match=f"{merge}: merge commits are unsupported"
    ):
        LedgerReader(ledger).events(tip=merge)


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


@pytest.mark.parametrize(
    ("destination", "label"),
    (
        ("projects/_Archive/paper.md", "archive-move"),
        ("outside.md", "out-of-scope-move"),
    ),
)
def test_reader_deletes_the_source_when_a_rename_leaves_scope(
    tmp_vault, destination, label
):
    """A rename out of scope removes the source from the covered corpus.

    Dropping the whole entry left the in-scope source in the derived current
    state forever, so reports kept describing a file that no longer exists.
    """
    cfg = Config.load(tmp_vault)
    source = tmp_vault / "projects" / "live" / "paper.md"
    source.parent.mkdir(parents=True)
    source.write_text("finished project prose\n", encoding="utf-8")
    ledger = Ledger(tmp_vault)
    ledger.init()
    commit(
        ledger,
        f"baseline: {label}\n\nAttribution-Agent: unknown\nAttribution-Capture: baseline",
        author=cfg.agents["unknown"],
        paths=("projects",),
    )

    target = tmp_vault / destination
    target.parent.mkdir(parents=True, exist_ok=True)
    source.rename(target)
    commit(
        ledger,
        "catchup: archived\n\nAttribution-Agent: human\nAttribution-Capture: catchup",
        author=cfg.agents["human"],
        paths=("projects", target.parent.relative_to(tmp_vault).as_posix() or "."),
    )

    events = LedgerReader(ledger).events(tip=ledger.tip()[0])

    assert not cfg.in_scope(target)
    assert events[-1].files == (FileSnapshot("projects/live/paper.md", None, None),)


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
